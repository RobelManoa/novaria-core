# Image du serveur de suivi MLflow du projet (ADR-034) : l'image officielle épinglée, plus
#   - un utilisateur sans droits (uid 10001) au lieu de root ;
#   - l'authentification de base de MLflow avec trois rôles (voir src/serveur_mlflow/entrypoint.py), et une extension qui ferme l'écriture au lecteur ;
#   - un démarrage qui refuse de se lancer sans les trois mots de passe (aucun mot de passe par défaut).
# Contexte de construction : ml/ (voir compose.yml). Aucun secret dans l'image : les mots de passe viennent de l'environnement au démarrage (fichier .env, jamais versionné).
FROM ghcr.io/mlflow/mlflow:v2.16.2

RUN useradd --system --uid 10001 --create-home --home-dir /home/mlflow --shell /usr/sbin/nologin mlflow \
 && mkdir -p /mlflow/artifacts \
 && chown -R mlflow:mlflow /mlflow

# L'extension est copiée telle quelle avec ses métadonnées (dist-info) : MLflow la trouve par le groupe `mlflow.app`. Aucun `pip install`
# d'un dossier local : il exécuterait un script de construction (règle Sonar docker:S8541) pour deux fichiers.
COPY src/serveur_mlflow /tmp/build/serveur_mlflow
COPY mlops/serveur_mlflow-1.0.0.dist-info /tmp/build/serveur_mlflow-1.0.0.dist-info
RUN SP="$(python3 -c 'import sysconfig; print(sysconfig.get_paths()["purelib"])')" \
 && cp -r /tmp/build/serveur_mlflow /tmp/build/serveur_mlflow-1.0.0.dist-info "$SP/" \
 && rm -rf /tmp/build

USER mlflow
WORKDIR /home/mlflow
EXPOSE 5000
VOLUME ["/mlflow"]
ENTRYPOINT ["python3", "-m", "serveur_mlflow.entrypoint"]
