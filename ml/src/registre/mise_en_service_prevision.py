"""Mettre le réseau de prévision enregistré au service de l'API : un plan vérifié d'abord, une copie seulement sur demande.

L'API de prévision lit `prevision-<réseau>-reseau.json` dans `var/models/` (monté en lecture seule dans le conteneur
`traitement`). Ce module prépare le geste, il ne le fait pas tout seul :

- **plan** (par défaut, n'écrit rien) : le run est enregistré et du format réseau, le fichier du magasin a l'empreinte de `model_runs`
  (lignée sans écart), le fichier se charge comme le fait l'API, et la fiche du modèle est lue comme l'API et le front-end la liront ;
- **appliquer** : copie octet pour octet (donc `file_sha256` de l'API = `model_sha256` de `model_runs`), de façon atomique, en gardant
  le fichier précédent ; refusé s'il y a un écart, ou un avertissement non accepté explicitement ;
- **rétablir** : remet le fichier précédent (ou retire le fichier s'il n'y en avait pas).

Le front-end écrit « jugé sur la période de test » et affiche un tableau « erreur sur la période de test » : un modèle dont le test
n'a pas été lu doit le dire, c'est l'avertissement qui l'impose. Bibliothèque standard seulement (numpy pour relire le fichier).
"""

import hashlib
import json
import os
import re
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from registre import documents, lignee
from registre.registre import FORMAT_RESEAU, cle_du_modele
from registre.runs import RunStore
from stockage import ObjectStore, StockageErreur

RESEAU = re.compile(r"[a-z0-9][a-z0-9-]{0,39}")
SUFFIXE_PRECEDENT = ".precedent"


class MiseEnServiceRefusee(RuntimeError):
    pass


@dataclass
class Plan:
    run_id: str
    fichier: str = ""  # nom du fichier que lit l'API
    model_sha256: str = ""
    ecarts: list[str] = field(default_factory=list)
    avertissements: list[str] = field(default_factory=list)
    informations: list[str] = field(default_factory=list)

    @property
    def applicable(self) -> bool:
        return not self.ecarts

    def en_dict(self) -> dict:
        return {"run_id": self.run_id, "fichier": self.fichier, "model_sha256": self.model_sha256, "applicable": self.applicable,
                "ecarts": self.ecarts, "avertissements": self.avertissements, "informations": self.informations}


def nom_du_fichier(reseau: str) -> str:
    if not RESEAU.fullmatch(reseau):
        raise MiseEnServiceRefusee(f"nom de réseau refusé : {reseau!r}")
    return f"prevision-{reseau}-reseau.json"


def sha256(octets: bytes) -> str:
    return hashlib.sha256(octets).hexdigest()


def preparer(runs: RunStore, objets: ObjectStore, run_id: str, dossier: Path, *, depot: Path | None = None) -> Plan:
    """Le plan : tout ce qui se vérifie sans rien écrire."""
    plan = Plan(run_id)
    run = runs.obtenir(documents.valider_run_id(run_id))
    if run is None:
        plan.ecarts.append(f"{run_id} : aucun run sous ce nom")
        return plan
    if run["status"] != documents.REGISTERED or run.get("model_format") != FORMAT_RESEAU:
        plan.ecarts.append(f"{run_id} : « {run['status']} », format {run.get('model_format')!r} : seul un réseau de prévision enregistré se met en service")
        return plan
    plan.model_sha256 = run["model_sha256"]
    chaine = lignee.verifier_la_chaine(run, objets, **({"depot": depot} if depot else {}))
    plan.ecarts += [f"lignée : {e}" for e in chaine.ecarts]
    plan.informations += [f"lignée : {v}" for v in chaine.verifie]
    if plan.ecarts:
        return plan
    octets = objets.get(cle_du_modele(run_id))
    try:
        from registre import lecteur_reseau

        modele = lecteur_reseau.ModeleReseau.depuis_octets(octets)
    except (ImportError, ValueError) as erreur:
        plan.ecarts.append(f"le fichier ne se charge pas comme le fait l'API : {erreur}")
        return plan
    meta = modele.meta
    try:
        plan.fichier = nom_du_fichier(str(meta.get("reseau", "")))
    except MiseEnServiceRefusee as erreur:
        plan.ecarts.append(str(erreur))
        return plan
    plan.informations.append(f"l'API lira {plan.fichier} et affichera file_sha256 = {plan.model_sha256[:16]}… (celui de model_runs)")
    actuel = dossier / plan.fichier
    if actuel.is_file():
        plan.informations.append(f"un fichier est déjà servi : {sha256(actuel.read_bytes())[:16]}… ; il serait gardé (« {plan.fichier}{SUFFIXE_PRECEDENT} »)")
    else:
        plan.informations.append("aucun fichier n'est servi aujourd'hui : l'API répond « aucun modèle entraîné » pour ce réseau")
    plan.avertissements += fiche_lue_par_l_api(meta)
    return plan


