"""Export de `model_runs` vers MLflow (ADR-034) : contre un faux serveur local, sans réseau extérieur ni MLflow installé.

    Linux   : cd ml && python3 -m unittest tests.test_exporter_mlflow
    Windows : cd ml ; py -3 -m unittest tests.test_exporter_mlflow

Ce que les tests prouvent : l'adresse doit être locale en http(s) ; un run est créé une fois et une seule ; les métriques
non numériques sont comptées, pas envoyées ; un run rejeté part avec son motif ; aucun fichier de modèle n'est envoyé ;
`model_runs` n'est pas modifié ; un serveur absent ou en erreur donne un refus clair. Ce qu'ils ne prouvent pas : le
comportement du vrai serveur MLflow (le faux serveur imite les routes `/api/2.0/mlflow/` utilisées ici).
"""

# ruff: noqa: I001  (`tests.support` ajoute `ml/src` au chemin d'import : il doit rester avant les imports du registre)

import base64
import json
import os
import socket
import threading
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, HTTPServer
from io import StringIO
from types import SimpleNamespace
from unittest import mock

from tests import support  # noqa: F401  chemins d'import : avant ceux du registre

from registre import __main__ as cli
from registre import exporter_mlflow as ex
from registre.runs import MemoireRunStore

GIT = "a" * 40
JEU = "b" * 64
MODELE = "c" * 64


class FauxMlflow(BaseHTTPRequestHandler):
    """Les routes de MLflow 2.x que l'export utilise, avec un état en mémoire partagé par la classe de serveur."""

    def log_message(self, *_):  # pas de bruit dans la sortie des tests
        pass

    def _repondre(self, statut, corps):
        octets = json.dumps(corps).encode()
        self.send_response(statut)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(octets)))
        self.end_headers()
        self.wfile.write(octets)

    def _corps(self):
        taille = int(self.headers.get("Content-Length") or 0)
        return json.loads(self.rfile.read(taille)) if taille else {}

    def _autorise(self):
        """Sans identifiants attendus, tout passe ; sinon l'en-tête de base doit être celui du compte attendu."""
        attendu = self.server.etat.get("identifiants")
        if attendu is None:
            return True
        jeton = base64.b64encode(":".join(attendu).encode()).decode()
        if self.headers.get("Authorization") == "Basic " + jeton:
            return True
        self._repondre(401, {"error_code": "UNAUTHENTICATED"})
        return False

    def do_GET(self):
        etat = self.server.etat
        if not self._autorise():
            return
        etat["appels"].append(("GET", self.path))
        if etat.get("panne"):
            return self._repondre(500, {"error_code": "INTERNAL_ERROR", "message": "panne"})
        if "experiments/get-by-name" in self.path:
            if etat["experience"]:
                return self._repondre(200, {"experiment": {"experiment_id": "7"}})
            return self._repondre(404, {"error_code": "RESOURCE_DOES_NOT_EXIST", "message": "absente"})
        self._repondre(404, {"error_code": "ENDPOINT_NOT_FOUND"})

    def do_POST(self):
        etat, corps = self.server.etat, self._corps()
        if not self._autorise():
            return
        etat["appels"].append(("POST", self.path, corps))
        chemin = self.path.rsplit("/api/2.0/mlflow/", 1)[1]
        if chemin == "experiments/create":
            etat["experience"] = True
            return self._repondre(200, {"experiment_id": "7"})
        if chemin == "runs/search":
            marque = corps["filter"].split("'")[1]
            trouves = [{"info": {"run_id": rid}} for rid, tags in etat["runs"].items() if tags.get(ex.ETIQUETTE_RUN) == marque]
            return self._repondre(200, {"runs": trouves})
        if chemin == "runs/create":
            rid = f"m{len(etat['runs']) + 1}"
            etat["runs"][rid] = {t["key"]: t["value"] for t in corps["tags"]}
            return self._repondre(200, {"run": {"info": {"run_id": rid}}})
        if chemin in ("runs/log-batch", "runs/update"):
            return self._repondre(200, {})
        self._repondre(404, {"error_code": "ENDPOINT_NOT_FOUND"})


