# Conception de la base de données TriVoie (version simple)

Version du 19/12/2026. Elle remplace la version détaillée du 18/12/2026.

Ce document décrit la conception. Elle est implémentée dans `src/trivoie/schema.sql` et `src/trivoie/importer.py` (branche `feature/base-simple`) ; les écarts constatés à l'implémentation sont listés dans `docs/base_de_donnees.md`.

Il s'appuie sur l'inventaire `docs/sources_de_donnees.md` et sur les décisions validées le 18/12/2026.

---

## 1. Le besoin en bref

TriVoie compare 3 voies pour une personne : **rester**, **métier proche** ou **reconversion**.

Chaque voie reçoit une note de 0 à 100 sur 5 critères :

| Critère | Source |
|---|---|
| Compétences | ROME 4.0 v63 |
| Formation | Mon Compte Formation |
| Demande locale | BMO 2026 |
| Salaire | Dares, net, 2023-2025 |
| Exposition à l'IA | LIFT |

**Score global** : la personne donne une priorité de 0 à 5 à chaque critère.
- Score = Σ (priorité × note) / Σ priorités.
- Un critère sans donnée est retiré du calcul et signalé à l'écran. Il ne compte jamais comme 0.

**Chaque chiffre affiché cite sa source** (nom, version, date, licence, lien). Toute table qui porte un chiffre a donc un `source_id`.

### Principes de simplicité

1. **Les replis sont calculés à l'import.** Le repli par fiche parente ou par Formacode est résolu une seule fois, quand on charge les données.
   - Le résultat est stocké avec une colonne `methode` : `directe`, `fiche_parente` ou `formacode`.
   - Cette colonne est affichée à l'utilisateur.
   - L'application ne fait ensuite que des jointures simples.
2. **Les comptes sont à part, dans le schéma `compte`.**
   - Décision révisée : l'équipe a choisi d'ajouter les comptes utilisateurs (module B).
   - Ils sont dans un schéma séparé, car l'import recrée le schéma `trivoie` à chaque fois.
   - On garde le minimum : e-mail, nom facultatif, mot de passe chiffré, dates. Voir [comptes.md](comptes.md).
   - Le stockage de CV n'est pas encore fait.
3. **Une seule table pour les compétences**, macro-compétences comprises.
   - Les savoirs ne sont pas stockés : ils n'entrent pas dans le score.
4. **L'exposition à l'IA est dans `metier`**, car il n'y a qu'une valeur par métier.
5. **Aucune donnée sensible** : ni âge, ni sexe, ni origine, ni handicap.

---

## 2. MCD

```mermaid
erDiagram
    SOURCE ||--o{ JOURNAL_IMPORT : trace

    METIER |o--o{ METIER : "fiche parente"
    METIER ||--o{ METIER_COMPETENCE : requiert
    COMPETENCE ||--o{ METIER_COMPETENCE : ""
    COMPETENCE |o--o{ COMPETENCE : "macro-competence"
    METIER ||--o{ PASSERELLE : depart
    METIER ||--o{ PASSERELLE : cible

    FAP |o--o{ FAP : "parent (22>86>228>341)"
    METIER ||--o{ METIER_FAP : ""
    FAP ||--o{ METIER_FAP : ""

    REGION ||--|{ DEPARTEMENT : contient
    DEPARTEMENT ||--|{ COMMUNE : contient
    REGION ||--|{ BASSIN_EMPLOI : contient

    FAP ||--o{ DEMANDE_LOCALE : ""
    DEPARTEMENT ||--o{ DEMANDE_LOCALE : ""
    BASSIN_EMPLOI ||--o{ DEMANDE_LOCALE : ""

    FAP |o--o{ SALAIRE : "net (Dares)"
    METIER |o--o{ SALAIRE : "brut (offres)"

    FORMATION ||--|{ FORMATION_METIER : "rang 1-5"
    METIER ||--o{ FORMATION_METIER : ""
    DEPARTEMENT |o--o{ FORMATION : lieu

    METIER ||--o{ MOT_CLE_METIER : ""
```

**Règles de gestion**
- Une compétence a **une seule** macro-compétence. C'est vérifié en v63 sur les 19 582 compétences.
- Une ligne BMO correspond à FAP × bassin × département × CLPE.
  - Un bassin appartient à une région.
  - 19 bassins couvrent plusieurs départements.
  - Pour cette raison, `demande_locale` garde le département **et** le bassin.
- Un salaire est **soit** net par FAP (Dares), **soit** brut par ROME (offres). Jamais les deux.

---