def fiche_lue_par_l_api(meta: dict) -> list[str]:
    """Ce que la fiche du fichier ferait afficher de faux ou de vide dans l'API et le front-end."""
    avertissements = []
    if not meta.get("test"):
        avertissements.append("la fiche n'a aucun score de test : le tableau « erreur sur la période de test » du front-end sera vide")
        if meta.get("periodes", {}).get("test"):
            avertissements.append("le front-end écrira « jugé sur la période de test (dates) » alors que le test n'a pas été lu pour ce modèle : inexact")
    if not meta.get("entraine_le"):
        avertissements.append("la fiche n'a pas de date d'entraînement : « date non communiquée »")
    if not meta.get("variables"):
        avertissements.append("la fiche ne liste pas les variables : la section « Ce qu'il regarde » sera vide")
    return avertissements


def _ecrire(chemin: Path, octets: bytes) -> None:
    """Écriture atomique : fichier temporaire du même dossier, puis renommage ; lisible par le conteneur (autre compte)."""
    descripteur, temporaire = tempfile.mkstemp(dir=chemin.parent, prefix=".mise-en-service-")
    try:
        with os.fdopen(descripteur, "wb") as fichier:
            fichier.write(octets)
        os.chmod(temporaire, 0o644)
        os.replace(temporaire, chemin)
    except BaseException:
        Path(temporaire).unlink(missing_ok=True)
        raise


def appliquer(plan: Plan, objets: ObjectStore, dossier: Path, *, accepter_les_avertissements: bool = False) -> Path:
    """Copie le réseau sous le nom que lit l'API. Refusé : plan avec écart, ou avertissements non acceptés."""
    if not plan.applicable:
        raise MiseEnServiceRefusee("le plan a des écarts : " + " ; ".join(plan.ecarts))
    if plan.avertissements and not accepter_les_avertissements:
        raise MiseEnServiceRefusee("le plan a des avertissements, à accepter explicitement : " + " ; ".join(plan.avertissements))
    try:
        octets = objets.get(cle_du_modele(plan.run_id))
    except StockageErreur as erreur:
        raise MiseEnServiceRefusee(str(erreur)) from erreur
    if sha256(octets) != plan.model_sha256:
        raise MiseEnServiceRefusee("le fichier du magasin n'a plus l'empreinte de model_runs : rien n'est copié")
    dossier.mkdir(parents=True, exist_ok=True)
    cible = dossier / plan.fichier
    precedent = cible.with_name(cible.name + SUFFIXE_PRECEDENT)
    if cible.is_file():
        _ecrire(precedent, cible.read_bytes())
    elif precedent.exists():
        precedent.unlink()  # il n'y avait rien avant : un ancien « précédent » n'est pas celui-ci
    _ecrire(cible, octets)
    if sha256(cible.read_bytes()) != plan.model_sha256:
        raise MiseEnServiceRefusee("la copie n'a pas l'empreinte attendue")
    return cible


def retablir(reseau: str, dossier: Path) -> str:
    """Remet le fichier précédent, ou retire le fichier servi s'il n'y en avait pas. Rend ce qui a été fait."""
    cible = dossier / nom_du_fichier(reseau)
    precedent = cible.with_name(cible.name + SUFFIXE_PRECEDENT)
    if precedent.is_file():
        _ecrire(cible, precedent.read_bytes())
        precedent.unlink()
        return f"fichier précédent rétabli ({sha256(cible.read_bytes())[:16]}…)"
    if cible.is_file():
        cible.unlink()
        return "aucun fichier précédent : le fichier servi est retiré (l'API répond « aucun modèle entraîné »)"
    return "rien à rétablir : aucun fichier servi, aucun précédent"


def en_json(plan: Plan) -> str:
    return json.dumps(plan.en_dict(), ensure_ascii=False, indent=2)
