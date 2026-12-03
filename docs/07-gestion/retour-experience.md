# Retour d'expérience et registre des risques final

Projet : Novaria Core, socle d'UrbanHub (bloc de compétences BC05)
Issue : GES-12 (#100) · Responsables : Daddy Luciano et Manoa Robel (relecture croisée) · Rédigé avec Claude à la demande de Manoa Robel
Dernière mise à jour : 01/12/2026, soit neuf jours avant la soutenance du 10/12/2026
Statut : à valider par les deux membres (relecture de la pull request)

Critère d'acceptation de GES-12 : **chaque recommandation est liée à un constat.** Ici, chaque action (A-xx) cite au moins un constat (K-xx), et chaque constat de type « écart » a au moins une action : un test le vérifie (`scripts/dev/test_retour_experience.py`). La mise à jour du registre est dans [registre-risques.md](registre-risques.md), résumée en section 6.

Abréviations : BC05 (bloc de compétences 5 : données décisionnelles et intelligence artificielle), CI (Continuous Integration, intégration continue), PR (Pull Request, demande de fusion), ADR (Architecture Decision Record, fiche de décision d'architecture), P0 (priorité essentielle).

## 1. En bref

Le projet tient ses jalons M0 à M4 (111 issues fermées sur 125), le parcours de bout en bout fonctionne en local, et chaque résultat dit ce qui n'est pas vérifié. Les écarts portent moins sur le code que sur **la preuve et le suivi** :

| Thème | Écart principal | Constats |
|---|---|---|
| Preuves et backlog | 10 issues fermées citent une preuve introuvable ; du travail livré n'a pas d'issue | K-03, K-04, K-05 |
| Relecture | La relecture croisée est complète sur `main` (41 sur 41), absente des branches d'intégration, dont `dev-citoyen` | K-06 |
| Intégration continue | 34,8 % des exécutions échouent, surtout sur les contrôles de sécurité et de qualité ; une partie du code n'est pas couverte | K-07, K-08, K-16 |
| Décisions | Neuf décisions sur dix attendues du professeur ne sont pas écrites | K-09 |
| Documents et postes | Deux documents d'exploitation sont périmés ; Windows n'est quasi pas vérifié | K-10, K-11 |
| Plan | La charge annoncée (125 jours pour 74 de capacité) n'a pas été mesurée | K-01 |

## 2. Méthode et limites

```mermaid
flowchart LR
    S["Sources<br/>GitHub · dépôt · tableau de bord"] --> K["Constats K-xx<br/>fait + preuve"]
    K --> C["Causes<br/>certitude dite"]
    C --> A["Actions A-xx<br/>responsable · échéance · critère"]
    A --> R["Registre des risques<br/>mis à jour"]
```

| Règle | Détail |
|---|---|
| **Sans reproche** | On décrit ce qui s'est passé et pourquoi le système l'a permis, pas qui a fauté. Les chiffres par personne décrivent la répartition du travail, pas sa valeur |
| **Un constat est un fait vérifiable** | Il cite sa preuve : fichier, issue, PR, commit, ou la commande qui le recalcule |
| **Une cause a une certitude** | **Établie** (un document ou une mesure la dit), **probable** (cohérente avec les faits, non démontrée) ou **non établie** |
| **Une action a un responsable, une échéance et un critère** | Une action sans critère de réussite n'est pas acceptée |
| **Aucune action ne touche la CI ni la protection de `main`** sans accord écrit des deux membres | `CLAUDE.md`, section 6 : ces actions sont des **propositions** (A-09, A-12) |

Limites de la mesure :

| Limite | Conséquence |
|---|---|
| Aucune durée réelle n'est consignée dans le projet | Impossible de calculer un écart entre durée estimée et durée réelle (K-01) |
| Les revues sont celles que GitHub enregistre | Une relecture faite à l'oral ou dans une conversation n'apparaît pas : « aucune approbation enregistrée » ne veut pas dire « aucune relecture » |
| « Fermée » n'est pas « livrée » | La date de fermeture d'une issue n'est pas celle de l'arrivée du livrable dans `main` (K-03) |
| Les chiffres sont ceux d'un jour | Mesurés le 01/12/2026 entre 12 h 49 et 13 h 03 (UTC), sur le dépôt `RobelManoa/novaria-core` |
| Le projet n'est pas terminé | Ce retour d'expérience est **intermédiaire** : M5, M6 et M7 sont en cours. Une version finale est à faire après le 10/12/2026 |

## 3. Le projet en chiffres

Recalcul : `python3 scripts/dev/mesures_projet.py --jobs` (Windows : `py -3 scripts/dev/mesures_projet.py --jobs`) et `python3 scripts/dev/dev.py tableau-de-bord` (Windows : `py -3 scripts/dev/dev.py tableau-de-bord`).

| Mesure | Valeur au 01/12/2026 | Source |
|---|---|---|
| Issues | 125, dont **111 fermées (88,8 %)** et 14 ouvertes (M5 : 7, M6 : 1, M7 : 6) ; 11 issues P0 ouvertes | `mesures_projet.py`, `tableau-de-bord` |
| Issues créées avant le 18/10/2026 | 101 sur 125 ; dernière création le 17/11, dernière fermeture le 21/11 | `mesures_projet.py` |
| Jalons M0 à M4 | 100 % fermés ; aucune issue fermée après l'échéance de M1 à M4, 2 sur 9 pour M0 (deux jours de retard) | `mesures_projet.py` |
| Exigences prouvées | 23 sur 53 (43,4 %) ; 19 « Doit » prouvées, 16 partielles, 3 à faire | `tableau-de-bord` (lu sur `main`) |
| Pull requests | 177 : 120 humaines fusionnées (Manoa Robel 89, Daddy Luciano 31), 37 de Dependabot, 42 fermées sans fusion | `mesures_projet.py` |
| Fusions dans `main` | 41 humaines, **41 approuvées par l'autre membre**, 28 fusionnées par leur auteur après approbation | `mesures_projet.py` |
| Fusions hors `main` | 79 humaines (`dev`, `dev-backend`, `dev-frontend`, `dev-ia`, `dev-citoyen`…), **8 approuvées**, 72 fusionnées par leur auteur ; 11 sur 11 pour `dev-citoyen` | `mesures_projet.py` |
| PR avec « Closes #n » | 33 sur 120 | `mesures_projet.py` |
| CI | 296 exécutions, **103 en échec (34,8 %)**, 9 annulées ; 81 échecs uniquement sur `sonarqube`, `snyk`, `docker` ou `gitleaks` | `mesures_projet.py --jobs` |
| Jobs de CI en échec | `sonarqube` 59, `snyk` 45, `docker` 37, `ml` 11, `frontend` 8, `backend` 6, `gitleaks` 5, services 8 (une exécution peut en compter plusieurs) | `mesures_projet.py --jobs` |
| Tests des outils du poste | 1 106 tests dans `scripts/dev`, 230 dans `citizen/` (non exécutés par la CI) | `unittest`, `dev.py citoyen test` |
| Décisions écrites | 31 ADR sur `dev-citoyen` (32 sur `main`), 8 demandes de périmètre au journal | `docs/01-architecture/adr/`, [journal-changements.md](journal-changements.md) |
| Usages de l'IA consignés | 84 lignes, chacune avec ce qui a été vérifié et ce qui ne l'est pas | [journal-usage-ia.md](../ia/journal-usage-ia.md) |

## 4. Constats

« Réussite » : à conserver. « Écart » : demande une action.

| ID | Type | Constat | Preuve |
|---|---|---|---|
| K-01 | Écart | Le plan du 20/10 annonçait une charge de 125 jours (avec l'assistance de Claude, facteur 0,75) pour 74 jours de capacité, et 32 tâches sur 75 terminées après le 10/12. L'avancement réel le contredit : M0 à M4 sont fermés. Le facteur 0,75 n'a **jamais été mesuré** : aucune durée réelle n'est consignée | [charge-et-calendrier.md](charge-et-calendrier.md) §1 à §2 ; `mesures_projet.py` ; le dépôt compte 125 issues, le modèle 75 tâches : **non comparables une à une** |
| K-02 | Réussite | Les échéances de M1 à M4 sont tenues (0 issue fermée en retard) ; 101 issues sur 125 existaient dès le 17/10 et les changements de périmètre sont au journal (huit demandes, C-01 à C-08) | `mesures_projet.py` ; [journal-changements.md](journal-changements.md) |
| K-03 | Écart | **Dix issues fermées citent une preuve introuvable** : #39, #51, #56, #62, #63, #64, #66, #84, #93, #152 (chemins `backend/`, `contract/`, `couts-aws.md`, `prototype-flux.md`…). #84 (DAT-09) est fermée alors que son livrable ne figure que dans une PR fermée sans fusion | `dev.py tableau-de-bord` (section « Preuves citées… introuvables ») ; [registre-des-demandes.md](registre-des-demandes.md) pour GES-09 |
| K-04 | Écart | Du travail livré n'a **pas d'issue** : IA-12 à IA-17 sont cités plus de 60 fois dans la documentation de `main` et CIT-10, CIT-11 dans les PR #299 et #300, alors que le backlog s'arrête à IA-11 et CIT-08 (dernière création le 17/11, dernière fermeture le 21/11) | `mesures_projet.py` ; `git grep "IA-16" origin/main -- docs ml` ; `scripts/github/issues_*.py` |
| K-05 | Écart | Le gabarit de PR demande « Closes # » et un relecteur, mais **33 PR sur 120 seulement** ont un « Closes #n » dans leur description ; 89 titres sur 120 n'ont pas d'identifiant d'issue | [PULL_REQUEST_TEMPLATE.md](../../.github/PULL_REQUEST_TEMPLATE.md) ; `mesures_projet.py` |
| K-06 | Écart | La relecture croisée est tenue sur `main` (41 sur 41), **mais pas ailleurs** : sur les 79 PR fusionnées hors `main`, 72 l'ont été par leur auteur et 71 n'ont aucune approbation (8 approuvées). Les **11 PR de `dev-citoyen`** (ADR-030 et 031, API publique, application, 230 tests) sont fusionnées par leur auteur, sans approbation enregistrée. Or `CLAUDE.md` (§6 et §9) dit que les PR de Manoa sont relues et fusionnées par Daddy | `mesures_projet.py` ; [CLAUDE.md](../../CLAUDE.md) §9 et §10 |
| K-07 | Écart | **34,8 % des exécutions de CI échouent** (103 sur 296), surtout sur les contrôles de sécurité et de qualité : 81 échecs sur 103 ne touchent que `sonarqube`, `snyk`, `docker` ou `gitleaks` ; `sonarqube` échoue 59 fois. Quatre semaines concentrent 87 des 103 échecs (S42, S44, S46, S47) | `mesures_projet.py --jobs` ; [exceptions.md](../04-devsecops/exceptions.md) §10 à §15 |
| K-08 | Écart | **Une part du code n'est pas exécutée par la CI** : `citizen/` (230 tests), `scripts/dev` (1 106 tests), `gateway/`, `simulator/`, et aucun poste Windows. Les jobs sont `services`, `backend`, `frontend`, `etl`, `ml`, `bigdata`, `gitleaks`, `snyk`, `docker`, `sonarqube` | [ci.yml](../../.github/workflows/ci.yml) ; [ci-application-citoyenne.md](../04-devsecops/ci-application-citoyenne.md) (proposition non appliquée) |
| K-09 | Écart | **Neuf lignes sur dix de [decisions-professeur.md](decisions-professeur.md) sont vides** (niveaux BC05, jeux de données, questions Q1 à Q4 de DAT-10…). La seule décision écrite (exécution locale, 20/10) est **orale, sans confirmation écrite 42 jours plus tard** (risque R7). Cinq demandes du journal portent « validation du professeur à demander » | [decisions-professeur.md](decisions-professeur.md) ; [journal-changements.md](journal-changements.md) ; R7 |
| K-10 | Écart | Deux documents d'exploitation sont **périmés** : [pile-locale.md](../08-exploitation/pile-locale.md) (27/10) décrit encore `collecte`, `alerte`, `reponse` et `simulateur` comme des squelettes, et [poste-de-travail.md](../08-exploitation/poste-de-travail.md) cite un dossier `backend/` qui n'existe pas | [guide d'exploitation](../08-exploitation/README.md) §7, point 7 |
| K-11 | Écart | **Windows est presque jamais vérifié** : 55 documents disent « non vérifié » et 85 parlent de Windows, mais la seule exécution Windows gardée comme preuve est LOC-02 ; aucune procédure du guide d'exploitation n'a été rejouée sous PowerShell | [preuve-loc-02-mongodb.md](../03-donnees/preuve-loc-02-mongodb.md) ; [guide d'exploitation](../08-exploitation/README.md) §4 et §7 |
| K-12 | Écart | **Le travail est très inégalement réparti** : 74 % des PR fusionnées sont de Manoa Robel (89), 26 % de Daddy Luciano (31). Le plan de charge prévoyait 59 % et 41 % | `mesures_projet.py` ; [charge-et-calendrier.md](charge-et-calendrier.md) §3 |
| K-13 | Écart | La passerelle **garde l'adresse périmée d'un service recréé** et répond 503 jusqu'à un `nginx -s reload` : défaut connu, contourné, jamais corrigé (aucun `resolver` dans `gateway/`) | [rollback.md](../08-exploitation/rollback.md) §6 point 2 ; `CLAUDE.md` §11 ; `grep resolver gateway/*.conf` (aucune ligne) |
| K-14 | Réussite | **Honnêteté et traçabilité** : chaque usage de l'IA est consigné avec sa vérification (84 lignes), chaque résultat dit « non vérifié » quand c'est le cas, et le tableau de bord distingue « zéro » de « non mesuré » | [journal-usage-ia.md](../ia/journal-usage-ia.md) ; [tableau-de-bord.md](tableau-de-bord.md) |
| K-15 | Réussite | **Le parcours de bout en bout est atteint** : 13 cas satisfaits le 18/11 (MS-15), 7 cas sur 7 rejoués le 01/12 en 53 s. En revanche, le **point de décision du 15/11** prévu par l'ADR-008 (bascule possible vers un monolithe) n'a aucune décision consignée | [tests-integration.md](../08-exploitation/tests-integration.md) ; [guide d'exploitation](../08-exploitation/procedures/11-rejouer-le-flux-complet.md) ; [ADR-008](../01-architecture/adr/ADR-008-microservices.md) |
| K-16 | Écart | **Cinq exceptions de sécurité arrivent à échéance** : les trois de `libsqlite3-0` le **03/12/2026**, les deux autres (`attr`, `acl`) le 09/12/2026. Sans nouvelle vérification, elles expirent et la CI de `main` échoue | `.snyk` ; [registre-risques.md](registre-risques.md) R10 ; [exceptions.md](../04-devsecops/exceptions.md) §4 |

### Causes et effets

| ID | Cause | Certitude | Effet |
|---|---|---|---|
| K-01 | Pas de relevé de durée ; le périmètre a baissé (douze issues AWS différées, quatorze réorientées vers le local) ; l'assistance de Claude a pu raccourcir la construction. **Aucune de ces causes n'est démontrée** | Non établie | Le plan n'a pas servi à piloter ; on ne peut pas dire à la soutenance quel gain l'assistance a donné |
| K-02 | Backlog figé très tôt (101 issues le 17/10) et décisions de périmètre écrites au journal | Probable | Peu de surprises de calendrier sur M1 à M4 ; mais « fermée » masque K-03 |
| K-03 | Les chemins de preuve ont été écrits à la planification ; des fichiers ont changé de nom ou n'ont jamais été créés (le pivot vers l'exécution locale du 20/10 a laissé `couts-aws.md` non écrit : [registre-des-demandes.md](registre-des-demandes.md), GES-09) ; l'issue a été fermée sans revérifier le chemin | Probable (le pivot est établi par C-05) | La preuve attendue de 10 issues sur 111 (9 %) ne peut pas être montrée au jury |
| K-04 | Du travail a été ajouté après la création du backlog (prévision, campagnes du simulateur, « Mes trajets ») et numéroté dans les documents sans créer l'issue ; le backlog vient de fichiers `issues_*.py` qui n'ont pas été étendus | Probable | Le tableau de bord sous-compte le travail réel ; une preuve citée sous IA-16 ne mène à aucune issue |
| K-05 | Les PR sont souvent créées en ligne de commande avec `--body`, qui ignore le gabarit | Probable (non vérifié PR par PR) | Une issue ne se ferme pas toute seule et le lien PR vers issue se perd |
| K-06 | Seule `main` est protégée (1 approbation) ; les branches d'intégration ne demandent aucune approbation et la fusion y est immédiate (délai médian de 6 minutes) | Établie (`CLAUDE.md` §10, `mesures_projet.py`) | La partie citoyenne, dont la surface publique (R13), arrivera dans `main` en une grosse PR si elle n'a pas été relue avant |
| K-07 | Failles d'images de base sans correctif publié (R10) ; seuils de couverture et de duplication de SonarQube vus après le push alors que la mesure locale ne reproduisait pas l'environnement de la CI (sans PyTorch) ; expirations d'exceptions | Probable (failles : documenté dans `exceptions.md` ; SonarQube : vécu sur la PR #301, non tracé dans un document) | Des allers-retours : la branche de la PR #301 compte 4 exécutions, dont 3 en échec, toutes sur `sonarqube` |
| K-08 | La CI a été conçue pour `services/`, `frontend`, `etl`, `ml`, `bigdata` ; `citizen/` est arrivé le 20/11 (C-08) et la proposition de job n'est pas appliquée faute d'accord écrit | Établie | Une régression dans `citizen/` ou `scripts/dev` n'est vue que si quelqu'un lance les tests à la main |
| K-09 | Aucun canal ni échéance n'a été fixé avec le professeur ; le binôme a décidé seul faute de réponse | Probable | Le périmètre peut être contesté à la soutenance ; R7 reste ouvert |
| K-10 | Chaque document est écrit pour une issue puis plus relu ; les tests contrôlent la forme (deux variantes), pas l'exactitude | Probable | Un lecteur extérieur est induit en erreur, ce qui touche le critère de DOC-06 |
| K-11 | Les vérifications Windows ne sont pas des tâches du plan ; Daddy Luciano a fait 26 % des PR ; Docker, `dev.py` et les fins de ligne (R8) devaient suffire | Probable | La démonstration sur un poste Windows n'est pas garantie |
| K-12 | Les tâches d'IA, de front-end et de livraison étaient attribuées à Manoa Robel au plan (74,2 jours contre 50,8) ; l'assistance de Claude s'est surtout exercée de son côté | Établie pour le plan, probable pour la suite | Dépendance à une personne ; relecture et vérifications Windows concentrées sur l'autre membre en fin de projet |
| K-13 | nginx résout le nom d'un service au démarrage ; le projet a préféré documenter le rechargement plutôt que modifier la passerelle | Établie | Un 503 après chaque recréation d'un service, perte de temps à chaque occurrence |
| K-14 | Règles `CLAUDE.md` §5 et §9 : ne rien affirmer sans vérification, consigner chaque usage de l'IA | Établie | Les limites sont connues avant le jury |
| K-15 | Gabarit de service, `dev.py`, banc de test de bout en bout ; mais le point du 15/11 n'a pas été inscrit au journal des changements | Probable | Le risque R12 peut être clos ; la décision « pas de bascule » n'est tracée nulle part |
| K-16 | Aucun correctif de `libsqlite3-0`, `attr` et `acl` n'était publié pour Debian 13 à la dernière vérification (15/11) | Établie à cette date | Échec de la CI de `main` à partir du 03/12 si rien n'est fait |

## 5. Actions recommandées

Toutes les actions sont **proposées** : elles deviennent des engagements après relecture croisée. Chaque action cite le constat qui la justifie.

| ID | Constats | Action | Responsable | Échéance | Critère de réussite |
|---|---|---|---|---|---|
| A-01 | K-01 | Présenter à la soutenance l'avancement **mesuré** (issues, PR, tests) et dire que le facteur 0,75 n'a pas été mesuré | Les deux | 08/12/2026 | La phrase figure dans le support de soutenance |
| A-02 | K-01 | Pour un projet suivant : consigner dans chaque issue la date de début et la durée réelle | Les deux | Après le 10/12/2026 | Modèle d'issue modifié (hors périmètre de ce projet) |
| A-03 | K-02 | Garder la pratique : backlog figé tôt, tout changement de périmètre écrit au journal, relu au jalon | Les deux | Continu | Une ligne au journal pour chaque changement |
| A-04 | K-03 | Corriger ou rouvrir les dix issues : repointer le chemin vers le fichier réel, créer le document manquant, ou rouvrir l'issue | Les deux | 08/12/2026 | `dev.py tableau-de-bord` ne liste plus aucune preuve introuvable |
| A-05 | K-03 | Lancer `dev.py tableau-de-bord` avant la fermeture de chaque issue restante (M5, M6, M7) | Les deux | Continu | Aucune issue fermée avec une preuve introuvable |
| A-06 | K-04 | Ajouter au backlog les issues IA-12 à IA-17 et CIT-09 à CIT-11 (ou une table de correspondance) : `sync_backlog.py --dry-run` d'abord | Manoa | 08/12/2026 | Chaque identifiant cité par une PR ou un document de `main` existe comme issue |
| A-07 | K-05 | Créer chaque PR à partir du gabarit (`gh pr create --body-file .github/PULL_REQUEST_TEMPLATE.md`, puis compléter) pour garder « Closes # » et le relecteur | Les deux | Dès la prochaine PR | Toute PR nouvelle a un « Closes #n » |
| A-08 | K-06 | Faire relire par Daddy Luciano **l'ensemble** du diff de `dev-citoyen` avant sa fusion dans `main` (surface publique R13, liste blanche, CORS, tests) | Daddy | Avant la fusion dans `main`, au plus tard le 08/12/2026 | PR `dev-citoyen` vers `main` approuvée par Daddy Luciano, avec une liste de contrôle remplie |
| A-09 | K-06 | Décider par écrit, à deux : **protéger** les branches d'intégration, ou **corriger `CLAUDE.md`** (§9) pour dire ce qui se fait réellement. Modifier une protection demande l'accord écrit des deux (§6) | Les deux | 03/12/2026 | Décision inscrite dans `CLAUDE.md` §10 |
| A-10 | K-07 | Documenter la commande locale qui reproduit la couverture de la CI (environnement sans PyTorch, `--require-hashes`) | Manoa | 06/12/2026 | Une section de `docs/04-devsecops/tests-et-couverture.md` donne la commande, Linux et Windows |
| A-11 | K-07, K-16 | Revérifier les exceptions Snyk **le 02/12** (`libsqlite3-0`, échéance 03/12) puis **le 08/12** (`attr`, `acl`, échéance 09/12) ; reconstruire les images ; ne renouveler qu'après vérification d'un correctif | Manoa | 02/12 et 08/12/2026 | `snyk` et `docker` verts sur `main` le 10/12 ; `exceptions.md` à jour |
| A-12 | K-08 | Avant chaque PR : lancer `scripts/dev` et `citizen/` en local et **coller le résultat** dans la description. Décider, avec accord écrit, d'ajouter les jobs de CI proposés | Les deux | Dès la prochaine PR ; décision le 03/12/2026 | Résultat présent dans chaque PR ; décision consignée |
| A-13 | K-09 | Écrire **un seul message** au professeur qui liste les décisions à confirmer (exécution locale, Q1 à Q4, niveaux BC05, jeux de données) ; joindre la réponse à `decisions-professeur.md` | Manoa | 03/12/2026 | Message envoyé ; lignes renseignées à réception |
| A-14 | K-09 | Sans réponse au 08/12 : dire à la soutenance que ces décisions sont celles du binôme | Les deux | 08/12/2026 | Diapositive ou note de l'oral |
| A-15 | K-10 | Corriger `pile-locale.md` (services réels, date) et `poste-de-travail.md` (supprimer `backend/`) | Daddy | 08/12/2026 | Plus aucune mention « squelette » ni `cd backend` dans ces deux documents |
| A-16 | K-10 | Revue de fraîcheur des documents de `docs/08-exploitation/` à chaque jalon : comparer « Dernière mise à jour » aux changements de code | Les deux | M7 | Ligne de revue au registre |
| A-17 | K-11 | Rejouer sous PowerShell [P02](../08-exploitation/procedures/02-demarrer-la-pile.md), [P03](../08-exploitation/procedures/03-verifier-la-sante.md) et [P11](../08-exploitation/procedures/11-rejouer-le-flux-complet.md) et consigner le résultat dans chaque page | Daddy | 06/12/2026 | Colonne « Windows » des trois pages passée de « non vérifié » à une date |
| A-18 | K-11 | Décider le poste de la soutenance et répéter dessus (SIT-03) | Les deux | 08/12/2026 | Répétition chronométrée sur ce poste |
| A-19 | K-12 | Répartir la fin de projet : relecture de `dev-citoyen`, Windows et documents d'exploitation à Daddy (A-08, A-15, A-17) ; backlog, professeur et exceptions à Manoa (A-06, A-11, A-13) | Les deux | 02/12/2026 | Les actions ont un responsable accepté par les deux |
| A-20 | K-13 | **Ne pas modifier `gateway/` avant le 10/12** (risque de régression sur l'API publique) ; garder le rechargement documenté ; corriger après la soutenance (résolution dynamique des adresses) | Les deux | Après le 10/12/2026 | Le rechargement figure dans P02, P05 et P10 (déjà fait) ; issue ouverte pour la correction |
| A-21 | K-15 | Ajouter au journal des changements la ligne du point de décision du 15/11 (parcours atteint, pas de bascule) | Manoa | 06/12/2026 | Ligne datée au journal |
| A-22 | K-14 | Garder les trois pratiques : journal d'usage de l'IA, mention « non vérifié », tableau de bord avec « zéro » distinct de « non mesuré » | Les deux | Continu | Chaque nouveau livrable dit ce qui n'est pas vérifié |

### Constat vers actions

| Constat | Actions |
|---|---|
| K-01 | A-01, A-02 |
| K-02 | A-03 |
| K-03 | A-04, A-05 |
| K-04 | A-06 |
| K-05 | A-07 |
| K-06 | A-08, A-09 |
| K-07 | A-10, A-11 |
| K-08 | A-12 |
| K-09 | A-13, A-14 |
| K-10 | A-15, A-16 |
| K-11 | A-17, A-18 |
| K-12 | A-19 |
| K-13 | A-20 |
| K-14 | A-22 |
| K-15 | A-21 |
| K-16 | A-11 |

## 6. Mise à jour du registre des risques

Le registre est mis à jour dans [registre-risques.md](registre-risques.md) : **aucune ligne n'est supprimée**, chaque statut porte la date du 01/12/2026 et le constat qui le justifie. Résultat : 19 risques, dont **17 ouverts, 1 suspendu, 1 clos**.

| Risque | Avant | Après (01/12/2026) | Constat ou action |
|---|---|---|---|
| R1 Neuf compétences | Ouvert | Ouvert : jalons M0 à M4 fermés, reste la preuve de 10 issues | K-03, A-04 |
| R2 Données inadaptées | Ouvert | Ouvert, réduit : jeux retenus et chargés ; licence de METR-LA à part (R17) | K-02 |
| R3 Coûts du cloud | Suspendu | Suspendu : aucune ressource n'a été créée ; CLD-21 (contrôle) reste ouverte | K-03 |
| R4 Modèle sans valeur | Ouvert | Ouvert, réduit : classifieur appris rejeté, prévision supérieure à la persistance, hors alertes | K-14 |
| R5 Cahier des charges | Ouvert | Ouvert : huit demandes au journal, aucune depuis le 20/11 ; validations non écrites | K-09, A-13 |
| R6 Local contre cible AWS | Ouvert | Ouvert : inchangé | K-14 |
| R7 Consigne orale | Ouvert | Ouvert, aggravé : 42 jours sans écrit, 9 lignes sur 10 vides | K-09, A-13, A-14 |
| R8 Windows et Linux | Ouvert | Ouvert : aucune procédure rejouée sous Windows | K-11, A-17 |
| R9 Simulé pris pour réel | Ouvert | Ouvert : mention « Données simulées » partout | K-14 |
| R10 Failles sans correctif | Ouvert | Ouvert : échéances du 03/12 et du 09/12 | K-16, A-11 |
| R11 Complexité d'exploitation | Ouvert | Ouvert, réduit : guide d'exploitation, démarrage en 48 s ; Windows non vérifié | K-11, K-15 |
| R12 Parcours de bout en bout | Ouvert | **Clos le 01/12/2026** : 13 cas le 18/11, 7 sur 7 le 01/12 (à confirmer par les deux à la relecture) | K-15, A-21 |
| R13 Surface publique | Ouvert, réduit | Ouvert : aucune relecture croisée enregistrée de `dev-citoyen` | K-06, A-08 |
| R14 Partie citoyenne tardive | Ouvert | Ouvert, réduit : 7 CIT sur 8 fermées, CIT-10 et CIT-11 livrées ; restent CIT-08 et SIT-01 à SIT-03 | K-04 |
| **R15** Preuves introuvables ou hors backlog | — | **Nouveau**, ouvert | K-03, K-04, K-05, A-04 à A-07 |
| **R16** Code fusionné sans relecture croisée | — | **Nouveau**, ouvert | K-06, A-08, A-09 |
| **R17** Licence de METR-LA non établie | — | **Nouveau**, ouvert : fichier jamais dans le dépôt | K-14 |
| **R18** Documents d'exploitation périmés | — | **Nouveau**, ouvert | K-10, A-15, A-16 |
| **R19** Code non exécuté par la CI | — | **Nouveau**, ouvert | K-08, A-12 |

## 7. Ce qui n'est pas vérifié

| Sujet | État |
|---|---|
| Relecture par Daddy Luciano | À faire : les causes (K-05, K-06, K-11, K-12) décrivent aussi son travail |
| Les causes « probables » | Non démontrées : aucune durée réelle, aucun entretien ; à confirmer par les deux membres |
| Approbations hors GitHub | Non visibles (section 2) |
| Chiffres après le 01/12/2026 | Non mesurés : relancer `mesures_projet.py` |
| Windows | Les commandes de recalcul sont les mêmes ; non rejouées sous PowerShell |
