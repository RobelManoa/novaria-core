# Suivi des essais avec MLflow (ADR-034)

Dernière mise à jour : 06/12/2026 · Décision : [ADR-034](../../docs/01-architecture/adr/ADR-034-mlops-suivi-des-essais-mlflow-kubeflow-cible.md)

Abréviations : ADR (Architecture Decision Record, fiche de décision d'architecture), ML (Machine Learning, apprentissage automatique), REST (Representational State Transfer), SQLite (base de données dans un fichier).

`model_runs` (MongoDB) reste la **source de vérité** du registre. MLflow en est une **vue de comparaison** : l'export copie
paramètres, métriques, état, empreintes et motif de rejet. Il n'envoie **aucun fichier de modèle**, ne modifie jamais
`model_runs` et ne parle qu'à une machine locale.

## 1. Utiliser

| Étape | Linux (bash) | Windows (PowerShell) |
|---|---|---|
| 1. Démarrer le serveur (complète `.env` avec trois mots de passe aléatoires, non affichés ; construit l'image) | `python3 scripts/dev/dev.py mlflow up` | `py -3 scripts/dev/dev.py mlflow up` |
| 2. Vérifier les droits des trois comptes | `python3 scripts/dev/dev.py mlflow essai` | `py -3 scripts/dev/dev.py mlflow essai` |
| 3. Exporter les runs (pile et `ml-env` requis ; compte `entrainement` pris dans `.env`) | `python3 scripts/dev/dev.py ml-registre exporter-mlflow` | `py -3 scripts/dev/dev.py ml-registre exporter-mlflow` |
| 4. Voir la comparaison (compte `lecteur`, mot de passe dans `.env`) | http://127.0.0.1:5000 | http://127.0.0.1:5000 |
| 5. Arrêter (le volume, donc les runs, est conservé) | `python3 scripts/dev/dev.py mlflow down` | `py -3 scripts/dev/dev.py mlflow down` |
| Tout lancer d'un coup, MLflow compris (dossier commun) | `python3 lancer.py` | `py -3 lancer.py` |
| Tests de l'export, de la règle du lecteur et du démarrage du serveur | `cd ml && python3 -m unittest tests.test_exporter_mlflow tests.test_regles_mlflow tests.test_serveur_mlflow` | `cd ml ; py -3 -m unittest tests.test_exporter_mlflow tests.test_regles_mlflow tests.test_serveur_mlflow` |
| Tests de `dev.py mlflow` (sans Docker) | `python3 -m unittest discover -s scripts/dev -p "test_mlflow_serveur.py"` | `py -3 -m unittest discover -s scripts/dev -p "test_mlflow_serveur.py"` |

L'adresse peut venir de `MLFLOW_TRACKING_URI` ou de `--adresse` ; une adresse qui n'est pas `localhost`, `127.0.0.1` ou `::1` est refusée.
Relancer l'export ne crée pas de doublon : un run est reconnu par l'étiquette `novaria.run_id`.

## 2. L'image du projet et ses trois rôles

L'image est construite par `Dockerfile` à partir de l'image officielle `ghcr.io/mlflow/mlflow:v2.16.2` (épinglée). Elle ajoute un
utilisateur sans droits (uid 10001, au lieu de root), l'authentification de base de MLflow et une extension (`ml/src/serveur_mlflow/`, dans la zone de code que mesure la CI). L'extension est **copiée** dans l'image avec ses métadonnées (`serveur_mlflow-1.0.0.dist-info/`) au lieu d'être installée par `pip install` : un `pip install` d'un dossier local exécute un script de construction, ce que Sonar relève (règle `docker:S8541`).

| Compte | Rôle | Droits | Utilisé par |
|---|---|---|---|
| `admin` | administration | tout ; crée les deux autres comptes | personne au quotidien |
| `entrainement` | pipeline d'entraînement | crée l'expérience et les runs, dont il est propriétaire | `dev.py ml-registre exporter-mlflow` |
| `lecteur` | consultation | lecture et recherche seulement ; **aucune écriture, pas même la création d'une expérience** | la personne qui regarde |

Pourquoi une extension : avec l'authentification de base de MLflow 2.16.2 seule, un compte « lecteur » pouvait **créer une
expérience** (la permission par défaut `READ` ne protège que ce qui existe). Constaté le 06/12/2026 sur le vrai serveur
(code 200), corrigé par l'extension (code 403). Aucun mot de passe n'est écrit dans l'image ni dans un fichier du dépôt :
le serveur refuse de démarrer sans les trois (16 caractères au moins). Le port n'est publié que sur `127.0.0.1`.

**Limite connue.** Le mot de passe `admin` serait lu à la création de la base d'authentification (premier démarrage). Si la
valeur de `MLFLOW_ADMIN_PASSWORD` change ensuite dans `.env`, le serveur garde l'ancienne pour `admin` et ne peut plus réaligner les deux
autres comptes (le démarrage l'écrit : « NON mis à jour »). Remède : garder le même `.env`, ou repartir d'un volume neuf
(`docker volume rm novaria-mlflow_novaria-mlflow` : **commande destructive**, elle efface les runs ; à lancer seulement sur demande, l'export les recrée depuis `model_runs`).
**Hypothèse non vérifiée** : ni lue dans le code de MLflow ni reproduite ; elle repose sur le fonctionnement attendu de l'authentification de base.

## 3. Ce qui est vérifié, ce qui ne l'est pas

| Point | État au 06/12/2026 (Linux) |
|---|---|
| Image officielle `v2.16.2` téléchargée ; image du projet construite ; serveur démarré, « healthy » | **Vérifié** (`dev.py mlflow up`) |
| Droits des trois comptes sur le vrai serveur : sans compte 401, mauvais mot de passe 401, lecteur : recherche 200, création d'expérience, de run et de compte 403 ; entraînement : création d'expérience 200, création de compte 403 | **Vérifié** (`dev.py mlflow essai`, 8 essais conformes) |
| Export réel de `model_runs` (MongoDB de la pile) vers ce serveur, relu avec le compte `lecteur` : 2 runs, la régression logistique d'IA-03 (**rejetée**, 54 métriques) et le **réseau de prévision d'IA-16 (accepté, enregistré, 14 métriques)** ; relancé : « déjà présent » | **Vérifié** |
| Logique de l'export (création, idempotence, adresses refusées, valeurs non numériques, listes de métriques exportées par rang, comptes, panne du serveur) | **Vérifié** : 21 tests contre un faux serveur ; couverture de `exporter_mlflow.py` 100 % |
| Règle du `lecteur` (sans MLflow) et fichiers (image, compose, démarrage) | **Vérifié** : 4 et 12 tests |
| Écran de MLflow dans un navigateur (affichage, connexion du lecteur) | **Non vérifié** |
| Un modèle **accepté** dans `model_runs` | **Fait le 06/12/2026** : réseau réentraîné (38 minutes) et enregistré, **pas en service** (voir `ml/registry/README.md`, section 8). Ses chiffres sont ceux de la validation ; le test n'est pas relu |
| Kubeflow | **Non déployé** (Kubernetes requis) : cible documentée dans l'ADR-034 |
| Windows | Non vérifié |
