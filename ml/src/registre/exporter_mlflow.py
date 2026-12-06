"""Exporte les runs de `model_runs` vers un serveur de suivi MLflow local (ADR-034) : une vue de comparaison, rien de plus.

`model_runs` reste la source de vérité. L'export :

- ne modifie jamais `model_runs` ni le modèle en service ;
- n'envoie **aucun fichier de modèle** (pas de `pickle`), seulement paramètres, métriques, état et empreintes ;
- ne parle qu'à une machine locale (`localhost`, `127.0.0.1`, `::1`) en `http` ou `https` ;
- est **idempotent** : un run déjà exporté (étiquette `novaria.run_id`) n'est pas recréé ;
- n'utilise que la bibliothèque standard (appels REST de MLflow 2.x : aucune dépendance ajoutée aux lockfiles).

Un run rejeté est exporté avec son motif : la comparaison montre aussi ce qui a échoué.
"""

import base64
import json
import math
import os
import re
import urllib.error
import urllib.parse
import urllib.request

EXPERIENCE = "novaria-core"
ADRESSE_PAR_DEFAUT = "http://127.0.0.1:5000"
HOTES_LOCAUX = ("localhost", "127.0.0.1", "::1")
ETIQUETTE_RUN = "novaria.run_id"
TAILLE_PARAMETRE = 500  # MLflow 2.x refuse un paramètre plus long : on tronque et on le dit
CLE_INVALIDE = re.compile(r"[^0-9A-Za-z_\-. /]")


class ExportRefuse(RuntimeError):
    """Adresse non locale, schéma interdit, ou serveur injoignable."""


def verifier_adresse(adresse: str) -> str:
    """Rend l'adresse sans barre finale ; refuse tout ce qui n'est pas http(s) vers une machine locale."""
    analyse = urllib.parse.urlparse(adresse)
    if analyse.scheme not in ("http", "https"):
        raise ExportRefuse(f"schéma refusé : {analyse.scheme or '(aucun)'} (http ou https seulement)")
    if analyse.hostname not in HOTES_LOCAUX:
        raise ExportRefuse(f"hôte refusé : {analyse.hostname} (le suivi MLflow du PoC est local : {', '.join(HOTES_LOCAUX)})")
    return adresse.rstrip("/")


def cle(nom: str) -> str:
    """Une clé acceptée par MLflow : les caractères inattendus deviennent `_`."""
    return CLE_INVALIDE.sub("_", str(nom))[:250]


def aplatir(valeur, prefixe: str = "") -> dict:
    """{"a": {"b": 1}} devient {"a.b": 1} ; les listes sont gardées en JSON (un paramètre, pas des métriques)."""
    sortie = {}
    for nom, contenu in valeur.items():
        chemin = f"{prefixe}.{nom}" if prefixe else str(nom)
        if isinstance(contenu, dict):
            sortie.update(aplatir(contenu, chemin))
        else:
            sortie[chemin] = contenu
    return sortie


MAX_METRIQUES = 1000  # limite d'un envoi MLflow (`log-batch`)


def feuilles(valeur, chemin: str = ""):
    """Toutes les valeurs finales d'une structure : les objets par leur nom, les listes par leur rang (`gain.0`, `gain.1`…)."""
    if isinstance(valeur, dict):
        for nom, contenu in valeur.items():
            yield from feuilles(contenu, f"{chemin}.{nom}" if chemin else str(nom))
    elif isinstance(valeur, list):
        for rang, contenu in enumerate(valeur):
            yield from feuilles(contenu, f"{chemin}.{rang}" if chemin else str(rang))
    else:
        yield chemin, valeur


def metriques(document: dict) -> tuple[list[dict], int]:
    """Les métriques numériques du run (liste MLflow) et le nombre de valeurs ignorées (texte, booléen, NaN, infini, au-delà de la limite)."""
    horodatage = int(document["created_at"].timestamp() * 1000)
    retenues, ignorees = [], 0
    for nom, valeur in feuilles(document["metrics"]):
        if isinstance(valeur, (int, float)) and not isinstance(valeur, bool) and math.isfinite(valeur) and len(retenues) < MAX_METRIQUES:
            retenues.append({"key": cle(nom), "value": float(valeur), "timestamp": horodatage, "step": 0})
        else:
            ignorees += 1
    return retenues, ignorees


def parametres(document: dict) -> list[dict]:
    """Paramètres du run, plus la graine ; une valeur trop longue est tronquée avec une marque visible."""
    valeurs = aplatir(document["params"])
    valeurs["seed"] = document["seed"]
    sortie = []
    for nom, valeur in valeurs.items():
        texte = valeur if isinstance(valeur, str) else json.dumps(valeur, ensure_ascii=False, default=str)
        if len(texte) > TAILLE_PARAMETRE:
            texte = texte[: TAILLE_PARAMETRE - 1] + "…"
        sortie.append({"key": cle(nom), "value": texte})
    return sortie


