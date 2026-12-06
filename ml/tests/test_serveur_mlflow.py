# ruff: noqa: I001  (`tests.support` ajoute `ml/src` au chemin d'import : il doit rester avant les imports du projet)
"""Démarrage et application du serveur MLflow du projet (ADR-034), sans MLflow, sans Flask et sans Docker.

    Linux   : cd ml && python3 -m unittest tests.test_serveur_mlflow
    Windows : cd ml ; py -3 -m unittest tests.test_serveur_mlflow

Ce que les tests prouvent : le démarrage refuse l'absence ou la faiblesse des mots de passe, écrit une configuration lisible par son seul
propriétaire sans les mots de passe des autres comptes, crée les comptes d'entraînement et de consultation (ou remet leur mot de passe
à l'environnement s'ils existent), n'expose pas les mots de passe au processus du serveur, et l'application refuse l'écriture au seul
compte de consultation. Ce qu'ils ne prouvent pas : le comportement du vrai serveur (`dev.py mlflow essai` le fait).
"""

import json
import os
import stat
import sys
import tempfile
import threading
import types
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest import mock

from tests import support  # noqa: F401  chemins d'import

from serveur_mlflow import app, entrypoint as entree

ENV = {"MLFLOW_ADMIN_PASSWORD": "a" * 20, "MLFLOW_TRAINER_PASSWORD": "b" * 20, "MLFLOW_READER_PASSWORD": "c" * 20}


class Mots(unittest.TestCase):
    def test_sans_mot_de_passe_ou_avec_un_mot_court_le_serveur_ne_demarre_pas(self):
        for manquant in ENV:
            with self.subTest(manquant=manquant), self.assertRaises(SystemExit) as e:
                entree.mots_de_passe({k: v for k, v in ENV.items() if k != manquant})
            self.assertIn(manquant, str(e.exception))
        with self.assertRaises(SystemExit) as e:
            entree.mots_de_passe({**ENV, "MLFLOW_READER_PASSWORD": "court"})
        self.assertIn("trop court", str(e.exception))

    def test_les_trois_comptes_ont_leur_mot_de_passe(self):
        self.assertEqual(entree.mots_de_passe(ENV), {"admin": "a" * 20, "entrainement": "b" * 20, "lecteur": "c" * 20})

    def test_la_configuration_est_lisible_par_son_seul_proprietaire_et_sans_les_autres_mots_de_passe(self):
        with tempfile.TemporaryDirectory() as dossier:
            chemin = os.path.join(dossier, "auth.ini")
            entree.ecrire_configuration(chemin, entree.mots_de_passe(ENV))
            texte = Path(chemin).read_text(encoding="utf-8")
            if os.name != "nt":
                self.assertEqual(stat.S_IMODE(os.stat(chemin).st_mode), 0o600)
        self.assertIn("default_permission = READ", texte)
        self.assertIn("admin_password = " + "a" * 20, texte)
        self.assertNotIn("b" * 20, texte)
        self.assertNotIn("c" * 20, texte)


class FauxMlflow(BaseHTTPRequestHandler):
    """/health, la création de compte (`entrainement` nouveau, `lecteur` déjà présent) et le changement de mot de passe."""

    def log_message(self, *_):
        pass

    def _repondre(self, code):
        self.send_response(code)
        self.send_header("Content-Length", "2")
        self.end_headers()
        self.wfile.write(b"{}")

    def _corps(self):
        return json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")

    def do_GET(self):
        self.server.appels.append(("GET", self.path, None))
        self._repondre(200 if self.path == "/health" else 404)

    def do_POST(self):
        corps = self._corps()
        self.server.appels.append(("POST", self.path, corps))
        self._repondre(400 if corps.get("username") in self.server.existants else 200)

    def do_PATCH(self):
        corps = self._corps()
        self.server.appels.append(("PATCH", self.path, corps))
        self._repondre(self.server.patch_code)


