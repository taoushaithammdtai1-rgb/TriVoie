# Sources de données de TriVoie

Inventaire établi le 18/12/2026 en ouvrant chaque fichier de `data/raw/` et `data/manuel/`.
Ce qui n'a pas pu être vérifié dans un fichier est noté **« à confirmer »**.

Règle éthique : l'âge, le sexe, l'origine et le handicap n'entrent jamais dans le score de TriVoie.
Les fichiers qui portent sur ces sujets sont classés « non utilisé ».

Statut :
- **en base** : lu par `src/trivoie/importer.py` aujourd'hui. Je n'ai pas ouvert la base, donc le fait que l'import ait déjà tourné est à confirmer.
- **à importer** : utile, pas encore lu par l'importeur.
- **plus tard**, **non utilisé**, **doublon** : comme leur nom l'indique.

---

## 1. Tableau de synthèse

| Source | Producteur | Dossier | Ce que c'est | À quoi ça sert dans TriVoie | Critère | Clé de jointure | Période | Licence | Statut |
|---|---|---|---|---|---|---|---|---|---|
| ROME 4.0 v63, CSV (`RefRomeCsv.zip`) | France Travail | `raw/rome/` | Référentiel des 1 923 fiches métiers, appellations, compétences, savoirs et passerelles | Décrire les métiers, comparer les compétences, proposer les métiers proches | compétences, référentiel | code ROME, code OGR | v63 publiée le 10/12/2026 | Licence Ouverte ROME (PDF `rome_licence_ouverte.pdf`) | en base |
| ROME v62, Excel (3 fichiers `261014-…`) | France Travail | `raw/rome/` | Mêmes arborescences en Excel, version 62 (octobre 2026) | Aucun : la référence est le CSV v63 | aucun | code ROME | v62, 19/10/2026 | Licence Ouverte ROME | non utilisé |
| ROME v63, JSON et XML | France Travail | `raw/rome/` | Même référentiel en JSON (13 fichiers) et XML ISO-8859-15 (13 fichiers) | Aucun (autre format) | aucun | code ROME | v63 | Licence Ouverte ROME | non utilisé |
| Correspondance ROME ↔ Formacode V14 | France Travail | `raw/archives/OpenData_FranceTravail.zip` → `ROME/261014-ref-formacode-v14-rome-26m10-v62-pour-open-data.xlsx` | Liste des Formacodes rattachés à chaque fiche ROME | Relier une formation à un métier par son Formacode | formation | code ROME, Formacode | ROME v62, mise à disposition le 19/10/2026 | à confirmer (la licence ROME ne cite pas le Formacode) | en base |
| Autres fichiers d'`OpenData_FranceTravail.zip` | France Travail | `raw/archives/` | BMO 2016-2025, résultats et indicateurs, indemnisation, subventions, bilan carbone, etc. | Historique BMO possible | demande locale | code FAP, bassin | 2016-2025 | à confirmer | plus tard |
| `OpenData_FranceTravail_PDF.zip` | France Travail | `raw/archives/` | 44 PDF, dont la licence ROME et la présentation du ROME ; le reste est hors sujet (comptes rendus CESI, etc.) | Preuve de la licence ROME | aucun | — | — | — | non utilisé |
| BMO 2026 (`Base-open-data-BMO-2026.xlsx`) | France Travail | `raw/bmo/` | Projets de recrutement par métier BMO et bassin d'emploi | Mesurer la demande locale | demande locale | code FAP-2021 (niveau 228), région, département, bassin | 2026 | à confirmer | en base |
| Offres diffusées T1 2026 | France Travail | `raw/marche_travail/` | Séries mensuelles d'offres (total, contrat) et une coupe par domaine professionnel | Tendance nationale seulement | demande locale (national) | domaine professionnel ROME (libellé) | 2015 – T1 2026 | à confirmer | plus tard |
| Offre de formation (`formations_pilote.csv`) | Caisse des Dépôts (Mon Compte Formation) | `raw/formations/` | 4 707 formations certifiantes RNCP pour les 8 métiers pilotes | Proposer des formations pour la reconversion : durée, coût, lieu | formation | code ROME (1 à 5), Formacode (1 à 5), code région, code département | extraction du 14/12/2026 | à confirmer | à importer |
| Nomenclature FAP-2021 (`dares_nomenclature_fap2021.csv`) | Dares | `raw/fap/` | Hiérarchie des familles professionnelles 22 / 86 / 228 / 341 | Référentiel des codes FAP (BMO, salaires Dares) | référentiel | code FAP | FAP-2021 | à confirmer | à importer |
| Descriptif FAP-2021 (PDF, 79 p.) | Dares | `raw/fap/` | Méthode FAP-2021 et table « FAP / libellés PCS / ROME » par qualification | Valider les liens ROME → FAP de `metier_fap.csv` | référentiel | code ROME (V3), code FAP | version du 30/03/2026 | à confirmer | à importer (indirect, via `metier_fap.csv`) |
| Note méthodologique de rétropolation FAP-2021 (PDF) | Dares | `raw/dares_metiers/` | Méthode de recodage des séries passées en FAP-2021 | Documentation | aucun | — | avril 2026 | à confirmer | non utilisé |
| Dares, salaire mensuel net médian | Dares | `raw/dares_metiers/utile/` | Salaire net médian par code FAP | Critère salaire | salaire | code FAP | 2003-2005 et 2023-2025 | à confirmer | à importer |
| Dares, salaire mensuel net (tranches) | Dares | `raw/dares_metiers/utile/` | Répartition des salariés par tranche de salaire net | Montrer la dispersion du salaire | salaire | code FAP | 2023-2025 | à confirmer | à importer |
| Dares, effectifs 2004-2024 | Dares | `raw/dares_metiers/utile/` | Nombre de personnes en emploi par code FAP et par année | Taille et évolution du métier | demande locale (contexte) | code FAP | 2004-2024 | à confirmer | à importer |
| Dares, répartition départementale | Dares | `raw/dares_metiers/utile/` | Poids du métier dans l'emploi de chaque département | Contexte local | demande locale | code FAP, code département | 2022 | à confirmer | à importer |
| Dares, répartition régionale | Dares | `raw/dares_metiers/utile/` | Même chose par région | Contexte local | demande locale | code FAP, code région | 2022 | à confirmer | à importer |
| Dares, 12 fichiers « plus tard » | Dares | `raw/dares_metiers/plus_tard/` | Demandeurs d'emploi, conditions d'emploi, diplômes | Pistes d'amélioration | aucun pour l'instant | code FAP | variable | à confirmer | plus tard |
| Dares, 10 fichiers « non utilisé » | Dares | `raw/dares_metiers/non_utilise/` | Âge, femmes, étrangers et immigrés, handicap, indépendants, employeurs | Exclus par la règle éthique, ou hors besoin | aucun | code FAP | variable | à confirmer | non utilisé |
| Indice LIFT (`lift_metiers_exposes.zip`) | HEC Paris (LIFT) | `raw/lift/` | Rang d'exposition théorique à l'IA de 1 584 fiches ROME, et données annexes | Critère exposition à l'IA | exposition à l'IA | code ROME | commit du 15/12/2026 | CC BY 4.0 (`SOURCE.txt`) | à importer |
| Mots-clés de CV (2 fichiers) | data.gouv.fr ; colonne `sources` : ROME, JobAlign (producteur à confirmer) | `raw/mots_cles_cv/` | Mots-clés (compétences, outils, diplômes…) par métier ROME | Lire un CV et proposer des métiers | lecture du CV | code ROME, mot-clé | téléchargé le 16/12/2026 | à confirmer | à importer |
| API Géo (régions, départements, communes) | Etalab / geo.api.gouv.fr | `raw/geo/` | 18 régions, 101 départements, 34 969 communes | Référentiel des territoires, recherche d'une commune | référentiel | code région, code département, code commune | téléchargé le 16/12/2026 | à confirmer | à importer |
| `telechargements.txt` | TriVoie | `raw/` | Journal des 7 téléchargements : date, fichier, URL | Remplir la table SOURCE (URL, date) | référentiel | nom de fichier | 16/12/2026 | — | à importer (métadonnées) |
| `data/manuel/salaires.csv` | TriVoie (relevé sur Data Emploi) | `manuel/` | Salaires BRUTS proposés dans les offres, par ROME | Salaire indicatif des offres | salaire | code ROME | aucune valeur saisie | — | en base (fichier vide) |
| `data/manuel/metier_fap.csv` | TriVoie | `manuel/` | 15 liens ROME → FAP proposés, tous « a_valider » | Relier un métier ROME à BMO et aux salaires Dares | référentiel | code ROME, code FAP | — | — | en base |
| `hors_perimetre/` (5 fichiers) | France Travail | `raw/hors_perimetre/` | Allocations chômage, allocataires, séries CVS des demandeurs d'emploi, entrées en formation | Hors périmètre | aucun | — | 2014-2026 | à confirmer | non utilisé |
| `doublons/` (8 fichiers + 1 dossier) | — | `raw/doublons/` | Copies identiques (SHA-256 vérifié) : BMO, CVS, offres, entrées en formation, `ppp.zip`, `mo.zip` et un extrait du zip LIFT | Aucun | aucun | — | — | — | doublon |
| `TriVoie_kit_depot.zip` | TriVoie | `raw/archives/` | Ancienne version du kit du dépôt (README, LaTeX, `salaires.csv`) | Archive | aucun | — | 16/12/2026 | — | non utilisé |

