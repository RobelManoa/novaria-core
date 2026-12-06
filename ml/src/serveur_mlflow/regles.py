"""Règle du rôle `lecteur`, sans dépendance (testée sans MLflow ni Flask).

L'authentification de base de MLflow 2.x laisse tout compte connecté **créer** une expérience (il en devient propriétaire) :
`default_permission = READ` ne protège que ce qui existe déjà. Le compte de consultation serait donc un compte d'écriture.
Cette règle le ferme : le `lecteur` fait des lectures (`GET`) et les recherches de l'API, qui sont des `POST` en lecture.
"""

LECTEUR = "lecteur"
METHODES_DE_LECTURE = ("GET", "HEAD", "OPTIONS")
# Les recherches de MLflow 2.x sont des POST qui ne modifient rien.
RECHERCHES = ("/experiments/search", "/runs/search", "/registered-models/search", "/model-versions/search")


def ecriture_refusee(compte: str | None, methode: str, chemin: str) -> bool:
    """Vrai si la requête doit être refusée (403) : le lecteur qui n'écrit pas seulement."""
    if compte != LECTEUR or methode.upper() in METHODES_DE_LECTURE:
        return False
    return not chemin.rstrip("/").endswith(RECHERCHES)
