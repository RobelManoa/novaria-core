"""Second processus du robot (ADR-019, 06/12/2026) : dérive des indicateurs et alertes de courte durée, sans réseau.

    Linux   : python3 -m unittest discover -s automation/rpa/tests -t automation/rpa -p "test_derive.py"
    Windows : py -3 -m unittest discover -s automation\\rpa\\tests -t automation\\rpa -p "test_derive.py"

Ce que les tests prouvent : le PSI vaut 0 sur deux distributions identiques et grandit quand elles s'écartent ; il refuse de
conclure sur un échantillon trop pauvre ; une alerte résolue en moins de cinq minutes est comptée comme de courte durée ; le
rapport dit que les données sont simulées et que l'indice de fausse alerte n'est pas une mesure ; le dépôt ne remplace pas le
rapport hebdomadaire ; les erreurs et les reprises sont celles du premier processus. Ce qu'ils ne prouvent pas : que les seuils
du PSI conviennent à nos données (ce sont des conventions) ni le comportement sur la vraie pile.
"""

import json
import shutil
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import UTC, datetime, timedelta
from io import StringIO
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from rapport import __main__ as principal
from rapport import api, chaine, contenu_derive, depot, derive, periode
from tests.donnees import DEBUT, indicateur

ENV = {"NOVARIA_RPA_USER": "robot", "NOVARIA_RPA_PASSWORD": "secret-de-test-12"}
MAINTENANT = datetime(2026, 10, 26, 6, 0, tzinfo=UTC)
SEMAINE = periode.semaine_de(DEBUT.date())
AVANT = chaine.periode_de_reference(SEMAINE)


def serie(n, ratio, etat="FREE_FLOW"):
    return api.Indicateurs([indicateur("ROAD_001", m, etat, ratio) for m in range(n)], tronque=False)


def repartie(n, valeurs):
    return api.Indicateurs([indicateur("ROAD_001", m, "FREE_FLOW", valeurs[m % len(valeurs)]) for m in range(n)], tronque=False)


def alerte(ouverte, resolue_apres_s=None, accusee=False, genre="CONGESTION"):
    debut = DEBUT + timedelta(minutes=ouverte)
    return {"alert_id": f"a{ouverte}", "kind": genre, "state": "RESOLVED" if resolue_apres_s is not None else "CREATED",
            "opened_at": debut.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "resolved_at": (debut + timedelta(seconds=resolue_apres_s)).strftime("%Y-%m-%dT%H:%M:%SZ") if resolue_apres_s is not None else None,
            "acknowledged_at": debut.strftime("%Y-%m-%dT%H:%M:%SZ") if accusee else None}


class Psi(unittest.TestCase):
    def test_deux_distributions_identiques_donnent_zero(self):
        valeurs = [0.2, 0.5, 0.8, 0.95] * 20
        self.assertAlmostEqual(derive.psi(valeurs, list(valeurs)), 0.0)

    def test_l_ecart_grandit_avec_la_dérive_et_les_niveaux_suivent(self):
        base = [0.2, 0.5, 0.8, 0.95] * 20
        legere = [0.2, 0.5, 0.8, 0.95] * 17 + [0.25] * 12  # un peu plus de ralentissements
        forte = [0.1] * 60 + [0.2] * 20
        a, b, c = derive.psi(base, base), derive.psi(base, legere), derive.psi(base, forte)
        self.assertLess(a, b)
        self.assertLess(b, c)
        self.assertEqual((derive.niveau(a), derive.niveau(c)), ("stable", "forte"))
        self.assertEqual(derive.niveau(0.15), "modérée")
        self.assertEqual(derive.niveau(None), "non évaluée")

    def test_un_echantillon_trop_pauvre_ne_conclut_pas(self):
        self.assertIsNone(derive.psi([0.5] * 29, [0.5] * 100))
        self.assertIsNone(derive.psi([0.5] * 100, [0.5] * 5))

    def test_les_valeurs_hors_bornes_tombent_dans_les_classes_extremes(self):
        self.assertEqual((derive.classe(-0.4), derive.classe(0.0), derive.classe(0.99), derive.classe(5.0)), (0, 0, 9, 11))


class Alertes(unittest.TestCase):
    def test_les_alertes_de_courte_duree_les_non_accusees_et_les_taux(self):
        liste = [alerte(0, 120, accusee=True), alerte(10, 600), alerte(20, None, genre="SENSOR_FAULT"), alerte(30, 299)]
        r = derive.resumer_alertes(liste, troncons_observes=2, jours=7)
        self.assertEqual((r.total, r.resolues, r.courte_duree, r.sans_accuse), (4, 3, 2, 3))
        self.assertEqual(r.par_type, {"CONGESTION": 3, "SENSOR_FAULT": 1})
        self.assertAlmostEqual(r.par_troncon_et_jour, 4 / 14)
        self.assertAlmostEqual(r.courte_duree_par_troncon_et_jour, 2 / 14)

    def test_cinq_minutes_pile_n_est_pas_de_courte_duree(self):
        self.assertEqual(derive.resumer_alertes([alerte(0, derive.DUREE_COURTE_S)], 1, 7).courte_duree, 0)

    def test_sans_troncon_observe_aucun_taux_n_est_invente(self):
        r = derive.resumer_alertes([], 0, 7)
        self.assertEqual((r.total, r.par_troncon_et_jour, r.courte_duree_par_troncon_et_jour), (0, None, None))


