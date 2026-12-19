# Base de données TriVoie

PostgreSQL 18.1 dans Docker. Toutes les tables sont dans le schéma `trivoie` de la base `trivoie`.
Les tests utilisent une base séparée, `trivoie_test`.

## 1. Installation (une fois par PC)

Prérequis : Docker Desktop démarré, Python 3.11 ou plus récent.

```powershell
# 1. Environnement Python
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt

# 2. Mots de passe : copier le modèle, puis remplir .env (jamais publié sur Git)
copy .env.example .env

# 3. Démarrer PostgreSQL (image postgres:18.1, port 5433 accessible depuis ce PC seulement)
docker compose up -d
docker compose ps        # attendre l'état "healthy"
```

Au **premier** démarrage, `docker/initdb/01_trivoie.sh` crée l'utilisateur `trivoie` (non superutilisateur) et les bases `trivoie` et `trivoie_test`.
Ce script ne s'exécute plus ensuite : changer `TRIVOIE_DB_PASSWORD` dans `.env` ne change pas le mot de passe d'une base existante.

Les données sont dans le volume Docker `trivoie_trivoie_pgdata`, monté sur `/var/lib/postgresql` (emplacement propre à PostgreSQL 18).

- `docker compose down` arrête la base **sans** perdre les données.
- `docker compose down -v` **supprime le volume et toutes les données** : à ne pas utiliser sans sauvegarde.

## 2. Import

Les fichiers sources se placent comme indiqué dans [data/README.md](../data/README.md).

```powershell
.\.venv\Scripts\python src\trivoie\importer.py
```

- La connexion est lue dans `DATABASE_URL` (fichier `.env`).
- Tous les fichiers sont lus et vérifiés **avant** d'écrire dans la base.
- Le schéma `trivoie` est ensuite supprimé puis recréé **dans une seule transaction**. En cas d'erreur, rien n'est enregistré et la base garde son état précédent. Rien n'est touché en dehors du schéma `trivoie`.
- L'import est relançable : il donne toujours le même résultat, sans doublon.
- Les grosses tables sont chargées avec `COPY`.
- Un rapport s'affiche à la fin : lignes lues, chargées et écartées par étape, avec la raison. Il est aussi enregistré dans la table `journal_import`.

Fichiers utilisés :

| Clé | Fichier | Contenu |
| --- | --- | --- |
| rome | `RefRomeCsv.zip` | ROME 4.0 v63, CSV en UTF-8 |
| bmo | `Base-open-data-BMO-2026.xlsx`, feuille `BMO_2026_open_data` | Enquête BMO 2026 |
| opendata | `OpenData_FranceTravail.zip`, fichier `ROME/…ref-formacode-v14-rome…xlsx` | Lien ROME (v62) - Formacode V14 |
| salaires | `data/manuel/salaires.csv` | Relevé manuel des salaires proposés |
| metier_fap | `data/manuel/metier_fap.csv` | Lien ROME - FAP proposé, à valider |

Les fichiers rangés dans `data/raw/doublons/` ou `data/raw/hors_perimetre/`, et les copies « (1) », sont ignorés.

Calcul de proximité depuis un métier :

```powershell
.\.venv\Scripts\python src\trivoie\proximite.py M1607
```

## 3. Tests

```powershell
.\.venv\Scripts\python -m pytest -v
```

Les tests importent les données dans `trivoie_test` (adresse `TEST_DATABASE_URL`, ou `DATABASE_URL` avec le nom de base remplacé). Ils refusent de s'exécuter sur une autre base.

## 4. Tables et relations

```
source ──< (toutes les tables de données, par source_id)

metier ─┬─< appellation
        ├─< metier_competence >── competence >── arborescence_competence
        ├─< passerelle (code_rome -> code_rome_cible)
        ├─< metier_formacode
        ├─< metier_fap >── fap ──< demande_locale >── territoire
        ├─< formation
        └─< indicateur
```

