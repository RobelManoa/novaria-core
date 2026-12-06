"""Le réseau de prévision (IA-16) dans le registre : enregistré, jamais « en service » (sans PyTorch, sans MongoDB).

    Linux   : cd ml && python3 -m unittest tests.test_importer_ia16
    Windows : cd ml ; py -3 -m unittest tests.test_importer_ia16

Ce que les tests prouvent : la règle d'acceptation (bat la persistance aux trois horizons, sur la validation seulement), un run
accepté stocke le fichier du réseau et n'écrit **pas** le pointeur `en-service.json`, le classificateur en service reste celui
d'avant, un classificateur ne se promeut pas « hors service », un réseau ne devient pas le classificateur, et le test n'est pas
lu. Le script `prevision.enregistrer_reseau` (PyTorch) n'est pas lancé ici ; son essai réel est dit dans `ml/registry/README.md`.
"""

# ruff: noqa: I001  (`tests.support` ajoute `ml/src` au chemin d'import : il doit rester avant les imports du registre)

import importlib.util
import json
import tempfile
import unittest
from datetime import UTC, datetime
from pathlib import Path

from tests import support  # noqa: F401  chemins d'import

from registre import importer_ia16 as imp
from registre.registre import FORMAT_RESEAU, POINTEUR, Registre, RegistreErreur, nom_du_format
from registre.runs import MemoireRunStore
from stockage import StockageLocal
from tests.test_registre import octets_de_modele, run_pret

NUMPY = importlib.util.find_spec("numpy") is not None
T0 = datetime(2026, 12, 6, 12, 0, tzinfo=UTC)
GIT = "d" * 40
JEU = "e" * 64


def epoque(numero, mae, gains):
    return {"epoque": numero, "perte": 1.0, "mae_validation": mae, "gain_5_15_30": gains}


def journal(gains_finaux=(0.2, 0.22, 0.25)):
    return {"persistance_validation": {"1": 2.0, "3": 3.0, "6": 4.0}, "epoques": [
        epoque(1, [2.5, 2.7, 3.2, 3.4, 3.7, 4.2], [-0.25, -0.07, -0.05]),
        epoque(2, [1.6, 1.8, 2.3, 2.6, 2.9, 3.0], list(gains_finaux)),
        epoque(3, [1.7, 1.9, 2.4, 2.7, 3.0, 3.1], [0.15, 0.2, 0.22]),
    ]}


def octets_du_reseau() -> bytes:
    from tests.test_lecteur_reseau import _document, _octets

    return _octets(_document(0.01))


class Regle(unittest.TestCase):
    def test_la_meilleure_epoque_est_celle_du_meilleur_score(self):
        self.assertEqual(imp.meilleure_epoque(journal())["epoque"], 2)

    def test_il_faut_battre_la_persistance_aux_trois_horizons(self):
        self.assertEqual(imp.decision(imp.meilleure_epoque(journal())), ("accepté", None))
        juge, raison = imp.decision(imp.meilleure_epoque(journal((0.2, -0.01, 0.25))))
        self.assertEqual(juge, "rejeté")
        self.assertIn("15 min : gain -1,0 %".replace(",", "."), raison)
        self.assertEqual(imp.decision(imp.meilleure_epoque(journal((0.0, 0.1, 0.1))))[0], "rejeté", "un gain nul ne bat pas la persistance")

    def test_les_metriques_disent_que_le_test_n_est_pas_lu(self):
        m = imp.metriques(journal(), imp.meilleure_epoque(journal()))
        self.assertEqual((m["decision"], m["validation"]["epoque_retenue"], m["validation"]["epoques"]), ("accepté", 2, 3))
        self.assertEqual(m["validation"]["mae_persistance_5_15_30"], [2.0, 3.0, 4.0])
        self.assertIn("non lu", m["test"])

    def test_l_identifiant_porte_les_poids_et_le_code(self):
        self.assertEqual(imp.identifiant("a" * 64, GIT, False), "ia16-reseau-aaaaaaaaaa-dddddddd")
        self.assertTrue(imp.identifiant("a" * 64, None, True).endswith("-sans-git-modifie"))


