"""Serveur de suivi MLflow du projet (ADR-034) : mots de passe dans `.env`, essais de rôles. Bibliothèque standard seule.

    Linux   : python3 scripts/dev/dev.py mlflow up | down | etat | essai
    Windows : py -3 scripts/dev/dev.py mlflow up | down | etat | essai

Ce module ne lance pas Docker (c'est `dev.py`) : il complète `.env` et interroge le serveur. Aucun mot de passe n'est affiché.
"""

from __future__ import annotations

import base64
import json
import secrets
import urllib.error
import urllib.request

COMPTES = {"admin": "MLFLOW_ADMIN_PASSWORD", "entrainement": "MLFLOW_TRAINER_PASSWORD", "lecteur": "MLFLOW_READER_PASSWORD"}
PORT_PAR_DEFAUT = 5000


def completer_env(texte: str) -> tuple[str, list[str]]:
    """Ajoute à la fin de `.env` les mots de passe MLflow absents (aléatoires, 32 caractères) ; ne touche à rien d'autre.

    Rend le nouveau texte et les noms des variables ajoutées (jamais leurs valeurs).
    """
    presentes = {ligne.partition("=")[0].strip() for ligne in texte.splitlines() if "=" in ligne and not ligne.lstrip().startswith("#")}
    vides = {ligne.partition("=")[0].strip() for ligne in texte.splitlines() if "=" in ligne and ligne.partition("=")[2].strip() in ("", "change-me-local")}
    manquantes = [v for v in COMPTES.values() if v not in presentes or v in vides]
    if not manquantes:
        return texte, []
    corps = "\n".join(ligne for ligne in texte.rstrip("\n").splitlines() if ligne.partition("=")[0].strip() not in manquantes)
    ajout = ["", "# --- MLflow (ADR-034) : mots de passe des trois comptes du serveur de suivi (admin, entrainement, lecteur) ---"]
    ajout += [f"{variable}={secrets.token_urlsafe(24)}" for variable in manquantes]
    return corps + "\n" + "\n".join(ajout) + "\n", manquantes


def appeler(adresse: str, methode: str, chemin: str, compte: str | None = None, mot_de_passe: str | None = None, corps: dict | None = None) -> int:
    en_tetes = {"Content-Type": "application/json"} if corps is not None else {}
    if compte is not None:
        en_tetes["Authorization"] = "Basic " + base64.b64encode(f"{compte}:{mot_de_passe}".encode()).decode()
    requete = urllib.request.Request(f"{adresse}{chemin}", data=json.dumps(corps).encode() if corps is not None else None, method=methode, headers=en_tetes)  # noqa: S310  adresse locale de dev.py
    try:
        with urllib.request.urlopen(requete, timeout=5) as reponse:  # noqa: S310  adresse locale de dev.py
            return reponse.status
    except urllib.error.HTTPError as erreur:
        erreur.close()
        return erreur.code


def essais_de_roles(adresse: str, env: dict[str, str]) -> list[tuple[str, int, int]]:
    """Les droits des trois comptes sur le serveur qui tourne : (essai, code attendu, code obtenu).

    Le seul essai qui écrit crée une expérience `essai-roles-…` avec le compte d'entraînement (elle reste, vide : MLflow la supprime à la demande de l'administrateur).
    """
    api = "/api/2.0/mlflow"
    mdp = {compte: env.get(variable, "") for compte, variable in COMPTES.items()}
    nom = f"essai-roles-{secrets.token_hex(3)}"
    lignes = [
        ("sans compte : lecture refusée", 401, appeler(adresse, "POST", f"{api}/experiments/search", corps={})),
        ("mauvais mot de passe refusé", 401, appeler(adresse, "POST", f"{api}/experiments/search", "entrainement", "faux", {})),
        ("lecteur : recherche permise", 200, appeler(adresse, "POST", f"{api}/experiments/search", "lecteur", mdp["lecteur"], {"max_results": 1})),
        ("lecteur : création d'expérience refusée", 403, appeler(adresse, "POST", f"{api}/experiments/create", "lecteur", mdp["lecteur"], {"name": nom + "-l"})),
        ("lecteur : création de run refusée", 403, appeler(adresse, "POST", f"{api}/runs/create", "lecteur", mdp["lecteur"], {"experiment_id": "0"})),
        ("lecteur : création de compte refusée", 403, appeler(adresse, "POST", f"{api}/users/create", "lecteur", mdp["lecteur"], {"username": nom, "password": nom * 3})),
        ("entraînement : création de compte refusée", 403, appeler(adresse, "POST", f"{api}/users/create", "entrainement", mdp["entrainement"], {"username": nom, "password": nom * 3})),
        ("entraînement : création d'expérience permise", 200, appeler(adresse, "POST", f"{api}/experiments/create", "entrainement", mdp["entrainement"], {"name": nom})),
    ]
    return lignes
