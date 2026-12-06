"""La suite Robot Framework du second processus (rapport de dérive) contre une fausse API HTTP locale : un vrai passage par `robot`."""

import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from tests.donnees import DEBUT, RACINE, indicateur
from tests.test_derive import alerte
from tests.test_robot import robot_disponible

SUITE = RACINE / "rapport_derive.robot"
COURANT = [indicateur("ROAD_001", m, "FREE_FLOW", 0.1 if m % 5 else 0.9) for m in range(80)]
REFERENCE = [indicateur("ROAD_001", m, "FREE_FLOW", [0.2, 0.5, 0.8, 0.95][m % 4]) for m in range(80)]
ALERTES = [alerte(5, 120), alerte(40, 900, accusee=True)]
DEBUT_SEMAINE = DEBUT.strftime("%Y-%m-%dT00:00:00Z")


class Api(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _envoyer(self, statut, corps):
        octets = json.dumps(corps).encode()
        self.send_response(statut)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(octets)))
        self.end_headers()
        self.wfile.write(octets)

    def do_POST(self):
        saisie = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
        if saisie.get("password") == "secret-de-test-12":
            return self._envoyer(200, {"access_token": "jeton-opaque", "token_type": "bearer"})
        self._envoyer(401, {"code": "INVALID_CREDENTIALS"})

    def do_GET(self):
        if self.headers.get("Authorization") != "Bearer jeton-opaque":
            return self._envoyer(401, {"code": "UNAUTHENTICATED"})
        coupe = urlsplit(self.path)
        q = parse_qs(coupe.query)
        if coupe.path == "/api/v1/alerts":
            return self._envoyer(200, {"items": ALERTES, "next_cursor": None})
        lignes = COURANT if q["from"][0] == DEBUT_SEMAINE else REFERENCE
        self._envoyer(200, {"items": lignes, "next_cursor": None})


@unittest.skipUnless(robot_disponible(), "Robot Framework n'est pas installé (pip install -r automation/rpa/requirements.txt)")
class SuiteRobotDerive(unittest.TestCase):
    def setUp(self):
        self.serveur = ThreadingHTTPServer(("127.0.0.1", 0), Api)
        threading.Thread(target=self.serveur.serve_forever, daemon=True).start()
        self.addCleanup(self.serveur.shutdown)
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.sortie = Path(self._tmp.name)

    def lancer(self, mot_de_passe="secret-de-test-12"):
        environnement = {**os.environ, "NOVARIA_RPA_USER": "robot", "NOVARIA_RPA_PASSWORD": mot_de_passe, "NOVARIA_RPA_ATTENTE_S": "0"}
        return subprocess.run(  # noqa: S603  arguments écrits dans ce fichier
            [sys.executable, "-m", "robot", "--outputdir", str(self.sortie / "robot"), "--variable", f"API:http://127.0.0.1:{self.serveur.server_port}",
             "--variable", f"DOSSIER:{self.sortie / 'rapports'}", "--variable", "DEBUT:2026-10-19", str(SUITE)],
            capture_output=True, text=True, env=environnement, cwd=RACINE,
        )

    def test_la_suite_produit_et_depose_le_rapport_de_derive(self):
        resultat = self.lancer()
        self.assertEqual(resultat.returncode, 0, resultat.stdout + resultat.stderr)
        meta = json.loads(next((self.sortie / "rapports").glob("*.json")).read_text(encoding="utf-8"))
        self.assertEqual(meta["file_name"], "rapport-derive-2026-S43.pdf")
        self.assertIn("dérive forte", (self.sortie / "rapports" / "notifications.log").read_text(encoding="utf-8"))

    def test_un_mot_de_passe_refuse_est_notifie_sans_etre_ecrit_dans_les_journaux(self):
        resultat = self.lancer("mauvais-mot-de-passe-1")
        self.assertNotEqual(resultat.returncode, 0)
        journal = (self.sortie / "rapports" / "notifications.log").read_text(encoding="utf-8")
        self.assertIn("Rapport de dérive non produit", journal)
        for fichier in (self.sortie / "robot").glob("*"):
            if fichier.suffix in (".xml", ".html"):
                self.assertNotIn("mauvais-mot-de-passe-1", fichier.read_text(encoding="utf-8", errors="replace"))