@unittest.skipUnless(NUMPY, "numpy absent (ml/.venv)")
class Enregistrement(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.magasin = StockageLocal(Path(self._tmp.name))
        self.r = Registre(MemoireRunStore(), self.magasin, lambda: T0)

    def importer(self, jrn=None, **plus):
        return imp.importer(self.r, journal=jrn or journal(), octets_du_modele=octets_du_reseau(), params={"reseau": "essai"}, poids_sha256="a" * 64,
                            git_sha=GIT, git_dirty=False, dataset_sha256=JEU, seed=42, created_at=T0, **plus)

    def test_un_reseau_accepte_est_enregistre_sans_pointeur(self):
        run_id, document, cree = self.importer()
        self.assertTrue(cree)
        self.assertEqual((document["status"], document["model_format"]), ("registered", FORMAT_RESEAU))
        self.assertTrue((Path(self._tmp.name) / run_id / "modele.json").is_file())
        self.assertFalse((Path(self._tmp.name) / POINTEUR).exists(), "le pointeur du classificateur n'est pas écrit")
        self.assertEqual(document["dataset_id"], "metr-la")

    def test_le_reseau_n_est_jamais_le_classificateur_en_service(self):
        run_pret(self.r, "classif-1")
        self.r.promouvoir("classif-1", octets_de_modele())
        pointeur_avant = (Path(self._tmp.name) / POINTEUR).read_bytes()
        self.importer()
        self.assertEqual(self.r.en_service()["run_id"], "classif-1")
        self.assertEqual((Path(self._tmp.name) / POINTEUR).read_bytes(), pointeur_avant)

    def test_sans_classificateur_aucun_modele_n_est_en_service_malgre_le_reseau(self):
        self.importer()
        self.assertIsNone(self.r.en_service())

    def test_un_reseau_rejete_laisse_sa_trace_sans_fichier(self):
        run_id, document, _ = self.importer(journal((0.2, -0.05, 0.25)))
        self.assertEqual(document["status"], "rejected")
        self.assertIn("ne bat pas la persistance", document["reason"])
        self.assertNotIn("model_sha256", document)
        self.assertFalse((Path(self._tmp.name) / run_id).exists())

    def test_relancer_ne_cree_pas_de_doublon(self):
        premier, _, cree = self.importer()
        second, _, cree_encore = self.importer()
        self.assertEqual((premier, cree, cree_encore), (second, True, False))
        self.assertEqual(len(self.r.runs.lister()), 1)

    def test_un_reseau_ne_se_promeut_pas_en_service(self):
        run_pret(self.r, "r-reseau")
        with self.assertRaises(RegistreErreur) as e:
            self.r.promouvoir("r-reseau", octets_du_reseau())
        self.assertIn("en_service=False", str(e.exception))
        self.assertEqual(self.r.runs.obtenir("r-reseau")["status"], "trained")

    def test_un_classificateur_ne_se_promeut_pas_hors_service(self):
        run_pret(self.r, "r-classif")
        with self.assertRaises(RegistreErreur) as e:
            self.r.promouvoir("r-classif", octets_de_modele(), en_service=False)
        self.assertIn("en service", str(e.exception))

    def test_un_reseau_enregistre_ne_se_remet_pas_en_service(self):
        run_id, _, _ = self.importer()
        with self.assertRaises(RegistreErreur) as e:
            self.r.remettre_en_service(run_id)
        self.assertIn("réseau de prévision", str(e.exception))

    def test_un_fichier_qui_n_est_aucun_des_deux_formats_est_refuse(self):
        run_pret(self.r, "r-faux")
        with self.assertRaises(RegistreErreur):
            self.r.promouvoir("r-faux", json.dumps({"format": "autre"}).encode(), en_service=False)
        with self.assertRaises(RegistreErreur):
            self.r.promouvoir("r-faux", b"\x80pas du json")

    def test_la_lignee_d_un_reseau_n_a_ni_ecart_ni_avertissement_de_pointeur(self):
        from registre import lignee

        _, document, _ = self.importer()
        resultat = lignee.verifier_la_chaine(document, self.magasin, depot=Path(self._tmp.name))
        self.assertEqual(resultat.ecarts, [])
        self.assertEqual([a for a in resultat.avertissements if "pointeur" in a], [])
        self.assertTrue(any("réseau de prévision" in v for v in resultat.verifie))
        self.assertFalse(resultat.chaine["en_service"])

    def test_un_fichier_de_reseau_altere_est_vu_par_la_lignee(self):
        from registre import lignee

        run_id, document, _ = self.importer()
        chemin = Path(self._tmp.name) / run_id / "modele.json"
        chemin.chmod(0o644)
        chemin.write_bytes(chemin.read_bytes() + b" ")
        self.assertTrue(any("empreinte" in e for e in lignee.verifier_la_chaine(document, self.magasin, depot=Path(self._tmp.name)).ecarts))

    def test_l_empreinte_du_fichier_metr_la_se_recalcule_avec_jeu(self):
        from unittest import mock

        from registre import lignee

        _, document, _ = self.importer()
        racine = Path(self._tmp.name) / "racine"
        (racine / "data" / "datasets" / "metr-la").mkdir(parents=True)
        fichier = racine / "data" / "datasets" / "metr-la" / "metr-la.h5"
        with mock.patch.object(lignee, "RACINE", racine):
            absent = lignee.verifier_la_chaine(document, self.magasin, jeu=racine, depot=Path(self._tmp.name))
            fichier.write_bytes(b"contenu")
            autre = lignee.verifier_la_chaine(document, self.magasin, jeu=racine, depot=Path(self._tmp.name))
            import hashlib

            fichier.write_bytes(b"x")
            document["dataset_sha256"] = hashlib.sha256(b"x").hexdigest()
            bon = lignee.verifier_la_chaine(document, self.magasin, jeu=racine, depot=Path(self._tmp.name))
        self.assertTrue(any("absent du disque" in n for n in absent.non_verifie))
        self.assertTrue(any("n'a pas l'empreinte" in e for e in autre.ecarts))
        self.assertTrue(any("METR-LA du disque est celui" in v for v in bon.verifie))

    def test_le_nom_du_format_est_reconnu(self):
        self.assertEqual(nom_du_format(octets_du_reseau()), FORMAT_RESEAU)
        self.assertNotEqual(nom_du_format(octets_de_modele()), FORMAT_RESEAU)


if __name__ == "__main__":
    unittest.main()
