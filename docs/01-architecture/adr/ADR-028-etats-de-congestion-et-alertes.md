# ADR-028 — États de congestion, hystérésis et alertes par épisode

| Champ | Valeur |
|---|---|
| Date | 20/10/2026 ; relue contre le code et les migrations le 20/11/2026 (DOC-11) |
| Statut | Proposée : seuils fixés définitivement, sans changement, dans le [cadrage ML](../../06-ia-mlops/cadrage-ml.md) du 12/11/2026 (IA-01) ; question Q1 au professeur sans réponse |
| Décideurs | Manoa Robel, Daddy Luciano |
| Validation du professeur | À demander avec les indicateurs (ADR-014). **Décision du binôme du 06/12/2026 : seuils fixes**, plateaux mesurés en section 10 |
| Issues liées | IA-01, IA-08, MS-09, MS-10, MS-11, DAT-10 |
| Compétences BC05 | Processus décisionnels, Traitement de flux en temps réel, Machine Learning |
| S'appuie sur | [ADR-009](ADR-009-bus-evenements.md), [ADR-011](ADR-011-temps-reel-et-batch.md), [ADR-014](ADR-014-architecture-decisionnelle.md) |
| Complété par | [Dictionnaire de données](../../03-donnees/dictionnaire-de-donnees.md), section 7 (valeurs) |

## 1. Problème

L'usager reçoit une alerte quand la circulation se dégrade. Deux erreurs coûtent cher : l'alerte qui **clignote** (une vitesse qui passe et repasse sous un seuil provoque dix alertes) et l'alerte qui **accuse à tort** (« accident » alors qu'il s'agit d'un ralentissement). Il faut définir ce qu'est « congestionné », comment l'état change, et quand une alerte naît.

## 2. Forces de décision

| Critère | Poids |
|---|---|
| Pas d'alerte qui clignote | Fort |
| Délai de détection court | Fort |
| Explicabilité devant le professeur et l'usager | Fort |
| Pas d'affirmation non prouvée sur la cause | Fort |
| Indépendance de la règle et du modèle | Moyen |

## 3. Options comparées

| Option | Avantages | Inconvénients | Verdict |
|---|---|---|---|
| A. Un seuil de vitesse unique | Simple | Clignote autour du seuil ; ne tient pas compte de la route | Écartée |
| B. Ratio de vitesse (vitesse / vitesse fluide) avec seuils différents à la montée et à la descente (hystérésis) et durée minimale | Comparable d'un tronçon à l'autre ; stable ; explicable | Délai de 2 à 3 minutes ; seuils à régler | **Retenue comme référence** |
| C. Modèle d'apprentissage seul | Peut capter des motifs complexes | Boîte noire, pas de référence, besoin de données | Candidat comparé à B ([ADR-015](ADR-015-modeles-ia.md)) |

## 4. Choix

1. L'état d'un tronçon est calculé sur des fenêtres de **1 minute** à partir du **ratio de vitesse** (vitesse moyenne ÷ vitesse en circulation fluide du tronçon).
2. Quatre états ordonnés : `UNKNOWN` (données insuffisantes), `FREE_FLOW` (fluide), `SLOW` (ralenti), `CONGESTED` (congestionné).
3. Les transitions utilisent des **seuils différents à la montée et à la descente** et exigent un **nombre de fenêtres consécutives** (valeurs de départ dans le tableau).
4. Un **épisode** s'ouvre quand l'état quitte `FREE_FLOW` pour `SLOW` ou `CONGESTED`, et se ferme au retour à `FREE_FLOW`.
5. **Une alerte par épisode** de congestion : un index unique garantit au plus une alerte non résolue par type, tronçon et run.
6. La **cause** d'une alerte reste `UNKNOWN` tant qu'aucun événement confirmé n'existe : une baisse de vitesse ne prouve pas un accident.
7. Un classificateur appris est **comparé** à cette règle ; il la remplace seulement s'il la bat au seuil fixé avant l'entraînement. Le label d'apprentissage est la **vérité terrain** du générateur, pas la sortie de la règle ([ADR-027](ADR-027-jeux-de-donnees-et-provenance.md)).