class Comptes(unittest.TestCase):
    def serveur(self, existants=("lecteur",), patch_code=200):
        http = HTTPServer(("127.0.0.1", 0), FauxMlflow)
        http.appels, http.existants, http.patch_code = [], set(existants), patch_code
        threading.Thread(target=http.serve_forever, daemon=True).start()
        self.addCleanup(lambda: (http.shutdown(), http.server_close()))
        patcher = mock.patch.object(entree, "PORT", http.server_port)
        patcher.start()
        self.addCleanup(patcher.stop)
        return http

    def test_le_compte_nouveau_est_cree_et_le_compte_present_est_realigne(self):
        http = self.serveur()
        sortie = []
        with mock.patch("builtins.print", lambda *a, **k: sortie.append(" ".join(map(str, a)))):
            entree.creer_les_comptes(entree.mots_de_passe(ENV), attente_s=5)
        postes = [(m, c["username"]) for m, p, c in http.appels if m == "POST"]
        self.assertEqual(postes, [("POST", "entrainement"), ("POST", "lecteur")])
        patches = [c for m, p, c in http.appels if m == "PATCH"]
        self.assertEqual(patches, [{"username": "lecteur", "password": "c" * 20}])
        self.assertIn("Compte créé : entrainement", sortie)
        self.assertIn("Compte lecteur : mot de passe mis à jour", sortie)
        self.assertFalse(any("b" * 20 in ligne or "c" * 20 in ligne for ligne in sortie), "aucun mot de passe n'est écrit")

    def test_un_mot_de_passe_non_realigne_est_dit(self):
        self.serveur(existants=("lecteur", "entrainement"), patch_code=401)
        sortie = []
        with mock.patch("builtins.print", lambda *a, **k: sortie.append(" ".join(map(str, a)))):
            entree.creer_les_comptes(entree.mots_de_passe(ENV), attente_s=5)
        self.assertEqual(sum("NON mis à jour (401)" in ligne for ligne in sortie), 2)

    def test_un_serveur_qui_ne_repond_pas_est_dit_sans_planter(self):
        sortie = []
        with mock.patch.object(entree, "PORT", 1), mock.patch.object(entree.time, "sleep", lambda s: None), mock.patch("sys.stderr") as erreur:
            with mock.patch.object(entree.time, "monotonic", side_effect=[0, 0, 1000]):
                entree.creer_les_comptes(entree.mots_de_passe(ENV), attente_s=1)
        self.assertTrue(erreur.write.called)
        self.assertEqual(sortie, [])


class Demarrage(unittest.TestCase):
    def test_le_serveur_demarre_sans_voir_les_mots_de_passe_et_rend_son_code_de_sortie(self):
        class FauxProcessus:
            def __init__(self, commande, env):
                self.commande, self.env, self.arrete = commande, env, False

            def wait(self):
                return 3

            def terminate(self):
                self.arrete = True

        crees = []

        def fabrique(commande, env):
            crees.append(FauxProcessus(commande, env))
            return crees[-1]

        with tempfile.TemporaryDirectory() as dossier:
            with (mock.patch.dict(os.environ, ENV), mock.patch.object(entree, "CONFIG", os.path.join(dossier, "a.ini")),
                  mock.patch.object(entree.subprocess, "Popen", fabrique), mock.patch.object(entree.threading, "Thread") as fil,
                  mock.patch.object(entree.signal, "signal") as signal):
                code = entree.main()
        self.assertEqual(code, 3)
        [serveur] = crees
        self.assertEqual(serveur.commande[:3], ["mlflow", "server", "--app-name"])
        self.assertIn("novaria", serveur.commande)
        self.assertEqual(serveur.env["MLFLOW_AUTH_CONFIG_PATH"], os.path.join(dossier, "a.ini"))
        for variable in ENV:
            self.assertNotIn(variable, serveur.env, "le serveur n'a pas besoin de voir les mots de passe")
        fil.return_value.start.assert_called_once()
        self.assertEqual(signal.call_count, 2)
        arret = signal.call_args_list[0].args[1]
        arret()
        self.assertTrue(serveur.arrete, "un signal d'arrêt arrête le serveur")

    def test_sans_mot_de_passe_rien_n_est_lance(self):
        with mock.patch.dict(os.environ, {}, clear=True), mock.patch.object(entree.subprocess, "Popen") as popen:
            with self.assertRaises(SystemExit):
                entree.main()
        popen.assert_not_called()


class Application(unittest.TestCase):
    """`create_app` avec de faux modules Flask et MLflow : ce qui compte est le crochet posé après l'authentification de MLflow."""

    def monter(self, compte, methode, chemin):
        requete = types.SimpleNamespace(authorization=types.SimpleNamespace(username=compte) if compte else None, method=methode, path=chemin)
        crochets = []
        application = types.SimpleNamespace(before_request=lambda f: crochets.append(f) or f)
        flask = types.ModuleType("flask")
        flask.Response = lambda texte, status: (texte, status)
        flask.request = requete
        mlflow, serveur, auth = types.ModuleType("mlflow"), types.ModuleType("mlflow.server"), types.ModuleType("mlflow.server.auth")
        serveur.app, serveur.auth, auth.create_app = object(), auth, lambda a: application
        mlflow.server = serveur
        modules = {"flask": flask, "mlflow": mlflow, "mlflow.server": serveur, "mlflow.server.auth": auth}
        with mock.patch.dict(sys.modules, modules):
            retourne = app.create_app()
        self.assertIs(retourne, application)
        [crochet] = crochets
        return crochet()

    def test_le_lecteur_qui_ecrit_recoit_un_403(self):
        reponse = self.monter("lecteur", "POST", "/api/2.0/mlflow/experiments/create")
        self.assertEqual(reponse[1], 403)

    def test_le_lecteur_qui_cherche_et_les_autres_comptes_passent(self):
        self.assertIsNone(self.monter("lecteur", "POST", "/api/2.0/mlflow/runs/search"))
        self.assertIsNone(self.monter("entrainement", "POST", "/api/2.0/mlflow/experiments/create"))
        self.assertIsNone(self.monter(None, "POST", "/api/2.0/mlflow/experiments/create"), "sans compte : l'authentification de MLflow répond 401 avant")


if __name__ == "__main__":
    unittest.main()