class Serveur:
    def __enter__(self):
        self.http = HTTPServer(("127.0.0.1", 0), FauxMlflow)
        self.http.etat = {"experience": False, "runs": {}, "appels": []}
        threading.Thread(target=self.http.serve_forever, daemon=True).start()
        self.adresse = f"http://127.0.0.1:{self.http.server_port}"
        self.etat = self.http.etat
        return self

    def __exit__(self, *_):
        self.http.shutdown()
        self.http.server_close()


def run(nom="r1", statut="registered", **plus):
    document = {"run_id": nom, "created_at": datetime(2026, 12, 6, 10, 0, tzinfo=UTC), "git_sha": GIT, "dataset_sha256": JEU, "seed": 42,
                "params": {"modele": "regression-logistique", "reglages": {"c": 1.0, "liste": [1, 2]}},
                "metrics": {"f1_macro": 0.97, "validation": {"rappel": 0.9, "note": "bon", "nan": float("nan"), "vrai": True}}, "status": statut}
    if statut == "registered":
        document.update(model_sha256=MODELE, model_uri="local://" + nom, model_format="lineaire-json", registered_at=datetime(2026, 12, 6, 11, 0, tzinfo=UTC))
    document.update(plus)
    return document


class Adresse(unittest.TestCase):
    def test_une_machine_locale_en_http_est_acceptee(self):
        for adresse in ("http://127.0.0.1:5000", "http://localhost:5000/", "https://localhost", "http://[::1]:5000"):
            self.assertFalse(ex.verifier_adresse(adresse).endswith("/"), adresse)

    def test_tout_le_reste_est_refuse(self):
        for adresse in ("http://exemple.org:5000", "https://10.0.0.5", "file:///etc/passwd", "ftp://127.0.0.1", "127.0.0.1:5000", ""):
            with self.assertRaises(ex.ExportRefuse, msg=adresse):
                ex.ClientMlflow(adresse)


class Conversions(unittest.TestCase):
    def test_cle_et_aplatissement(self):
        self.assertEqual(ex.cle("a b/c é#"), "a b/c __")
        self.assertEqual(ex.aplatir({"a": {"b": 1, "c": {"d": 2}}, "e": 3}), {"a.b": 1, "a.c.d": 2, "e": 3})

    def test_les_metriques_non_numeriques_sont_comptees_pas_envoyees(self):
        envoyees, ignorees = ex.metriques(run())
        self.assertEqual({m["key"]: m["value"] for m in envoyees}, {"f1_macro": 0.97, "validation.rappel": 0.9})
        self.assertEqual(ignorees, 3)  # texte, NaN, booléen
        self.assertTrue(all(m["timestamp"] == int(datetime(2026, 12, 6, 10, tzinfo=UTC).timestamp() * 1000) for m in envoyees))

    def test_les_listes_de_metriques_sont_exportees_par_rang(self):
        document = run(metrics={"validation": {"gain": [0.2, 0.22, 0.25], "mae": [2.1, None]}, "conditions": [{"valeur": 1.5, "libelle": "x"}]})
        envoyees, ignorees = ex.metriques(document)
        self.assertEqual({m["key"]: m["value"] for m in envoyees},
                         {"validation.gain.0": 0.2, "validation.gain.1": 0.22, "validation.gain.2": 0.25, "validation.mae.0": 2.1, "conditions.0.valeur": 1.5})
        self.assertEqual(ignorees, 2, "le texte et None sont comptés, pas envoyés")

    def test_au_dela_de_la_limite_de_mlflow_les_metriques_sont_comptees_pas_envoyees(self):
        envoyees, ignorees = ex.metriques(run(metrics={"serie": list(range(ex.MAX_METRIQUES + 5))}))
        self.assertEqual((len(envoyees), ignorees), (ex.MAX_METRIQUES, 5))

    def test_les_parametres_portent_la_graine_et_tronquent_avec_une_marque(self):
        parametres = {p["key"]: p["value"] for p in ex.parametres(run(params={"long": "x" * 900, "liste": [1, 2]}))}
        self.assertEqual(parametres["seed"], "42")
        self.assertEqual(parametres["liste"], "[1, 2]")
        self.assertEqual(len(parametres["long"]), ex.TAILLE_PARAMETRE)
        self.assertTrue(parametres["long"].endswith("…"))

    def test_les_etiquettes_relient_a_la_source_de_verite(self):
        tags = {t["key"]: t["value"] for t in ex.etiquettes(run("r2", "rejected", reason="sous le seuil", git_dirty=True))}
        self.assertEqual(tags[ex.ETIQUETTE_RUN], "r2")
        self.assertEqual((tags["novaria.status"], tags["novaria.reason"], tags["novaria.git_dirty"]), ("rejected", "sous le seuil", "True"))
        self.assertEqual((tags["novaria.git_sha"], tags["novaria.dataset_sha256"]), (GIT, JEU))
        self.assertNotIn("novaria.model_sha256", tags, "un run rejeté n'a pas de modèle")