class Resume(unittest.TestCase):
    def test_la_part_de_fenetres_sans_etat_et_la_provenance(self):
        courant = api.Indicateurs([indicateur("ROAD_001", 0, "UNKNOWN", None), indicateur("ROAD_001", 1, "FREE_FLOW", 0.9)], tronque=False)
        r = derive.resumer(courant, serie(3, 0.9), [], False, SEMAINE, AVANT)
        self.assertEqual(r.part_inconnue, 0.5)
        self.assertTrue(r.simule)
        self.assertIsNone(r.indice, "deux fenêtres ne suffisent pas à comparer des distributions")

    def test_une_lecture_tronquee_est_dite(self):
        r = derive.resumer(api.Indicateurs([], tronque=True), serie(3, 0.9), [], False, SEMAINE, AVANT)
        self.assertTrue(r.tronque)
        self.assertIsNone(r.ratio_moyen)

    def test_une_periode_sans_donnee_ne_plante_pas(self):
        r = derive.resumer(api.Indicateurs([], False), api.Indicateurs([], False), [], False, SEMAINE, AVANT)
        self.assertEqual((r.niveau, r.part_inconnue, r.alertes.total), ("non évaluée", None, 0))


class FausseApiDerive:
    """Indicateurs selon la période demandée (`from`), alertes de la période ; les appels sont notés."""

    def __init__(self, courant, reference, alertes, mot_de_passe="secret-de-test-12"):
        self.courant, self.reference, self.alertes, self.mot_de_passe, self.appels = courant, reference, alertes, mot_de_passe, []

    def __call__(self, requete):
        self.appels.append((requete.get_method(), requete.full_url))
        corps = requete.data.decode() if requete.data else ""
        if requete.full_url.endswith("/api/v1/auth/login"):
            if json.loads(corps)["password"] != self.mot_de_passe:
                return 401, b'{"code": "INVALID_CREDENTIALS"}'
            return 200, b'{"access_token": "jeton-opaque", "token_type": "bearer"}'
        if dict((k.lower(), v) for k, v in requete.header_items()).get("authorization") != "Bearer jeton-opaque":
            return 401, b'{"code": "UNAUTHENTICATED"}'
        coupe = urlsplit(requete.full_url)
        q = parse_qs(coupe.query)
        if coupe.path == "/api/v1/alerts":
            return 200, json.dumps({"items": self.alertes, "next_cursor": None}).encode()
        lignes = self.courant if q["from"][0] == SEMAINE.api(SEMAINE.debut) else self.reference
        return 200, json.dumps({"items": lignes, "next_cursor": None}).encode()


def donnees_de_derive():
    base = [0.2, 0.5, 0.8, 0.95]
    courant = [indicateur("ROAD_001", m, "FREE_FLOW", 0.1 if m % 5 else 0.9) for m in range(80)]
    reference = [indicateur("ROAD_001", m, "FREE_FLOW", base[m % 4]) for m in range(80)]
    return courant, reference, [alerte(5, 120), alerte(40, 900, accusee=True)]


