"""Démarrage du serveur MLflow du projet : trois rôles, aucun mot de passe par défaut (ADR-034).

Rôles (authentification de base de MLflow 2.x, enrichie par l'extension `serveur_mlflow`, `--app-name novaria`) :

| compte | rôle | droits |
|---|---|---|
| `admin` | administration | tout ; sert à créer les deux autres comptes, pas à entraîner |
| `entrainement` | pipeline d'entraînement | crée l'expérience et les runs (il en est le propriétaire) |
| `lecteur` | consultation | lecture seule : permission par défaut READ, et l'extension refuse toute écriture (même la création d'une expérience) |

Les trois mots de passe viennent de l'environnement (`MLFLOW_ADMIN_PASSWORD`, `MLFLOW_TRAINER_PASSWORD`,
`MLFLOW_READER_PASSWORD`) ; sans eux, le serveur ne démarre pas. Ils ne sont jamais affichés. La bibliothèque standard seule.
"""

import base64
import json
import os
import signal
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request

PORT = 5000
RACINE = "/mlflow"
CONFIG = "/home/mlflow/basic_auth.ini"
VARIABLES = {"admin": "MLFLOW_ADMIN_PASSWORD", "entrainement": "MLFLOW_TRAINER_PASSWORD", "lecteur": "MLFLOW_READER_PASSWORD"}
LONGUEUR_MINIMALE = 16


def mots_de_passe(environnement) -> dict:
    manquants = [v for v in VARIABLES.values() if not environnement.get(v)]
    if manquants:
        raise SystemExit(f"Refus de démarrer : {', '.join(manquants)} absente(s). Lancer `dev.py mlflow up`, qui les crée dans .env.")
    courts = [v for v in VARIABLES.values() if len(environnement[v]) < LONGUEUR_MINIMALE]
    if courts:
        raise SystemExit(f"Refus de démarrer : {', '.join(courts)} trop court(s) (au moins {LONGUEUR_MINIMALE} caractères).")
    return {compte: environnement[variable] for compte, variable in VARIABLES.items()}


def ecrire_configuration(chemin: str, secrets: dict) -> None:
    """Le fichier de configuration de l'authentification, lisible par le seul utilisateur du conteneur."""
    texte = (
        "[mlflow]\n"
        "default_permission = READ\n"
        f"database_uri = sqlite:///{RACINE}/basic_auth.db\n"
        "admin_username = admin\n"
        f"admin_password = {secrets['admin']}\n"
        "authorization_function = mlflow.server.auth:authenticate_request_basic_auth\n"
    )
    descripteur = os.open(chemin, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descripteur, "w", encoding="utf-8") as fichier:
        fichier.write(texte)


def appeler(methode: str, chemin: str, compte: str, mot_de_passe: str, corps: dict | None = None):
    jeton = base64.b64encode(f"{compte}:{mot_de_passe}".encode()).decode()
    en_tetes = {"Authorization": f"Basic {jeton}"}
    donnees = None
    if corps is not None:
        donnees = json.dumps(corps).encode()
        en_tetes["Content-Type"] = "application/json"
    requete = urllib.request.Request(f"http://127.0.0.1:{PORT}{chemin}", data=donnees, method=methode, headers=en_tetes)
    try:
        with urllib.request.urlopen(requete, timeout=5) as reponse:  # noqa: S310  adresse locale écrite dans ce fichier
            return reponse.status, reponse.read().decode()
    except urllib.error.HTTPError as erreur:
        detail = erreur.read().decode("utf-8", "replace")
        erreur.close()
        return erreur.code, detail


def creer_les_comptes(secrets: dict, attente_s: float = 120.0) -> None:
    """Attend le serveur, crée `entrainement` et `lecteur` ; s'ils existent déjà, remet leur mot de passe à celui de l'environnement."""
    fin = time.monotonic() + attente_s
    while time.monotonic() < fin:
        try:
            if urllib.request.urlopen(f"http://127.0.0.1:{PORT}/health", timeout=2).status == 200:  # noqa: S310  adresse locale fixe
                break
        except (urllib.error.URLError, OSError):
            time.sleep(1)
    else:
        print("Les comptes n'ont pas été créés : le serveur n'a pas répondu à temps.", file=sys.stderr)
        return
    for compte in ("entrainement", "lecteur"):
        statut, _ = appeler("POST", "/api/2.0/mlflow/users/create", "admin", secrets["admin"], {"username": compte, "password": secrets[compte]})
        if statut == 200:
            print(f"Compte créé : {compte}", flush=True)
        else:  # déjà présent (ou autre refus) : on aligne le mot de passe, puis on le dit
            statut, detail = appeler("PATCH", "/api/2.0/mlflow/users/update-password", "admin", secrets["admin"], {"username": compte, "password": secrets[compte]})
            print(f"Compte {compte} : mot de passe {'mis à jour' if statut == 200 else 'NON mis à jour (' + str(statut) + ')'}", flush=True)


def main() -> int:
    secrets = mots_de_passe(os.environ)
    ecrire_configuration(CONFIG, secrets)
    environnement = {**os.environ, "MLFLOW_AUTH_CONFIG_PATH": CONFIG}
    for variable in VARIABLES.values():  # le serveur n'a pas besoin de les voir une seconde fois
        environnement.pop(variable, None)
    serveur = subprocess.Popen(  # noqa: S603  arguments écrits dans ce fichier ; `mlflow` est celui de l'image
        ["mlflow", "server", "--app-name", "novaria", "--host", "0.0.0.0", "--port", str(PORT),  # noqa: S607, S104  0.0.0.0 : dans le conteneur ; compose publie sur 127.0.0.1
         "--backend-store-uri", f"sqlite:///{RACINE}/mlflow.db", "--default-artifact-root", f"{RACINE}/artifacts"],
        env=environnement)
    for signal_recu in (signal.SIGTERM, signal.SIGINT):
        signal.signal(signal_recu, lambda *_: serveur.terminate())
    threading.Thread(target=creer_les_comptes, args=(secrets,), daemon=True).start()
    return serveur.wait()


if __name__ == "__main__":
    sys.exit(main())