## 3. MLD (PostgreSQL, schéma `trivoie`)

Conventions :
- les codes sont en `text` ;
- les effectifs sont en `integer` ;
- les montants sont en `numeric` ;
- `source_id` est toujours `text NOT NULL REFERENCES source`.

Abréviations : PK = clé primaire, FK = clé étrangère, NN = NOT NULL, UQ = UNIQUE.

### 3.1 Traçabilité

| Table | Colonnes | Contraintes |
|---|---|---|
| `source` | source_id, nom, producteur, version, date_publication, date_telechargement, licence, licence_statut, url, fichier | PK source_id. licence_statut CHECK IN ('verifiee','a_confirmer') |
| `journal_import` | id, execute_le, etape, source_id, lignes_lues, lignes_chargees, lignes_ecartees, raison | PK id. CHECK chargees + ecartees ≤ lues |

### 3.2 Métiers et compétences (ROME v63)

**`metier`**
- Colonnes :
  - code_rome, libelle, code_domaine, libelle_domaine ;
  - code_rome_parent, emploi_cadre (NULL si non renseigné), pilote ;
  - rang_ia_pct, ia_methode, ia_code_rome_origine, ia_source_id ;
  - source_id.
- Contraintes :
  - PK code_rome, CHECK `^[A-N][0-9]{4}$`.
  - code_rome_parent NN FK metier.
  - rang_ia_pct CHECK 0 à 100.
  - ia_methode CHECK IN ('directe','fiche_parente').
  - ia_source_id FK source.

**`competence`**
- Colonnes : code_ogr, libelle, type, code_ogr_macro, code_objectif, objectif, source_id.
- Contraintes :
  - PK code_ogr.
  - type CHECK IN ('competence','macro').
  - code_ogr_macro FK competence. Il est NN si type = 'competence' et NULL si type = 'macro'.
  - code_objectif NN.

**`metier_competence`**
- Colonnes : code_rome, code_ogr, principale, source_id.
- Contraintes : PK (code_rome, code_ogr). principale boolean NN (vrai si `coeur_metier` = 'Principale').
- Index : code_ogr.

**`passerelle`**
- Colonnes : code_rome, code_rome_cible, ordre, source_id.
- Contraintes : PK (code_rome, code_rome_cible). ordre CHECK 1 à 20. CHECK code_rome ≠ cible.

### 3.3 FAP et lien ROME → FAP

**`fap`**
- Colonnes : code_fap, libelle, niveau, code_parent, source_id.
- Contraintes :
  - PK code_fap.
  - niveau CHECK IN (22, 86, 228, 341).
  - code_parent FK fap, NULL seulement au niveau 22.
- Volume : 515 codes. Un code 341 identique à son code 228 n'est stocké qu'une fois.

**`metier_fap`**
- Colonnes : code_rome, code_fap, qualification, statut, methode, par_defaut, justification, reference, source_id.
- Contraintes :
  - PK (code_rome, code_fap, qualification).
  - qualification CHECK IN ('employe','technicien','cadre','toutes').
  - statut CHECK IN ('a_valider','confirme','confirme_indirect','infirme').
  - methode CHECK IN ('directe','fiche_parente').
  - UQ partielle (code_rome) WHERE par_defaut : un seul lien par défaut par métier.

### 3.4 Découpage administratif

Le référentiel vient de l'API Géo. Les bassins d'emploi viennent du BMO.

**`region`**
- Colonnes : code_region, libelle, source_id.
- Contraintes : PK code_region, CHECK `^[0-9]{2}$`.
- Volume : 18 régions.

**`departement`**
- Colonnes : code_departement, libelle, code_region, source_id.
- Contraintes : PK code_departement (`01`, `2A`, `971`). code_region NN FK region.
- Volume : 101 départements.

**`commune`**
- Colonnes : code_commune, libelle, code_departement, codes_postaux, population, source_id.
- Contraintes :
  - PK code_commune (code INSEE).
  - code_departement NN FK departement.
  - codes_postaux text[].
  - population integer ≥ 0.
- Index : code_departement, et GIN sur codes_postaux (recherche par code postal).
- Volume : 34 969 communes.

**`bassin_emploi`**
- Colonnes : code_bassin, libelle, code_region, millesime, source_id.
- Contraintes : PK code_bassin. code_region NN FK region. millesime = 'BE26'.
- Volume : 406 bassins.

