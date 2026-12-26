# Rapport d'implémentation : base TriVoie « version simple »

Branche `feature/base-simple`, le 19/12/2026. Ce fichier n'est pas commité.
Rien n'a été poussé. Aucune pull request n'a été ouverte. `.gitignore` n'a pas été modifié.

## 0. Comment les tests ont tourné

- Docker était arrêté et `.env` absent : je n'ai ouvert ni l'un ni l'autre.
- PostgreSQL **18.1** est installé sur le PC (`C:\Program Files\PostgreSQL\18`). J'ai lancé une **instance temporaire et isolée** :
  - dossier : `C:\Users\hayth\AppData\Local\Temp\claude\s\007720502776\scratchpad\pgdata` ;
  - port 54329, accès local seulement, sans mot de passe ;
  - rôle `trivoie` non superutilisateur et base `trivoie_test`, comme dans le Docker.
- Vos données Docker (volume, port 5433) n'ont pas été touchées.
- Les tests ont été lancés avec la variable d'environnement `TEST_DATABASE_URL=postgresql://trivoie@127.0.0.1:54329/trivoie_test` (sans mot de passe), puis `.venv/Scripts/python -m pytest`.
- Cette instance est arrêtée à la fin.

**À refaire de votre côté :** `docker compose up -d`, puis `.venv\Scripts\python -m pytest`. C'est la seule différence avec votre environnement : la base est la même, PostgreSQL 18.1.

## 1. Bilan par étape

| Étape | Statut | Tests (suite complète) | Lignes chargées |
|---|---|---|---|
| 0. Branche + commit de l'existant | fait | 30 / 30 (référence avant changement) | — |
| 1. source, journal_import, region, departement, commune, bassin_emploi | fait | 29 / 29 | region 18 ; departement 101 ; **commune 34 875** (34 969 lues, 94 écartées) ; bassin_emploi 406 |
| 2. metier, competence, metier_competence, passerelle | fait | 39 / 39 ; proximité **identique** (36, 34, 29, 14, 13, 13, 13) | metier 1 923 ; competence 20 088 ; metier_competence 66 860 ; passerelle 18 601 |
| 3. fap, metier_fap (v2) | fait | 65 / 65 | fap 515 ; metier_fap 27 ; un seul `par_defaut` par métier |
| 4. demande_locale + demande.py | fait | 83 / 83 | 53 786 ; masques 13 039 / 26 130 / 39 908 |
| 5. salaire | fait | 93 / 93 ; repli L0X60c → L0X60 = 1 725 € | 395 (310 directs + 85 replis 341 → 228 ; 0 brut) |
| 6. Colonnes IA de metier | fait | 105 / 105 | 1 584 directes + 339 par fiche parente |
| 7. formation, formation_metier | fait | 117 / 117 | formation 4 707 (2 129 durées NULL) ; formation_metier 11 127 |
| 8. mot_cle_metier | fait | 121 / 121 | 46 662 lignes, **1 911** codes ROME (voir § 3) |
| 9. docs/base_de_donnees.md | fait | **123 / 123** | source 11 ; journal_import 21 ; 17 tables |

Aucun échec : aucun commit ne porte « [ÉCHEC] ». Deux tests étaient faux au premier essai, et je les ai corrigés : le compte des liens infirmés (5, pas 7), et une comparaison entre un Decimal et un float.

## 2. Choix faits seul (option la plus prudente)

1. **94 communes d'outre-mer écartées.** Les codes 975, 977, 978, 984, 986 à 989 n'ont ni département ni région dans l'API Géo. Comme `code_departement` est NN FK, les charger aurait demandé d'inventer un département. Elles sont donc écartées et tracées dans `journal_import`. Le test vérifie 34 969 lues, 34 875 chargées et 94 écartées.
2. **`metier.code_domaine`** reprend le domaine professionnel (par exemple M16), plus fin que le grand domaine.
3. **Savoirs et contextes de travail** : non chargés, mais comptés comme écartés (40 715 + 17 335).
4. **metier_fap_v2.csv** : j'ai **relu moi-même** les pages 43 à 51 du descriptif FAP-2021 avant d'écrire chaque ligne.
   - `qualification` vient du PDF : Q_0123456 → `employe`, Q_78 → `technicien`, Q_9 → `cadre`, sans qualification → `toutes`. Pour L4X82 (Q_012345678), il y a deux lignes : `employe` et `technicien`.
   - Les liens infirmés portent la qualification `toutes`.
   - `par_defaut` s'écrit `oui` ou `non` dans le CSV.
   - M1502 → L5X92 reste `a_valider`.
