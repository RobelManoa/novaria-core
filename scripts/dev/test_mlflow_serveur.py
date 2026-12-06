"""Serveur MLflow du projet (ADR-034) : mots de passe de `.env`, image, compose, démarrage et essais de rôles, sans Docker.

    Linux   : python3 -m unittest discover -s scripts/dev -p "test_mlflow_serveur.py"
    Windows : py -3 -m unittest discover -s scripts/dev -p "test_mlflow_serveur.py"

Ce test prouve que l'image et le compose sont écrits comme l'ADR l'annonce (version épinglée, utilisateur sans droits, port local,
aucun mot de passe écrit) et que le démarrage refuse l'absence ou la faiblesse des mots de passe. Il ne prouve pas que le serveur
démarre : `dev.py mlflow up` puis `dev.py mlflow essai` le font sur un vrai serveur.
"""

import base64
import importlib.util
import os
import re
import stat
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
MLOPS = RACINE / "ml" / "mlops"
sys.path.insert(0, str(Path(__file__).resolve().parent))
import mlflow_serveur as m  # noqa: E402

ENTREE = RACINE / "ml" / "src" / "serveur_mlflow" / "entrypoint.py"
spec = importlib.util.spec_from_file_location("entrypoint_mlflow", ENTREE)
entree = importlib.util.module_from_spec(spec)
spec.loader.exec_module(entree)


class EnvFile(unittest.TestCase):
    def test_les_trois_mots_de_passe_sont_ajoutes_sans_toucher_au_reste(self):
        texte = "A=1\n# commentaire\nB=deux\n"
        nouveau, ajoutees = m.completer_env(texte)
        self.assertEqual(ajoutees, list(m.COMPTES.values()))
        self.assertTrue(nouveau.startswith(texte.rstrip("\n")))
        valeurs = dict(ligne.split("=", 1) for ligne in nouveau.splitlines() if "=" in ligne and not ligne.startswith("#"))
        self.assertTrue(all(len(valeurs[v]) >= 16 for v in m.COMPTES.values()), "au moins 16 caractères")
        self.assertEqual(len({valeurs[v] for v in m.COMPTES.values()}), 3, "trois mots de passe distincts")

    def test_un_second_passage_ne_change_rien(self):
        nouveau, _ = m.completer_env("A=1\n")
        self.assertEqual(m.completer_env(nouveau), (nouveau, []))

    def test_une_valeur_vide_ou_modele_est_remplacee_une_valeur_choisie_est_gardee(self):
        texte = "MLFLOW_ADMIN_PASSWORD=\nMLFLOW_TRAINER_PASSWORD=change-me-local\nMLFLOW_READER_PASSWORD=choisi-par-la-personne\n"
        nouveau, ajoutees = m.completer_env(texte)
        self.assertEqual(ajoutees, ["MLFLOW_ADMIN_PASSWORD", "MLFLOW_TRAINER_PASSWORD"])
        self.assertIn("MLFLOW_READER_PASSWORD=choisi-par-la-personne", nouveau)
        self.assertNotIn("change-me-local", nouveau)


class Fichiers(unittest.TestCase):
    def test_l_image_est_epinglee_sans_root_et_sans_secret(self):
        docker = (MLOPS / "Dockerfile").read_text(encoding="utf-8")
        self.assertRegex(docker, r"(?m)^FROM ghcr\.io/mlflow/mlflow:v\d+\.\d+\.\d+$")
        self.assertRegex(docker, r"(?m)^USER mlflow$")
        self.assertIn("--uid 10001", docker)
        self.assertNotRegex(docker, r"(?i)password\s*=\s*\S")
        self.assertNotRegex(docker, r"(?m)^\s*(RUN\s+)?pip install", "pas de pip install sans --only-binary (Sonar docker:S8541)")

    def test_le_compose_publie_seulement_sur_127_0_0_1_et_exige_les_mots_de_passe(self):
        compose = (MLOPS / "compose.yml").read_text(encoding="utf-8")
        for port in re.findall(r'(?m)^\s+- "([^"]*:\d+:\d+)"', compose):
            self.assertTrue(port.startswith("127.0.0.1:"), port)
        for variable in m.COMPTES.values():
            self.assertIn("${" + variable + ":?", compose, f"{variable} doit être exigée, sans valeur par défaut")
        self.assertIn("no-new-privileges", compose)
        self.assertIn("cap_drop", compose)

    def test_le_nom_de_l_extension_est_le_meme_partout(self):
        self.assertIn("novaria = serveur_mlflow.app:create_app", (MLOPS / "serveur_mlflow-1.0.0.dist-info" / "entry_points.txt").read_text(encoding="utf-8"))
        self.assertIn('"--app-name", "novaria"', ENTREE.read_text(encoding="utf-8"))


