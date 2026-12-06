*** Settings ***
Documentation     Rapport de dérive et d'alertes de courte durée (second processus, ADR-019, 06/12/2026). Le robot lit
...               l'API en lecture seule (indicateurs de la semaine et de la précédente, alertes), calcule l'indice de
...               stabilité de population (PSI), assemble le PDF et le dépose. Aucune étape d'interface : l'automatisation
...               par API est plus rapide, plus stable et plus facile à tester. Il ne commande aucun équipement.
...               Le compte de service vient de NOVARIA_RPA_USER et NOVARIA_RPA_PASSWORD (environnement).
Library           NovariaRapport.py
Library           OperatingSystem
Test Teardown     Notifier un échec

*** Variables ***
${API}            http://127.0.0.1:8000
${DOSSIER}        var/reports
${DEBUT}          ${EMPTY}
${FIN}            ${EMPTY}

*** Test Cases ***
Produire le rapport de dérive
    [Documentation]    Un rapport est produit sans intervention manuelle ; relancer la même semaine le remplace.
    ${periode}=       Choisir la période    ${DEBUT}    ${FIN}
    Se connecter      ${API}
    ${donnees}=       Lire les données de dérive    ${API}    ${periode}
    ${resume}=        Résumer la dérive    ${donnees}    ${periode}
    ${pdf}=           Assembler le rapport de dérive    ${resume}
    ${depot}=         Déposer le rapport de dérive    ${DOSSIER}    ${periode}    ${resume}    ${pdf}
    Notifier          ${DOSSIER}    INFO    Rapport de dérive déposé : ${depot.metadonnees['file_name']} (dérive ${resume.niveau})
    File Should Exist    ${depot.chemin_pdf}
    File Should Exist    ${depot.chemin_metadonnees}

*** Keywords ***
Notifier un échec
    Run Keyword If Test Failed    Notifier    ${DOSSIER}    ERREUR    Rapport de dérive non produit : ${TEST MESSAGE}
