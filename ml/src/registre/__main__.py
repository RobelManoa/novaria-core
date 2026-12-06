"""`python -m registre <commande>` : lire et alimenter le registre des modèles (IA-04).

| commande | effet |
|---|---|
| `importer-ia03` | écrit dans `model_runs` le run d'IA-03 (`ml/evaluation/`), rejeté : trace sans fichier de modèle |
| `lister` | les runs, du plus ancien au plus récent |
| `en-service` | le modèle en service et sa lignée (côté entraînement : MongoDB) |
| `lignee RUN [--jeu]` | la chaîne d'un modèle enregistré : entraînement, code Git, jeu, modèle ; `--jeu` recalcule l'empreinte du jeu |
| `exporter-mlflow [--adresse URL]` | copie les runs de `model_runs` vers un serveur MLflow local (ADR-034) : paramètres, métriques, état, empreintes ; aucun fichier de modèle ; compte : `MLFLOW_TRACKING_USERNAME` et `MLFLOW_TRACKING_PASSWORD` |
| `mettre-en-service-prevision RUN [--appliquer [--accepter-les-avertissements]]` | le réseau de prévision enregistré au service de l'API : plan vérifié (rien n'est écrit), puis copie octet pour octet sur demande |
| `retablir-prevision [--reseau metr-la]` | remet le fichier servi précédent (ou retire le fichier) |
| `charger` | côté service : charge le modèle du pointeur depuis le magasin, sans MongoDB (aucun droit sur `model_runs`) |

L'adresse MongoDB (compte `svc_ml`) vient de la variable `MONGO_URL` et n'est jamais affichée ; le magasin est `var/models/`
(`STORAGE_BACKEND=local`, seul adaptateur : S3 est documenté, non exécuté).
Code de sortie : 0 conforme, 1 écart ou refus, 2 configuration absente.
"""

import argparse
import json
import os
import sys
from pathlib import Path

from jeu_entrainement.simulation import RACINE
from registre import (
    documents,
    exporter_mlflow,
    importer_ia03,
    lignee,
    mise_en_service_prevision,
    service,
)
from registre.registre import Registre
from registre.runs import MongoRunStore
from stockage import ObjectStore, StockageNonConfigure, ouvrir_magasin

RACINE_DU_MAGASIN = RACINE / "var" / "models"


class Configuration(RuntimeError):
    pass


def magasin() -> ObjectStore:
    try:
        return ouvrir_magasin(RACINE_DU_MAGASIN)
    except StockageNonConfigure as erreur:
        raise Configuration(str(erreur)) from erreur


def registre() -> Registre:
    adresse = os.environ.get("MONGO_URL")
    if not adresse:
        raise Configuration("MONGO_URL est absente (via `dev.py ml-registre`, qui la lit dans .env)")
    return Registre(MongoRunStore.depuis_l_adresse(adresse), magasin())


def _afficher(valeur) -> None:
    print(json.dumps(valeur, ensure_ascii=False, indent=2, default=str))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m registre", description=__doc__.splitlines()[0])
    sous = parser.add_subparsers(dest="commande", required=True)
    for nom in ("importer-ia03", "lister", "en-service", "charger"):
        sous.add_parser(nom)
    commande_export = sous.add_parser("exporter-mlflow")
    commande_export.add_argument("--adresse", default=os.environ.get("MLFLOW_TRACKING_URI", "http://127.0.0.1:5000"), help="serveur MLflow local (défaut : MLFLOW_TRACKING_URI ou http://127.0.0.1:5000)")
    commande_service = sous.add_parser("mettre-en-service-prevision")
    commande_service.add_argument("run")
    commande_service.add_argument("--appliquer", action="store_true", help="copier le fichier (sans cette option : le plan seulement)")
    commande_service.add_argument("--accepter-les-avertissements", action="store_true", help="appliquer malgré les avertissements du plan")
    commande_retour = sous.add_parser("retablir-prevision")
    commande_retour.add_argument("--reseau", default="metr-la")
    commande_lignee = sous.add_parser("lignee")
    commande_lignee.add_argument("run")
    commande_lignee.add_argument("--jeu", action="store_true", help="recalcule l'empreinte du jeu de données du disque")
    arguments = parser.parse_args(argv)
    try:
        if arguments.commande == "charger":
            modele = service.charger_le_modele_en_service(magasin())
            _afficher({"run_id": modele.run_id, "lignee": modele.manifeste})
            return 0
        if arguments.commande == "retablir-prevision":
            print(mise_en_service_prevision.retablir(arguments.reseau, RACINE_DU_MAGASIN))
            return 0
        r = registre()
        if arguments.commande == "mettre-en-service-prevision":
            plan = mise_en_service_prevision.preparer(r.runs, r.objets, documents.valider_run_id(arguments.run), RACINE_DU_MAGASIN)
            print(mise_en_service_prevision.en_json(plan))
            if arguments.appliquer:
                cible = mise_en_service_prevision.appliquer(plan, r.objets, RACINE_DU_MAGASIN, accepter_les_avertissements=arguments.accepter_les_avertissements)
                print(f"Copié : {cible}")
                return 0
            return 0 if plan.applicable else 1
        if arguments.commande == "importer-ia03":
            run_id, document, cree = importer_ia03.importer(r)
            print(f"{'Écrit' if cree else 'Déjà présent'} : {run_id} ({document['status']})")
            return 0
        if arguments.commande == "exporter-mlflow":
            _afficher(exporter_mlflow.exporter(r.runs.lister(), exporter_mlflow.ClientMlflow.depuis_l_environnement(arguments.adresse)))
            return 0
        if arguments.commande == "lister":
            _afficher([{k: v for k, v in documents.en_json(d).items() if k in ("run_id", "status", "created_at", "git_sha", "dataset_sha256", "model_sha256")} for d in r.runs.lister()])
            return 0
        if arguments.commande == "en-service":
            run = r.en_service()
            if run is None:
                print("Aucun modèle enregistré : la règle de seuils reste le classificateur en service (ADR-015).")
                return 0
            _afficher(lignee.verifier_la_chaine(run, r.objets).en_dict())
            return 0
        run = r.runs.obtenir(documents.valider_run_id(arguments.run))
        if run is None:
            print(f"Échec : aucun run « {arguments.run} »", file=sys.stderr)
            return 1
        resultat = lignee.verifier_la_chaine(run, r.objets, jeu=Path(importer_jeu()) if arguments.jeu else None)
        _afficher(resultat.en_dict())
        return 0 if resultat.intacte else 1
    except Configuration as erreur:
        print(f"Configuration : {erreur}", file=sys.stderr)
        return 2
    except mise_en_service_prevision.MiseEnServiceRefusee as erreur:
        print(f"Mise en service refusée : {erreur}", file=sys.stderr)
        return 1
    except exporter_mlflow.ExportRefuse as erreur:
        print(f"Export refusé : {erreur}", file=sys.stderr)
        return 1
    except exporter_mlflow.ErreurMlflow as erreur:
        print(f"Export en échec : {erreur}", file=sys.stderr)
        return 1
    except (service.ModeleRefuse, documents.DocumentInvalide) as erreur:
        print(f"Refusé : {erreur}", file=sys.stderr)
        return 1


def importer_jeu() -> Path:
    from preparation.donnees import DOSSIER_JEU

    return DOSSIER_JEU


if __name__ == "__main__":
    sys.exit(main())
