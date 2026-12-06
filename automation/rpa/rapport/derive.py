"""Dérive des indicateurs et alertes de courte durée : le second processus du robot (ADR-019, décision du 06/12/2026).

Ce que le rapport mesure, et ce qu'il ne mesure pas :

- **Dérive** : l'indice de stabilité de population (PSI, Population Stability Index) compare la distribution du ratio de
  vitesse de la semaine à celle de la semaine précédente. Les seuils 0,10 et 0,25 sont des **conventions d'usage**, pas des
  valeurs établies sur nos données.
- **Alertes douteuses** : une alerte résolue en moins de `DUREE_COURTE_S` secondes est « de courte durée ». C'est un **indice**
  de fausse alerte, pas une mesure : sans vérité terrain (elle n'existe que dans le simulateur, ADR-027), aucune fausse
  alerte ne se compte sur l'API. Le taux de 0,02 par tronçon et par jour de l'ADR-028 (section 10) est une autre grandeur.

Bibliothèque standard seulement ; fonctions pures, testées sans réseau.
"""

import math
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime

from rapport.api import Indicateurs
from rapport.periode import Periode

CLASSES = 12  # des classes de 0,1 de ratio : [0 ; 0,1[ … [1,1 ; ∞[ ; ce qui est négatif va dans la première
LARGEUR_CLASSE = 0.1
SEUIL_PSI_MODERE = 0.10
SEUIL_PSI_FORT = 0.25
ECHANTILLON_MINIMAL = 30  # en dessous, la distribution est trop pauvre pour être comparée
PLANCHER = 1e-4  # une classe vide ne doit pas donner un logarithme infini
DUREE_COURTE_S = 300


def ratios(donnees: Indicateurs) -> list[float]:
    return [x["speed_ratio"] for x in donnees.lignes if x.get("speed_ratio") is not None]


def classe(valeur: float) -> int:
    return min(max(math.floor(valeur / LARGEUR_CLASSE), 0), CLASSES - 1)


def parts(valeurs: list[float]) -> list[float]:
    effectifs = Counter(classe(v) for v in valeurs)
    return [max(effectifs.get(i, 0) / len(valeurs), PLANCHER) for i in range(CLASSES)]


def psi(reference: list[float], courant: list[float]) -> float | None:
    """Indice de stabilité de population ; `None` quand l'un des deux échantillons est trop petit pour être comparé."""
    if len(reference) < ECHANTILLON_MINIMAL or len(courant) < ECHANTILLON_MINIMAL:
        return None
    a, b = parts(reference), parts(courant)
    return sum((y - x) * math.log(y / x) for x, y in zip(a, b, strict=True))


def niveau(indice: float | None) -> str:
    if indice is None:
        return "non évaluée"
    if indice < SEUIL_PSI_MODERE:
        return "stable"
    return "modérée" if indice < SEUIL_PSI_FORT else "forte"


def instant(texte: str) -> datetime:
    return datetime.fromisoformat(texte.replace("Z", "+00:00"))


@dataclass(frozen=True)
class Alertes:
    total: int
    par_type: dict[str, int]
    resolues: int
    courte_duree: int  # résolues en moins de DUREE_COURTE_S
    sans_accuse: int  # jamais accusées de réception
    par_troncon_et_jour: float | None  # alertes / (tronçons observés × jours) ; None sans tronçon observé
    courte_duree_par_troncon_et_jour: float | None


def resumer_alertes(alertes: list[dict], troncons_observes: int, jours: float) -> Alertes:
    resolues = [a for a in alertes if a.get("resolved_at")]
    courtes = [a for a in resolues if (instant(a["resolved_at"]) - instant(a["opened_at"])).total_seconds() < DUREE_COURTE_S]
    base = troncons_observes * jours
    return Alertes(
        total=len(alertes),
        par_type=dict(sorted(Counter(a["kind"] for a in alertes).items())),
        resolues=len(resolues),
        courte_duree=len(courtes),
        sans_accuse=sum(1 for a in alertes if not a.get("acknowledged_at")),
        par_troncon_et_jour=len(alertes) / base if base else None,
        courte_duree_par_troncon_et_jour=len(courtes) / base if base else None,
    )


@dataclass(frozen=True)
class Derive:
    periode: Periode
    reference: Periode
    indice: float | None
    niveau: str
    echantillon: int
    echantillon_reference: int
    ratio_moyen: float | None
    ratio_moyen_reference: float | None
    part_inconnue: float | None  # fenêtres UNKNOWN : un capteur muet ou une mesure incomplète
    part_inconnue_reference: float | None
    alertes: Alertes
    tronque: bool
    sources: list[str] = field(default_factory=list)
    simule: bool = field(init=False)

    def __post_init__(self) -> None:
        # Une donnée simulée n'est jamais présentée comme réelle : tout ce qui n'est pas réel est dit simulé.
        object.__setattr__(self, "simule", any(s == "SIMULATED" for s in self.sources))


def moyenne(valeurs: list[float]) -> float | None:
    return sum(valeurs) / len(valeurs) if valeurs else None


def part_inconnue(donnees: Indicateurs) -> float | None:
    return sum(1 for x in donnees.lignes if x["congestion_state"] == "UNKNOWN") / len(donnees.lignes) if donnees.lignes else None


def resumer(courant: Indicateurs, reference: Indicateurs, alertes: list[dict], alertes_tronquees: bool, periode: Periode, periode_reference: Periode) -> Derive:
    a, b = ratios(reference), ratios(courant)
    indice = psi(a, b)
    troncons = {x["road_segment_id"] for x in courant.lignes}
    jours = (periode.fin - periode.debut).total_seconds() / 86400
    return Derive(
        periode=periode,
        reference=periode_reference,
        indice=indice,
        niveau=niveau(indice),
        echantillon=len(b),
        echantillon_reference=len(a),
        ratio_moyen=moyenne(b),
        ratio_moyen_reference=moyenne(a),
        part_inconnue=part_inconnue(courant),
        part_inconnue_reference=part_inconnue(reference),
        alertes=resumer_alertes(alertes, len(troncons), jours),
        tronque=courant.tronque or reference.tronque or alertes_tronquees,
        sources=sorted({x["provenance"]["source_type"] for x in courant.lignes}),
    )
