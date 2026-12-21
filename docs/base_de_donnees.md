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

Les fichiers sources utilisés par l'import sont **dans le dépôt** (voir [data/README.md](../data/README.md) et [data/LICENCES.md](../data/LICENCES.md)) : après `git clone`, aucun téléchargement n'est nécessaire.

```powershell
.\.venv\Scripts\python src\trivoie\importer.py
```

- La connexion est lue dans `DATABASE_URL` (fichier `.env`).
- Tous les fichiers sont lus et vérifiés **avant** d'écrire dans la base.
- Le schéma `trivoie` est ensuite supprimé puis recréé **dans une seule transaction**. En cas d'erreur, rien n'est enregistré et la base garde son état précédent. Rien n'est touché en dehors du schéma `trivoie`.
- L'import est relançable : il donne toujours le même résultat, sans doublon.
- Les tables sont chargées avec `COPY`.
- Un rapport s'affiche à la fin : lignes lues, chargées et écartées par étape, avec la raison. Il est aussi enregistré dans la table `journal_import`. Aucune ligne n'est écartée en silence.
- **Les replis sont calculés à l'import** (fiche parente, Formacode, FAP 341 → 228). Le résultat est stocké avec une colonne `methode`, affichée à l'utilisateur. L'application ne fait ensuite que des jointures simples.

Fichiers utilisés :