**Nombre de sources :** 28 lignes dans ce tableau. Elles se répartissent ainsi :
- 5 en base ;
- 12 à importer, dont 5 fichiers Dares ;
- 3 lignes plus tard ;
- 7 lignes non utilisé ;
- 1 ligne doublon.

---

## 2. Fiches des sources « en base » et « à importer »

### 2.1 ROME 4.0 v63 — `data/raw/rome/RefRomeCsv.zip`

**Format et version**
- Format : 29 CSV et un `version.txt`, séparateur `,`.
- Les noms de fichiers portent le suffixe `v463`, mais `version.txt` indique « Numéro de version : 63 ».
- Dates : publication le 10/12/2026, validation le 05/11/2026.
- Selon `version.txt`, cette version n'ajoute que les liens ROME-NAF2025 et ne modifie aucune fiche.

**Encodage**
- Tous les fichiers sont en UTF-8, sauf `unix_arborescence_secteur_naf` et `unix_secteur_naf`. Ces deux-là sont en cp1252 malgré leur nom `_utf8`.

**Fichiers utiles et colonnes réelles**

| Fichier | Lignes | Colonnes |
|---|---|---|
| `referentiel_code_rome` | 1 923 | code_rome, code_fiche_metier, code_ogr, libelle_rome, transition_eco, transition_num, transition_demo, emploi_reglemente, emploi_cadre, code_rome_parent |
| `referentiel_appellation` | 14 330 | code_ogr, libelle_appellation_long, libelle_appellation_court, code_rome, transition_eco, transition_num, transition_demo, emploi_reglemente, emploi_cadre, classification, origine, code_rome_parent, peu_usite |
| `referentiel_competence` | 20 088 (19 582 compétences + 506 macro-compétences) | code_ogr, nature, libelle_competence, definition, code_ogr_macro_comp, code_macro_comp, cat_comp, sous_cat_comp, transition_eco, transition_num, libelle_heterogeneite, libelle_origine |
| `arborescence_competences` | 19 598 | code_domaine_competence, domaine_competence, code_enjeu, enjeu, code_objectif, objectif, code_macro_competence, code_ogr_macro_competence, libelle_macro_competence, code_ogr_competence, libelle_competence |
| `referentiel_savoir` | 15 699 | code_ogr_savoir, libelle_savoir, categorie_savoir, sous_categorie_savoir, transition_eco, transition_num |
| `coherence_item` (lien métier ↔ compétence ou savoir) | 124 910 | code_rome, code_ogr, coeur_metier |
| `rubrique_mobilite` (passerelles) | 18 601 | code_rome, code_rome_cible, numero_ordre (1 à 20) |
| `cr_gd_dp` | 1 923 | code_rome, libelle_rome, codes et libellés du grand domaine et du domaine professionnel |

