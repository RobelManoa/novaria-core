"""Bibliothèque Robot Framework du rapport hebdomadaire (IA-07, ADR-019).

Chaque mot-clé enveloppe une étape du paquet `rapport`. Le compte de service se lit dans
l'environnement (`NOVARIA_RPA_USER`, `NOVARIA_RPA_PASSWORD`) : aucun secret ne passe en argument,
donc aucun n'entre dans `output.xml` ni dans `log.html`.
"""

import sys
from datetime import UTC, datetime
from pathlib import Path

from robot.api import logger
from robot.api.deco import keyword, library

sys.path.insert(0, str(Path(__file__).resolve().parent))

from rapport import (  # noqa: E402
    api,
    chaine,
    contenu,
    contenu_derive,
    depot,
    derive,
    notification,
    periode,
    synthese,
)


@library(scope="SUITE", auto_keywords=False)
class NovariaRapport:
    @keyword("Choisir la période")
    def choisir_la_periode(self, debut: str = "", fin: str = ""):
        """Période demandée (`AAAA-MM-JJ`, fin exclue) ou, sans date, la semaine précédente."""
        choisie = periode.choisir(debut or None, fin or None, datetime.now(UTC))
        logger.info(f"Période : {choisie.libelle} ({choisie.etiquette})")
        return choisie

    def __init__(self) -> None:
        # Le jeton reste dans la bibliothèque : s'il passait par une variable Robot (`${jeton}`), il
        # serait écrit dans `output.xml` et `log.html`.
        self._jeton: str | None = None

    @keyword("Se connecter")
    def se_connecter(self, base_api: str) -> None:
        """Ouvre une session avec le compte de service en lecture seule ; le jeton n'est pas rendu."""
        utilisateur, mot_de_passe = chaine.identifiants()
        self._jeton = chaine.avec_reprises(lambda: api.se_connecter(base_api, utilisateur, mot_de_passe), signaler=logger.warn)

    @keyword("Lire les indicateurs")
    def lire_les_indicateurs(self, base_api: str, quand):
        if self._jeton is None:
            raise AssertionError("Se connecter doit précéder la lecture des indicateurs")
        donnees = chaine.avec_reprises(lambda: api.lire_indicateurs(base_api, self._jeton, quand.api(quand.debut), quand.api(quand.fin)),
                                       signaler=logger.warn)
        logger.info(f"{len(donnees.lignes)} fenêtres lues (tronqué : {donnees.tronque})")
        return donnees

    @keyword("Résumer")
    def resumer(self, donnees, quand):
        return synthese.resumer(donnees, quand)

    @keyword("Assembler le rapport")
    def assembler_le_rapport(self, resume):
        """Le PDF du rapport, en octets."""
        return contenu.assembler(resume, datetime.now(UTC))

    @keyword("Déposer le rapport")
    def deposer_le_rapport(self, dossier: str, quand, resume, pdf):
        resultat = depot.deposer(Path(dossier), quand, contenu.titre(resume), pdf, datetime.now(UTC))
        logger.info(f"Rapport {resultat.identifiant} déposé : {resultat.metadonnees['file_name']} (remplacé : {resultat.remplace})")
        return resultat

    @keyword("Notifier")
    def notifier(self, dossier: str, niveau: str, message: str):
        """Une ligne dans `notifications.log`, et un courriel si `NOVARIA_RPA_SMTP` est défini."""
        notification.notifier(Path(dossier), niveau, message, datetime.now(UTC))

    # --- second processus : rapport de dérive et d'alertes de courte durée (ADR-019, 06/12/2026) ---

    @keyword("Lire les données de dérive")
    def lire_les_donnees_de_derive(self, base_api: str, quand):
        """Les indicateurs de la période et de la précédente, et les alertes de la période (lecture seule)."""
        if self._jeton is None:
            raise AssertionError("Se connecter doit précéder la lecture des données")
        avant = chaine.periode_de_reference(quand)

        def lire():
            courant = api.lire_indicateurs(base_api, self._jeton, quand.api(quand.debut), quand.api(quand.fin))
            reference = api.lire_indicateurs(base_api, self._jeton, avant.api(avant.debut), avant.api(avant.fin))
            alertes = api.lire_alertes(base_api, self._jeton, quand.api(quand.debut), quand.api(quand.fin))
            return courant, reference, alertes

        donnees = chaine.avec_reprises(lire, signaler=logger.warn)
        logger.info(f"{len(donnees[0].lignes)} fenêtres, {len(donnees[1].lignes)} de référence, {len(donnees[2].lignes)} alertes")
        return donnees

    @keyword("Résumer la dérive")
    def resumer_la_derive(self, donnees, quand):
        courant, reference, alertes = donnees
        return derive.resumer(courant, reference, alertes.lignes, alertes.tronque, quand, chaine.periode_de_reference(quand))

    @keyword("Assembler le rapport de dérive")
    def assembler_le_rapport_de_derive(self, resume):
        """Le PDF du rapport de dérive, en octets."""
        return contenu_derive.assembler(resume, datetime.now(UTC))

    @keyword("Déposer le rapport de dérive")
    def deposer_le_rapport_de_derive(self, dossier: str, quand, resume, pdf):
        resultat = depot.deposer(Path(dossier), quand, contenu_derive.titre(resume), pdf, datetime.now(UTC), depot.GENRE_DERIVE)
        logger.info(f"Rapport {resultat.identifiant} déposé : {resultat.metadonnees['file_name']} (dérive : {resume.niveau}, remplacé : {resultat.remplace})")
        return resultat

