# API des prévisions : la référence par persistance (IA-06, première tranche)

Dernière mise à jour : 10/11/2026 · Contrat : `GET /api/v1/forecasts` (`listForecasts`) de `contracts/openapi/traitement.openapi.yaml`

Abréviations : IA (intelligence artificielle), API (Application Programming Interface), DWH (Data WareHouse, entrepôt de données), UTC (Temps universel coordonné).

## 1. Ce qui est servi

Le service de traitement sert la route avec une **référence par persistance**, pas un modèle entraîné : la vitesse prévue est la dernière vitesse connue. C'est la référence que tout modèle doit battre ([ADR-015](../01-architecture/adr/ADR-015-modeles-ia.md)). Le contrat n'a pas changé.

```mermaid
flowchart LR
    DW[(dwh.v_indicator<br/>fenêtres d'une minute)] --> L[latest : dernière fenêtre<br/>de chaque tronçon,<br/>exécution la plus récente]
    L --> P[ForecastService.persistence]
    P --> R["GET /api/v1/forecasts<br/>model.kind = REFERENCE"]
    R --> F[Page Prévisions]
```

| Champ de la réponse | Valeur |
|---|---|
| `predicted_speed_ratio` | `speed_ratio` de la dernière fenêtre d'une minute du tronçon, identique à tous les horizons |
| `predicted_state` | état de congestion de cette même fenêtre |
| `issued_at` | fin de cette fenêtre (début + 60 s), en UTC : c'est l'instant de la **dernière donnée**, pas de la requête |
| `target_time` | `issued_at` + `horizon_min` |
| `model` | `kind` = `REFERENCE`, `name` = `persistance`, `version` = `1`, `run_id` = `null` |
| `provenance` | celle de la fenêtre lue (type de source, exécution, scénario, graine) |

## 2. Règles

| Cas | Comportement |
|---|---|
| Tronçon inconnu, ou dont la dernière fenêtre n'a pas de ratio (route vide) | absent de la liste ; aucune valeur inventée |
| Aucun tronçon demandé | tous les tronçons de l'exécution la plus récente, triés par identifiant |
| Entrepôt vide | 503 `FORECAST_UNAVAILABLE` (CE-21) |
| `horizon_min` hors de 5 à 60, tronçon mal formé, plus de 50 tronçons | 422 `VALIDATION_ERROR`, champ `query.…` nommé |
| Sans jeton | 401 `UNAUTHENTICATED` ; rôle `viewer` suffisant |
| Les données sont anciennes | la réponse est quand même servie : `issued_at` dit l'âge de la donnée |

## 3. Ce qui n'est pas fait