| Table | Lignes | Contenu |
| --- | ---: | --- |
| `source` | 5 | Nom, version, date de publication, licence, URL, fichier, remarque |
| `journal_import` | 13 | Bilan de chaque étape d'import |
| `metier` | 1 923 | Fiches ROME, avec domaine. `pilote = true` pour les 8 métiers du pilote |
| `appellation` | 14 330 | Appellations des métiers |
| `arborescence_competence` | 506 | Une ligne par macro-compétence : objectif, enjeu, domaine |
| `competence` | 35 787 | `type` = `competence` (20 088, dont 506 de `nature` « Macro-compétence ») ou `savoir` (15 699). `code_ogr_macro` pointe vers la macro-compétence |
| `metier_competence` | 107 575 | Compétences et savoirs de chaque métier, `principale` = cœur de métier |
| `passerelle` | 18 601 | Mobilités du ROME, avec leur ordre |
| `metier_formacode` | 5 958 | Lien ROME - Formacode |
| `territoire` | 525 | 18 régions, 101 départements, 406 bassins, tirés de BMO. Régions du pilote : 11 et 84 |
| `fap` | 217 | Métiers BMO (codes FAP) |
| `metier_fap` | 15 | Lien ROME - FAP proposé. **Seul le statut `valide` est utilisé** |
| `demande_locale` | 53 786 | BMO, toute la France |
| `formation` | 0 | En attente de l'offre de formation (Caisse des Dépôts) |
| `indicateur` | 0 | Salaires (`salaires.csv` vide pour l'instant) et exposition à l'IA (LIFT, pas encore téléchargé) |

Vues :

- `v_element_metier` : éléments d'un métier, avec leur macro-compétence et leur objectif. Une macro-compétence est sa propre macro.
- `v_demande_fap_region` : demande par FAP et région. Elle donne les sommes et le nombre de lignes et de bassins masqués pour chaque mesure, ainsi que `projets_exact`.
- `v_demande_metier_region` : la même chose par métier ROME, **uniquement** à travers les liens `metier_fap` au statut `valide`.

Les clés primaires, les clés étrangères, les contraintes `CHECK` (statuts, cohérence valeur/masque, `difficiles` et `saisonniers` inférieurs ou égaux à `projets`) et les index sur les clés de jointure sont dans [src/trivoie/schema.sql](../src/trivoie/schema.sql).

## 5. Règles de données

- **Codes** : toujours en `text` (`"01"` reste `"01"`). Le code bassin BMO, numérique dans le fichier, est converti en texte.
- **BMO** : `*` signifie « non diffusé ». La valeur est stockée à `NULL`, jamais à 0, et l'indicateur `projets_masque`, `difficiles_masque` ou `saisonniers_masque` passe à vrai. Il y a 13 039, 26 130 et 39 908 lignes masquées.
- **Sommes BMO** : une somme qui contient des valeurs masquées est un **minimum**. Les vues et `trivoie.demande` renvoient donc aussi le nombre de bassins masqués.
- **Granularité BMO** : une ligne correspond à un métier FAP × bassin × département × CLPE. Un bassin d'Île-de-France peut couvrir plusieurs départements. Le parent d'un bassin dans `territoire` est donc sa région.
- **coherence_item** (124 910 lignes) : 47 480 compétences, 19 380 macro-compétences et 40 715 savoirs sont chargés. Les **17 335 contextes de travail** sont écartés, comptés et inscrits dans `journal_import`. Ils pourront servir plus tard pour comparer les horaires ou les déplacements.
- **Macro-compétences** : dans la v63, chaque compétence a une seule macro. L'import **échoue avec un message clair** si une version future en donne plusieurs.
- **Proximité** : les macro-compétences comptent comme des compétences, des deux côtés. Les savoirs sont exclus.
- **Licences** : ROME : « Licence Ouverte, conditions propres au ROME (France Travail) ». BMO et lien ROME - Formacode : `NULL`, « à confirmer ».

## 6. Lien ROME - FAP à valider

`data/manuel/metier_fap.csv` propose une ou deux FAP par métier du pilote, tirées des libellés BMO. Chaque ligne a une justification et le statut `a_valider`.

Pour valider : comparer avec la table FAP 2021 de la Dares, passer le bon lien à `valide` (et les autres à `rejete`), puis relancer l'import.

Points d'attention :

- M1405, M1419 et M1811 ont la même FAP candidate (M2X90), et M1405 et M1419 partagent aussi L5X93. Si ces liens sont validés, ces métiers auront **exactement la même demande locale**.
- Pour M1502, le ROME indique `emploi_cadre = N`, alors que L5X92 vise des cadres.
- Aucun libellé BMO ne vise les secrétaires médicaux (M1609).

## 7. Sauvegarde et restauration sur un autre PC

Sous PowerShell, ne pas rediriger la sortie de `pg_dump` avec `>` : cela abîme le fichier binaire. Écrire le fichier dans le conteneur, puis le copier.

**Sauvegarde :**

```powershell
mkdir sauvegardes -Force
docker compose exec db pg_dump -U trivoie -d trivoie -n trivoie -Fc -f /tmp/trivoie.dump
docker compose cp db:/tmp/trivoie.dump sauvegardes/trivoie.dump
```

Les fichiers `*.dump`, `*.backup` et le dossier `sauvegardes/` sont exclus de Git. Pour transmettre une sauvegarde, utiliser une clé USB ou un partage privé.

**Restauration sur un autre PC** : cloner le dépôt, puis suivre l'installation (section 1) jusqu'à `docker compose up -d`. Ensuite :

```powershell
docker compose cp sauvegardes/trivoie.dump db:/tmp/trivoie.dump
docker compose exec db pg_restore -U trivoie -d trivoie --clean --if-exists --no-owner /tmp/trivoie.dump
```

Autre solution, si les fichiers sources sont présents : relancer simplement l'import (section 2).

## 8. Limites

- Le lien ROME - FAP n'est pas encore validé : aucune demande locale n'est rattachée aux métiers ROME.
- La table FAP 2021 de la Dares n'est pas importée.
- La correspondance ROME - Formacode date du ROME v62, alors que la base est en v63. Les 1 923 codes existent dans les deux versions.
- `formation` et `indicateur` sont vides : offre de formation et indice LIFT non téléchargés, salaires non relevés.
- `territoire` vient de BMO, pas de l'API Géo : il n'y a ni communes ni codes officiels des bassins hors BMO.
- Les secteurs NAF, les centres d'intérêt et les contextes de travail du ROME ne sont pas importés. Les fichiers NAF sont en cp1252 malgré leur nom.
- BMO : la feuille de description parle de `BE25`, alors que la colonne s'appelle `BE26`. 100 lignes (bassin de Monaco) n'ont pas de CLPE.

## 9. Plus tard : pgvector

Il servira à la recherche de compétences par similarité de texte (étape 6 du traitement du CV). Rien n'est installé pour l'instant. Le moment venu :

1. Remplacer l'image `postgres:18.1` par une image pgvector de même version de PostgreSQL, par exemple `pgvector/pgvector:0.8.x-pg18`, en fixant une version précise. Le volume existant reste compatible tant que la version majeure (18) ne change pas.
2. Exécuter `CREATE EXTENSION vector;` avec le superutilisateur.
3. Ajouter dans `schema.sql` une table `trivoie.competence_vecteur (code_ogr text PRIMARY KEY REFERENCES trivoie.competence, modele text, vecteur vector(n))` et un index HNSW. Elle se remplirait après l'import, sans modifier les tables existantes.
