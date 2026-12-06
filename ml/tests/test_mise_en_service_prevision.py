# ruff: noqa: I001  (`tests.support` ajoute `ml/src` au chemin d'import : il doit rester avant les imports du registre)
"""Mise en service préparée du réseau de prévision (IA-16) : plan, copie octet pour octet, retour arrière (sans PyTorch, sans MongoDB).

    Linux   : cd ml && python3 -m unittest tests.test_mise_en_service_prevision
    Windows : cd ml ; py -3 -m unittest tests.test_mise_en_service_prevision

Ce que les tests prouvent : le plan n'écrit rien ; il refuse un run qui n'est pas un réseau enregistré, un fichier altéré, un nom de
réseau douteux ; il signale ce que l'API et le front-end afficheraient de faux ou de vide (test non lu) ; `appliquer` copie les octets
tels quels (l'empreinte de l'API est celle de `model_runs`), garde le fichier précédent et ne passe pas outre les avertissements sans
accord explicite ; `rétablir` revient en arrière. Ce qu'ils ne prouvent pas : le comportement de la vraie API avec le fichier réel.
"""

import importlib.util
import json
import os
import stat
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import UTC, datetime
from io import StringIO
from pathlib import Path
from unittest import mock

from tests import support  # noqa: F401  chemins d'import

from registre import __main__ as cli
from registre import importer_ia16 as imp
from registre import mise_en_service_prevision as ms
from registre.registre import Registre
from registre.runs import MemoireRunStore
from stockage import StockageLocal
from tests.test_importer_ia16 import GIT, JEU, journal
from tests.test_registre import octets_de_modele, run_pret

NUMPY = importlib.util.find_spec("numpy") is not None
T0 = datetime(2026, 12, 6, 12, 0, tzinfo=UTC)
FICHE_COMPLETE = {
    "reseau": "metr-la", "jeu": "METR-LA", "type_de_source": "REAL_HISTORICAL", "nom": "reseau-spatio-temporel", "version": "1", "poids": 5,
    "entraine_le": "2026-12-06T13:00:00Z", "horizons_min": [5], "variables": ["vitesse des 12 derniers pas"],
    "periodes": {"test": {"debut": "2012-06-01T00:00:00Z", "fin": "2012-06-27T00:00:00Z", "pas": 10}},
    "test": {"5": {"mae_modele": 2.0, "mae_persistance": 2.5, "gain": 0.2, "intervalle_95": [-0.5, -0.4]}},
}
FICHE_SANS_TEST = {"reseau": "metr-la", "jeu": "METR-LA", "periodes": {"test": {"debut": "2012-06-01T00:00:00Z", "fin": "2012-06-27T00:00:00Z", "pas": 10}}}


def octets_du_reseau(meta: dict) -> bytes:
    from tests.test_lecteur_reseau import _document

    document = _document(0.01)
    document["meta"] = meta
    return json.dumps(document).encode("utf-8")


