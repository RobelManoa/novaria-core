# Décisions d'architecture (ADR)

Une ADR (Architecture Decision Record, fiche de décision d'architecture) consigne **une décision**, le **problème** qui l'impose, les **options** étudiées, le **choix** et ses **conséquences**. Ce dossier est la preuve de l'issue DOC-04 et la référence des arbitrages techniques de Novaria Core, socle d'UrbanHub.

Responsables : Daddy Luciano et Manoa Robel (relecture croisée).
Dernière mise à jour : 06/12/2026 (arbitrages du binôme : ADR 033 et 034, notes sur les ADR 011, 016, 017, 019 et 028) ; 03/12/2026 (reprise de `main` dans `dev-citoyen`, GES-13 : application citoyenne, ADR 030 et 031 ; données d'entraînement, ADR 032 ; exécution locale d'abord, ADR 023 à 028, relus contre le dépôt en DOC-11).

## Comment lire

1. Commencer par la carte des décisions ci-dessous.
2. Lire l'ADR concernée : le tableau d'en-tête donne le statut, les issues et les compétences BC05 touchées.
3. Chaque ADR se termine par un **plan de repli** (que faire si la décision échoue), une **vérification** (comment la prouver) et des **conditions de réexamen** (quand la rouvrir).

## Carte des décisions

```mermaid
flowchart TB
    subgraph SOCLE["Socle technique"]
        A1[001 Python + FastAPI]
        A2[002 PostgreSQL + MongoDB]
        A22[022 Hébergement MongoDB]
    end
    subgraph ARCH["Architecture"]
        A8[008 Microservices]
        A10[010 Hexagonale]
        A9[009 Événementiel + Kafka]
        A11[011 Temps réel et batch, Flink]
        A33[033 Flux : consommateurs Python]
        A12[012 Validation et contrats, Zod]
    end
    subgraph DATA["Données et IA"]
        A13[013 Intégration des données]
        A14[014 Architecture décisionnelle]
        A15[015 Modèles d'IA]
        A16[016 Big Data]
        A17[017 MLOps et MLSecOps]
        A19[019 RPA]
        A34[034 MLflow, Kubeflow cible]
    end
    subgraph LOC["Exécution locale (20/10/2026)"]
        A23[023 Local d'abord]
        A24[024 Bases locales]
        A25[025 Équivalents des services AWS]
        A26[026 Postes Windows et Linux]
        A27[027 Jeux de données et provenance]
        A28[028 États de congestion et alertes]
        A30[030 Application citoyenne]
    end
    subgraph LIV["Livraison et cloud (cible documentée)"]
        A3[003 AWS ECS Fargate + Docker]
        A6[006 Région eu-west-1]
        A7[007 Compte AWS, plafond, plan B]
        A20[020 Terraform]
        A21[021 Docker et déploiement]
    end
    subgraph SEC["Qualité et sécurité"]
        A4[004 main protégée]
        A5[005 SonarQube + Snyk]
        A18[018 DevSecOps]
    end
    A1 --> A10
    A8 --> A10
    A8 --> A9
    A9 --> A11
    A12 --> A9
    A2 --> A14
    A2 --> A22
    A13 --> A14
    A11 --> A13
    A14 --> A15
    A15 --> A17
    A7 --> A3
    A3 --> A20
    A20 --> A21
    A7 -. conditionne .-> A9
    A7 -. conditionne .-> A16
    A7 -. conditionne .-> A22
    A23 -. suspend .-> A3
    A23 -. suspend .-> A7
    A23 --> A24
    A23 --> A25
    A23 --> A26
    A2 --> A24
    A24 --> A14
    A13 --> A27
    A27 --> A15
    A28 --> A15
    A14 --> A28
    A4 --> A18
    A5 --> A18
    A18 --> A17
    A11 --> A33
    A17 --> A34
    A18 --> A21
```

## Index

| ADR | Décision | Statut | Validation du professeur |
|---|---|---|---|
| [001](ADR-001-python-fastapi.md) | Python 3.12 et FastAPI pour les services | Acceptée | Non requise |
| [002](ADR-002-postgresql-mongodb.md) | PostgreSQL (métier, entrepôt) et MongoDB (journaux, statistiques, événements bruts) | Acceptée | À consigner |
| [003](ADR-003-aws-ecs-fargate-docker.md) | Hébergement AWS avec ECS Fargate et Docker | Acceptée ; **déploiement suspendu** par 023 (cible documentée) | À consigner |
| [004](ADR-004-main-protegee-branches-courtes.md) | Branche `main` protégée et branches courtes | Acceptée | Non requise |
| [005](ADR-005-sonarqube-snyk-controles-bloquants.md) | SonarQube Cloud et Snyk comme contrôles bloquants | Acceptée | Non requise |
| [006](ADR-006-region-eu-west-1.md) | Région AWS eu-west-1 | Acceptée | À consigner |
| [007](ADR-007-compte-aws.md) | Compte AWS, plafond de dépense et plan B | **Différée** (023) : plan B appliqué | Requise si AWS reprend |
| [008](ADR-008-microservices.md) | Architecture en microservices (4 services) | Acceptée par le binôme | À demander (écart E-01) |
| [009](ADR-009-bus-evenements.md) | Architecture événementielle et bus Apache Kafka | Acceptée sous condition | À demander (B-03) |
| [010](ADR-010-architecture-hexagonale.md) | Architecture hexagonale pour les services à logique métier | Acceptée | Non requise |
| [011](ADR-011-temps-reel-et-batch.md) | Temps réel (Flink) et batch, rejeu par le même code | Acceptée sous condition ; **remplacée en partie par 033** (06/12) | À demander (B-03) |
| [012](ADR-012-validation-contrats-zod.md) | Validation et contrats : Pydantic, schémas JSON, Zod | Acceptée | Contrats à valider |
| [013](ADR-013-integration-donnees.md) | Intégration des données : ingestion, ETL, qualité, rejeu | Acceptée | Jeu de données à valider |
| [014](ADR-014-architecture-decisionnelle.md) | Architecture décisionnelle : étoile, indicateurs, CQRS | Acceptée | Indicateurs à valider |
| [015](ADR-015-modeles-ia.md) | Modèles d'IA : la congestion d'abord, la prévision ensuite (réécrite le 20/10) | Proposée | À consigner (niveau ML) |
| [016](ADR-016-big-data.md) | Big Data : prototype Spark, sans cluster Hadoop | Proposée ; note du 06/12 : sans Hadoop, décision du binôme | À demander (B-07) |
| [017](ADR-017-mlops-mlsecops.md) | MLOps et MLSecOps | Proposée ; complétée par 034 | À consigner (niveau MLOps) |
| [018](ADR-018-devsecops.md) | DevSecOps de bout en bout | Acceptée (étapes à ajouter planifiées) | À consigner |
| [019](ADR-019-rpa-automatisation.md) | RPA : Robot Framework, rapport hebdomadaire | Proposée ; note du 06/12 : second processus proposé | À consigner (niveau RPA) |
| [020](ADR-020-terraform.md) | Infrastructure as Code avec Terraform | Acceptée | À consigner |
| [021](ADR-021-docker-deploiement.md) | Docker, images signées, déploiement du code, des données et des modèles | Acceptée (signature à ajouter) | À consigner (R-09) |
| [022](ADR-022-hebergement-mongodb.md) | Hébergement de MongoDB sur AWS | Proposée ; essai différé par 023 | Non requise |
| [023](ADR-023-execution-locale-d-abord.md) | **Exécution locale d'abord** : AWS documenté, non exécuté | Acceptée (instruction orale, confirmation écrite à obtenir : toujours aucune réponse consignée au 20/11/2026) | Donnée oralement le 20/10/2026 |
| [024](ADR-024-bases-de-donnees-locales.md) | Bases de données locales : PostgreSQL et MongoDB dans Docker | Acceptée | Non requise |
| [025](ADR-025-equivalents-locaux-des-services-aws.md) | Équivalents locaux des services AWS et adaptateurs remplaçables | Acceptée | Non requise |
| [026](ADR-026-postes-de-travail-windows-et-linux.md) | Postes Windows et Linux : Docker et un lanceur Python commun | Acceptée | Non requise |
| [027](ADR-027-jeux-de-donnees-et-provenance.md) | Jeux de données et provenance : simulateur Python d'abord | Proposée | À demander (jeu de données) |
| [028](ADR-028-etats-de-congestion-et-alertes.md) | États de congestion, hystérésis et alertes par épisode | Proposée (seuils fixes, plateaux mesurés le 06/12) | À demander (indicateurs) |
| [029](ADR-029-passerelle-et-authentification.md) | Passerelle d'API : le jeton et le rôle sont contrôlés avant tout service | Proposée | Non demandée |
| [030](ADR-030-application-citoyenne-perimetre-et-acces.md) | Application citoyenne : un usager sans compte, en lecture seule, par des routes publiques à liste blanche | Proposée | À demander (C-08) |
| [031](ADR-031-application-citoyenne-v2-mes-trajets.md) | Application citoyenne v2 : « mes trajets », une décision de départ, la tendance et la cause confirmée | Proposée | Sans objet |
| [032](ADR-032-donnees-d-entrainement-et-reseau-extensible.md) | Données d'entraînement : campagnes du simulateur, METR-LA intégré en local, réseau extensible, modèles servis et expliqués | Proposée | Non demandée |
| [033](ADR-033-flux-consommateurs-python-flink-prototype-isole.md) | Flux : Kafka et consommateurs Python en service, Flink en prototype isolé | Acceptée par le binôme | À demander (point 5 de GES-06) |
| [034](ADR-034-mlops-suivi-des-essais-mlflow-kubeflow-cible.md) | MLOps : suivi des essais avec MLflow, Kubeflow en cible documentée | Proposée | Demande orale à confirmer par écrit |

Vocabulaire des statuts : **Acceptée** (décidée) · **Acceptée sous condition** (décidée, avec une porte de sortie datée) · **Proposée** (analysée, confirmation attendue) · **À décider** (décision ouverte) · **Remplacée par ADR-XXX**.

## Portes de décision datées

| Date | Décision à prendre | ADR | Repli si la porte échoue |
|---|---|---|---|
| ~~24/10/2026~~ | ~~Ouverture du compte AWS, plafond de dépense~~ : **différée** le 20/10/2026 | [007](ADR-007-compte-aws.md), [023](ADR-023-execution-locale-d-abord.md) | Démonstration locale (déjà appliquée), Terraform validé statiquement |
| Dès que possible | Confirmation écrite de l'instruction « localhost, pas AWS » | [023](ADR-023-execution-locale-d-abord.md) | Le registre des demandes garde la trace de l'instruction orale |
| 01/11/2026 (fin de M1) | Kafka et Flink ou bus léger, selon l'exigence de temps réel du professeur | [009](ADR-009-bus-evenements.md), [011](ADR-011-temps-reel-et-batch.md) | Redis Streams ou RabbitMQ, consommateur Python |
| Avant le premier entraînement (M4) | Cadrage ML : cible, métrique, seuil, seuils d'hystérésis | [015](ADR-015-modeles-ia.md), [028](ADR-028-etats-de-congestion-et-alertes.md) | Règle de seuils servie |
| 15/11/2026 (fin de M2) | Parcours de bout en bout en microservices opérationnel ? | [008](ADR-008-microservices.md) | Monolithe modulaire |
| ~~15/11/2026~~ | ~~Essai de persistance de MongoDB sur ECS~~ : différé (023) | [022](ADR-022-hebergement-mongodb.md) | MongoDB local ([024](ADR-024-bases-de-donnees-locales.md)) |

## Décisions attendues du professeur (issue GES-06)

1. Niveau de chaque compétence BC05 : Implémenté ou Prototype ciblé (ADR 015, 016, 017, 019).
2. Jeu de données : simulateur seul ou calé sur un jeu ouvert (ADR 013, 015).
3. Topologie et contrats : microservices, contrats d'API et d'événements (ADR 008, 009, 012).
4. Taux journalier, devise et plafond de dépense AWS (ADR 007).
5. Exigence formelle de temps réel, qui conditionne Kafka et Flink (ADR 009, 011).
6. **Confirmation écrite** de la consigne « exécution sur localhost, pas sur les services AWS » (ADR 023).

## ADR à rédiger

| Sujet | Issue | Jalon |
|---|---|---|
| Observabilité et résilience entre services | MS-16 | M4 |
| Relecture de la table d'équivalences locales/AWS | DOC-11 | M4 ; faite le 20/11/2026 (pull request de relecture) ; prochaine relecture : à chaque jalon |
| Signature des images (proposition d'issue CLD-25) | écart E-02 | M4 |

## Charge de travail et simplifications prévues

Les durées estimées dans le planning (`planning/novaria-core-projectlibre.xml`) dépassent la capacité des deux membres jusqu'au 10/12/2026. Chaque ADR indique donc un repli. Ordre d'abandon proposé si le planning glisse : prototypes P1 (Big Data, RPA, AWS Glue) ; Flink au profit d'un consommateur Python ; microservices au profit du monolithe modulaire à la porte du 15/11/2026. Les contrôles de sécurité et le parcours de bout en bout ne se retirent pas.

## Règles de vie du dossier

- Nom de fichier : `ADR-NNN-sujet-en-minuscules.md` ; le modèle est [`000-modele.md`](000-modele.md).
- Une ADR acceptée ne se réécrit pas : une nouvelle décision la **remplace** (statut « Remplacée par ADR-XXX », date, motif).
- Tout changement de statut ou de périmètre s'inscrit aussi dans `docs/07-gestion/journal-changements.md`.
- Les décisions du professeur s'inscrivent dans `docs/07-gestion/decisions-professeur.md`, puis dans l'ADR concernée.
- Diagrammes en Mermaid : GitHub les affiche sans outil supplémentaire.

## Glossaire

| Abréviation | Signification |
|---|---|
| ADR | Architecture Decision Record, fiche de décision d'architecture |
| DWH | Entrepôt décisionnel (DWH, *Data Warehouse*) : schéma `dwh` de PostgreSQL |
| API | Application Programming Interface, interface de programmation |
| AWS | Amazon Web Services |
| BC05 | Bloc de compétences 5 du référentiel RNCP39765 |
| CI/CD | Continuous Integration / Continuous Delivery (intégration et livraison continues) |
| CQRS | Command Query Responsibility Segregation (séparation écriture/lecture) |
| DAST | Dynamic Application Security Testing |
| DLQ | Dead Letter Queue, file des messages rejetés |
| ECR | Elastic Container Registry |
| ECS | Elastic Container Service |
| ETL | Extract, Transform, Load |
| IAM | Identity and Access Management |
| IaC | Infrastructure as Code |
| IoT | Internet of Things, internet des objets |
| JWT | JSON Web Token |
| METR-LA | Jeu ouvert de vitesses de capteurs routiers de Los Angeles |
| KRaft | Kafka Raft, mode de Kafka sans ZooKeeper |
| MFA | Multi-Factor Authentication |
| ML / MLOps / MLSecOps | Machine Learning / Machine Learning Operations / Machine Learning Security Operations |
| MSK | Managed Streaming for Apache Kafka |
| OIDC | OpenID Connect |
| RPA | Robotic Process Automation |
| SAST | Static Application Security Testing |
| SHA-256 | Secure Hash Algorithm, empreinte de 256 bits d'un fichier |
| SUMO | Simulation of Urban MObility, simulateur de trafic libre |
| SBOM | Software Bill of Materials |
| SCA | Software Composition Analysis |
| TTL | Time To Live, durée de vie |
| UCI | University of California, Irvine (dépôt de jeux de données) |
| VPC | Virtual Private Cloud |
