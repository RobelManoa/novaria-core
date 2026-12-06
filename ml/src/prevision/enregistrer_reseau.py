"""IA-16 : enregistre dans `model_runs` le réseau de prévision réentraîné (étape « entrainer » faite), sans le mettre en service.

    cd ml/src
    ../.venv/bin/python -m prevision.enregistrer_reseau --etat <reseau-metr-la-etat.npz> --journal <reseau-metr-la-apprentissage.json>

Ne lit **pas** la période de test. Lit les poids (`.npz`, jamais de `pickle`) et le journal de l'entraînement, reconstruit le
réseau, l'exporte au format `novaria-modele-reseau`, puis écrit le run dans MongoDB (`MONGO_URL`, compte `svc_ml`) et le
fichier dans le magasin `var/models/<run>/`. Le pointeur `en-service.json` et `prevision-metr-la-reseau.json` (le fichier que
sert l'API) ne sont pas touchés. Code de sortie : 0 enregistré ou déjà présent, 1 rejeté, 2 configuration absente.
"""

import argparse
import hashlib
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

from entrainement import tracabilite
from jeu_entrainement.simulation import RACINE
from registre import importer_ia16
from registre.__main__ import Configuration, registre

JEU = RACINE / "data" / "datasets" / "metr-la" / "metr-la.h5"


def construire(etat: Path, journal: dict) -> tuple[bytes, dict]:
    """Le fichier du réseau (octets) et ses réglages, sans lire le test (PyTorch est demandé ici seulement)."""
    import numpy as np
    import torch

    from jeu_entrainement import catalogue as cat
    from prevision import entrainer_reseau as e
    from prevision.reseau import Reseau, adjacence
    from registre import format_reseau

    serie, brut, instants, parties, rempli, donnees = e._preparer()
    modele = Reseau(adjacence(donnees.profil), cache=e.CACHE)
    poids = np.load(etat, allow_pickle=False)
    modele.load_state_dict({nom: torch.from_numpy(poids[nom]) for nom in poids.files})
    iso = lambda i: datetime.fromtimestamp(int(instants[i]) / 1000, UTC).strftime("%Y-%m-%dT%H:%M:%SZ")  # noqa: E731
    epoque = importer_ia16.meilleure_epoque(journal)
    fiche = {
        "reseau": "metr-la", "jeu": "METR-LA", "type_de_source": "REAL_HISTORICAL", "nom": "reseau-spatio-temporel", "version": "2",
        "enregistre_le": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"), "voisins": e.VOISINS, "cache": e.CACHE,
        "poids": sum(p.numel() for p in modele.parameters()), "horizons_min": [5, 10, 15, 20, 25, 30], "unite": "mph",
        "periodes": {nom: {"debut": iso(parties[c][0]), "fin": iso(parties[c][-1]), "pas": int(len(parties[c]))}
                     for nom, c in (("apprentissage", cat.TRAIN), ("validation", cat.VALIDATION), ("test", cat.TEST))},
        "validation": {"epoque_retenue": epoque["epoque"], "mae_par_horizon": epoque["mae_validation"], "gain_5_15_30": epoque["gain_5_15_30"]},
        "limites": ["appris sur METR-LA seulement", "test non lu pour ce modèle", "vitesses seules : ni incident ni météo"],
    }
    octets = format_reseau.exporter(modele, donnees, fiche, serie.capteurs)
    reglages = {"reseau": "spatio-temporel (GRU)", "epoques": e.EPOQUES, "cache": e.CACHE, "lot": e.LOT, "taux": e.TAUX, "voisins": e.VOISINS,
                "poids": fiche["poids"], "optimiseur": "AdamW, décroissance 1e-4, OneCycle", "versions": {"torch": torch.__version__, "numpy": np.__version__}}
    return octets, reglages


def main(argv: list[str] | None = None) -> int:
    parseur = argparse.ArgumentParser(prog="python -m prevision.enregistrer_reseau", description=__doc__.splitlines()[0])
    parseur.add_argument("--etat", type=Path, required=True)
    parseur.add_argument("--journal", type=Path, required=True)
    arguments = parseur.parse_args(argv)
    journal = json.loads(arguments.journal.read_text(encoding="utf-8"))
    octets, reglages = construire(arguments.etat, journal)
    git_sha = tracabilite._git("rev-parse", "HEAD") or "0" * 40
    statut = tracabilite._git("status", "--porcelain", "--", "ml")
    try:
        r = registre()
    except Configuration as erreur:
        print(f"Configuration : {erreur}", file=sys.stderr)
        return 2
    run_id, document, cree = importer_ia16.importer(
        r, journal=journal, octets_du_modele=octets, params=reglages, poids_sha256=hashlib.sha256(arguments.etat.read_bytes()).hexdigest(),
        git_sha=git_sha, git_dirty=bool(statut), dataset_sha256=tracabilite.sha256_fichier(JEU), seed=42,
        created_at=datetime.fromtimestamp(arguments.etat.stat().st_mtime, UTC))
    print(f"{'Écrit' if cree else 'Déjà présent'} : {run_id} ({document['status']}" + (f", {document['reason']}" if document["status"] == "rejected" else "") + ")")
    return 0 if document["status"] != "rejected" else 1


if __name__ == "__main__":
    sys.exit(main())
