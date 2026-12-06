# Décisions prises avec le professeur

Abréviations : ADR (Architecture Decision Record, enregistrement de décision d'architecture), API (Application Programming Interface, interface de programmation), AWS (Amazon Web Services).

| Date | Sujet | Décision | Décideur |
|---|---|---|---|
|  | Niveau de chaque compétence BC05 |  |  |
|  | Jeux de données urbaines |  |  |
|  | Équipes planifiées dans ProjectLibre |  |  |
|  | Taux journalier, devise, plafond AWS |  |  |
|  | Cahier des charges fonctionnel et contrats d'API |  |  |
|  | Seuils d'hystérésis des états de congestion (question Q1 de DAT-10) |  |  |
|  | Retard autorisé d'une mesure (question Q2 de DAT-10) |  |  |
| 04/12/2026 | Jours fériés dans la prévision (question Q3 de DAT-10) | Hors périmètre de la version PoC : aucun jour férié n'est chargé et `is_holiday` reste faux (un seul jour simulé : la colonne ne porte aucune information). La question n'est plus posée au professeur | Manoa Robel (confirmation de Daddy Luciano à consigner) |
|  | Jeu réel avec comptages exigé ou non (question Q4 de DAT-10) |  |  |
| 20/10/2026 | Environnement d'exécution | Le projet s'exécute sur `localhost` pour le moment ; les services AWS ne sont pas utilisés. Les documents AWS sont conservés, une documentation localhost et des ADR s'ajoutent. **Donnée oralement ; confirmation écrite à obtenir** (ADR-023, risque R7). | Professeur (transmis par Manoa Robel) |

## Décisions du binôme du 06/12/2026 (sans validation écrite du professeur)

| Date | Sujet | Décision | Suite |
|---|---|---|---|
| 06/12/2026 | Flink | Retiré de la plateforme ; Kafka et consommateurs Python en service ; prototype DAT-09 conservé, isolé ([ADR-033](../01-architecture/adr/ADR-033-flux-consommateurs-python-flink-prototype-isole.md)) | À confirmer par le professeur (point 5 de GES-06) |
| 06/12/2026 | Apprentissage automatique | Niveau « Implémenté » ; analyse des modèles refaite avec nos données ; plusieurs modèles comparés | Voir cadrage ML et ADR-015 |
| 06/12/2026 | MLflow et Kubeflow | Demande orale rapportée par Manoa Robel, **date et formulation à préciser** ; MLflow retenu en vue de comparaison, Kubeflow en cible documentée ([ADR-034](../01-architecture/adr/ADR-034-mlops-suivi-des-essais-mlflow-kubeflow-cible.md)) | **Demander par écrit ce que « utiliser » signifie** |
| 06/12/2026 | Big Data | Spark local, sans cluster Hadoop ([ADR-016](../01-architecture/adr/ADR-016-big-data.md)) | À confirmer par écrit |
| 06/12/2026 | Microservices | Maintenus : backend divisé en services (collecte, traitement, alerte usager, réponse extérieure), pas un seul ([ADR-008](../01-architecture/adr/ADR-008-microservices.md)) | Écart E-01 : toujours à valider |
| 06/12/2026 | Seuils de congestion | Fixes ; plateaux mesurés ([ADR-028](../01-architecture/adr/ADR-028-etats-de-congestion-et-alertes.md), section 10) | Question Q1 : sans réponse |
| 06/12/2026 | Fausses alertes et surapprentissage | Contrainte sur les fausses alertes, découpage par run, test lu une seule fois, validation croisée groupée en diagnostic | Second processus RPA préparé le 06/12/2026 ([ADR-019](../01-architecture/adr/ADR-019-rpa-automatisation.md)), non planifié, non essayé sur la vraie pile |

Notes :

- La ligne « Taux journalier, devise, plafond AWS » est sans objet tant que l'exécution reste locale ; elle se renseigne si AWS est autorisé.
- Une décision orale est inscrite ici avec la mention « oral » ; elle devient définitive à réception d'un écrit (courriel ou message du professeur), à joindre à la ligne.