| Sujet | État |
|---|---|
| Modèle entraîné sur METR-LA | **servi** depuis le 22/11/2026 par `GET /api/v1/speed-networks/{réseau}/forecasts` (section 5), pas par `/api/v1/forecasts` : `model.kind` = `MODEL` n'y est toujours jamais rendu, car ce modèle ne sert que le réseau METR-LA, jamais le réseau fictif (ADR-032). Gain de 20 à 25 % sur la persistance ([résultats](../../ml/evaluation/prevision-reseau.md)) |
| Date du dernier entraînement et métrique du modèle | absentes du contrat (`model` = `kind`, `name`, `version`, `run_id`) : à ajouter avec un modèle entraîné |
| Script de dérive et alerte locale (autres tâches d'IA-06) | faits : [Surveillance de la dérive](surveillance-derive.md) ; IA-06 (#82) reste ouverte tant que le modèle entraîné (IA-05, IA-10) et la date et la métrique du modèle manquent |
| Comparaison prévu contre observé | impossible sur cette référence : l'instant prévu est dans le futur de la dernière donnée, la page écrit « Pas encore observé » |

## 4. Preuves

| Preuve | Contenu |
|---|---|
| `services/traitement/tests/unit/test_forecast_service.py` | persistance, émission, horizon, tri, tronçon inconnu, route vide, exécution la plus récente, fenêtres de 5 minutes ignorées, entrepôt vide |
| `services/traitement/tests/contract/test_forecasts_contract.py` | réponses valides contre le schéma `Forecast`, bornes des paramètres identiques au contrat, 401, 422, 503, audit, aucun champ d'entraînement inventé |
| `services/traitement/tests/contract/test_errors_contract.py` | chaque erreur documentée du contrat a un test (401, 422, 503), les erreurs 500 et 503 de base se comportent comme celles des indicateurs |
| Pile Docker, via le front (`:8080`) | connexion, `GET /api/v1/forecasts` : 23 prévisions, 200 ; un tronçon à 60 minutes ; tronçon inconnu : liste vide ; `horizon_min=4` : 422. Le code de chargement de la page lit cette réponse : 23 tronçons, 6 horizons, 10 fenêtres observées |

Limite de la preuve : la page n'a pas été rouverte dans un navigateur après cette tranche (pas de captures nouvelles) ; seul son code de chargement et de comparaison a été exécuté contre l'API réelle.

## 5. Prévisions d'un modèle entraîné : `/api/v1/speed-networks` (IA-16, Proposition)

| Route | Rôle |
|---|---|
| `GET /api/v1/speed-networks` | Les réseaux de vitesse chargés (`dwh.speed_*`), leur couverture dans le temps, la **fiche du modèle** (jeu, périodes, erreur de test contre la persistance, variables, limites) ou `model_problem` s'il n'y a pas de modèle utilisable |
| `GET /api/v1/speed-networks/{réseau}/forecasts?as_of=&horizon_min=&sensor_id=` | Par capteur : la vitesse prévue par le **modèle**, celle de la **persistance** et, si l'instant prévu est déjà dans l'entrepôt, la vitesse **mesurée** (km/h). `as_of` : les dernières mesures à lire (le dernier instant du réseau si absent) ; `horizon_min` : 5, 10, 15, 20, 25 ou 30 |

| Cas | Réponse |
|---|---|
| Pas de fichier de modèle, modèle illisible, capteurs du modèle absents du réseau, pas du réseau différent de 5 minutes | **503** `FORECAST_UNAVAILABLE`, avec la raison ; jamais une persistance présentée comme un modèle |
| Réseau inconnu, ou aucune mesure à cette date ou avant | **404** `NOT_FOUND` |
| Horizon hors de 5 à 30 minutes ou pas multiple de 5, plus de 50 capteurs demandés | **422** |
| Capteur du réseau que le modèle ne connaît pas | Pas de prévision ; compté dans `sensors_without_model` |

Le modèle est lu dans `MODELS_DIR` (dossier monté en **lecture seule**, jamais copié dans l'image). Preuves : `services/traitement/tests/unit/test_speed_forecasts.py` (17 tests), `tests/contract/test_speed_networks_contract.py` (contrat, bornes, 401, 404, 422, 503), essai de bout en bout avec une vraie base : 207 capteurs, 1 924 971 mesures chargées en 1 min 42 s, 150 ms par requête, gain mesuré à travers l'API de 22,7 / 22,1 / 26,9 % (68 instants de la période de test) ; **essai sur la pile complète** (passerelle, front-end, navigateur, matrice d'accès) : [résultats](../../ml/evaluation/prevision-reseau.md), section 7.

### 5.1 Un modèle dont le test n'a pas été lu : `ModelCard.validation` (06/12/2026)

La fiche d'un modèle porte `test` (erreur sur la période de test, avec intervalle à 95 %) **ou**, quand le test n'a pas été lu pour ce modèle, `validation` : l'erreur sur la période de **validation** aux horizons de 5, 15 et 30 minutes (`mae_model_mph`, `mae_persistence_mph`, `gain`). Les règles :

| Règle | Détail |
|---|---|
| Rien n'est inventé | un horizon dont l'erreur ou le gain manque, n'est pas un nombre, ou est absurde (erreur nulle, gain de 1 ou plus) n'est pas rendu ; sans section `validation` dans la fiche, `validation` est `{}` |
| Persistance déduite | l'entraînement garde l'erreur du modèle et le gain ; l'erreur de la persistance vaut erreur du modèle / (1 − gain) |
| Pas un test | la validation a servi à choisir l'époque retenue : elle est un peu optimiste, sans intervalle, et l'écran le dit |
| Écran | `test` non vide : « jugé sur la période de test » et intervalle ; sinon `validation` : « Son erreur sur la période de validation (le test n'a pas été lu) » ; ni l'un ni l'autre : « aucun score », pas de tableau vide ; variables absentes : « la fiche ne les liste pas » |

Vérifié le 06/12/2026 (Linux) : tests de l'API (1 658 réussis, ruff propre), tests du front-end (461 réussis, lint, types et construction), lecture du vrai fichier du réseau enregistré par le code de l'API. **Non vérifié** : l'écran dans un navigateur ; la pile en marche (l'API et le front-end n'ont pas été reconstruits).

## 6. Mettre au service un modèle enregistré (préparé le 06/12/2026, non fait)

Le réseau de prévision réentraîné le 06/12/2026 est enregistré dans `model_runs` mais **n'est pas servi** : `var/models/prevision-metr-la-reseau.json` n'existe pas, l'API répond « aucun modèle entraîné ». `python3 scripts/dev/dev.py ml-registre mettre-en-service-prevision <run>` (Windows : `py -3 scripts/dev/dev.py ml-registre mettre-en-service-prevision <run>`) montre ce qui serait copié et ce que l'API et le front-end afficheraient, sans rien écrire. Avec l'écran de validation (§ 5.1, dans `main`) le plan réel ne garde que **deux avertissements** (pas de date d'entraînement, pas de liste de variables) ; une pile qui n'a pas été reconstruite afficherait encore l'ancien écran et sa phrase inexacte (« jugé sur la période de test »). Détail, options et retour arrière : [registre des modèles](../../ml/registry/README.md), section 9.

