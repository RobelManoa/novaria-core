"""Du réentraînement du réseau de prévision (IA-16) au document `model_runs` : enregistré, mais pas « en service ».

Ce que le run affirme, et rien d'autre : ses métriques sont celles de la **validation** (METR-LA, période de validation),
mesurées par l'entraînement ; la période de test n'est **pas** lue pour ce modèle (le test de METR-LA l'a déjà été trois
fois par un modèle précédent : `ml/evaluation/prevision-reseau.json`, qui n'est pas celui-ci). La règle d'acceptation est celle
du cadrage ML : le modèle bat la référence simple (la persistance) aux trois horizons, sur la validation. Un modèle qui ne la
remplit pas est rejeté, avec sa raison.

Le fichier du réseau entre dans le magasin avec son manifeste, **sans toucher au pointeur** `en-service.json` : le classificateur
en service et le fichier que sert l'API de prévision ne changent pas. Bibliothèque standard seulement.
"""

from datetime import datetime

from registre import documents
from registre.registre import Registre
from registre.runs import RunDejaEnregistre

HORIZONS_MIN = (5, 15, 30)  # les trois horizons de la règle ; l'entraînement mesure aussi 10, 20 et 25 minutes
INDICES = (0, 2, 5)  # leur position dans la liste des six erreurs par horizon
REGLE = "le réseau bat la persistance (erreur absolue moyenne de validation plus basse) à 5, 15 et 30 minutes"


def score(epoque: dict) -> float:
    """Le critère de l'entraînement : moyenne des erreurs de validation à 5, 15 et 30 minutes (plus bas = meilleur)."""
    return sum(epoque["mae_validation"][i] for i in INDICES) / len(INDICES)


def meilleure_epoque(journal: dict) -> dict:
    """L'époque dont les poids ont été gardés : la première au meilleur score (comme `entrainer_reseau.entrainer`)."""
    return min(journal["epoques"], key=score)


def decision(epoque: dict) -> tuple[str, str | None]:
    """(« accepté » ou « rejeté », raison du rejet) : le gain de validation doit être positif aux trois horizons."""
    gains = epoque["gain_5_15_30"]
    manques = [f"{minutes} min : gain {gain * 100:.1f} %" for minutes, gain in zip(HORIZONS_MIN, gains, strict=True) if gain <= 0]
    if manques:
        return "rejeté", "ne bat pas la persistance sur la validation (" + " ; ".join(manques) + ")"
    return "accepté", None


def identifiant(poids_sha256: str, git_sha: str | None, modifie: bool) -> str:
    return documents.valider_run_id(f"ia16-reseau-{poids_sha256[:10]}-{(git_sha or 'sans-git')[:8]}" + ("-modifie" if modifie else ""))


def metriques(journal: dict, epoque: dict) -> dict:
    juge, _ = decision(epoque)
    base = journal["persistance_validation"]
    return {
        "decision": juge,
        "regle": REGLE,
        "validation": {
            "epoque_retenue": epoque["epoque"], "epoques": len(journal["epoques"]),
            "mae_par_horizon": epoque["mae_validation"],
            "mae_persistance_5_15_30": [base[h] for h in ("1", "3", "6")],
            "gain_5_15_30": epoque["gain_5_15_30"],
        },
        "test": "non lu pour ce modèle (test de METR-LA déjà lu trois fois par un modèle précédent, voir prevision-reseau.json)",
    }


def importer(registre: Registre, *, journal: dict, octets_du_modele: bytes, params: dict, poids_sha256: str, git_sha: str,
             git_dirty: bool, dataset_sha256: str, seed: int, created_at: datetime) -> tuple[str, dict, bool]:
    """Écrit le run dans `model_runs`, puis le promeut (sans le mettre en service) ou le rejette. Rend (run_id, document, créé)."""
    run_id = identifiant(poids_sha256, git_sha, git_dirty)
    epoque = meilleure_epoque(journal)
    juge, raison = decision(epoque)
    try:
        registre.enregistrer_entrainement(run_id, git_sha=git_sha, git_dirty=git_dirty, dataset_id="metr-la", dataset_sha256=dataset_sha256,
                                          seed=seed, params=params, metrics=metriques(journal, epoque), created_at=created_at)
    except RunDejaEnregistre:
        return run_id, registre.runs.obtenir(run_id), False
    if juge == "accepté":
        registre.promouvoir(run_id, octets_du_modele, en_service=False)
    else:
        registre.rejeter(run_id, raison)
    return run_id, registre.runs.obtenir(run_id), True
