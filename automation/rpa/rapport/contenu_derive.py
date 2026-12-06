"""Mise en page du rapport de dérive et d'alertes douteuses : de la synthèse au PDF (second processus, ADR-019)."""

from datetime import datetime

from rapport import derive
from rapport.contenu import pourcent, ratio
from rapport.derive import Derive
from rapport.pdf import Document


def titre(resume: Derive) -> str:
    return f"Rapport de dérive et d'alertes, {resume.periode.libelle}"


def nombre(valeur: float | None, decimales: int = 3) -> str:
    return "n/d" if valeur is None else f"{valeur:.{decimales}f}".replace(".", ",")


def assembler(resume: Derive, genere_le: datetime) -> bytes:
    document = Document(titre(resume), genere_le)
    document.titre_principal(titre(resume))
    document.paragraphe(
        f"Semaine {resume.periode.etiquette}, comparée à la semaine précédente ({resume.reference.libelle}). "
        f"Généré le {genere_le:%d/%m/%Y à %H:%M} UTC par le robot, sans intervention manuelle."
    )
    if resume.simule:
        document.section("Origine des données : simulées")
        document.paragraphe(
            "Ce rapport décrit des données simulées par le simulateur de Novaria Core. Il ne décrit aucun trafic réel "
            "et ne doit pas être présenté comme tel.",
            gras=True,
        )
    else:
        document.section("Origine des données")
        document.paragraphe(f"Sources : {', '.join(resume.sources) or 'aucune'}.")

    document.section("Dérive du ratio de vitesse")
    if resume.indice is None:
        document.paragraphe(
            f"Dérive non évaluée : il faut au moins {derive.ECHANTILLON_MINIMAL} mesures de ratio dans chaque semaine "
            f"(cette semaine {resume.echantillon}, la précédente {resume.echantillon_reference}).",
            gras=True,
        )
    else:
        document.paragraphe(f"Indice de stabilité de population (PSI) : {nombre(resume.indice)}. Dérive {resume.niveau}.", gras=True)
    document.tableau([
        f"{'':<26}{'Cette semaine':>15}{'Semaine précédente':>20}",
        f"{'Mesures de ratio':<26}{resume.echantillon:>15}{resume.echantillon_reference:>20}",
        f"{'Ratio moyen':<26}{ratio(resume.ratio_moyen):>15}{ratio(resume.ratio_moyen_reference):>20}",
        f"{'Fenêtres sans état (UNKNOWN)':<26}{pourcent(resume.part_inconnue or 0.0) if resume.part_inconnue is not None else 'n/d':>15}"
        f"{pourcent(resume.part_inconnue_reference or 0.0) if resume.part_inconnue_reference is not None else 'n/d':>20}",
    ])

    a = resume.alertes
    document.section("Alertes de la semaine")
    if a.total == 0:
        document.paragraphe("Aucune alerte n'a été ouverte sur cette période.")
    else:
        document.tableau([
            f"{'Alertes ouvertes':<44}{a.total:>8}",
            *[f"  dont {genre:<38}{nombre_alertes:>8}" for genre, nombre_alertes in a.par_type.items()],
            f"{'Résolues':<44}{a.resolues:>8}",
            f"{'Résolues en moins de ' + str(derive.DUREE_COURTE_S // 60) + ' minutes (indice de fausse alerte)':<44}{a.courte_duree:>8}",
            f"{'Jamais accusées de réception':<44}{a.sans_accuse:>8}",
            f"{'Alertes par tronçon et par jour':<44}{nombre(a.par_troncon_et_jour):>8}",
            f"{'Alertes de courte durée par tronçon et par jour':<44}{nombre(a.courte_duree_par_troncon_et_jour):>8}",
        ])
    if resume.tronque:
        document.paragraphe("Attention : une lecture a été interrompue au plafond de pages ; la synthèse est partielle.", gras=True)

    document.section("Limites : ce que ce rapport ne dit pas")
    document.paragraphe(
        f"Le PSI compare deux distributions de ratio de vitesse (classes de 0,1). Les seuils {nombre(derive.SEUIL_PSI_MODERE, 2)} "
        f"(dérive modérée) et {nombre(derive.SEUIL_PSI_FORT, 2)} (dérive forte) sont des conventions d'usage, pas des valeurs "
        "établies sur les données de Novaria Core. Une dérive peut venir d'un changement de trafic, d'un capteur ou d'un "
        "simulateur réglé autrement : elle signale, elle n'explique pas."
    )
    document.paragraphe(
        "Une alerte de courte durée est un indice de fausse alerte, pas une mesure : sans vérité terrain, qui n'existe que "
        "dans le simulateur, l'API ne permet pas de compter les fausses alertes. Le taux mesuré sur le jeu simulé v1 (ADR-028) "
        "est une autre grandeur et ne se compare pas à celle-ci. Les seuils de la règle sont fixes : ce rapport ne les change pas. "
        "Le robot lit l'API et dépose ce fichier : il ne commande aucun équipement et ne modifie aucune donnée."
    )
    return document.octets()