5. **metier_fap ne contient que des codes 228.** C'est le niveau du BMO, et c'est contrôlé à l'import. Le code 341 propre à un métier (par exemple L0X60c pour M1608) n'est cité que dans la justification.
6. **FAP retenue** : d'abord la qualification du CV, puis `toutes`, puis le lien par défaut. Seuls les statuts confirme et confirme_indirect sont utilisés.
7. **Salaire**
   - `methode` prend les valeurs `directe` ou `fap_parente`. La conception ne fixait pas ces valeurs.
   - Le repli concerne seulement 341 → 228, comme dans la consigne. Il n'y a pas de repli vers 86.
   - Le fichier des tranches de salaire n'est pas importé : le type de salaire n'accepte que median, min ou max.
8. **Note de demande** : `100 × percent_rank()` sur la somme des projets (minimum si des valeurs sont masquées) parmi les FAP du département. Elle est calculée dans la vue `v_note_demande`.
9. **Formations**
   - Durée : colonne `nombre_heures_total_mean`. C'est la seule où 0 apparaît exactement 2 129 fois.
   - Prix : `frais_ttc_tot_mean`.
   - `a_distance` est vrai si `nb_session_a_distance` > 0.
   - Les **replis sont limités aux 8 métiers pilotes** qui n'ont aucun lien direct, car l'extrait est filtré sur ces métiers. Le rang d'un repli Formacode est la position du Formacode dans la formation ; celui d'un repli par fiche parente est le rang de la fiche parente.
   - Le Formacode est lu en mémoire et n'est pas stocké, puisque la conception retire `metier_formacode`.
10. **Mots-clés** : les 1 107 lignes sans code ROME (intitulés JobAlign) sont écartées et tracées.
11. **LIFT** : le code lit `data/lift/rome_metiers.csv`. `SOURCE.txt` sert à vérifier la licence (CC BY 4.0), le commit et la date.
12. **Tables retirées** : `appellation`, `arborescence_competence`, `metier_formacode`, `territoire`, `indicateur` (conception § 5).
13. **Documentation** : la phrase de la conception « schema.sql et importer.py ne changent pas » est remplacée par un renvoi vers l'implémentation.

## 3. À confirmer

- **Mots-clés : 1 911 ou 1 912 codes ?** Le fichier compte 1 912 valeurs distinctes de `code_rome`, mais l'une d'elles est **vide**. Il y a donc 1 911 vrais codes, tous présents dans `metier`. Le test vérifie 1 911.
- **Communes : 34 969 ou 34 875 ?** Voir le choix 1. Faut-il ajouter les collectivités d'outre-mer comme « départements » à part ? Ce serait inventer des données, donc je ne l'ai pas fait.
- **Salaires manquants**
  - L4X82 (niveau 228) n'a pas de salaire 2023-2025. M1419 et M1405 n'ont donc pas de salaire en qualification employé ou technicien.
  - 35 codes 341 restent sans valeur, faute de valeur au niveau 228.
  - Le champ couvert (salariés, temps complet ?) reste à confirmer.
- **M1502 → L5X92** : le PDF le range en cadres, mais le ROME indique `emploi_cadre = N`.
- **Utiliser le code 341 propre au métier pour le salaire ?** Par exemple L0X60c pour M1608. Il faudrait alors une colonne `code_fap_341` dans `metier_fap`.
- **Durée de 0 heure = durée inconnue ?** C'est l'hypothèse retenue.
- **Frais TTC** : s'agit-il d'un total par parcours ?
- **Formations sans département** : 1 170 lignes, dont 1 141 à distance.
- **Licences et dates de publication** : Dares, BMO, Mon Compte Formation, mots-clés de CV, API Géo, Formacode. Dans la base, la licence est `NULL` et `licence_statut` vaut `a_confirmer`.
- **Correspondance Formacode** : elle date du ROME v62, alors que la base est en v63.
- **Formations des métiers data** : M1419 et M1405 n'ont que 3 masters RH (par la fiche parente), et M1811 n'en a aucune. Il faudra une nouvelle extraction.

## 4. Proposition pour pousser les données (rien n'est fait)