Règles :
- **Département → région** : chaque département a exactement une région.
- **Commune → département → région** : la commune donne le département, qui donne la région.
- **Bassin → région** : un bassin peut couvrir plusieurs départements, donc il n'est rattaché qu'à sa région.
- **Commune → bassin** : il n'existe **aucun fichier** pour ce lien.
  - L'utilisateur saisit sa commune ou son code postal.
  - On en déduit son département et sa région.
  - La demande locale se calcule au département.
  - Les bassins de ce département sont affichés en détail.
- **Codes région de la Dares** : dans les fichiers Dares, le code région est un nombre (`1`). Il est complété à 2 caractères (`01`) à l'import.

### 3.5 Données chiffrées

**`demande_locale`**
- Colonnes :
  - id, annee, code_fap, code_departement, code_bassin, clpe ;
  - projets, projets_masque, difficiles, difficiles_masque, saisonniers, saisonniers_masque ;
  - source_id.
- Contraintes :
  - PK id.
  - code_fap FK fap (niveau 228).
  - code_departement FK departement ; code_bassin FK bassin_emploi.
  - CHECK `x_masque = (x IS NULL)` pour chaque mesure : `*` donne NULL, jamais 0.
  - CHECK difficiles ≤ projets et saisonniers ≤ projets.
  - UQ (annee, code_fap, code_bassin, code_departement, clpe).
- Index : (code_fap, code_departement).

**`salaire`**
- Colonnes : id, code_fap, niveau_fap, code_rome, nature, type, montant, periode, methode, source_id.
- Contraintes :
  - PK id.
  - Exactement un de code_fap et code_rome est rempli.
  - nature CHECK IN ('net','brut').
  - nature = 'net' ⇔ code_fap rempli.
  - type CHECK IN ('median','min','max').
  - montant > 0, en €/mois.
- Index : (code_fap, periode).

**`formation`**
- Colonnes :
  - id, numero_formation, intitule, organisme, code_rncp ;
  - code_departement, a_distance ;
  - heures, prix_ttc, date_extraction, source_id.
- Contraintes :
  - PK id.
  - code_departement FK departement, NULL si inconnu.
  - heures NULL quand la source donne 0.
  - prix_ttc > 0.
  - UQ (numero_formation, code_departement).

**`formation_metier`**
- Colonnes : formation_id, code_rome, rang, methode.
- Contraintes :
  - PK (formation_id, code_rome).
  - rang CHECK 1 à 5.
  - methode CHECK IN ('directe','formacode','fiche_parente').
- Index : (code_rome, rang).

**`mot_cle_metier`**
- Colonnes : code_rome, mot_cle, type, coeur_de_metier, source_id.
- Contraintes : PK (code_rome, mot_cle).
- Index : mot_cle.

**Total : 17 tables.**

| Groupe | Tables |
|---|---|
| Traçabilité | 2 |
| Métiers et compétences | 4 |
| FAP | 2 |
| Découpage administratif | 4 |
| Données chiffrées | 5 |

---

## 4. Lecture de chaque critère

**FAP retenue pour un métier**
- On prend `metier_fap` avec un statut 'confirme' ou 'confirme_indirect'.
- On choisit le lien de la qualification détectée dans le CV.
- À défaut, on prend le lien `par_defaut`.

**Compétences**
- Tables : `metier_competence` + `competence`, pour le métier cible, comparé aux compétences du profil.
- Poids : 2 si `principale`, 1 sinon.
- Valeur :
  - 1 si le même code ;
  - 0,5 si la même macro-compétence ;
  - 0,25 si le même objectif ;
  - 0 sinon.
- Note = 100 × Σ (poids × valeur) / Σ poids.

**Demande locale**
- Chemin : commune → `departement` → `metier_fap` (FAP retenue) → `demande_locale` (année 2026, département de la personne).
- On fait la somme des projets.
- Si une ligne est masquée, la somme est affichée comme un **minimum**.
- Note = rang percentile parmi les FAP du même département.

**Salaire**
- Chemin : `metier_fap` (FAP retenue) → `salaire` (nature 'net', type 'median', période 2023-2025).
- Code FAP : le code 341 s'il existe, sinon son parent 228.
- Le brut des offres est affiché à part et n'entre jamais dans la note.

**Formation**
- Chemin : `formation_metier` (rang 1) → `formation`.
- Filtre : département ou région de la personne, ou formation à distance.
- La `methode` est affichée.
- Voie « rester » : la note vaut 100.

**Exposition à l'IA**
- Source : `metier.rang_ia_pct`.
- Note = 100 − rang_ia_pct.
- L'écran indique « exposition théorique », et « via la fiche parente » si c'est le cas.

---

## 5. Écarts avec `src/trivoie/schema.sql` (15 tables)