def etiquettes(document: dict) -> list[dict]:
    """Ce qui relie la vue MLflow à la source de vérité : identifiant, état, révision Git, empreintes, motif."""
    champs = {ETIQUETTE_RUN: document["run_id"], "novaria.status": document["status"], "novaria.git_sha": document["git_sha"],
              "novaria.dataset_sha256": document["dataset_sha256"]}
    for nom in ("git_dirty", "dataset_id", "model_sha256", "model_format", "reason"):
        if nom in document:
            champs[f"novaria.{nom}"] = str(document[nom])
    return [{"key": nom, "value": str(valeur)[:5000]} for nom, valeur in champs.items()]


class ErreurMlflow(RuntimeError):
    def __init__(self, statut: int, code_mlflow: str, detail: str) -> None:
        super().__init__(f"MLflow a répondu {statut} {code_mlflow} : {detail}")
        self.statut, self.code_mlflow = statut, code_mlflow


class ClientMlflow:
    """Un client minimal de l'API REST de MLflow 2.x (`/api/2.0/mlflow/…`)."""

    def __init__(self, adresse: str = ADRESSE_PAR_DEFAUT, delai_s: float = 5.0, identifiants: tuple[str, str] | None = None) -> None:
        self.adresse = verifier_adresse(adresse)
        self.delai_s = delai_s
        self.identifiants = identifiants

    @classmethod
    def depuis_l_environnement(cls, adresse: str) -> "ClientMlflow":
        """Le compte vient de `MLFLOW_TRACKING_USERNAME` et `MLFLOW_TRACKING_PASSWORD` (les noms de MLflow), jamais d'un fichier."""
        compte, secret = os.environ.get("MLFLOW_TRACKING_USERNAME"), os.environ.get("MLFLOW_TRACKING_PASSWORD")
        return cls(adresse, identifiants=(compte, secret) if compte and secret else None)

    def appeler(self, methode: str, chemin: str, corps: dict | None = None) -> dict:
        donnees = json.dumps(corps).encode("utf-8") if corps is not None else None
        en_tetes = {"Content-Type": "application/json"} if donnees is not None else {}
        if self.identifiants:
            en_tetes["Authorization"] = "Basic " + base64.b64encode(":".join(self.identifiants).encode()).decode()
        requete = urllib.request.Request(f"{self.adresse}/api/2.0/mlflow/{chemin}", data=donnees, method=methode, headers=en_tetes)  # noqa: S310  adresse vérifiée par verifier_adresse
        try:
            with urllib.request.urlopen(requete, timeout=self.delai_s) as reponse:  # noqa: S310  schéma et hôte vérifiés par verifier_adresse
                texte = reponse.read().decode("utf-8")
        except urllib.error.HTTPError as erreur:
            detail = erreur.read().decode("utf-8", "replace")
            try:
                code = json.loads(detail).get("error_code", "")
            except (ValueError, AttributeError):
                code = ""
            raise ErreurMlflow(erreur.code, code, detail[:300]) from erreur
        except (urllib.error.URLError, TimeoutError, OSError) as erreur:
            raise ExportRefuse(f"serveur MLflow injoignable à {self.adresse} : {erreur}") from erreur
        return json.loads(texte) if texte else {}

    def experience(self, nom: str = EXPERIENCE) -> str:
        """L'identifiant de l'expérience : lue, ou créée si elle n'existe pas."""
        try:
            return self.appeler("GET", "experiments/get-by-name?" + urllib.parse.urlencode({"experiment_name": nom}))["experiment"]["experiment_id"]
        except ErreurMlflow as erreur:
            if erreur.code_mlflow != "RESOURCE_DOES_NOT_EXIST":
                raise
        return self.appeler("POST", "experiments/create", {"name": nom})["experiment_id"]

    def run_existant(self, experience_id: str, run_id: str) -> bool:
        reponse = self.appeler("POST", "runs/search", {"experiment_ids": [experience_id], "filter": f"tags.`{ETIQUETTE_RUN}` = '{run_id}'", "max_results": 1})
        return bool(reponse.get("runs"))

    def creer(self, experience_id: str, document: dict) -> str:
        debut = int(document["created_at"].timestamp() * 1000)
        run = self.appeler("POST", "runs/create", {"experiment_id": experience_id, "run_name": document["run_id"], "start_time": debut, "tags": etiquettes(document)})
        mlflow_id = run["run"]["info"]["run_id"]
        retenues, _ = metriques(document)
        self.appeler("POST", "runs/log-batch", {"run_id": mlflow_id, "metrics": retenues, "params": parametres(document)})
        fin = document.get("registered_at") or document["created_at"]
        self.appeler("POST", "runs/update", {"run_id": mlflow_id, "status": "FINISHED", "end_time": int(fin.timestamp() * 1000)})
        return mlflow_id


def exporter(runs: list[dict], client: ClientMlflow) -> dict:
    """Exporte les runs absents de MLflow. Rend le décompte : créés, déjà présents, valeurs de métriques ignorées."""
    experience_id = client.experience()
    bilan = {"experience": EXPERIENCE, "crees": [], "deja_presents": [], "valeurs_ignorees": 0}
    for document in runs:
        if client.run_existant(experience_id, document["run_id"]):
            bilan["deja_presents"].append(document["run_id"])
            continue
        client.creer(experience_id, document)
        bilan["crees"].append(document["run_id"])
        bilan["valeurs_ignorees"] += metriques(document)[1]
    return bilan