### a. Extraire le fichier Formacode
Il s'agit de `ROME/261014-ref-formacode-v14-rome-26m10-v62-pour-open-data.xlsx` (0,26 Mo), à extraire de `data/raw/archives/OpenData_FranceTravail.zip` vers `data/raw/rome/`. C'est un nouveau fichier ; le zip n'est pas modifié.

Changement dans `importer.py` :
- `FICHIERS["formacode"] = "261014-ref-formacode-v14-rome-26m10-v62-pour-open-data.xlsx"` ;
- `lire_formacode` lit ce fichier directement, et non plus le zip `opendata`.

Le test `test_replis_metiers_data` vérifie que le résultat ne change pas.

### b. `.gitignore`
Retirer la ligne `data/raw/`, puis ajouter :
```
data/raw/archives/
data/raw/doublons/
data/raw/hors_perimetre/
data/raw/lift/
data/raw/rome/RefRomeJson.zip
data/raw/rome/RefRomeXml.zip
data/raw/rome/261014-fiches-rome-*.xlsx
data/raw/rome/261014-rome_arbo*.xlsx
data/raw/dares_metiers/non_utilise/
```

### ⚠️ Contrôle 3 en échec sur `data/raw/formations/formations_pilote.csv`
- Les textes libres des organismes contiennent **17 adresses électroniques distinctes**, citées 286 fois : 7 génériques (contact@, formation@…) et **2 en forme prénom.nom@**, probablement nominatives.
- On y trouve aussi **78 numéros de téléphone**.
- Ces données sont seulement dans les colonnes `objectif_formation`, `contenu_formation` et `resultats_attendus_formation`, que **l'importeur ne lit pas**.

Je n'ai rien corrigé. Deux options :
1. Pousser le fichier tel quel. Ce sont des données publiques de la Caisse des Dépôts.
2. **(Prudent)** Pousser une copie sans ces 3 colonnes, par exemple `data/raw/formations/formations_pilote_sans_textes.csv`, et faire lire cette copie à l'importeur. L'original reste ignoré.

### ⚠️ Question éthique, à trancher
`data/raw/dares_metiers/plus_tard/` contient 2 fichiers sur les **moins de 30 ans** : « niveau de diplôme des moins de 30 ans » et « principales spécialités de diplôme des moins de 30 ans… ». L'âge n'y sert que de filtre, mais par prudence on peut aussi ignorer `data/raw/dares_metiers/plus_tard/`. L'import ne lit aucun fichier de ce dossier.

### c. `data/LICENCES.md` (projet)
```markdown
# Licences des données

| Source | Producteur | Licence | Statut | Lien | Téléchargé le |
|---|---|---|---|---|---|
| ROME 4.0 v63 (CSV) | France Travail | Licence Ouverte, conditions propres au ROME | vérifiée (rome_licence_ouverte.pdf) | https://www.francetravail.org/opendata/repertoire-operationnel-des-meti.html?type=article | à confirmer |
| Correspondance ROME – Formacode V14 | France Travail | à confirmer | à confirmer | à confirmer | à confirmer (mise à disposition le 19/10/2026) |
| BMO 2026 | France Travail | à confirmer | à confirmer | https://www.francetravail.org/opendata/enquete-besoins-en-main-doeuvre.html?type=article | à confirmer |
| Nomenclature FAP-2021 | Dares | à confirmer | à confirmer | https://www.data.gouv.fr/api/1/datasets/r/f1be98eb-0414-4648-a683-7dbed3ebaca7 | 16/12/2026 |
| Descriptif FAP-2021 (PDF, v20260330) | Dares | à confirmer | à confirmer | à confirmer | à confirmer |
| Portraits des métiers (salaires, effectifs, répartition) | Dares | à confirmer | à confirmer | à confirmer | à confirmer |
| Indice LIFT (rome_metiers.csv) | HEC Paris (LIFT) | CC BY 4.0 | vérifiée (SOURCE.txt) | https://heclift.github.io/website/ai-trackers/metiers-exposes/ | à confirmer (commit du 15/12/2026) |
| Offre de formation Mon Compte Formation | Caisse des Dépôts | à confirmer | à confirmer | https://opendata.caissedesdepots.fr/explore/dataset/moncompteformation_catalogueformation/ | 16/12/2026 |
| Mots-clés de CV | data.gouv.fr (ROME, JobAlign ; producteur à confirmer) | à confirmer | à confirmer | https://www.data.gouv.fr/api/1/datasets/r/1a5a5bce-494c-4eff-8e93-61e9607bcf47 | 16/12/2026 |
| API Géo (régions, départements, communes) | Etalab | à confirmer | à confirmer | https://geo.api.gouv.fr/ | 16/12/2026 |
| Offres diffusées T1 2026 | France Travail | à confirmer | à confirmer | à confirmer | à confirmer |
```

