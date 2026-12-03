# Notes de version : Novaria Core v1.0.0

Projet : Novaria Core, socle d'UrbanHub (bloc de compétences BC05)
Issue : GES-13 (#102) · Responsables : Daddy Luciano et Manoa Robel (relecture croisée)
Date du gel du code : 03/12/2026 · Soutenance : 10/12/2026
Statut : à valider par les deux membres (relecture de la pull request)

Critère d'acceptation de GES-13 : **la version déployée correspond au tag.** Preuve : la section 5 (commande de vérification, résultat de l'essai du gel) et la Release GitHub `v1.0.0`, dont cette page est le texte.

Abréviations : CI (Continuous Integration, intégration continue), SHA (Secure Hash Algorithm, ici l'identifiant d'un commit Git), PR (Pull Request, demande de fusion), ADR (Architecture Decision Record, fiche de décision d'architecture), API (Application Programming Interface, interface de programmation).

## 1. En bref

`v1.0.0` est la **première version étiquetée** du projet : aucune étiquette ni Release n'existait avant (vérifié le 03/12/2026 : `git tag` et `gh release list` vides). Elle réunit tout le code des PR fusionnées au 03/12/2026 : la plateforme (quatre services, passerelle, simulateur, bus, deux bases), l'intelligence artificielle, le tableau de bord, l'application citoyenne et le guide d'exploitation. **Le code est gelé** : après le gel, seuls des correctifs sont admis, chacun par une pull request relue.

| Ce que le tag est | Ce que le tag n'est pas |
|---|---|
| Un commit de `main`, avec la version `1.0.0` annoncée par chaque service | Une version « finale » : le projet est un travail universitaire à soutenir le 10/12/2026 |
| Reproductible : `dev.py up` à ce tag démarre la pile en environ 1 min 30 | Vérifié sous Windows (section 6) |
| Exécuté **en local** (décision du professeur, [ADR-023](../01-architecture/adr/ADR-023-execution-locale-d-abord.md)) | Déployé ailleurs : aucune ressource d'un fournisseur de cloud n'est créée |

## 2. Contenu de la version

| Domaine | Ce qui est livré | Preuve |
|---|---|---|
| Plateforme | Quatre services (`collecte` 8001, `traitement` 8002, `alerte` 8003, `reponse` 8004), simulateur (8005), passerelle (8000), tableau de bord (8080), trois travailleurs ; PostgreSQL 16 (9 migrations) et MongoDB 7 ; Kafka 4.3.1 avec six sujets | [pile-locale.md](../08-exploitation/pile-locale.md), [ADR-008](../01-architecture/adr/ADR-008-microservices.md) |
| Données | Entrepôt en étoile, ETL rejouable sans doublon, rejets comptés, dictionnaire de données ; jeu METR-LA lu en local, jamais redistribué | [dictionnaire-de-donnees.md](../03-donnees/dictionnaire-de-donnees.md), [PROVENANCE.md](../../data/datasets/metr-la/PROVENANCE.md) |
| Intelligence artificielle | Règle de seuils avec hystérésis **en service** ; classifieur appris évalué et **rejeté** (3 conditions sur 5) ; prévision de vitesse par un réseau spatio-temporel servi par l'API, supérieure à la persistance de 19,9 %, 21,8 % et 25,2 % sur METR-LA (hors alertes) | [ADR-028](../01-architecture/adr/ADR-028-etats-de-congestion-et-alertes.md), [résultats](../../ml/evaluation/resultats.md), `ml/evaluation/prevision-reseau.md` |
| Application citoyenne | « Mes trajets » : état de la circulation en quatre mots, conseils sans durée promise, alertes ; usager anonyme, routes publiques en lecture seule | [ADR-030](../01-architecture/adr/ADR-030-application-citoyenne-perimetre-et-acces.md), [application-citoyenne.md](../08-exploitation/application-citoyenne.md) |
| Sécurité | Jeton signé et rôles à la passerelle, matrice d'accès rejouable (`dev.py acces`), CORS dédié à l'espace public, exceptions de sécurité datées | [securite-acces-public.md](../04-devsecops/securite-acces-public.md), [exceptions.md](../04-devsecops/exceptions.md) |
| Exploitation | Guide d'exploitation (13 procédures), observatoire des pannes, sauvegarde et restauration vérifiées, retour de version | [guide d'exploitation](../08-exploitation/README.md) |
| Gestion | 32 ADR, registre de 19 risques, retour d'expérience (16 constats, 22 actions) | [registre-risques.md](registre-risques.md), [retour-experience.md](retour-experience.md) |

Reprises dans ce gel : la partie citoyenne (`dev-citoyen`), les dernières mises à jour de dépendances de `main`, et un **correctif de verrou** : la PR Dependabot #306 avait retiré `colorama` (marqueur Windows) des verrous de dev des cinq services ; il est restauré à l'identique du verrou précédent (`scripts/dev/test_dependances.py`).

## 3. Essais du gel (03/12/2026, Linux)

Tous mesurés sur l'arbre qui devient `v1.0.0`.

| Contrôle | Résultat |
|---|---|
| `scripts/dev` | 1 126 tests, aucun échec (1 ignoré) |
| Services | `alerte` 486, `collecte` 474, `reponse` 391, `traitement` 1 649 tests réussis ; `ruff` sans remarque sur `alerte` et `traitement` |
| Tableau de bord | 453 tests (48 fichiers) réussis ; `tsc` et `lint` sans erreur ; types d'API générés à jour |
| Application citoyenne | 230 tests (15 fichiers) réussis |
| `dev.py up` | 93 s, neuf sondes sur neuf, code 0 |
| Parcours de bout en bout | `dev.py flux-complet N1 à N7` : 7 cas sur 7 |
| CI de GitHub | À lire sur la pull request du gel : non connue au moment de la rédaction |

