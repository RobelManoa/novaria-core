"""Application MLflow du projet : l'authentification de base de MLflow, puis la règle du `lecteur` (`regles.py`).

Enregistrée sous le nom `novaria` dans le groupe `mlflow.app` (voir `pyproject.toml`) : `mlflow server --app-name novaria`.
Les imports de MLflow et de Flask sont dans la fonction : le module se charge sans eux (essais, couverture).
"""

from novaria_mlflow.regles import ecriture_refusee


def create_app(app=None):
    """Appelée sans argument par gunicorn (comme `mlflow.server.auth:create_app`) : l'application de MLflow est celle par défaut."""
    from flask import Response, request
    from mlflow.server import app as application_mlflow
    from mlflow.server import auth

    application = auth.create_app(app or application_mlflow)

    @application.before_request
    def refuser_l_ecriture_du_lecteur():  # exécuté après l'authentification de MLflow (401 si pas de compte valide)
        autorisation = request.authorization
        if autorisation and ecriture_refusee(autorisation.username, request.method, request.path):
            return Response("Le compte de consultation ne peut rien écrire.", status=403)
        return None

    return application