**Vérifications**
- Chaque compétence a **une seule** macro-compétence. Les 19 582 compétences ont toutes un `code_ogr_macro_comp`.
- Il y a 506 macro-compétences et 84 objectifs.
- Dans `coeur_metier`, il n'y a que deux valeurs : **« Principale »** (22 031 liens) ou **vide** (102 879).
  - La valeur « Secondaire » n'existe pas dans le fichier.
  - « Secondaire » devra être déduit du vide.
- Dans `coherence_item`, 66 860 liens pointent vers une compétence et 40 715 vers un savoir. Le reste pointe vers d'autres items, par exemple des contextes de travail (à confirmer).
- Les 1 923 fiches ont toutes un `code_rome_parent`, ce qui fait 532 fiches parentes distinctes.
  - Les 3 métiers data pilotes sont des fiches « filles ».
  - M1419 (Data analyst) et M1405 (Data scientist) ont pour parent M1403 (Chargé d'études socio-économiques).
  - M1811 (Data engineer) a pour parent M1802 (Expert systèmes et réseaux informatiques).

**Limites**
- `emploi_cadre` est vide pour M1607.
- Les Excel `261014-…` sont en v62 : ne pas les mélanger avec le CSV.

### 2.2 Correspondance ROME ↔ Formacode — dans `data/raw/archives/OpenData_FranceTravail.zip`

**Format**
- Fichier : `ROME/261014-ref-formacode-v14-rome-26m10-v62-pour-open-data.xlsx`.
- Il contient 2 feuilles : « Lisez-moi » et « ROME 26M10 - Formacode V14 ».

**Contenu**
- 5 958 lignes, couvrant 1 923 codes ROME et 1 220 Formacodes.
- Colonnes : Code ROME 26M10 V62, Libellé fiche ROME 26M10 V62, Code OGR ROME 26M10 V62, Code FORMACODE V14, Libellé FORMACODE V14.

**Version**
- Formacode V14 et ROME v62, date de mise à disposition le 19/10/2026.
- Les codes ROME sont identiques entre v62 et v63 : aucun écart dans un sens ou dans l'autre.

**Limites**
- Il n'y a pas de hiérarchie Formacode : on n'a que des libellés.
- Sur les 83 Formacodes utilisés dans `formations_pilote.csv`, seuls 52 figurent dans cette table.
- Les Excel France Travail ne s'ouvrent qu'en lecture seule (`read_only=True`) suivie de `reset_dimensions()`.

### 2.3 BMO 2026 — `data/raw/bmo/Base-open-data-BMO-2026.xlsx`

**Format**
- Feuilles : « Description_des_variables » et « BMO_2026_open_data ».
- 53 786 lignes, 15 colonnes : annee, Code métier BMO, Nom métier BMO, Famille_met, Lbl_fam_met, REG, NOM_REG, Dept, NomDept, BE26, NOMBE26, clpe, met, xmet, smet.

**Contenu**
- `met` = projets de recrutement, `xmet` = projets jugés difficiles, `smet` = projets saisonniers. L'unité est un nombre de projets.
- Les valeurs sont stockées en texte.
- `*` signifie valeur masquée, jamais zéro. Nombre de `*` :
  - `met` : 13 039 ;
  - `xmet` : 26 130 ;
  - `smet` : 39 908.

**Codes**
- Les 217 codes métier BMO sont tous des codes **FAP-2021 de niveau 228** (par exemple L0X60, M2X90). Sur les 228 codes de ce niveau, 11 sont absents du BMO.
- La description parle de « BE25 / NOMBE25 », mais les colonnes s'appellent BE26 / NOMBE26.

**Territoires**
- 18 régions, 101 départements, 406 bassins, 362 CLPE (`clpe` est vide sur 100 lignes).
- 19 bassins couvrent plusieurs départements.
- Le grain réel d'une ligne est : FAP × bassin × département × CLPE.
- Les codes région et département correspondent tous à l'API Géo.

**Limites**
- La date de publication et la licence ne figurent pas dans le fichier : à confirmer.
- L'année 2026 est déclarative (intentions d'embauche).