class Export(unittest.TestCase):
    def test_un_run_est_cree_une_fois_et_une_seule(self):
        with Serveur() as s:
            client = ex.ClientMlflow(s.adresse)
            premier = ex.exporter([run("r1"), run("r2", "rejected", reason="rappel trop bas")], client)
            second = ex.exporter([run("r1"), run("r2", "rejected", reason="rappel trop bas")], client)
        self.assertEqual((premier["crees"], premier["deja_presents"]), (["r1", "r2"], []))
        self.assertEqual((second["crees"], second["deja_presents"]), ([], ["r1", "r2"]))
        self.assertEqual(len(s.etat["runs"]), 2)
        self.assertEqual(premier["valeurs_ignorees"], 6)

    def test_l_experience_est_creee_si_elle_manque_et_relue_sinon(self):
        with Serveur() as s:
            ex.exporter([run()], ex.ClientMlflow(s.adresse))
            self.assertEqual(sum(1 for a in s.etat["appels"] if a[1].endswith("experiments/create")), 1)
            ex.exporter([], ex.ClientMlflow(s.adresse))
            self.assertEqual(sum(1 for a in s.etat["appels"] if a[1].endswith("experiments/create")), 1)

    def test_le_contenu_envoye_est_seulement_parametres_metriques_etiquettes_et_dates(self):
        with Serveur() as s:
            ex.exporter([run()], ex.ClientMlflow(s.adresse))
        envoyes = {a[1].rsplit("/", 1)[1]: a[2] for a in s.etat["appels"] if a[0] == "POST"}
        self.assertEqual(envoyes["create"]["run_name"], "r1")
        self.assertEqual(envoyes["create"]["experiment_id"], "7")
        self.assertEqual({m["key"] for m in envoyes["log-batch"]["metrics"]}, {"f1_macro", "validation.rappel"})
        self.assertEqual(envoyes["update"]["status"], "FINISHED")
        self.assertEqual(envoyes["update"]["end_time"], int(datetime(2026, 12, 6, 11, tzinfo=UTC).timestamp() * 1000))
        texte = json.dumps(envoyes)
        for interdit in ("model_uri", "local://", "pickle"):
            self.assertNotIn(interdit, texte, "aucun chemin ni fichier de modèle n'est envoyé")

    def test_un_run_rejete_n_a_pas_de_date_d_enregistrement(self):
        with Serveur() as s:
            ex.exporter([run("r3", "rejected", reason="x")], ex.ClientMlflow(s.adresse))
        fin = [a for a in s.etat["appels"] if a[0] == "POST" and a[1].endswith("runs/update")][0][2]["end_time"]
        self.assertEqual(fin, int(datetime(2026, 12, 6, 10, tzinfo=UTC).timestamp() * 1000))

    def test_une_panne_du_serveur_est_une_erreur_claire(self):
        with Serveur() as s:
            s.etat["panne"] = True
            with self.assertRaises(ex.ErreurMlflow) as e:
                ex.exporter([run()], ex.ClientMlflow(s.adresse))
        self.assertEqual((e.exception.statut, e.exception.code_mlflow), (500, "INTERNAL_ERROR"))

    def test_un_serveur_absent_est_un_refus_pas_une_trace(self):
        with socket.socket() as libre:
            libre.bind(("127.0.0.1", 0))
            port = libre.getsockname()[1]
        with self.assertRaises(ex.ExportRefuse) as e:
            ex.exporter([run()], ex.ClientMlflow(f"http://127.0.0.1:{port}", delai_s=1))
        self.assertIn("injoignable", str(e.exception))