@unittest.skipUnless(NUMPY, "numpy absent (ml/.venv)")
class Plan(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        racine = Path(self._tmp.name)
        self.magasin_dir, self.sortie = racine / "magasin", racine / "modeles"
        self.sortie.mkdir()
        self.magasin = StockageLocal(self.magasin_dir)
        self.r = Registre(MemoireRunStore(), self.magasin, lambda: T0)

    def reseau(self, meta, jrn=None, poids="a" * 64):
        run_id, _, _ = imp.importer(self.r, journal=jrn or journal(), octets_du_modele=octets_du_reseau(meta), params={}, poids_sha256=poids,
                                    git_sha=GIT, git_dirty=False, dataset_sha256=JEU, seed=42, created_at=T0)
        return run_id

    def plan(self, run_id, racine=None):
        """Sans `racine`, un dépôt sans contrat de validation : les avertissements ne dépendent pas du dépôt qui lance les tests."""
        return ms.preparer(self.r.runs, self.magasin, run_id, self.sortie, depot=Path(self._tmp.name), racine=racine or Path(self._tmp.name) / "sans-contrat")

    def test_un_reseau_sans_test_est_applicable_avec_des_avertissements_precis(self):
        p = self.plan(self.reseau(FICHE_SANS_TEST))
        self.assertTrue(p.applicable)
        self.assertEqual(p.fichier, "prevision-metr-la-reseau.json")
        texte = " ".join(p.avertissements)
        for attendu in ("aucun score de test", "jugé sur la période de test", "date d'entraînement", "variables"):
            self.assertIn(attendu, texte)
        self.assertTrue(any("aucun fichier n'est servi" in i for i in p.informations))

    def contrat(self, texte: str) -> Path:
        racine = Path(self._tmp.name) / "avec-contrat"
        (racine / "contracts" / "openapi").mkdir(parents=True, exist_ok=True)
        (racine / "contracts" / "openapi" / "traitement.openapi.yaml").write_text(texte, encoding="utf-8")
        return racine

    def test_un_contrat_qui_porte_la_validation_leve_les_deux_avertissements_sur_le_test(self):
        run_id = self.reseau(FICHE_SANS_TEST)
        racine = self.contrat("    ModelCard:\n      properties:\n        test: {}\n        validation:\n          type: object\n    SpeedNetwork:\n")
        p = self.plan(run_id, racine)
        texte = " ".join(p.avertissements)
        self.assertNotIn("aucun score de test", texte)
        self.assertNotIn("jugé sur la période de test", texte)
        self.assertIn("date d'entraînement", texte, "ce que la fiche ne dit pas reste signalé")
        self.assertTrue(any("ModelCard.validation" in i for i in p.informations))

    def test_un_contrat_sans_validation_ou_illisible_garde_les_avertissements(self):
        run_id = self.reseau(FICHE_SANS_TEST)
        for texte in ("    ModelCard:\n      properties:\n        test: {}\n    SpeedNetwork:\n", "validation: ailleurs que dans ModelCard\n"):
            with self.subTest(texte=texte[:20]):
                self.assertIn("aucun score de test", " ".join(self.plan(run_id, self.contrat(texte)).avertissements))
        self.assertFalse(ms.contrat_porte_la_validation(Path(self._tmp.name) / "absent"))

    def test_une_fiche_complete_n_a_aucun_avertissement(self):
        p = self.plan(self.reseau(FICHE_COMPLETE))
        self.assertEqual((p.applicable, p.avertissements), (True, []))

    def test_le_plan_n_ecrit_rien(self):
        run_id = self.reseau(FICHE_SANS_TEST)
        avant = sorted(str(f) for f in self.sortie.rglob("*"))
        self.plan(run_id)
        self.assertEqual(sorted(str(f) for f in self.sortie.rglob("*")), avant)
        self.assertEqual(avant, [])

    def test_ce_qui_n_est_pas_un_reseau_enregistre_est_refuse(self):
        self.assertIn("aucun run", self.plan("inconnu").ecarts[0])
        rejete = self.reseau(FICHE_COMPLETE, journal((0.2, -0.1, 0.2)), poids="b" * 64)
        self.assertFalse(self.plan(rejete).applicable)
        run_pret(self.r, "classif")
        self.r.promouvoir("classif", octets_de_modele())
        self.assertIn("seul un réseau de prévision enregistré", self.plan("classif").ecarts[0])

    def test_un_fichier_altere_dans_le_magasin_est_refuse_par_la_lignee(self):
        run_id = self.reseau(FICHE_COMPLETE)
        chemin = self.magasin_dir / run_id / "modele.json"
        chemin.chmod(0o644)
        chemin.write_bytes(chemin.read_bytes() + b" ")
        p = self.plan(run_id)
        self.assertFalse(p.applicable)
        self.assertTrue(any("lignée" in e and "empreinte" in e for e in p.ecarts))

    def test_un_nom_de_reseau_douteux_est_refuse(self):
        for nom in ("../metr", "METR LA", ""):
            with self.subTest(nom=nom):
                p = self.plan(self.reseau({**FICHE_COMPLETE, "reseau": nom}, poids=f"{abs(hash(nom)):x}".ljust(64, "0")))
                self.assertFalse(p.applicable)
        with self.assertRaises(ms.MiseEnServiceRefusee):
            ms.nom_du_fichier("a/b")

    def test_appliquer_copie_les_octets_tels_quels_et_garde_le_precedent(self):
        run_id = self.reseau(FICHE_COMPLETE)
        p = self.plan(run_id)
        cible = ms.appliquer(p, self.magasin, self.sortie)
        self.assertEqual(ms.sha256(cible.read_bytes()), self.r.runs.obtenir(run_id)["model_sha256"], "file_sha256 de l'API = model_sha256")
        if os.name != "nt":
            mode = stat.S_IMODE(cible.stat().st_mode)
            self.assertTrue(mode & stat.S_IROTH, "lisible par le conteneur (autre compte)")
            self.assertFalse(mode & stat.S_IWOTH, "jamais modifiable par n'importe qui")
        self.assertFalse(list(self.sortie.glob(f"*{ms.SUFFIXE_PRECEDENT}")), "rien n'était servi avant : pas de précédent")
        cible.write_bytes(b"ancien")  # un autre fichier est servi
        ms.appliquer(p, self.magasin, self.sortie)
        self.assertEqual((self.sortie / (p.fichier + ms.SUFFIXE_PRECEDENT)).read_bytes(), b"ancien")
        self.assertEqual(sorted(f.name for f in self.sortie.iterdir()), [p.fichier, p.fichier + ms.SUFFIXE_PRECEDENT], "aucun fichier temporaire ne reste")

    @unittest.skipIf(os.name == "nt", "umask : sans objet sous Windows")
    def test_un_umask_trop_strict_est_refuse_au_lieu_de_servir_un_fichier_illisible(self):
        p = self.plan(self.reseau(FICHE_COMPLETE))
        ancien = os.umask(0o077)
        try:
            with self.assertRaises(ms.MiseEnServiceRefusee) as e:
                ms.appliquer(p, self.magasin, self.sortie)
        finally:
            os.umask(ancien)
        self.assertIn("umask trop strict", str(e.exception))
        self.assertEqual(list(self.sortie.iterdir()), [], "ni fichier servi, ni fichier temporaire")

    def test_le_code_n_impose_aucune_permission(self):
        """Sonar python:S2612 : pas de `chmod` dans le module ; les droits sont ceux du umask du poste."""
        source = Path(ms.__file__).read_text(encoding="utf-8")
        self.assertNotRegex(source, r"os\.(l|f)?chmod\(|os\.umask\(|0o[0-7]{3}")

    def test_les_avertissements_demandent_un_accord_explicite(self):
        p = self.plan(self.reseau(FICHE_SANS_TEST))
        with self.assertRaises(ms.MiseEnServiceRefusee) as e:
            ms.appliquer(p, self.magasin, self.sortie)
        self.assertIn("accepter explicitement", str(e.exception))
        self.assertEqual(list(self.sortie.iterdir()), [])
        self.assertTrue(ms.appliquer(p, self.magasin, self.sortie, accepter_les_avertissements=True).is_file())

    def test_un_plan_avec_ecart_ne_s_applique_jamais(self):
        with self.assertRaises(ms.MiseEnServiceRefusee):
            ms.appliquer(self.plan("inconnu"), self.magasin, self.sortie, accepter_les_avertissements=True)

    def test_un_fichier_altere_entre_le_plan_et_la_copie_n_est_pas_copie(self):
        run_id = self.reseau(FICHE_COMPLETE)
        p = self.plan(run_id)
        chemin = self.magasin_dir / run_id / "modele.json"
        chemin.chmod(0o644)
        chemin.write_bytes(chemin.read_bytes() + b" ")
        with self.assertRaises(ms.MiseEnServiceRefusee) as e:
            ms.appliquer(p, self.magasin, self.sortie)
        self.assertIn("empreinte", str(e.exception))
        self.assertEqual(list(self.sortie.iterdir()), [])

    def test_retablir_remet_le_precedent_ou_retire_le_fichier(self):
        p = self.plan(self.reseau(FICHE_COMPLETE))
        self.assertIn("rien à rétablir", ms.retablir("metr-la", self.sortie))
        ms.appliquer(p, self.magasin, self.sortie)
        self.assertIn("retiré", ms.retablir("metr-la", self.sortie))
        self.assertEqual(list(self.sortie.iterdir()), [])
        (self.sortie / p.fichier).write_bytes(b"ancien")
        ms.appliquer(p, self.magasin, self.sortie)
        self.assertIn("précédent rétabli", ms.retablir("metr-la", self.sortie))
        self.assertEqual((self.sortie / p.fichier).read_bytes(), b"ancien")
        self.assertEqual(sorted(f.name for f in self.sortie.iterdir()), [p.fichier])

    def test_le_plan_se_lit_en_json(self):
        p = self.plan(self.reseau(FICHE_SANS_TEST))
        d = json.loads(ms.en_json(p))
        self.assertEqual((d["applicable"], d["fichier"]), (True, "prevision-metr-la-reseau.json"))


@unittest.skipUnless(NUMPY, "numpy absent (ml/.venv)")
class Commande(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        racine = Path(self._tmp.name)
        self.sortie = racine / "modeles"
        self.sortie.mkdir()
        self.r = Registre(MemoireRunStore(), StockageLocal(racine / "magasin"), lambda: T0)
        self.run_id, _, _ = imp.importer(self.r, journal=journal(), octets_du_modele=octets_du_reseau(FICHE_SANS_TEST), params={}, poids_sha256="c" * 64,
                                         git_sha=GIT, git_dirty=False, dataset_sha256=JEU, seed=42, created_at=T0)

    def lancer(self, *arguments):
        sortie, erreur = StringIO(), StringIO()
        with (mock.patch.object(cli, "registre", return_value=self.r), mock.patch.object(cli, "RACINE_DU_MAGASIN", self.sortie),
              mock.patch("registre.lignee.RACINE", Path(self._tmp.name)), redirect_stdout(sortie), redirect_stderr(erreur)):
            code = cli.main(list(arguments))
        return code, sortie.getvalue(), erreur.getvalue()

    def test_sans_appliquer_la_commande_montre_le_plan_et_n_ecrit_rien(self):
        code, sortie, _ = self.lancer("mettre-en-service-prevision", self.run_id)
        self.assertEqual(code, 0)
        self.assertTrue(json.loads(sortie[: sortie.rindex("}") + 1])["applicable"])
        self.assertEqual(list(self.sortie.iterdir()), [])

    def test_appliquer_sans_accord_est_refuse_avec_accord_est_fait_puis_retabli(self):
        code, _, erreur = self.lancer("mettre-en-service-prevision", self.run_id, "--appliquer")
        self.assertEqual(code, 1)
        self.assertIn("Mise en service refusée", erreur)
        code, sortie, _ = self.lancer("mettre-en-service-prevision", self.run_id, "--appliquer", "--accepter-les-avertissements")
        self.assertEqual(code, 0)
        self.assertIn("Copié :", sortie)
        self.assertTrue((self.sortie / "prevision-metr-la-reseau.json").is_file())
        code, sortie, _ = self.lancer("retablir-prevision")
        self.assertEqual(code, 0)
        self.assertIn("retiré", sortie)
        self.assertEqual(list(self.sortie.iterdir()), [])

    def test_un_run_inconnu_donne_le_code_1(self):
        code, sortie, _ = self.lancer("mettre-en-service-prevision", "inconnu")
        self.assertEqual(code, 1)
        self.assertIn("aucun run", sortie)


if __name__ == "__main__":
    unittest.main()