### d. Fichiers de données qui seraient poussés (calcul à blanc, sans changer `.gitignore`)

| Taille | Fichier |
|---:|---|
| 16,96 Mo | data/raw/formations/formations_pilote.csv (voir ⚠️ ci-dessus) |
| 4,96 Mo | data/raw/mots_cles_cv/mots-cles-cv-par-metier.csv |
| 4,56 Mo | data/raw/rome/RefRomeCsv.zip |
| 4,24 Mo | data/raw/geo/communes.json |
| 3,76 Mo | data/raw/bmo/Base-open-data-BMO-2026.xlsx |
| 1,45 Mo | data/raw/dares_metiers/utile/Répartition territoriale - … département….xlsx |
| 1,35 Mo | data/raw/mots_cles_cv/mots-cles-cv.csv |
| 1,24 Mo | data/raw/fap/Dares_Descriptif_nomenclature_FAP2021_v20260330.pdf |
| 0,58 Mo | data/raw/dares_metiers/Dares_Note_méthodologique_rétropolation_FAP2021.pdf |
| 0,30 Mo | data/raw/dares_metiers/utile/Répartition territoriale - … région….xlsx |
| 0,26 Mo | data/raw/rome/261014-ref-formacode-v14-rome-26m10-v62-pour-open-data.xlsx (à extraire) |
| 0,21 Mo | data/raw/dares_metiers/utile/Dynamique de l'emploi - effectifs de 2004 à 2024.xlsx |
| 0,18 Mo | data/lift/rome_metiers.csv |
| 0,07 Mo | data/raw/fap/dares_nomenclature_fap2021.csv |
| 0,05 Mo | data/raw/dares_metiers/utile/Qualité de l'emploi - salaire mensuel net.xlsx |
| 0,05 Mo | data/raw/marche_travail/series_offres_diffusees_T12026.xlsx |
| 0,02 Mo | data/raw/dares_metiers/utile/Qualité de l'emploi - salaire mensuel net médian.xlsx |
| 0,01 Mo | data/raw/geo/departements.json |
| < 0,01 Mo | data/raw/geo/regions.json, data/raw/telechargements.txt, data/lift/SOURCE.txt |
| 1,49 Mo | 12 fichiers de data/raw/dares_metiers/plus_tard/ (voir ⚠️ question éthique) |

**Total : 41,95 Mo pour 33 fichiers. Le plus gros fait 16,96 Mo.**
- ✅ Aucun fichier ne dépasse 50 Mo, et le total reste sous 60 Mo.
- ✅ Rien ne vient de `non_utilise/` ni du zip LIFT entier (pas de `embauches_*` ni de `quintiles_profil`).

### e. Commit séparé pour les données
Exemple de message : « Ajouter les données sources (sans données personnelles) et data/LICENCES.md ».

## 5. Commandes pour pousser, quand vous donnerez votre accord

⚠️ **Droits GitHub à régler d'abord.** `gh repo view taoushaithammdtai1-rgb/TriVoie` répond « Could not resolve to a Repository » avec le compte **TAOUSHaitham**. Ce compte ne voit pas le dépôt : soit le dépôt est privé et ce compte n'y a pas accès, soit le nom est différent. Il faut soit inviter TAOUSHaitham comme collaborateur, soit se connecter avec l'autre compte (`gh auth login`). Ensuite :

```powershell
gh repo view taoushaithammdtai1-rgb/TriVoie --json viewerPermission   # attendu : WRITE, MAINTAIN ou ADMIN
git status                                                            # aucun data/raw interdit, .env, ~$
git log --oneline origin/main..HEAD
git push -u origin feature/base-simple
gh pr create --repo taoushaithammdtai1-rgb/TriVoie --base main --head feature/base-simple `
  --title "Base de données « version simple » (17 tables)" --body-file PR_BODY.md
