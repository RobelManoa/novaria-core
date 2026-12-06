# ADR-034 — MLOps : suivi des essais avec MLflow, Kubeflow en cible documentée

| Champ | Valeur |
|---|---|
| Date | 06/12/2026 |
| Statut | Proposée par le binôme ; complète l'[ADR-017](ADR-017-mlops-mlsecops.md) (option B de cette ADR, condition de réexamen « plus de deux modèles ») |
| Décideurs | Manoa Robel (décision), Daddy Luciano (relecture à consigner) |
| Validation du professeur | **Demande orale rapportée par Manoa Robel** (« utiliser Kubeflow et MLflow pour tester les modèles »), date et formulation à préciser ; **aucune trace écrite dans le dépôt** |
| Issues liées | IA-03, IA-04, IA-05, IA-06, IA-10, IA-16 |
| Compétences BC05 | Gestion et déploiement des pipelines MLOps, Machine Learning |
| S'appuie sur | [ADR-015](ADR-015-modeles-ia.md), [ADR-017](ADR-017-mlops-mlsecops.md), [ADR-023](ADR-023-execution-locale-d-abord.md), [ADR-025](ADR-025-equivalents-locaux-des-services-aws.md), [ADR-032](ADR-032-donnees-d-entrainement-et-reseau-extensible.md) |