### 2.4 Offre de formation — `data/raw/formations/formations_pilote.csv`

**Format**
- CSV séparé par `;`, encodé en UTF-8 avec BOM.
- 4 707 lignes, 47 colonnes.

**Colonnes réelles**
- Identification : date_extract, nom_of, siret, numero_formation, intitule_formation.
- Lieu : nom_departement, nom_region, code_departement, code_region, coderegion_export.
- Certification : type_referentiel, code_inventaire, code_rncp, intitule_certification, libelle_niveau_sortie_formation, code_certifinfo.
- Formacodes : code_formacode_1 à 5, libelle_code_formacode_principal.
- Métiers : code_rome_1 à 5.
- Spécialités : libelle_nsf_1 à 3, code_nsf_1 à 3.
- Textes : points_forts, objectif_formation, contenu_formation, resultats_attendus_formation.
- Sessions : nb_action, nb_session_active, nb_session_a_distance.
- Durée : nombre_heures_total_min, nombre_heures_total_max, nombre_heures_total_mean.
- Coût : frais_ttc_tot_min, frais_ttc_tot_max, frais_ttc_tot_mean.
- Autre : nbaction_nbheures.

**Période et unités**
- Extraction du 14/12/2026 ; uniquement des certifications RNCP.
- Durée en heures. Frais en euros TTC ; à confirmer s'il s'agit d'un total par parcours.