| Clé | Fichier | Contenu |
| --- | --- | --- |
| geo_regions, geo_departements, geo_communes | `data/raw/geo/*.json` | API Géo : 18 régions, 101 départements, 34 969 communes |
| bmo | `data/raw/bmo/Base-open-data-BMO-2026.xlsx`, feuille `BMO_2026_open_data` | Enquête BMO 2026 |
| rome | `data/raw/rome/RefRomeCsv.zip` | ROME 4.0 v63, CSV en UTF-8 |
| lift | `data/lift/rome_metiers.csv` (+ `SOURCE.txt`) | Indice LIFT, extrait du zip LIFT (sans les fichiers âge et sexe) |
| fap | `data/raw/fap/dares_nomenclature_fap2021.csv` | Nomenclature FAP-2021 de la Dares |
| metier_fap | `data/manuel/metier_fap_v2.csv` | Lien ROME → FAP validé (d'après le descriptif FAP-2021) |
| dares_salaire | `data/raw/dares_metiers/utile/Qualité de l'emploi - salaire mensuel net médian.xlsx` | Salaire net médian par FAP |
| salaires_offres | `data/manuel/salaires.csv` | Salaires bruts des offres (relevé manuel, vide) |
| formacode | `data/raw/rome/261014-ref-formacode-v14-rome-26m10-v62-pour-open-data.xlsx` (extrait de `data/raw/archives/OpenData_FranceTravail.zip`) | Lien ROME (v62) – Formacode V14, lu pour le repli des formations |
| formations | `data/raw/formations/formations_pilote_sans_textes.csv` | Offre Mon Compte Formation (8 métiers pilotes), copie sans les textes libres `objectif_formation`, `contenu_formation`, `resultats_attendus_formation` (coordonnées d'organismes) |
| mots_cles | `data/raw/mots_cles_cv/mots-cles-cv-par-metier.csv` | Mots-clés de CV par métier ROME |

`data/raw/telechargements.txt` donne la date et l'URL de téléchargement reprises dans la table `source`.
Les fichiers rangés dans `data/raw/doublons/` ou `data/raw/hors_perimetre/`, et les copies « (1) », sont ignorés.
`data/manuel/metier_fap.csv` (première version, 15 liens « a_valider ») est conservé mais n'est plus lu.

Calcul de proximité depuis un métier :

```powershell
.\.venv\Scripts\python src\trivoie\proximite.py M1607
```

## 3. Tests

```powershell
.\.venv\Scripts\python -m pytest -v
```

Les tests importent les données dans `trivoie_test` (adresse `TEST_DATABASE_URL`, ou `DATABASE_URL` avec le nom de base remplacé). Ils refusent de s'exécuter sur une autre base.
Ils sont rangés par étape : `tests/test_etape1_territoire.py` à `tests/test_etape8_mots_cles.py`, plus `test_import.py` (relance, transaction) et `test_proximite.py` (notes de proximité).

## 4. Tables et relations

Référence : [docs/conception_base_de_donnees.md](conception_base_de_donnees.md). **17 tables.**

```
source ──< journal_import            (et toutes les tables de données, par source_id)

region ──< departement ──< commune
   └────< bassin_emploi

metier ─┬─ metier (fiche parente, ia_code_rome_origine)
        ├─< metier_competence >── competence ── competence (macro-compétence)
        ├─< passerelle (code_rome -> code_rome_cible)
        ├─< metier_fap >── fap ── fap (parent 22 > 86 > 228 > 341)
        ├─< formation_metier >── formation >── departement
        ├─< mot_cle_metier
        └─< salaire (brut des offres)

fap ──< demande_locale >── departement, bassin_emploi
fap ──< salaire (net Dares)
```

| Groupe | Table | Lignes | Contenu |
| --- | --- | ---: | --- |
| Traçabilité | `source` | 11 | Nom, producteur, version, dates de publication et de téléchargement, licence et `licence_statut` (`verifiee` ou `a_confirmer`), URL, fichier |
| | `journal_import` | 21 | Bilan de chaque étape : lignes lues, chargées, écartées, raison |
| Métiers et compétences | `metier` | 1 923 | Fiches ROME v63 : domaine professionnel, fiche parente, `emploi_cadre`, `pilote`, exposition à l'IA (`rang_ia_pct`, `ia_methode`) |
| | `competence` | 20 088 | 19 582 compétences + 506 macro-compétences (`type`), avec l'objectif |
| | `metier_competence` | 66 860 | Compétences de chaque métier, `principale` = cœur de métier |
| | `passerelle` | 18 601 | Mobilités du ROME, `ordre` 1 à 20 |
| FAP | `fap` | 515 | FAP-2021 : 22 + 86 + 228 + 179 codes (niveaux 22, 86, 228, 341) |
| | `metier_fap` | 27 | Lien ROME → FAP par qualification, avec statut, méthode et lien par défaut |
| Découpage administratif | `region` | 18 | API Géo |
| | `departement` | 101 | API Géo (`01`, `2A`, `971`…) |
| | `commune` | 34 875 | API Géo, avec codes postaux (index GIN) et population |
| | `bassin_emploi` | 406 | Bassins BE26 du BMO, rattachés à leur région |
| Données chiffrées | `demande_locale` | 53 786 | BMO 2026, FAP × bassin × département × CLPE |
| | `salaire` | 395 | 310 salaires nets Dares directs + 85 replis 341 → 228 ; 0 brut |
| | `formation` | 4 707 | Formations Mon Compte Formation, une par département |
| | `formation_metier` | 11 127 | 11 121 liens directs + 6 replis par fiche parente |
| | `mot_cle_metier` | 46 662 | Mots-clés de CV de 1 911 métiers ROME |

Vues :

- `v_element_metier` : compétences d'un métier, avec leur macro-compétence et leur objectif. Une macro-compétence est sa propre macro.
- `v_demande_fap_departement` : demande par FAP et département (sommes, nombre de lignes masquées, `projets_exact`).
- `v_note_demande` : la même chose avec la note (rang percentile de la FAP parmi les FAP du département).

Modules de lecture : `trivoie.proximite` (compétences), `trivoie.demande` (FAP retenue, demande au département), `trivoie.salaire` (salaire net médian de la FAP retenue).

Les clés primaires, les clés étrangères, les contraintes `CHECK` et les index sont dans [src/trivoie/schema.sql](../src/trivoie/schema.sql).

## 5. Règles de données

- **Codes** : toujours en `text` (`"01"` reste `"01"`). Le code bassin BMO, numérique dans le fichier, est converti en texte.
- **Excel** (France Travail, Dares) : lus avec `load_workbook(..., read_only=True, data_only=True)` puis `ws.reset_dimensions()`.
- **Territoires** : commune → département → région. Il n'existe **aucun lien commune → bassin** : la demande locale se calcule au département, et les bassins du département sont affichés en détail. Un bassin n'est rattaché qu'à sa région (19 bassins couvrent plusieurs départements).
- **Communes d'outre-mer hors départements** : 94 communes de collectivités d'outre-mer (975, 977, 978, 984, 986 à 989) n'ont ni département ni région dans l'API Géo. Elles sont écartées et tracées dans `journal_import` (34 969 lues, 34 875 chargées).
- **ROME** : `coeur_metier` vaut « Principale » ou vide (vide = non principale). Les savoirs (40 715 liens) et les contextes de travail (17 335) ne sont pas chargés : ils n'entrent pas dans le score. Dans la v63, chaque compétence a une seule macro ; l'import **échoue avec un message clair** si une version future en donne plusieurs.
- **FAP** : un code 341 identique à son code 228 n'est stocké qu'une fois. Les 217 codes métier du BMO sont des FAP-2021 de niveau 228 (contrôlé à l'import).
- **Lien ROME → FAP** : seuls les statuts `confirme` et `confirme_indirect` servent. La FAP retenue est celle de la qualification détectée dans le CV, puis la qualification `toutes`, puis le lien `par_defaut` (un seul par métier, garanti par un index unique partiel).
- **BMO** : `*` signifie « non diffusé ». La valeur est `NULL`, jamais 0, et `projets_masque`, `difficiles_masque` ou `saisonniers_masque` passe à vrai : 13 039, 26 130 et 39 908 valeurs masquées. Une somme qui en contient est un **minimum** (`projets_exact` = faux).
- **Salaire** : net Dares, période **2023-2025 seulement**, en € par mois. Le code 341 s'il a une valeur, sinon son code 228 (`methode` = `fap_parente`, `niveau_fap` = 228), par exemple L0X60c → L0X60. Le brut des offres (`salaires.csv`) est stocké à part (`nature` = `brut`, par code ROME) et n'entre jamais dans la note.
- **Exposition à l'IA** : `rang_ia_pct` de LIFT (exposition théorique, pas un risque de perte d'emploi). Une fiche absente de LIFT prend le rang de sa fiche parente (`ia_methode` = `fiche_parente`) : 1 584 directes, 339 par fiche parente.
- **Formations** : clé (`numero_formation`, `code_departement`). Une durée de 0 heure devient `NULL` (2 129 formations). `formation_metier.rang` = position du code ROME (1 à 5) dans la formation. Pour un métier pilote sans lien direct : repli par Formacode, puis par fiche parente (`methode`).
- **Mots-clés de CV** : 1 107 lignes sans code ROME (intitulés JobAlign) sont écartées et tracées.
- **Licences** : vérifiées dans un fichier pour ROME (Licence Ouverte ROME) et LIFT (CC BY 4.0, `SOURCE.txt`). Les autres sont `NULL` avec `licence_statut` = `a_confirmer` : BMO, Formacode, Dares, API Géo, Mon Compte Formation, mots-clés de CV.

## 6. Lien ROME → FAP (`data/manuel/metier_fap_v2.csv`)

Colonnes : `code_rome`, `code_fap`, `qualification` (`employe`, `technicien`, `cadre`, `toutes`), `statut` (`a_valider`, `confirme`, `confirme_indirect`, `infirme`), `methode` (`directe`, `fiche_parente`), `par_defaut` (`oui` / `non`), `justification`, `reference` (page du descriptif FAP-2021 de la Dares, v20260330).

27 liens pour les 8 métiers pilotes, d'après le § 7 de la conception, chacun vérifié dans le PDF : 14 confirmés, 7 confirmés indirectement (par la fiche parente, pour les métiers data absents du PDF), 5 infirmés, 1 à valider.

| Métier | FAP par défaut | Statut |
| --- | --- | --- |
| M1607, M1608, M1609 | L0X60 | confirmé |
| M1501, M1502 | L4X80 | confirmé |
| M1419, M1405 | L5X93 | confirmé indirectement, via M1403 |
| M1811 | M2X93 | confirmé indirectement, via M1802 |

Points d'attention :

- **M1502 → L5X92** reste `a_valider` : le PDF le range en cadres (Q_9), alors que le ROME v63 indique `emploi_cadre = N`.
- M1419 et M1405 ont la même FAP par défaut (L5X93) : ils ont **exactement la même demande locale et le même salaire**.
- `metier_fap` ne contient que des codes de niveau 228 (ceux du BMO). Le code 341 propre à un métier (par exemple L0X60c pour M1608) est cité dans `justification`.

Pour modifier un lien : éditer le CSV, puis relancer l'import. Un fichier avec deux liens par défaut pour un même métier fait échouer tout l'import.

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

- **Lien commune → bassin** : aucun fichier n'existe. La demande locale se calcule au département.
- **Formations des métiers data** : aucune formation directe ni par Formacode pour M1419, M1405 et M1811. Par fiche parente : 3 formations pour M1419 et M1405 (des masters RH, sans rapport), 0 pour M1811. Il faudra une nouvelle extraction Mon Compte Formation.
- **Salaires** : `salaires.csv` (brut des offres) est vide. Pas de salaire net 2023-2025 pour L4X82 (niveau 228) : M1419 et M1405 en qualification employé ou technicien n'ont pas de salaire. 35 codes 341 restent sans valeur, faute de valeur au niveau 228.
- **Correspondance ROME – Formacode** : établie sur le ROME v62, alors que la base est en v63 (les 1 923 codes existent dans les deux versions). 31 des 83 Formacodes des formations n'y figurent pas.
- **Licences et dates à confirmer** : Dares, BMO, Mon Compte Formation, mots-clés de CV, API Géo, Formacode.
- Les secteurs NAF, les centres d'intérêt et les contextes de travail du ROME ne sont pas importés. Les fichiers NAF sont en cp1252 malgré leur nom.
- BMO : la feuille de description parle de `BE25`, alors que la colonne s'appelle `BE26`. 100 lignes (bassin de Monaco) n'ont pas de CLPE.

## 9. Plus tard : pgvector

Il servira à la recherche de compétences par similarité de texte (étape 6 du traitement du CV). Rien n'est installé pour l'instant. Le moment venu :

1. Remplacer l'image `postgres:18.1` par une image pgvector de même version de PostgreSQL, par exemple `pgvector/pgvector:0.8.x-pg18`, en fixant une version précise. Le volume existant reste compatible tant que la version majeure (18) ne change pas.
2. Exécuter `CREATE EXTENSION vector;` avec le superutilisateur.
3. Ajouter dans `schema.sql` une table `trivoie.competence_vecteur (code_ogr text PRIMARY KEY REFERENCES trivoie.competence, modele text, vecteur vector(n))` et un index HNSW. Elle se remplirait après l'import, sans modifier les tables existantes.