```

Ne pas merger : l'équipe relit d'abord. `PR_BODY.md` (à créer, contenu proposé) :

```markdown
## Résumé
Implémentation de docs/conception_base_de_donnees.md : 17 tables PostgreSQL, import en une
transaction, replis calculés à l'import (colonne methode), un commit et des tests par étape.

## Tables
| Table | Lignes | | Table | Lignes |
|---|---:|---|---|---:|
| source | 11 | | fap | 515 |
| journal_import | 21 | | metier_fap | 27 |
| region | 18 | | demande_locale | 53 786 |
| departement | 101 | | salaire | 395 |
| commune | 34 875 | | formation | 4 707 |
| bassin_emploi | 406 | | formation_metier | 11 127 |
| metier | 1 923 | | mot_cle_metier | 46 662 |
| competence | 20 088 | | metier_competence | 66 860 |
| passerelle | 18 601 | | | |

## Tests passés (123)
18 régions, 101 départements, 406 bassins ; codes BMO et formations tous trouvés ; proximité
inchangée (36, 34, 29, 14, 13, 13, 13) ; 515 FAP ; un seul par_defaut par métier ; 53 786 lignes
BMO, 13 039 / 26 130 / 39 908 masques (NULL, jamais 0) ; repli salaire L0X60c -> L0X60 ;
IA 1 584 directes + 339 fiche parente ; 4 707 formations, 2 129 durées NULL ; mots-clés : 1 911 codes.

## À confirmer
- 94 communes d'outre-mer sans département ni région dans l'API Géo, écartées (34 875 sur 34 969).
- Mots-clés : 1 912 valeurs distinctes dont une vide -> 1 911 codes.
- M1502 -> L5X92 « a_valider » ; L4X82 sans salaire ; durée 0 = inconnue ; licences (Dares, BMO,
  Mon Compte Formation, mots-clés, API Géo, Formacode).
- Formations des métiers data : 3 masters RH (M1419, M1405), aucune pour M1811.

## Relancer l'import sur son PC
1. git clone, puis copier .env.example en .env et remplir les mots de passe.
2. docker compose up -d
3. .venv\Scripts\python src\trivoie\importer.py (puis python -m pytest)
(Si les données ne sont pas dans le dépôt : python telecharger_sources.py, ou récupérer data/raw/.)

🤖 Generated with [Claude Code](https://claude.com/claude-code)
```

## 6. Commits (`git log --oneline`)

```
a50a4c4 Étape 9 : documentation de la base version simple
e501269 Étape 8 : mot_cle_metier (mots-clés de CV)
16a4730 Étape 7 : formation et formation_metier (replis à l'import)
d6a771b Étape 6 : colonnes d'exposition à l'IA de metier (LIFT)
54e3e59 Étape 5 : salaire (net Dares 2023-2025, repli 341 -> 228)
9afe4c2 Étape 4 : demande_locale au département et demande.py
dbe1612 Étape 3 : fap (515 codes) et metier_fap depuis metier_fap_v2.csv
b827fa2 Étape 2 : metier, competence, metier_competence, passerelle
e6de3f8 Étape 1 : source, journal_import et découpage administratif
c97e40d Ajouter l'existant : base v1, import, tests, Docker et documentation
9c1e0dc first commit
```

Fichiers de code qui seraient poussés : 40 fichiers, 0,84 Mo. Le contrôle « données sensibles » est passé avant chacun des 10 commits.
Non commités : `data/lift/` (réservé au commit des données) et ce rapport.

## Résumé
- Les étapes 0 à 9 sont faites, avec 10 commits locaux sur `feature/base-simple`. Rien n'est poussé.
- 17 tables PostgreSQL 18.1, avec un import en une seule transaction et les replis calculés à l'import.
- **123 tests passés sur 123**, sur une instance PostgreSQL 18.1 temporaire (votre Docker était arrêté).
- Les chiffres de la consigne sont atteints, sauf 2 écarts expliqués : 34 875 communes (94 d'outre-mer écartées) et 1 911 codes de mots-clés (le 1 912e est vide).
- `metier_fap_v2.csv` : 27 liens, vérifiés page par page dans le PDF de la Dares.
- Bloquant pour le push : le compte gh TAOUSHaitham ne voit pas le dépôt taoushaithammdtai1-rgb/TriVoie.
- Bloquant pour les données : des courriels et téléphones dans `formations_pilote.csv`, et la question des fichiers « moins de 30 ans ».
- À décider : M1502 → L5X92, le code 341 pour le salaire, les licences à confirmer.
