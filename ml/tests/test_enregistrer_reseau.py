# ruff: noqa: I001  (`tests.support` ajoute `ml/src` au chemin d'import : il doit rester avant les imports du projet)
"""Le script qui enregistre le réseau de prévision réentraîné (IA-16), sans PyTorch : tout sauf la reconstruction du réseau.

    Linux   : cd ml && python3 -m unittest tests.test_enregistrer_reseau
    Windows : cd ml ; py -3 -m unittest tests.test_enregistrer_reseau

La reconstruction du réseau (`construire`) demande PyTorch et le jeu METR-LA : elle est remplacée ici par des octets fabriqués. Ce que les
tests prouvent : les arguments, la traçabilité (révision Git, jeu, graine), l'enregistrement accepté ou rejeté, la relance sans doublon et
le code de sortie. Ce qu'ils ne prouvent pas : que le réseau reconstruit est le bon (le contrôle de lignée du run réel le fait).
"""

import importlib.util
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import UTC, datetime
from io import StringIO
from pathlib import Path
from unittest import mock

from tests import support  # noqa: F401  chemins d'import

from prevision import enregistrer_reseau as script
from registre.registre import Registre
from registre.runs import MemoireRunStore
from stockage import StockageLocal
from tests.test_importer_ia16 import journal
from tests.test_mise_en_service_prevision import FICHE_COMPLETE, octets_du_reseau

NUMPY = importlib.util.find_spec("numpy") is not None
GIT = "f" * 40


@unittest.skipUnless(NUMPY, "numpy absent (ml/.venv)")
class Script(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        racine = Path(self._tmp.name)
        self.etat, self.journal = racine / "etat.npz", racine / "journal.json"
        self.etat.write_bytes(b"poids de l'essai")
        self.registre = Registre(MemoireRunStore(), StockageLocal(racine / "magasin"), lambda: datetime(2026, 12, 6, 12, tzinfo=UTC))

    def lancer(self, jrn=None, git=GIT, registre=None):
        self.journal.write_text(json.dumps(jrn or journal()), encoding="utf-8")
        sortie, erreur = StringIO(), StringIO()
        with (mock.patch.object(script, "construire", return_value=(octets_du_reseau(FICHE_COMPLETE), {"reseau": "essai"})),
              mock.patch.object(script.tracabilite, "_git", side_effect=lambda *a: git if a[0] == "rev-parse" else ""),
              mock.patch.object(script.tracabilite, "sha256_fichier", return_value="e" * 64),
              mock.patch.object(script, "registre", registre or (lambda: self.registre)), redirect_stdout(sortie), redirect_stderr(erreur)):
            code = script.main(["--etat", str(self.etat), "--journal", str(self.journal)])
        return code, sortie.getvalue(), erreur.getvalue()

    def test_un_reseau_accepte_est_ecrit_avec_sa_tracabilite(self):
        code, sortie, _ = self.lancer()
        self.assertEqual(code, 0)
        self.assertIn("Écrit : ia16-reseau-", sortie)
        self.assertIn("(registered)", sortie)
        [run] = self.registre.runs.lister()
        self.assertEqual((run["git_sha"], run["git_dirty"], run["dataset_id"], run["dataset_sha256"], run["seed"]), (GIT, False, "metr-la", "e" * 64, 42))
        self.assertEqual(run["model_format"], "novaria-modele-reseau")
        self.assertIsNone(self.registre.en_service(), "le réseau n'est pas le classificateur en service")

    def test_relancer_ne_cree_pas_de_doublon(self):
        self.lancer()
        code, sortie, _ = self.lancer()
        self.assertEqual(code, 0)
        self.assertIn("Déjà présent", sortie)
        self.assertEqual(len(self.registre.runs.lister()), 1)

    def test_un_reseau_qui_ne_bat_pas_la_persistance_est_rejete_avec_sa_raison(self):
        code, sortie, _ = self.lancer(journal((0.2, -0.05, 0.25)))
        self.assertEqual(code, 1)
        self.assertIn("(rejected, ne bat pas la persistance", sortie)

    def test_sans_git_la_revision_est_nulle_et_dite_par_le_run(self):
        self.lancer(git="")
        [run] = self.registre.runs.lister()
        self.assertEqual(run["git_sha"], "0" * 40)

    def test_sans_configuration_du_registre_le_code_est_2_et_rien_n_est_ecrit(self):
        def sans_mongo():
            raise script.Configuration("MONGO_URL est absente")

        code, _, erreur = self.lancer(registre=sans_mongo)
        self.assertEqual(code, 2)
        self.assertIn("Configuration : MONGO_URL est absente", erreur)
        self.assertEqual(self.registre.runs.lister(), [])


if __name__ == "__main__":
    unittest.main()