Abréviations : ADR (Architecture Decision Record, fiche de décision d'architecture), API (Application Programming Interface, interface de programmation), BC05 (bloc de compétences 5), GRU (Gated Recurrent Unit, réseau récurrent à portes), METR-LA (jeu ouvert de vitesses de capteurs routiers de Los Angeles), REST (Representational State Transfer).

## 1. Problème

Le suivi des essais est aujourd'hui **maison** : la collection `model_runs` (MongoDB), des manifestes et des tableaux Markdown dans `ml/evaluation/`. Il prouve la lignée (code, jeu de données, graine, empreinte), mais il n'offre ni écran de comparaison ni registre lisible par une personne extérieure. Le professeur aurait demandé MLflow et Kubeflow pour tester les modèles. Le projet compare en réalité **plus de deux modèles** (règle de seuils, régression logistique, HistGradientBoosting, persistance, réseau GRU), ce qui remplit la condition de réexamen de l'ADR-017.

## 2. Options comparées

| Option | Avantages | Inconvénients | Verdict |
|---|---|---|---|
| A. Suivi maison seul (`model_runs`) | Déjà fait, vérifié, sans serveur | Pas d'écran de comparaison ; ne répond pas à la demande | Conservé comme **source de vérité** |
| **B. MLflow (serveur de suivi local en conteneur), alimenté depuis `model_runs`** | Écran de comparaison, registre ; un seul conteneur ; aucune dépendance Python ajoutée (appels REST de la bibliothèque standard) | Un service de plus, hors de la pile principale | **Retenue** |
| C. Kubeflow Pipelines | Orchestration complète de pipelines de modèles | Exige Kubernetes ; plusieurs jours d'installation et de réglage ; hors de portée avant le 10/12/2026 sans risquer la démonstration | **Écartée du déploiement, documentée comme cible** |
| D. SageMaker (AWS) | Équivalent géré | Hors exécution locale ([ADR-023](ADR-023-execution-locale-d-abord.md)) | Cible documentée seulement |

## 3. Choix

```mermaid
flowchart LR
    DS[(Jeu v1 / METR-LA<br/>empreinte SHA-256)] --> TR[Entraînement<br/>graine fixée]
    TR --> MR[(model_runs<br/>SOURCE DE VÉRITÉ)]
    MR -->|python3 -m registre exporter-mlflow| ML[MLflow<br/>suivi local, comparaison]
    TR -.cible documentée.-> KF[Kubeflow Pipelines<br/>Kubernetes : non déployé]
```

| Sujet | Décision |
|---|---|
| Source de vérité | `model_runs` reste le registre. MLflow en est une **vue** : un export ne change jamais `model_runs` ni le modèle en service. |
| Contenu exporté | Paramètres, métriques, graine, état (`registered`, `rejected`), empreintes de jeu et de modèle, révision Git (étiquettes). Les modèles rejetés sont exportés avec leur motif : la comparaison montre aussi ce qui a échoué. |
| Sécurité | Aucun fichier de modèle n'est envoyé (pas de `pickle`), aucun secret dans un fichier ; l'adresse vient de l'environnement et doit être locale ; le port n'est publié que sur `127.0.0.1`. **Image du projet** (`ml/mlops/Dockerfile`, image officielle `v2.16.2` épinglée) : utilisateur sans droits, trois comptes (`admin`, `entrainement` qui écrit, `lecteur` en lecture seule), mots de passe générés dans `.env` par `dev.py mlflow up`, démarrage refusé sans eux. L'authentification de base de MLflow 2.16.2 laissait le `lecteur` créer une expérience : une extension (`ml/src/serveur_mlflow/`) le lui interdit. |
| Sans MLflow | Le pipeline, le registre et la lignée fonctionnent comme avant : l'export est facultatif. |
| Kubeflow | **Non déployé.** Le passage de notre pipeline à Kubeflow Pipelines (une étape par bloc : validation, entraînement, évaluation, seuil, enregistrement) est décrit comme cible, de la même façon que les services AWS. |
| Niveau BC05 | ML et MLOps restent **Implémenté** ; MLflow ajoute l'écran de comparaison, Kubeflow n'est pas démontré. |

## 4. Conséquences

**Positives**

- Une comparaison visuelle des modèles, avec leurs paramètres, sans changer la lignée.
- Un seul conteneur ; aucune dépendance supplémentaire dans les lockfiles à empreintes.

**Compromis acceptés**

- Le professeur peut attendre Kubeflow exécuté : l'écart est dit à l'avance et **la signification de « utiliser » doit être confirmée par écrit**.
- Un export est une copie : si `model_runs` change après l'export, MLflow est en retard jusqu'au prochain export.

| Risque | Parade |
|---|---|
| Manque de temps avant le 10/12/2026 | MLflow reste facultatif ; le dossier existant fait foi |
| Image MLflow indisponible hors ligne | Image épinglée par version, téléchargée et démarrée le 06/12/2026 ; hors ligne, elle doit déjà être en cache |
| Présenter Kubeflow comme fait | Cette ADR et la note de cadrage disent « cible documentée » |

## 5. Plan de repli

Sans MLflow, présenter `model_runs`, les tableaux de `ml/evaluation/` et la lignée (`python3 scripts/dev/dev.py ml-registre lignee <run>` ; Windows : `py -3 scripts/dev/dev.py ml-registre lignee <run>`). Le suivi maison remplit déjà les critères de IA-04 et IA-05.

## 6. Vérification

- **Fait le 06/12/2026 (Linux), (code livré avec cette ADR)** : serveur réel démarré par `dev.py mlflow up` ; droits des trois comptes essayés (`dev.py mlflow essai`, 8 essais conformes) ; export réel du run d'IA-03 (31 métriques, 14 paramètres, 7 étiquettes), relancé sans doublon, relu avec le compte `lecteur` ; 19 tests de l'export contre un faux serveur (100 % de couverture du module), 4 tests de la règle du lecteur, 12 tests de `dev.py mlflow`. Détail : `ml/mlops/README.md`.
- **Un modèle accepté est dans `model_runs` depuis le 06/12/2026** : le réseau de prévision d'IA-16, réentraîné (38 minutes) et enregistré **sans être mis en service** (ni le pointeur, ni le fichier que sert l'API ne changent). Il bat la persistance sur la **validation** (gains de 20,3 %, 22,3 % et 25,8 % à 5, 15 et 30 minutes) ; son **test n'est pas relu** (déjà lu trois fois par le modèle précédent), donc ses chiffres ne sont pas des chiffres de test. Sa lignée est vérifiée (0 écart). MLflow montre deux runs : ce réseau (accepté) et la régression logistique d'IA-03 (rejetée).
- **Limite honnête** : l'écran de MLflow dans un navigateur n'a pas été vérifié ; le réseau n'est **pas mis en service** dans l'API : la mise en service est **préparée** (plan vérifié, copie octet pour octet, retour arrière) mais non appliquée, car l'API et le front-end en marche doivent d'abord être reconstruits avec l'écran de validation (#312, qui ne dit plus « jugé sur la période de test » pour un modèle au test non lu) ; le plan réel garde alors deux avertissements (pas de date d'entraînement, pas de liste de variables). Détail : `ml/registry/README.md`, section 9.
- `model_runs` identique avant et après l'export : garanti par le code (l'export ne fait que lire) et testé sur la commande.

## 7. Conditions de réexamen

- Une réponse écrite du professeur sur « utiliser Kubeflow et MLflow ».
- Un poste disposant de Kubernetes (par exemple en conteneurs locaux) et du temps de l'installer.