**Clé**
- `numero_formation` n'est pas unique : il y a 3 322 valeurs pour 4 707 lignes.
- Le couple (numero_formation, code_departement) est unique.

**Limites**
- Aucune formation pour M1419, M1405 et M1811 : les 3 métiers data n'ont aucune ligne.
- Pour les 5 autres métiers pilotes, M1607 n'apparaît jamais au rang 1, mais il est présent dans 664 lignes, tous rangs confondus.
- 1 170 lignes n'ont ni département ni région ; 1 141 d'entre elles ont des sessions à distance.
- 2 129 lignes, soit 45 %, ont une durée de 0 heure : c'est sans doute une durée inconnue, à confirmer.
- Tous les frais sont supérieurs à 0.

### 2.5 Nomenclature FAP-2021 — `data/raw/fap/dares_nomenclature_fap2021.csv`

- CSV séparé par `;`, encodé en UTF-8 avec BOM.
- 341 lignes, 8 colonnes : Code FAP 22, Intitulé FAP 22, Code FAP 86, Intitulé FAP 86, Code FAP 228, Intitulé FAP 228, Code FAP 341, Intitulé FAP 341.
- On compte bien 22, 86, 228 et 341 codes distincts.
- Quand une famille n'est pas subdivisée, le code 341 est égal au code 228 (par exemple B0X30).
- **Aucun code ROME.**

### 2.6 Descriptif FAP-2021 — `data/raw/fap/Dares_Descriptif_nomenclature_FAP2021_v20260330.pdf`

**Ce que contient le document**
- PDF de 79 pages. Il contient la table « FAP / libellés PCS / ROME / qualification » : domaine L aux pages 43 à 48, domaine M aux pages 49 à 51.
- Les codes ROME y sont **en version V3** : le document le dit à sa page 1.
- Un même ROME peut aller dans plusieurs FAP selon la qualification.

**Codes de qualification**

| Code | Qualification |
|---|---|
| Q_0123456 | employés, ouvriers, indépendants ou non précisé |
| Q_78 | techniciens, agents de maîtrise |
| Q_9 | ingénieurs, cadres |

**Limites**
- Ce PDF n'est pas une table de passage en fichier.
- Les codes ROME 4.0 récents (M1419, M1405, M1811) n'y figurent pas.

### 2.7 Dares, portraits des métiers — `data/raw/dares_metiers/utile/` (5 fichiers)

