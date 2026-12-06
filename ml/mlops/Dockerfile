# Image du serveur de suivi MLflow du projet (ADR-034) : l'image officielle épinglée, plus
#   - un utilisateur sans droits (uid 10001) au lieu de root ;
#   - l'authentification de base de MLflow avec trois rôles (voir src/serveur_mlflow/entrypoint.py), et une extension qui ferme l'écriture au lecteur ;
#   - un démarrage qui refuse de se lancer sans les trois mots de passe (aucun mot de passe par défaut).
# Contexte de construction : ml/ (voir compose.yml). Aucun secret dans l'image : les mots de passe viennent de l'environnement au démarrage (fichier .env, jamais versionné).
FROM ghcr.io/mlflow/mlflow:v2.16.2

RUN useradd --system --uid 10001 --create-home --home-dir /home/mlflow --shell /usr/sbin/nologin mlflow \
 && mkdir -p /mlflow/artifacts \
 && chown -R mlflow:mlflow /mlflow

COPY mlops/pyproject.toml /tmp/novaria-mlflow/pyproject.toml
COPY src/serveur_mlflow /tmp/novaria-mlflow/serveur_mlflow
RUN pip install --no-cache-dir --no-deps /tmp/novaria-mlflow && rm -rf /tmp/novaria-mlflow

USER mlflow
WORKDIR /home/mlflow
EXPOSE 5000
VOLUME ["/mlflow"]
ENTRYPOINT ["python3", "-m", "serveur_mlflow.entrypoint"]