class Chaine(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.dossier = Path(self._tmp.name) / "rapports"

    def produire(self, fausse=None, **kw):
        return chaine.produire_derive("http://127.0.0.1:8000", self.dossier, debut="2026-10-19", maintenant=MAINTENANT,
                                      envoyer=fausse or FausseApiDerive(*donnees_de_derive()), environnement=ENV, **kw)

    def test_un_rapport_est_produit_de_bout_en_bout_et_nomme_comme_un_rapport_de_derive(self):
        resultat = self.produire()
        pdf = resultat.chemin_pdf.read_bytes()
        self.assertTrue(pdf.startswith(b"%PDF-1.4"))
        self.assertEqual(resultat.metadonnees["file_name"], "rapport-derive-2026-S43.pdf")
        self.assertEqual(resultat.metadonnees["size_bytes"], len(pdf))
        self.assertIn("derive", resultat.metadonnees["title"].lower().replace("é", "e"))

    def test_trois_lectures_en_lecture_seule_et_rien_d_autre(self):
        fausse = FausseApiDerive(*donnees_de_derive())
        self.produire(fausse)
        methodes = [m for m, _ in fausse.appels]
        chemins = [urlsplit(u).path for _, u in fausse.appels]
        self.assertEqual(methodes, ["POST", "GET", "GET", "GET"])
        self.assertEqual(chemins, ["/api/v1/auth/login", "/api/v1/indicators", "/api/v1/indicators", "/api/v1/alerts"])
        debuts = [parse_qs(urlsplit(u).query).get("from") or parse_qs(urlsplit(u).query).get("opened_from") for _, u in fausse.appels[1:]]
        self.assertEqual(debuts, [["2026-10-19T00:00:00Z"], ["2026-10-12T00:00:00Z"], ["2026-10-19T00:00:00Z"]])

    def test_le_rapport_de_derive_ne_remplace_pas_le_rapport_hebdomadaire(self):
        hebdo = depot.identifiant(SEMAINE)
        autre = depot.identifiant(SEMAINE, depot.GENRE_DERIVE)
        self.assertNotEqual(hebdo, autre)
        self.assertEqual(depot.nom_de_fichier(SEMAINE), "rapport-hebdomadaire-2026-S43.pdf")
        resultat = self.produire()
        self.assertEqual(resultat.identifiant, autre)

    def test_relancer_remplace_le_rapport(self):
        self.assertFalse(self.produire().remplace)
        self.assertTrue(self.produire().remplace)
        self.assertEqual(len(list(self.dossier.glob("*.json"))), 1)

    def test_la_notification_dit_le_niveau_de_derive(self):
        self.produire()
        ligne = json.loads((self.dossier / depot.NOM_NOTIFICATIONS).read_text(encoding="utf-8").splitlines()[0])
        self.assertEqual(ligne["niveau"], "INFO")
        self.assertIn("rapport de dérive 2026-S43", ligne["message"])
        self.assertIn("dérive forte", ligne["message"])

    def test_le_contenu_dit_simule_et_n_affirme_pas_une_mesure_de_fausses_alertes(self):
        courant, reference, alertes = donnees_de_derive()
        r = derive.resumer(api.Indicateurs(courant, False), api.Indicateurs(reference, False), alertes, False, SEMAINE, AVANT)
        pdf = contenu_derive.assembler(r, MAINTENANT)
        if not shutil.which("pdftotext"):
            self.skipTest("pdftotext absent")
        chemin = Path(self._tmp.name) / "d.pdf"
        chemin.write_bytes(pdf)
        texte = subprocess.run(["pdftotext", "-layout", str(chemin), "-"], capture_output=True, text=True, check=True).stdout  # noqa: S603, S607  outil de lecture de PDF, chemin de test
        for attendu in ("simulées", "aucun trafic réel", "indice de fausse alerte", "pas une mesure", "conventions d'usage", "Dérive forte"):
            self.assertIn(attendu.lower(), texte.lower())

    def test_sans_echantillon_suffisant_le_rapport_dit_non_evaluee(self):
        fausse = FausseApiDerive([indicateur("ROAD_001", 0)], [indicateur("ROAD_001", 0)], [])
        resultat = self.produire(fausse)
        self.assertTrue(resultat.chemin_pdf.is_file())
        self.assertIn("non évaluée", (self.dossier / depot.NOM_NOTIFICATIONS).read_text(encoding="utf-8"))

    def test_sans_identifiants_rien_n_est_appele(self):
        fausse = FausseApiDerive(*donnees_de_derive())
        with self.assertRaises(chaine.IdentifiantsAbsents):
            chaine.produire_derive("http://x", self.dossier, envoyer=fausse, environnement={})
        self.assertEqual(fausse.appels, [])

    def test_un_mot_de_passe_refuse_n_est_pas_rejoue(self):
        fausse = FausseApiDerive(*donnees_de_derive(), mot_de_passe="autre")
        with self.assertRaises(api.ErreurApi) as e:
            self.produire(fausse, dormir=lambda s: self.fail("aucune attente pour un refus"))
        self.assertFalse(e.exception.transitoire)
        self.assertNotIn("secret-de-test-12", str(e.exception))
        self.assertEqual(len(fausse.appels), 1)

    def test_la_periode_de_reference_est_celle_d_avant(self):
        self.assertEqual((AVANT.debut, AVANT.fin), (SEMAINE.debut - timedelta(days=7), SEMAINE.debut))


class PointDEntree(unittest.TestCase):
    def test_type_derive_appelle_le_second_processus(self):
        appels = []

        def faux(*args, **kw):
            appels.append(args)
            raise api.ErreurApi("API injoignable : essai", transitoire=False)

        sortie, erreur = StringIO(), StringIO()
        from unittest import mock

        with mock.patch.object(principal.chaine, "produire_derive", faux), redirect_stdout(sortie), redirect_stderr(erreur), tempfile.TemporaryDirectory() as dossier:
            code = principal.main(["--type", "derive", "--dossier", dossier])
            journal = (Path(dossier) / depot.NOM_NOTIFICATIONS).read_text(encoding="utf-8")
        self.assertEqual((code, len(appels)), (1, 1))
        self.assertIn("rapport de dérive non produit", journal)

    def test_le_type_par_defaut_reste_le_rapport_hebdomadaire(self):
        from unittest import mock

        with mock.patch.object(principal.chaine, "produire_derive") as derive_, mock.patch.object(principal.chaine, "produire", side_effect=chaine.IdentifiantsAbsents("x")), redirect_stderr(StringIO()):
            self.assertEqual(principal.main([]), 2)
        derive_.assert_not_called()


if __name__ == "__main__":
    unittest.main()