class Identifiants(unittest.TestCase):
    def test_le_compte_est_envoye_en_authentification_de_base(self):
        with Serveur() as s:
            s.etat["identifiants"] = ("entrainement", "secret-d-essai")
            bilan = ex.exporter([run()], ex.ClientMlflow(s.adresse, identifiants=("entrainement", "secret-d-essai")))
        self.assertEqual(bilan["crees"], ["r1"])

    def test_sans_compte_ou_avec_un_mauvais_compte_le_serveur_refuse(self):
        with Serveur() as s:
            s.etat["identifiants"] = ("entrainement", "secret-d-essai")
            for identifiants in (None, ("entrainement", "autre")):
                with self.assertRaises(ex.ErreurMlflow) as e:
                    ex.exporter([run()], ex.ClientMlflow(s.adresse, identifiants=identifiants))
                self.assertEqual((e.exception.statut, e.exception.code_mlflow), (401, "UNAUTHENTICATED"))

    def test_le_compte_vient_de_l_environnement_de_mlflow(self):
        with mock.patch.dict(os.environ, {"MLFLOW_TRACKING_USERNAME": "u", "MLFLOW_TRACKING_PASSWORD": "p"}):
            self.assertEqual(ex.ClientMlflow.depuis_l_environnement("http://127.0.0.1:5000").identifiants, ("u", "p"))
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertIsNone(ex.ClientMlflow.depuis_l_environnement("http://127.0.0.1:5000").identifiants)

    def test_une_reponse_d_erreur_qui_n_est_pas_du_json_objet_reste_une_erreur_claire(self):
        class Texte(BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass

            def do_GET(self):
                self.send_response(502)
                self.send_header("Content-Length", "2")
                self.end_headers()
                self.wfile.write(b"[]")

        http = HTTPServer(("127.0.0.1", 0), Texte)
        threading.Thread(target=http.serve_forever, daemon=True).start()
        try:
            with self.assertRaises(ex.ErreurMlflow) as e:
                ex.ClientMlflow(f"http://127.0.0.1:{http.server_port}").experience()
        finally:
            http.shutdown()
            http.server_close()
        self.assertEqual((e.exception.statut, e.exception.code_mlflow), (502, ""))


class Commande(unittest.TestCase):
    def lancer(self, adresse, runs):
        store = MemoireRunStore()
        for r in runs:
            store.inserer(r)
        sortie, erreur = StringIO(), StringIO()
        with mock.patch.object(cli, "registre", return_value=SimpleNamespace(runs=store)), redirect_stdout(sortie), redirect_stderr(erreur):
            code = cli.main(["exporter-mlflow", "--adresse", adresse])
        return code, sortie.getvalue(), erreur.getvalue(), store

    def test_la_commande_exporte_et_ne_modifie_pas_model_runs(self):
        with Serveur() as s:
            avant = [run("r1"), run("r2", "rejected", reason="x")]
            code, sortie, _, store = self.lancer(s.adresse, avant)
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(sortie)["crees"], ["r1", "r2"])
        self.assertEqual(store.lister(), sorted(avant, key=lambda d: d["created_at"]))

    def test_une_adresse_distante_donne_le_code_1(self):
        code, _, erreur, _ = self.lancer("http://exemple.org:5000", [run()])
        self.assertEqual(code, 1)
        self.assertIn("Export refusé", erreur)

    def test_une_panne_du_serveur_donne_le_code_1(self):
        with Serveur() as s:
            s.etat["panne"] = True
            code, _, erreur, _ = self.lancer(s.adresse, [run()])
        self.assertEqual(code, 1)
        self.assertIn("Export en échec", erreur)


if __name__ == "__main__":
    unittest.main()