## 4. Numéros de version

Quatre numéros à ne pas confondre (les trois premiers sont définis dans [erreurs-et-versions-api.md](../02-specifications/erreurs-et-versions-api.md)) :

| Numéro | Valeur | Où |
|---|---|---|
| **Version du produit** | `1.0.0` | Champ `version` de `GET /api/v1/health` de chaque service ; `app_version` dans `app/core/config.py` et `pyproject.toml` des quatre services |
| **Révision** | SHA du commit du tag | Champ `revision` du même `/health`, injecté au build par la variable `GIT_SHA` |
| Version de l'API | `v1` | Dans le chemin `/api/v1/` |
| Version des contrats | `1.0.0-draft.1` (`1.0.0-draft.2` pour `reponse`) | `info.version` de `contracts/openapi/` : la majeure suit celle de l'API, le suffixe `draft` est conservé |

Les paquets JavaScript (`frontend`, `citizen`) et le gabarit de service gardent la version `0.1.0` : ce ne sont pas des artefacts versionnés.

## 5. Démarrer cette version et vérifier qu'elle correspond au tag

Prérequis : [P01](../08-exploitation/procedures/01-preparer-le-poste.md). L'étiquette est **annotée** : le SHA du commit se lit avec `v1.0.0^{commit}`, pas avec le SHA de l'étiquette.

| Étape | Linux (bash) | Windows (PowerShell) |
|---|---|---|
| Récupérer le tag | `git fetch --tags && git switch --detach v1.0.0` | `git fetch --tags; git switch --detach v1.0.0` |
| Démarrer toute la pile **en annonçant la révision du tag** | `GIT_SHA=$(git rev-parse v1.0.0^{commit}) python3 scripts/dev/dev.py up` | `$env:GIT_SHA = (git rev-parse "v1.0.0^{commit}"); py -3 scripts/dev/dev.py up` |
| Lire ce que chaque service annonce | `curl -s http://127.0.0.1:8002/api/v1/health` | `Invoke-RestMethod http://127.0.0.1:8002/api/v1/health` |
| Lire le SHA attendu | `git rev-parse v1.0.0^{commit}` | `git rev-parse "v1.0.0^{commit}"` |

**Résultat attendu** : `"version": "1.0.0"` et `"revision"` égal au SHA attendu, pour les ports 8001 à 8004 (services) et 8005 (simulateur) ; `dev.py up` affiche `(révision <SHA>)` pour chaque service. Sans `GIT_SHA`, la révision annoncée est `local` : la pile démarre, mais le lien avec le tag n'est pas prouvé.

Essai du gel, sur un commit jetable portant le même arbre que le futur tag : les six ports interrogés (8000 à 8005) annoncent `version` `1.0.0` et une `revision` **égale** au commit injecté. L'essai avec le vrai tag est à refaire une fois le tag posé (même commande).

## 6. Limites connues et non vérifié

| Sujet | État |
|---|---|
| **Windows** | **Non vérifié** : `dev.py up` n'a jamais été exécuté sous PowerShell ; les commandes de la section 5 sont celles du guide d'exploitation, non rejouées. À faire par Daddy Luciano et à consigner ici avant la soutenance |
| Essai par une personne extérieure | Non fait ([guide d'exploitation](../08-exploitation/README.md), section 6) |
| Modèle de prévision | Le modèle appris n'est **pas** dans le dépôt (licence de METR-LA non établie) : sur un clone neuf, la prévision demande l'entraînement local |
| Classifieur appris | Rejeté : aucun modèle appris ne remplace la règle de seuils |
| Données | Simulées (ville fictive) ou historiques (Los Angeles, 2012) ; jamais présentées comme réelles d'aujourd'hui |
| Exceptions de sécurité | Les trois de `libsqlite3-0` ont expiré le 03/12/2026 à 00 h UTC ; la CI de `main` de ce jour (13 h 34 UTC) est pourtant verte (`snyk` et `docker` réussis) : l'exception n'est vraisemblablement plus nécessaire, **non vérifié** (rapport Snyk non lu). Celles de `attr` et `acl` expirent le **09/12/2026** : à revérifier avant cette date ([exceptions.md](../04-devsecops/exceptions.md), R10) |
| Passerelle | Garde l'adresse d'un service recréé : après un service recréé, `docker compose exec -T passerelle nginx -s reload` |
| `dev.py db-check` | Peut rendre le code 1 sur un volume MongoDB ancien (collection `ingestion_runs` absente) : voir [P03](../08-exploitation/procedures/03-verifier-la-sante.md) |
| Relecture | Les 11 PR de la partie citoyenne ont été fusionnées dans `dev-citoyen` sans approbation enregistrée ([retour d'expérience](retour-experience.md), K-06) : la PR de `dev-citoyen` vers `main` est leur première relecture croisée |
| Hors de ce tag | Le site de soutenance vit dans la branche `presentation`, volontairement séparée |

## 7. Pour reproduire ces notes

| Besoin | Commande |
|---|---|
| Le tag existe et pointe où | `git show v1.0.0 --stat` (Windows : identique) |
| Les chiffres de GitHub | `python3 scripts/dev/mesures_projet.py` (Windows : `py -3 scripts/dev/mesures_projet.py`) |
| Les tests du gel | `python3 -m unittest discover -s scripts/dev` (Windows : `py -3 -m unittest discover -s scripts/dev`) |
