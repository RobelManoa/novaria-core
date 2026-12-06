# Journal des changements de périmètre

Projet : Novaria Core, socle d'UrbanHub (bloc de compétences BC05)
Responsables : Daddy Luciano et Manoa Robel (relecture croisée)
Dernière mise à jour : 20/11/2026
Issue de suivi : GES-07

Ce journal consigne, dans l'ordre des dates, chaque changement de périmètre : ce qui est demandé, la décision, son impact et qui a décidé.

## Mode d'emploi

- Chaque demande du registre des demandes (`registre-des-demandes.md`, section 3) a une ligne ici, sous le même identifiant C-xx. Une ligne n'est jamais supprimée ni réécrite : une décision nouvelle ajoute une ligne.
- Décision : **Incluse**, **Exclue** ou **Arbitrée** (avec l'arbitrage).
- Chaque changement qui crée ou modifie un risque est aussi reporté dans `registre-risques.md`.
- Abréviations : AWS (Amazon Web Services), IoT (Internet of Things, internet des objets), LOC (issues d'exécution locale), SUMO (Simulation of Urban MObility), UCI (University of California, Irvine).

## Changements

| Date | Demande | Décision (incluse, exclue, arbitrée) | Impact (lots, ressources, critères) | Décideur |
|---|---|---|---|---|
| 17/10/2026 | C-01 : construire Novaria Core en microservices depuis zéro (collecte, traitement, alerte usager, réponse extérieure) | Incluse (validation du professeur à demander : la topologie présentée décrit un seul back-end) | Issues MS-01 à MS-17 ; les deux membres, jalons M1 à M4 | Binôme |
| 17/10/2026 | C-02 : service de collecte alimenté par des données IoT simulées | Incluse (validation du professeur à demander) | Issues MS-07 et MS-08 ; données, jalon M2 | Binôme |
| 17/10/2026 | C-03 : service d'alerte usager, alertes consultables sur le tableau de bord | Incluse (validation du professeur à demander) | Issues MS-11 et MS-14 ; back-end et front-end, jalons M2 et M3 | Binôme |
| 17/10/2026 | C-04 : service de réponse extérieure (gestion des feux de circulation) | Incluse (validation du professeur à demander) | Issue MS-12 ; back-end, jalon M2 | Binôme |
| 20/10/2026 | C-05 : exécution sur `localhost`, pas sur les services AWS | Incluse (instruction orale du professeur, confirmation écrite à obtenir) | Issues AWS différées ou réorientées (voir ADR-023) ; 6 issues LOC ajoutées ; documents AWS conservés ; planning recalculé | Professeur (oral), binôme |
| 20/10/2026 | C-06 : congestion avant prévision ; label = vérité terrain du simulateur | Incluse | ADR-015 réécrite ; IA-08, IA-09 ajoutées ; IA-01 et IA-03 modifiées | Binôme |
| 20/10/2026 | C-07 : générateur Python v0, SUMO conditionnel, METR-LA pour la prévision, UCI pour le tutoriel | Incluse | ADR-027 ; IA-08, IA-10, IA-11, DAT-10 ajoutées | Binôme |
| 18/11/2026 | IA-11 : prototype SUMO lancé (décision de lancement consignée) | Incluse (conditionnelle levée) | ADR-027, option B ; `docs/06-ia-mlops/prototype-sumo.md` ; image Docker `ml/sumo/` hors pile | Manoa Robel (validation de Daddy Luciano à faire) |
| 20/11/2026 | C-08 : application citoyenne (PoC), usager sans compte, lecture seule, routes publiques à liste blanche ; exclusions X-07 (compte, notifications réelles, géolocalisation, application native) | Incluse (validation du professeur à demander) | [ADR-030](../01-architecture/adr/ADR-030-application-citoyenne-perimetre-et-acces.md) ; issues CIT-01 à CIT-08 (jalon M6) ; risques R13 et R14 ; code sur la branche temporaire `dev-citoyen` avant fusion dans `main` ; contrôles SonarQube et Snyk **inchangés** (non bloquants pour cette branche seulement, à passer ou à excepter par écrit avant la fusion dans `main`) | Manoa Robel (validation de Daddy Luciano à faire) |
| 06/12/2026 | C-09 : Flink retiré de la plateforme, prototype DAT-09 conservé isolé ; MLflow en vue de comparaison, Kubeflow en cible documentée ; Big Data sans Hadoop ; seuils fixes avec plateaux mesurés ; second processus RPA préparé (non planifié, non essayé sur la vraie pile) ; serveur MLflow avec trois rôles et réseau de prévision réentraîné et enregistré, pas en service (code sur `feature/mlflow-suivi-essais`) | Incluse (décisions du binôme, **aucune validation écrite du professeur** ; la demande MLflow et Kubeflow est orale, à confirmer) | [ADR-033](../01-architecture/adr/ADR-033-flux-consommateurs-python-flink-prototype-isole.md), [ADR-034](../01-architecture/adr/ADR-034-mlops-suivi-des-essais-mlflow-kubeflow-cible.md), notes des ADR 011, 016, 017, 019 et 028 ; note de cadrage (niveau du flux, MLOps) ; `decisions-professeur.md` | Manoa Robel (validation de Daddy Luciano à faire) |