**Format commun**
- Une feuille « Sheet 1 » par fichier.
- Les codes FAP mélangent les 4 niveaux : 22, 86, 228 et 341.
- Les fichiers ne contiennent ni date de publication ni licence : à confirmer (« juillet 2026 » d'après la consigne).

| Fichier | Lignes | Colonnes réelles | Période | Unité et remarques |
|---|---|---|---|---|
| Salaire mensuel net médian | 597 | Code FAP, Libellé, Année, Salaire médian | « 2003-2005 » et « 2023-2025 » (texte) | **€ net par mois.** 310 codes en 2023-2025, dont 151 sur 228 au niveau 228. Absents en 2023-2025 : L0X60c, L3X80c, L3X80d, L4X82. Champ couvert (salariés, temps complet ?) à confirmer. |
| Salaire mensuel net (tranches) | 1 529 | Code FAP, Libellé, Salaire, Période, Pourcentage, Effectif | 2023-2025 | 5 tranches, de « Moins de 1 500 € » à « 3 000 € ou plus ». Part en 0-1. |
| Effectifs de 2004 à 2024 | 10 380 | Année, Code FAP, Libellé, Effectif | 2004 à 2024 | Personnes en emploi, arrondies à la centaine. Source probable : recensement (EAR) d'après la note méthodologique, à confirmer. |
| Répartition départementale | 50 610 | Code département, Département, Code FAP, Libellé, Année, Pourcentage, Pourcentage, Effectif | 2022 | **Deux colonnes portent le même nom « Pourcentage ».** D'après les valeurs, la 1re serait la part du département dans l'emploi national du métier et la 2e la part du métier dans l'emploi du département : à confirmer. 100 départements. 100 lignes sans code FAP (totaux ?). |
| Répartition régionale | 8 629 | Code région, Région, Code FAP, Libellé, Année, Pourcentage, Pourcentage, Effectif | 2022 | Même remarque sur les deux colonnes. Le code région est un nombre (1 au lieu de « 01 ») : il faut le compléter par un zéro. 17 régions, Mayotte absente (à confirmer). |

Lecture technique : `load_workbook(..., read_only=True, data_only=True)` puis `ws.reset_dimensions()`. Ces 5 fichiers se lisent bien de cette façon.

### 2.8 Indice LIFT — `data/raw/lift/lift_metiers_exposes.zip`

**Provenance**
- Le zip contient 12 fichiers.
- `SOURCE.txt` indique : HEC Paris, CC BY 4.0, dépôt `heclift/website`, commit 71810aee du 2026-12-15.

**Fichier utile : `rome_metiers.csv`**
- Encodage UTF-8, séparateur `,`, 1 584 lignes.
- Colonnes : rome, intitule, domaine, n_savoir_faire, s, rang_pct, voie, fiche_parente.
- `rang_pct` va de 0,03 à 99,97. C'est un **rang d'exposition théorique à l'IA** parmi les fiches ROME, pas un risque de perte d'emploi.

**Couverture**
- Les 1 584 codes LIFT existent tous en v63.
- 339 codes v63 n'ont pas de rang LIFT ; tous ont une fiche parente qui en a un.
- La colonne `voie` vaut : migration (892), code_v3 (529), fiche_parente (163).

**Rang des 8 métiers pilotes**

| Code | Rang LIFT (`rang_pct`) |
|---|---|
| M1607 | 99,7 |
| M1608 | 99,5 |
| M1609 | 86,0 |
| M1501 | 95,7 |
| M1502 | 57,4 |
| M1419 | 96,2 |
| M1405 | 87,5 |
| M1811 | 84,2 |

**Limites**
- Les intitulés suivent d'anciens libellés ROME : M1607 s'appelle « Secrétaire » chez LIFT, « Assistant administratif » en v63.
- `fap.csv` utilise la **FAP-2009** (codes en « Z ») : à ne pas mélanger avec la FAP-2021.
- Les fichiers `embauches_*` et `quintiles_profil` contiennent l'âge et le sexe : ils ne sont pas utilisés.

### 2.9 Mots-clés de CV — `data/raw/mots_cles_cv/`

**`mots-cles-cv-par-metier.csv`**
- UTF-8, séparateur `,`, 47 769 lignes, 1 912 codes ROME.
- Colonnes : code_rome, metier, mot_cle, type, sources, coeur_de_metier.
- `type` vaut : Compétence métier, Certification ou diplôme, Savoir-être, Méthode ou norme, Outil ou logiciel, Langage ou technologie, Langue.
- `coeur_de_metier` vaut : oui (2 559), non (43 911), vide (1 299).

**`mots-cles-cv.csv`**
- 14 137 lignes.
- Colonnes : mot_cle, type, sources, nb_metiers_rome, variantes, libelles_rome.

**Limites**
- La colonne `sources` cite « ROME », « Offres JobAlign » et « Guides JobAlign » : le producteur exact, la licence et la version ROME utilisée sont à confirmer.

### 2.10 API Géo — `data/raw/geo/`

| Fichier | Lignes | Champs |
|---|---|---|
| `regions.json` | 18 | nom, code |
| `departements.json` | 101 | nom, code, codeRegion |
| `communes.json` | 34 969 | nom, code, codesPostaux, codeDepartement, codeRegion, population |

- Les codes sont en texte (« 01 », « 2A », « 971 »).
- Tous les codes région et département du BMO et des formations y figurent.
- Limite : il n'y a **aucun lien commune → bassin d'emploi BMO**.

### 2.11 Fichiers manuels — `data/manuel/`

**`salaires.csv`**
- 8 lignes, une par métier pilote.
- Colonnes : code_rome, metier, territoire, salaire_min, salaire_max, salaire_median, periode, url, date_consultation.
- **Aucune valeur saisie** : seuls l'URL Data Emploi et le territoire « France » sont remplis.
- Ce sont des salaires **BRUTS** proposés dans les offres. Ils ne se mélangent jamais avec le net Dares.

**`metier_fap.csv`**
- 15 lignes, 2 FAP candidates par métier (une seule pour M1609).
- Colonnes : code_rome, libelle_rome, code_fap, libelle_fap, statut, justification.
- Statut : toutes les lignes sont « a_valider ». La vérification ligne par ligne est au § 3.

---

## 3. Vérification de `metier_fap.csv` (proposition, le fichier n'est pas modifié)

**Ce que dit le PDF descriptif FAP-2021** (ROME V3, niveau 341, ramené au niveau 228 du BMO) :

| Métier ROME | Employés (Q_0123456) | Techniciens et agents de maîtrise (Q_78) | Cadres (Q_9) | Pages |
|---|---|---|---|---|
| M1607 | L0X60a → **L0X60** | L3X80b → **L3X80** | **L5X90** | 43, 44, 47 |
| M1608 | L0X60c → **L0X60** | L3X80c → **L3X80** | **L5X90** | 43, 44, 47 |
| M1609 | L0X60d → **L0X60** | L3X80d → **L3X80** | **L5X90** | 43, 45, 47 |
| M1501 | **L2X61** | L4X80a → **L4X80** | **L5X92** | 44, 45, 48 |
| M1502 | **L2X61** | L4X80a → **L4X80** | **L5X92** | 44, 45, 48 |
| M1403, parent de M1419 et M1405 | **L4X82** (qualifications 0 à 8) | **L4X82** | **L5X93** | 46, 48 |
| M1802, parent de M1811 | **M2X93** (toutes qualifications) | **M2X93** | **M2X93** | 51 |
| M1805, pour mémoire (études et développement informatique) | **M1X80** (qualifications 0 à 8) | **M1X80** | **M2X90** | 49, 50 |

**Verdict pour chaque ligne du fichier**

| # | Ligne de `metier_fap.csv` | Verdict | Preuve |
|---|---|---|---|
| 1 | M1607 → L2X61 | **infirmé** | Le PDF ne range pas M1607 en L2X61 (p. 43, 44, 47) |
| 2 | M1607 → L0X60 | **confirmé** (employés) | L0X60a, p. 43 |
| 3 | M1608 → L1X60 | **infirmé** | M1608 va en L0X60c, L3X80c ou L5X90, pas en L1X60 (p. 43) |
| 4 | M1608 → L0X60 | **confirmé** (employés) | L0X60c, p. 43 |
| 5 | M1609 → L0X60 | **confirmé** (employés) | L0X60d, p. 43 |
| 6 | M1501 → L4X80 | **confirmé** (techniciens, agents de maîtrise) | L4X80a, p. 45 |
| 7 | M1501 → L2X61 | **confirmé** (employés) | p. 44 |
| 8 | M1502 → L5X92 | **confirmé** (cadres seulement) | p. 48. Mais `emploi_cadre` = N dans le ROME v63 |
| 9 | M1502 → L4X80 | **confirmé** (techniciens, agents de maîtrise) | L4X80a, p. 45 |
| 10 | M1419 → L5X93 | **confirmé indirectement** | Code absent du PDF. Parent ROME M1403, avec `emploi_cadre` = O → L5X93 (p. 48) |
| 11 | M1419 → M2X90 | **infirmé indirectement** | Le parent M1403 ne mène pas à M2X90 |
| 12 | M1405 → M2X90 | **infirmé indirectement** | Même parent M1403 (p. 46, 48) |
| 13 | M1405 → L5X93 | **confirmé indirectement** | Parent M1403, cadre → L5X93 (p. 48) |
| 14 | M1811 → M2X90 | **infirmé indirectement** | Le parent M1802 mène à M2X93 |
| 15 | M1811 → M2X93 | **confirmé indirectement** | Parent M1802 → M2X93, toutes qualifications (p. 51) |

**Candidats que le fichier ne propose pas**
- L3X80 (secrétaires de direction) pour M1607, M1608 et M1609 au niveau technicien.
- L5X90 pour les mêmes métiers au niveau cadre.

« Indirectement » veut dire : par la fiche parente du ROME v63, puisque le code récent n'est pas dans le PDF. C'est une règle à valider (voir § 5).

---

## 4. Schéma des jointures

```
                         Formacode V14
                              │ (table ROME↔Formacode, en v62)
 FORMATION ──code_rome_1..5──►│
   │  └─code_formacode_1..5───┘
   │
   │ code_region / code_departement
   ▼
 REGION ◄─codeRegion── DEPARTEMENT ◄─codeDepartement── COMMUNE   (API Géo)
   ▲                       ▲
   │ REG                   │ Dept          (aucun lien commune → bassin)
   └──── BASSIN BMO (BE26) ┘
              ▲
              │ bassin × département × CLPE
        DEMANDE_LOCALE (BMO 2026) ──Code métier BMO = FAP-2021 niveau 228──┐
                                                                            │
 FAMILLE_FAP 22 → 86 → 228 → 341  (Dares nomenclature) ◄────────────────────┤
              ▲                                                             │
              │ code FAP (niveaux mélangés)                                 │
        SALAIRE NET Dares, EFFECTIFS, RÉPARTITION dép./rég.                 │
                                                                            │
 METIER (code ROME v63) ──METIER_FAP (validé, par qualification)────────────┘
   │  ├─ code OGR ── APPELLATION
   │  ├─ code OGR ── COMPETENCE ── MACRO_COMPETENCE ── objectif (arborescence)
   │  ├─ code_rome_cible ── PASSERELLE (ordre 1..20)
   │  ├─ code_rome_parent ── METIER (fiche parente)
   │  ├─ rome ── EXPOSITION_IA (LIFT, 1 584 fiches ; sinon fiche parente ?)
   │  ├─ code_rome ── MOTS_CLES_CV
   │  └─ code_rome ── SALAIRE BRUT offres (data/manuel/salaires.csv, vide)
```

**Formats des codes**

| Code | Format |
|---|---|
| ROME | 1 lettre + 4 chiffres (`M1607`) |
| OGR | entier, à stocker en texte |
| FAP-2021 | `L0X60` au niveau 228, `L0X60a` au niveau 341 |
| Formacode | 5 chiffres, en texte |
| Région INSEE | 2 caractères (`01`, `11`, `84`) ; dans les fichiers Dares, nombre sans zéro devant |
| Département | `01`, `2A`, `971` |
| Bassin BMO | entier BE26, à stocker en texte |

---

## 5. Ce qui manque

1. **Table de passage ROME → FAP-2021 de la Dares (fichier)**
   - Elle est introuvable dans Téléchargements et dans le dépôt.
   - Seul le PDF descriptif contient la correspondance, et elle est en ROME V3.
2. **Lien commune → bassin d'emploi BMO**
   - Sans lui, on ne peut pas placer l'utilisateur dans un bassin à partir de sa commune.
   - Seuls le département et la région sont possibles.
3. **Formations pour les 3 métiers data** (M1419, M1405, M1811) : 0 ligne dans `formations_pilote.csv`.
4. **Salaires bruts des offres** : `salaires.csv` est vide.
5. **Référentiel Formacode V14 complet** (libellés et hiérarchie) : 31 des 83 Formacodes des formations n'ont pas de libellé dans la table ROME ↔ Formacode.
6. **Salaire net médian Dares 2023-2025** absent pour L0X60c, L3X80c, L3X80d et L4X82 : il faut remonter au niveau 228.
7. **Licences à confirmer** : BMO, Formacode, Caisse des Dépôts, Dares, mots-clés de CV, API Géo.
   - Seules deux licences sont vérifiées dans un fichier : ROME (Licence Ouverte ROME) et LIFT (CC BY 4.0).
8. **Dates de publication à confirmer** : Dares portraits (juillet 2026 ?) et BMO 2026.

## 6. Questions à trancher

1. **Choix de la FAP selon la qualification.** Un même ROME a 2 ou 3 FAP. Deux possibilités :
   - garder les trois avec la qualification ;
   - n'en garder qu'une seule par défaut, dans ce cas laquelle ?
2. **Règle de la fiche parente.** Pour les codes ROME 4.0 absents du PDF FAP (métiers data) et de LIFT (339 fiches), peut-on reprendre la valeur de la fiche parente ?
3. **M1502, statut cadre.** Le ROME dit non-cadre, alors que L5X92 est réservé aux cadres. Garder L5X92 ?
4. **Niveau FAP pour le salaire.** Faut-il le prendre au niveau 228, pour suivre le BMO, ou au niveau 341 quand il existe, avec repli sur le niveau 228 ?
5. **Formations sans département** (à distance, 1 170 lignes). Faut-il les compter dans toutes les régions ?
6. **Durée de 0 heure** (2 129 formations). Faut-il la traiter comme une durée inconnue ?
7. **Formations : rang du code ROME.** Compter tous les rangs (1 à 5), ou seulement le rang 1 ?
8. **Fichiers Dares « Effectifs » et « Répartition ».** Servent-ils vraiment au score de demande locale, ou seulement au contexte affiché ?
9. **Colonnes « Pourcentage » en double.** Faut-il accepter le sens déduit des valeurs ?
10. **Salaire brut des offres.** Le garder, sachant qu'il n'est jamais mélangé au net Dares et qu'il est affiché à part ? Ou l'abandonner tant que le relevé est vide ?