| Table actuelle | Décision | Raison |
|---|---|---|
| `source` | modifier | Ajouter producteur, date_telechargement et licence_statut |
| `journal_import` | garder | Ajouter la date d'exécution |
| `metier` | modifier | Ajouter les colonnes d'exposition à l'IA |
| `appellation` | retirer | Pas utilisée dans le score. La recherche de métier passe par `mot_cle_metier` |
| `arborescence_competence` + `competence` | fusionner en `competence` | Une seule table, avec `type` et l'objectif. Supprime la clé étrangère circulaire |
| `metier_competence` | garder | Les savoirs ne sont plus chargés |
| `passerelle` | garder | Rien à changer |
| `metier_formacode` | retirer | Utilisée seulement à l'import, pour le repli |
| `territoire` | remplacer par `region`, `departement`, `commune`, `bassin_emploi` | Clés étrangères simples, et référentiel API Géo |
| `fap` | modifier | Toute la hiérarchie Dares, avec `niveau` et `code_parent` |
| `metier_fap` | modifier | Ajouter qualification, methode et par_defaut. Nouveaux statuts |
| `demande_locale` | modifier | Clés étrangères vers les nouvelles tables de territoire |
| `formation` | modifier | Grain réel : une formation par département. Le lien au métier va dans `formation_metier` |
| `indicateur` | remplacer par `salaire` et les colonnes IA de `metier` | Permet de séparer net et brut |
| — | ajouter `formation_metier`, `mot_cle_metier` | Nouvelles sources |

---

## 6. Ordre d'implémentation

Chaque étape se termine par un test.

1. `source` et `journal_import`.
   - Test : chaque source est présente.
2. Découpage administratif.
   - Test : 18 régions, 101 départements, 34 969 communes, 406 bassins.
   - Test : tous les codes du BMO et des formations sont trouvés.
3. `metier`, `competence`, `metier_competence`, `passerelle`.
   - Test : mêmes notes de proximité qu'aujourd'hui pour les 8 métiers pilotes.
4. `fap` et `metier_fap`.
   - Test : 515 codes FAP.
   - Test : un seul `par_defaut` par métier.
5. `demande_locale`.
   - Test : 53 786 lignes.
   - Test : 13 039, 26 130 et 39 908 valeurs masquées.
6. `salaire` (net Dares).
   - Test : repli 341 → 228 vérifié sur L0X60c → L0X60.
7. Colonnes IA de `metier`.
   - Test : 1 584 valeurs directes et 339 par fiche parente.
8. `formation` et `formation_metier`.
   - Test : 4 707 formations.
   - Test : 2 129 durées NULL.
9. `mot_cle_metier`.
   - Test : 1 912 codes ROME, tous présents dans `metier`.
10. Calcul de bout en bout pour le profil de démo.
    - Profil : M1607, en Île-de-France.
    - Test : 3 voies × 5 critères, chaque note avec sa source.

---

## 7. Corrections proposées pour `data/manuel/metier_fap.csv`

Le fichier n'est pas modifié. Les pages citées sont celles du descriptif FAP-2021.

**Liens à passer en « infirmé »**
- M1607 → L2X61 (p. 43, 44 et 47)
- M1608 → L1X60 (p. 43)
- M1419 → M2X90
- M1405 → M2X90
- M1811 → M2X90

**Liens proposés par défaut**

| Métier | FAP par défaut | Statut |
|---|---|---|
| M1607, M1608, M1609 | L0X60 | confirmé |
| M1501, M1502 | L4X80 | confirmé |
| M1419, M1405 | L5X93 | confirmé indirectement, via M1403 |
| M1811 | M2X93 | confirmé indirectement, via M1802 |

**Liens à ajouter**
- L3X80 et L5X90 pour M1607, M1608 et M1609.
- L5X92 pour M1501.
- L2X61 pour M1502.
- L4X82 pour M1419 et M1405.

---

## 8. Limites

- **Lien commune → bassin** : aucun fichier n'existe. La demande locale se calcule donc au département.
- **Formations des métiers data** : aucune formation pertinente dans l'extrait actuel.
  - Méthodes directe et Formacode : 0 formation pour M1419, M1405 et M1811.
  - Fiche parente : 3 formations pour M1419 et M1405 (des masters RH, sans rapport) et 0 pour M1811.
  - Il faudra une nouvelle extraction Mon Compte Formation.
- **Salaires bruts des offres** : `salaires.csv` est vide pour l'instant.
- **Licences à confirmer** : Dares, BMO, Mon Compte Formation, mots-clés de CV et API Géo.