| Transition | Condition (fixée dans [`cadrage-ml.md`](../../06-ia-mlops/cadrage-ml.md), section 5.2) |
|---|---|
| FREE_FLOW → SLOW | ratio < 0,60 pendant 2 fenêtres |
| SLOW → CONGESTED | ratio < 0,35 pendant 2 fenêtres |
| FREE_FLOW → CONGESTED | ratio < 0,35 pendant 2 fenêtres |
| CONGESTED → SLOW | ratio > 0,45 pendant 3 fenêtres |
| SLOW → FREE_FLOW et CONGESTED → FREE_FLOW | ratio > 0,70 pendant 3 fenêtres |
| tout état → UNKNOWN | complétude de la fenêtre < 0,5 |

```mermaid
stateDiagram-v2
    direction LR
    [*] --> UNKNOWN
    UNKNOWN --> FREE_FLOW
    FREE_FLOW --> SLOW
    SLOW --> CONGESTED
    CONGESTED --> SLOW
    SLOW --> FREE_FLOW
    CONGESTED --> FREE_FLOW
    FREE_FLOW --> CONGESTED
```

```mermaid
flowchart LR
    W[Fenêtre de 1 min<br/>ratio de vitesse] --> H{Hystérésis}
    H --> S[État stabilisé]
    S -->|quitte FREE_FLOW| E[Ouverture d'un épisode]
    S -->|devient CONGESTED| A[Alerte créée<br/>cause UNKNOWN]
    S -->|retour FREE_FLOW| F[Clôture de l'épisode<br/>alerte résolue AUTO]
```

## 5. Conséquences

**Positives**

- Peu d'alertes parasites : l'état ne change qu'après confirmation.
- Comparable d'un tronçon à l'autre (le ratio neutralise la vitesse limite).
- Chaque seuil est une valeur nommée et testable ; le cadrage ML peut la modifier sans toucher au code.

**Compromis acceptés**

- Délai de détection de 2 à 3 minutes : la stabilité coûte du retard.
- Le ratio dépend de la vitesse fluide, connue pour le simulateur (égale à la vitesse limite), estimée pour des données réelles.
- Les seuils de départ sont des hypothèses : ils se règlent après un premier run.

**Risques et parades**

