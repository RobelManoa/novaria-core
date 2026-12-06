"""Règle du rôle `lecteur` du serveur MLflow (ADR-034) : sans MLflow ni Flask.

    Linux   : cd ml && python3 -m unittest tests.test_regles_mlflow
    Windows : cd ml ; py -3 -m unittest tests.test_regles_mlflow

La règle est aussi essayée sur un vrai serveur : `python3 scripts/dev/dev.py mlflow essai` (Windows : `py -3 ...`).
"""

import importlib
import sys
import unittest

from tests import support

sys.path.insert(0, str(support.RACINE_ML / "mlops"))
regles = importlib.import_module("novaria_mlflow.regles")
app = importlib.import_module("novaria_mlflow.app")


class Lecteur(unittest.TestCase):
    def test_il_lit_et_il_cherche(self):
        for methode, chemin in (("GET", "/api/2.0/mlflow/runs/get"), ("get", "/ajax-api/2.0/mlflow/experiments/list"), ("HEAD", "/health"),
                                ("POST", "/api/2.0/mlflow/experiments/search"), ("POST", "/api/2.0/mlflow/runs/search/"),
                                ("POST", "/ajax-api/2.0/mlflow/registered-models/search")):
            with self.subTest(methode=methode, chemin=chemin):
                self.assertFalse(regles.ecriture_refusee("lecteur", methode, chemin))

    def test_il_n_ecrit_rien(self):
        for methode, chemin in (("POST", "/api/2.0/mlflow/experiments/create"), ("POST", "/api/2.0/mlflow/runs/create"),
                                ("POST", "/api/2.0/mlflow/runs/log-batch"), ("POST", "/api/2.0/mlflow/users/create"),
                                ("PATCH", "/api/2.0/mlflow/users/update-password"), ("DELETE", "/api/2.0/mlflow/experiments/delete"),
                                ("PUT", "/api/2.0/mlflow/experiments/update")):
            with self.subTest(methode=methode, chemin=chemin):
                self.assertTrue(regles.ecriture_refusee("lecteur", methode, chemin))

    def test_les_autres_comptes_ne_sont_pas_concernes_par_cette_regle(self):
        for compte in ("entrainement", "admin", None):
            self.assertFalse(regles.ecriture_refusee(compte, "POST", "/api/2.0/mlflow/experiments/create"))


class Fabrique(unittest.TestCase):
    def test_le_module_de_l_application_se_charge_sans_mlflow_ni_flask(self):
        self.assertTrue(callable(app.create_app))


if __name__ == "__main__":
    unittest.main()