class Demarrage(unittest.TestCase):
    ENV = {"MLFLOW_ADMIN_PASSWORD": "a" * 20, "MLFLOW_TRAINER_PASSWORD": "b" * 20, "MLFLOW_READER_PASSWORD": "c" * 20}

    def test_sans_mot_de_passe_le_serveur_ne_demarre_pas(self):
        for manquant in self.ENV:
            with self.subTest(manquant=manquant), self.assertRaises(SystemExit) as e:
                entree.mots_de_passe({k: v for k, v in self.ENV.items() if k != manquant})
            self.assertIn(manquant, str(e.exception))

    def test_un_mot_de_passe_court_est_refuse(self):
        with self.assertRaises(SystemExit) as e:
            entree.mots_de_passe({**self.ENV, "MLFLOW_READER_PASSWORD": "court"})
        self.assertIn("MLFLOW_READER_PASSWORD", str(e.exception))

    def test_la_configuration_est_lisible_par_son_seul_proprietaire(self):
        secrets = entree.mots_de_passe(self.ENV)
        with tempfile.TemporaryDirectory() as dossier:
            chemin = os.path.join(dossier, "auth.ini")
            entree.ecrire_configuration(chemin, secrets)
            texte = Path(chemin).read_text(encoding="utf-8")
            if os.name != "nt":
                self.assertEqual(stat.S_IMODE(os.stat(chemin).st_mode), 0o600)
        self.assertIn("default_permission = READ", texte)
        self.assertIn("admin_username = admin", texte)
        self.assertIn(f"admin_password = {'a' * 20}", texte)
        self.assertNotIn("b" * 20, texte, "les mots de passe des autres comptes ne sont pas dans ce fichier")


class FauxServeur(BaseHTTPRequestHandler):
    """Applique la politique attendue : 401 sans bon compte, 403 pour tout ce qui est écriture du lecteur ou administration."""

    def log_message(self, *_):
        pass

    def _repondre(self, code):
        self.send_response(code)
        self.send_header("Content-Length", "2")
        self.end_headers()
        self.wfile.write(b"{}")

    def do_POST(self):
        self.rfile.read(int(self.headers.get("Content-Length") or 0))
        brut = self.headers.get("Authorization", "")
        if not brut.startswith("Basic "):
            return self._repondre(401)
        compte, _, secret = base64.b64decode(brut[6:]).decode().partition(":")
        if self.server.mots.get(compte) != secret:
            return self._repondre(401)
        if self.path.endswith("/search"):
            return self._repondre(200)
        if compte != "entrainement" or self.path.endswith("/users/create") or self.path.endswith("/runs/create"):
            return self._repondre(403)
        self._repondre(200)


class Essais(unittest.TestCase):
    def lancer(self, mots):
        http = HTTPServer(("127.0.0.1", 0), FauxServeur)
        http.mots = {"entrainement": mots["MLFLOW_TRAINER_PASSWORD"], "lecteur": mots["MLFLOW_READER_PASSWORD"], "admin": mots["MLFLOW_ADMIN_PASSWORD"]}
        threading.Thread(target=http.serve_forever, daemon=True).start()
        try:
            return m.essais_de_roles(f"http://127.0.0.1:{http.server_port}", mots)
        finally:
            http.shutdown()
            http.server_close()

    def test_la_politique_attendue_donne_huit_essais_conformes(self):
        mots = Demarrage.ENV
        lignes = self.lancer(mots)
        self.assertEqual(len(lignes), 8)
        self.assertEqual([(n, a, o) for n, a, o in lignes if a != o], [])

    def test_un_lecteur_qui_peut_ecrire_est_vu_comme_un_ecart(self):
        class Laxiste(FauxServeur):
            def do_POST(self):
                self.rfile.read(int(self.headers.get("Content-Length") or 0))
                self._repondre(200)

        http = HTTPServer(("127.0.0.1", 0), Laxiste)
        threading.Thread(target=http.serve_forever, daemon=True).start()
        try:
            lignes = m.essais_de_roles(f"http://127.0.0.1:{http.server_port}", Demarrage.ENV)
        finally:
            http.shutdown()
            http.server_close()
        ecarts = [n for n, a, o in lignes if a != o]
        self.assertIn("lecteur : création d'expérience refusée", ecarts)
        self.assertIn("sans compte : lecture refusée", ecarts)


class Commande(unittest.TestCase):
    def test_la_commande_est_declaree_avec_ses_quatre_actions(self):
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import dev

        arguments = dev.build_parser().parse_args(["mlflow", "essai"])
        self.assertEqual(arguments.action, "essai")
        for action in ("up", "down", "etat", "essai"):
            dev.build_parser().parse_args(["mlflow", action])
        with self.assertRaises(SystemExit):
            dev.build_parser().parse_args(["mlflow", "supprimer"])

    def test_ml_registre_accepte_les_commandes_documentees(self):
        """Les commandes que `ml/mlops/README.md` et `ml/registry/README.md` donnent doivent passer l'analyse de dev.py."""
        import dev

        for commande in ("exporter-mlflow", "mettre-en-service-prevision", "retablir-prevision", "lignee", "lister"):
            with self.subTest(commande=commande):
                self.assertEqual(dev.build_parser().parse_args(["ml-registre", commande]).commande, commande)
        for commande in dev.ML_REGISTRE_COMMANDES:  # et la CLI du registre les connaît toutes
            self.assertIn(commande, (RACINE / "ml" / "src" / "registre" / "__main__.py").read_text(encoding="utf-8"), commande)


if __name__ == "__main__":
    unittest.main()
