# ADR-033 — Flux : Kafka et consommateurs Python en service, Flink en prototype isolé

| Champ | Valeur |
|---|---|
| Date | 06/12/2026 |
| Statut | Acceptée par le binôme (aucune validation écrite du professeur) ; remplace en partie l'[ADR-011](ADR-011-temps-reel-et-batch.md) |
| Décideurs | Manoa Robel (décision), Daddy Luciano (relecture et confirmation à consigner) |
| Validation du professeur | À demander (exigence formelle de temps réel, point 5 de GES-06) |
| Issues liées | DAT-09, MS-13, MS-15 |
| Compétences BC05 | Traitement de flux en temps réel (Kafka, Flink) |
| S'appuie sur | [ADR-009](ADR-009-bus-evenements.md), [ADR-011](ADR-011-temps-reel-et-batch.md), [ADR-023](ADR-023-execution-locale-d-abord.md), [ADR-027](ADR-027-jeux-de-donnees-et-provenance.md) |

Abréviations : ADR (Architecture Decision Record, fiche de décision d'architecture), BC05 (bloc de compétences 5), ETL (Extract, Transform, Load : extraction, transformation, chargement), METR-LA (jeu ouvert de vitesses de capteurs routiers de Los Angeles), SQL (Structured Query Language).

## 1. Problème

L'ADR-011 retenait Flink pour les agrégats par fenêtre, « sous condition » : une exigence formelle de temps réel posée par le professeur. Cette exigence n'est jamais arrivée (porte du 01/11/2026 sans réponse). Deux faits ont changé depuis :

| Fait | Source |
|---|---|
| Les données sont celles du **simulateur** et l'historique METR-LA de **2012** : aucune source réelle en direct | [ADR-027](ADR-027-jeux-de-donnees-et-provenance.md) |
| Kafka, la file des rejets (DLQ, Dead Letter Queue) et trois consommateurs Python font déjà le travail de flux : fenêtres de 1 et de 5 minutes, indicateurs, états de congestion, épisodes, alertes | code `services/traitement/app/flux`, `dev.py flux-complet` |

Faut-il un second moteur de flux (Flink) dans la plateforme pour obtenir le même résultat ?

## 2. Options comparées

| Option | Avantages | Inconvénients | Verdict |
|---|---|---|---|
| A. Flink dans le parcours principal | Fidèle à la lettre du référentiel | Un moteur de plus à exploiter, une JVM (Java Virtual Machine), un second code pour la même règle ; les agrégats sont déjà produits | Écartée |
| B. Consommateurs Python seuls | Un seul code pour le temps réel et le rejeu ; déjà testé de bout en bout | Aucune démonstration de Flink | Retenue pour la plateforme |
| **C. B + prototype Flink isolé, conservé** | Le référentiel cite Flink : une preuve mesurée existe, sans toucher au parcours principal | Un dossier de plus à maintenir | **Retenue** |

## 3. Choix

```mermaid
flowchart LR
    SIM[Simulateur] --> K[(Kafka<br/>iot.raw)]
    K --> PY[Consommateurs Python<br/>fenêtres, états, alertes]
    PY --> PLAT[Plateforme<br/>EN SERVICE]
    K -.-> FL[Flink SQL<br/>data/streaming/]
    FL -.-> MG[(MongoDB<br/>stream_window_aggregates)]
    FL -.- ISO[PROTOTYPE ISOLÉ<br/>hors du parcours]
```

| Sujet | Décision |
|---|---|
| Traitement de flux de la plateforme | Kafka et les consommateurs Python. **Flink n'en fait pas partie.** |
| Prototype Flink (DAT-09) | Conservé dans `data/streaming/`, lancé à part (`dev.py flux-proto`), sans lien avec `docker-compose.yml` principal |
| Ce que le prototype démontre | 312 fenêtres identiques à un recalcul par lots ; deux écarts mesurés avec l'ADR-011 : un doublon compté deux fois, un message tardif perdu sans trace (13 limites au total, rapport `docs/03-donnees/prototype-flux.md`, mesuré sur Windows 11 le 16/11/2026) |
| Ce qu'il ne démontre pas | Une charge réelle, la tolérance aux pannes d'un cluster, un déploiement géré (AWS) ; **non vérifié sur Linux** |
| Niveau BC05 annoncé | Kafka et consommateurs Python : **Implémenté** ; Flink : **Prototype ciblé**. L'écart avec le référentiel est dit, pas masqué. |

## 4. Conséquences

**Positives**

- Une seule règle de fenêtre dans le code en service : pas de divergence entre deux moteurs.
- La plateforme démarre sans JVM supplémentaire.
- La démonstration de Flink reste possible, avec ses défauts mesurés.

**Compromis acceptés**

- Si le professeur lit « Flink » au sens strict, la compétence repose sur un prototype. Le rapport le dit.
- Le prototype n'est exécuté ni par la CI ni par le Sonar de la plateforme : voir la décision de la CI à prendre par les deux membres (CLAUDE.md, section 6). Elle n'est pas prise ici.

| Risque | Parade |
|---|---|
| Présenter Flink comme « en service » | Cette ADR, le rapport du prototype et la note de cadrage disent « prototype isolé » |
| Prototype qui se dégrade, sans test en CI | Ses 42 tests se lancent à la main (`python3 -m unittest discover -s tests -t .` depuis `data/streaming` ; Windows : `py -3 -m unittest discover -s tests -t .`) |

## 5. Plan de repli

Si le professeur exige Flink dans le parcours : brancher le job SQL du prototype derrière le même sujet `iot.raw` avec un groupe de consommateurs distinct, comparer ses sorties à celles des consommateurs Python, puis décider.

## 6. Vérification

- `python3 scripts/dev/dev.py flux-complet` (Windows : `py -3 scripts/dev/dev.py flux-complet`) : cas nominaux N1 à N7 sans Flink.
- Depuis `data/streaming` : `python3 -m unittest discover -s tests -t .` (Windows : `py -3 -m unittest discover -s tests -t .`), tests du prototype.
- `grep -ci flink docker-compose.yml` rend 0 (vérifié le 06/12/2026).

## 7. Conditions de réexamen

- Le professeur pose une exigence formelle de temps réel ou de Flink.
- Une source réelle en direct remplace le simulateur.