| Risque | Parade |
|---|---|
| Seuils mal réglés (trop d'alertes ou détection trop tardive) | Mesure du délai de détection et des fausses alertes par jour (IA-03) ; réglage avant l'entraînement |
| Route vide prise pour une route arrêtée | Vitesse `null` quand aucun véhicule : une fenêtre **complète mais sans véhicule** (route vide) est fluide et compte pour le retour à `FREE_FLOW`. Une fenêtre **sans message** d'un tronçon déjà vu n'est pas fluide : elle est `UNKNOWN` (complétude < 0,5) |
| Capteur défaillant vu comme congestion | Complétude < 0,5 ⇒ `UNKNOWN` ; alerte `SENSOR_FAULT` distincte |
| Accusation de cause | Cause `UNKNOWN` par défaut |

## 6. Plan de repli

Si l'hystérésis s'avère difficile à régler, un seuil unique avec durée minimale (2 fenêtres) est utilisé en attendant ; le schéma des données ne change pas.

## 7. Vérification

| Contrôle | Preuve |
|---|---|
| Le classificateur de référence applique le tableau de transitions | Tests unitaires sur des séries de ratios (IA-01) |
| Pas de clignotement | Test : une série qui oscille autour du seuil produit au plus une transition |
| Une alerte par épisode | Contrainte d'unicité testée sur PostgreSQL (20/10/2026) ; test de service (MS-10) |
| Cause par défaut | Contrainte `DEFAULT 'UNKNOWN'` en base |

## 8. Conditions de réexamen

- Le premier run montre un délai de détection ou un taux de fausses alertes inacceptable.
- Le professeur définit autrement « congestion ».
- Un jeu réel avec comptages permet de calibrer les seuils.

## 9. État vérifié le 20/11/2026 (DOC-11)

| Point de l'ADR | Constat dans le dépôt | Preuve |
|---|---|---|
| Seuils et nombre de fenêtres du tableau de transitions | **Identiques** : 0,60, 0,35, 0,45, 0,70 et complétude 0,5 | `services/traitement/app/flux/rules.py` (tableau des seuils) |
| Fenêtres de 1 minute, quatre états | Conforme ; le service calcule aussi des fenêtres de 5 minutes pour les tendances ([ADR-011](ADR-011-temps-reel-et-batch.md)) | `services/traitement/app/flux/windows.py` |
| Route vide fluide, capteur muet `UNKNOWN` | Conforme (corrigé dans la section 5 : l'ADR disait « fenêtre vide comptée comme fluide ») | `classifier.py` ; exemples `indicateur-route-vide.json` (`FREE_FLOW`) et `indicateur-donnees-insuffisantes.json` (`UNKNOWN`) |
| Une alerte par épisode | Index unique partiel `alert_one_open_per_segment_idx` sur (`kind`, `road_segment_id`, `run_id`) pour les alertes non résolues : un index par **type**, tronçon et run, comme écrit | `db/postgres/migrations/0003_alertes.sql` |
| Cause `UNKNOWN` par défaut | `DEFAULT 'UNKNOWN'` et `CHECK` sur les cinq causes | même migration |
| Classificateur appris comparé à la règle (point 7) | **Fait (IA-03, 12/11/2026) : le modèle retenu est rejeté** ; la règle de seuils reste le classificateur en service | [exigences](../../02-specifications/exigences.md), EXG-IA-03 ; [`ml/evaluation/`](../../../ml/evaluation/comparaison.md) |
| Statut « Proposée » | **Inchangé** : la question Q1 au professeur est sans réponse ; les seuils sont fixés dans le cadrage ML et ne dépendent pas de cette réponse pour tourner | [cadrage ML](../../06-ia-mlops/cadrage-ml.md) |

## 10. Sensibilité des seuils, mesurée le 06/12/2026

Les seuils sont **fixes** (décision du binôme du 06/12/2026). Pour savoir s'ils sont fragiles, chaque paramètre a été changé **seul**, les autres restant aux valeurs de la section 3, sur le jeu v1 reconstruit à l'identique (même empreinte `5fc6f183…`). Commande : `python3 scripts/dev/dev.py reference-mesure --sensibilite` (Windows : `py -3 scripts/dev/dev.py reference-mesure --sensibilite`). Les chiffres ci-dessous sont ceux de l'ensemble entraînement et validation (216 séries (run, tronçon), 27 épisodes de congestion).

| Paramètre | Valeur actuelle | Plateau mesuré (résultat inchangé ou meilleur) | Hors plateau |
|---|---|---|---|
| `slow_below` (ralenti sous) | 0,60 | 0,55 à 0,65 | 0,50 : F1 macro 0,966 contre 0,976 |
| `congested_below` (bloqué sous) | 0,35 | 0,30 à 0,35 | 0,40 : fausses alertes 0,10 par tronçon et jour contre 0,02 |
| `free_above` (libre au-dessus de) | 0,70 | 0,65 à 0,80 | aucune dégradation sur l'intervalle essayé |
| `recover_to_slow_above` (retour à ralenti) | 0,45 | 0,40 à 0,45 | 0,50 : précision C 0,867 contre 0,965 |
| `degrade_windows` | 2 | 2 | 1 : fausses alertes 0,26 ; 3 : délai médian 2 min contre 1 |
| `recover_windows` | 3 | 2 à 3 | 4 : précision C 0,950 ; 5 : 0,935 |
| Sans durée minimale (aucune hystérésis) | | | fausses alertes 0,74 par tronçon et jour |

**Lecture.** Les valeurs actuelles sont au milieu de plateaux, pas sur une arête : un changement raisonnable ne casse pas la règle. La durée minimale (hystérésis) est ce qui supprime les fausses alertes. Aucun épisode n'est manqué avec les valeurs actuelles (0 sur 27).

**Limites.** Un seul jeu simulé et un seul paramètre à la fois : les interactions entre paramètres ne sont pas mesurées. Les intervalles valent pour le simulateur, pas pour une ville réelle. La question Q1 (valeur de la littérature ou de la ville) reste sans réponse. Le résultat « `recover_to_slow_above` = 0,40 » est légèrement meilleur (F1 macro 0,979) : il n'est pas retenu, pour ne pas ajuster les seuils au jeu de mesure.
