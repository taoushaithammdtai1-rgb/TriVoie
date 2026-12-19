-- Schéma de la base TriVoie (PostgreSQL 18), version simple.
-- Référence : docs/conception_base_de_donnees.md.
-- Toutes les tables vivent dans le schéma "trivoie". L'import (importer.py) supprime
-- et recrée ce schéma, et lui seul, dans une transaction unique.
-- Conventions : text pour les codes, integer pour les effectifs, numeric pour les
-- montants, date pour les dates, boolean pour les indicateurs.

CREATE SCHEMA trivoie;

-- ================================================================ 3.1 Traçabilité
CREATE TABLE trivoie.source (
    source_id           text PRIMARY KEY,
    nom                 text NOT NULL,
    producteur          text NOT NULL,
    version             text,
    date_publication    date,
    date_telechargement date,
    licence             text,             -- NULL tant qu'elle n'est pas confirmée
    licence_statut      text NOT NULL CHECK (licence_statut IN ('verifiee', 'a_confirmer')),
    url                 text,
    fichier             text NOT NULL,
    CHECK (licence_statut = 'a_confirmer' OR licence IS NOT NULL)
);

-- Bilan de chaque étape d'import : aucune ligne n'est écartée en silence.
CREATE TABLE trivoie.journal_import (
    id              integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    execute_le      timestamptz NOT NULL DEFAULT now(),
    etape           text    NOT NULL,
    source_id       text    NOT NULL REFERENCES trivoie.source,
    lignes_lues     integer NOT NULL CHECK (lignes_lues >= 0),
    lignes_chargees integer NOT NULL CHECK (lignes_chargees >= 0),
    lignes_ecartees integer NOT NULL CHECK (lignes_ecartees >= 0),
    raison          text,
    CHECK (lignes_chargees + lignes_ecartees <= lignes_lues)
);

-- ================================================================ 3.4 Découpage administratif
-- Référentiel API Géo ; bassins d'emploi du BMO. Aucun lien commune -> bassin n'existe.
CREATE TABLE trivoie.region (
    code_region text PRIMARY KEY CHECK (code_region ~ '^[0-9]{2}$'),
    libelle     text NOT NULL,
    source_id   text NOT NULL REFERENCES trivoie.source
);

CREATE TABLE trivoie.departement (
    code_departement text PRIMARY KEY CHECK (code_departement ~ '^([0-9]{2}|2A|2B|97[0-9])$'),
    libelle          text NOT NULL,
    code_region      text NOT NULL REFERENCES trivoie.region,
    source_id        text NOT NULL REFERENCES trivoie.source
);
CREATE INDEX ON trivoie.departement (code_region);

CREATE TABLE trivoie.commune (
    code_commune     text PRIMARY KEY,               -- code INSEE
    libelle          text NOT NULL,
    code_departement text NOT NULL REFERENCES trivoie.departement,
    codes_postaux    text[] NOT NULL,
    population       integer CHECK (population >= 0), -- NULL si absente de l'API Géo
    source_id        text NOT NULL REFERENCES trivoie.source
);
CREATE INDEX ON trivoie.commune (code_departement);
CREATE INDEX ON trivoie.commune USING gin (codes_postaux);

-- Un bassin peut couvrir plusieurs départements : il n'est rattaché qu'à sa région.
CREATE TABLE trivoie.bassin_emploi (
    code_bassin text PRIMARY KEY,
    libelle     text NOT NULL,
    code_region text NOT NULL REFERENCES trivoie.region,
    millesime   text NOT NULL CHECK (millesime = 'BE26'),
    source_id   text NOT NULL REFERENCES trivoie.source
);
CREATE INDEX ON trivoie.bassin_emploi (code_region);

-- ================================================================ 3.2 Métiers et compétences (ROME v63)
CREATE TABLE trivoie.metier (
    code_rome        text PRIMARY KEY CHECK (code_rome ~ '^[A-N][0-9]{4}$'),
    libelle          text NOT NULL,
    code_domaine     text NOT NULL,     -- domaine professionnel (ex. M16)
    libelle_domaine  text NOT NULL,
    code_rome_parent text NOT NULL REFERENCES trivoie.metier (code_rome),
    emploi_cadre     boolean,           -- NULL si non renseigné dans le ROME
    pilote           boolean NOT NULL DEFAULT false,
    -- Exposition théorique à l'IA (LIFT) : rang percentile parmi les fiches ROME.
    -- Fiche absente de LIFT : valeur de la fiche parente (ia_methode 'fiche_parente').
    rang_ia_pct          numeric CHECK (rang_ia_pct BETWEEN 0 AND 100),
    ia_methode           text CHECK (ia_methode IN ('directe', 'fiche_parente')),
    ia_code_rome_origine text REFERENCES trivoie.metier (code_rome),
    ia_source_id         text REFERENCES trivoie.source,
    source_id        text NOT NULL REFERENCES trivoie.source,
    CHECK (num_nulls(rang_ia_pct, ia_methode, ia_code_rome_origine, ia_source_id) IN (0, 4)),
    CHECK ((ia_methode = 'directe') = (ia_code_rome_origine = code_rome))
);
CREATE INDEX ON trivoie.metier (code_rome_parent);

-- Une seule table pour les compétences et les macro-compétences (savoirs non chargés).
-- Une compétence a exactement une macro-compétence ; une macro-compétence n'en a pas.
CREATE TABLE trivoie.competence (
    code_ogr       text PRIMARY KEY,
    libelle        text NOT NULL,
    type           text NOT NULL CHECK (type IN ('competence', 'macro')),
    code_ogr_macro text REFERENCES trivoie.competence (code_ogr),
    code_objectif  text NOT NULL,
    objectif       text NOT NULL,
    source_id      text NOT NULL REFERENCES trivoie.source,
    CHECK ((type = 'competence') = (code_ogr_macro IS NOT NULL))
);
CREATE INDEX ON trivoie.competence (code_ogr_macro);
CREATE INDEX ON trivoie.competence (code_objectif);

CREATE TABLE trivoie.metier_competence (
    code_rome  text    NOT NULL REFERENCES trivoie.metier,
    code_ogr   text    NOT NULL REFERENCES trivoie.competence,
    principale boolean NOT NULL,       -- vrai si coeur_metier = 'Principale'
    source_id  text    NOT NULL REFERENCES trivoie.source,
    PRIMARY KEY (code_rome, code_ogr)
);
CREATE INDEX ON trivoie.metier_competence (code_ogr);

CREATE TABLE trivoie.passerelle (
    code_rome       text    NOT NULL REFERENCES trivoie.metier,
    code_rome_cible text    NOT NULL REFERENCES trivoie.metier (code_rome),
    ordre           integer NOT NULL CHECK (ordre BETWEEN 1 AND 20),
    source_id       text    NOT NULL REFERENCES trivoie.source,
    PRIMARY KEY (code_rome, code_rome_cible),
    CHECK (code_rome <> code_rome_cible)
);
CREATE INDEX ON trivoie.passerelle (code_rome_cible);

-- Éléments d'un métier avec leur macro-compétence et leur objectif.
-- Une macro-compétence est sa propre macro.
CREATE VIEW trivoie.v_element_metier AS
SELECT mc.code_rome, mc.code_ogr, mc.principale, c.type,
       COALESCE(c.code_ogr_macro, c.code_ogr) AS code_ogr_macro,
       c.code_objectif
FROM trivoie.metier_competence mc
JOIN trivoie.competence c USING (code_ogr);

-- ================================================================ 3.3 FAP et lien ROME -> FAP
-- Hiérarchie FAP-2021 de la Dares : 22 > 86 > 228 > 341.
-- Un code 341 identique à son code 228 n'est stocké qu'une fois (au niveau 228).
CREATE TABLE trivoie.fap (
    code_fap    text    PRIMARY KEY,
    libelle     text    NOT NULL,
    niveau      integer NOT NULL CHECK (niveau IN (22, 86, 228, 341)),
    code_parent text    REFERENCES trivoie.fap (code_fap),
    source_id   text    NOT NULL REFERENCES trivoie.source,
    CHECK ((niveau = 22) = (code_parent IS NULL))
);
CREATE INDEX ON trivoie.fap (code_parent);

-- Lien ROME -> FAP, par qualification (data/manuel/metier_fap_v2.csv).
-- Seuls les statuts 'confirme' et 'confirme_indirect' servent dans les calculs.
CREATE TABLE trivoie.metier_fap (
    code_rome     text    NOT NULL REFERENCES trivoie.metier,
    code_fap      text    NOT NULL REFERENCES trivoie.fap,
    qualification text    NOT NULL CHECK (qualification IN ('employe', 'technicien', 'cadre',
                                                            'toutes')),
    statut        text    NOT NULL CHECK (statut IN ('a_valider', 'confirme',
                                                     'confirme_indirect', 'infirme')),
    methode       text    NOT NULL CHECK (methode IN ('directe', 'fiche_parente')),
    par_defaut    boolean NOT NULL DEFAULT false,
    justification text    NOT NULL,
    reference     text    NOT NULL,
    source_id     text    NOT NULL REFERENCES trivoie.source,
    PRIMARY KEY (code_rome, code_fap, qualification),
    CHECK (NOT par_defaut OR statut IN ('confirme', 'confirme_indirect'))
);
CREATE INDEX ON trivoie.metier_fap (code_fap);
-- Un seul lien par défaut par métier.
CREATE UNIQUE INDEX metier_fap_un_par_defaut ON trivoie.metier_fap (code_rome) WHERE par_defaut;

-- ================================================================ 3.5 Données chiffrées
-- Une ligne BMO = un métier FAP (niveau 228) x bassin x département x CLPE.
-- "*" dans la source = valeur non diffusée : NULL + indicateur *_masque, jamais 0.
CREATE TABLE trivoie.demande_locale (
    id                 integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    annee              integer NOT NULL,
    code_fap           text    NOT NULL REFERENCES trivoie.fap,
    code_departement   text    NOT NULL REFERENCES trivoie.departement,
    code_bassin        text    NOT NULL REFERENCES trivoie.bassin_emploi,
    clpe               text,                          -- vide sur 100 lignes du BMO 2026
    projets            integer CHECK (projets >= 0),
    projets_masque     boolean NOT NULL,
    difficiles         integer CHECK (difficiles >= 0),
    difficiles_masque  boolean NOT NULL,
    saisonniers        integer CHECK (saisonniers >= 0),
    saisonniers_masque boolean NOT NULL,
    source_id          text    NOT NULL REFERENCES trivoie.source,
    UNIQUE NULLS NOT DISTINCT (annee, code_fap, code_bassin, code_departement, clpe),
    CHECK (projets_masque     = (projets IS NULL)),
    CHECK (difficiles_masque  = (difficiles IS NULL)),
    CHECK (saisonniers_masque = (saisonniers IS NULL)),
    CHECK (difficiles  IS NULL OR projets IS NULL OR difficiles  <= projets),
    CHECK (saisonniers IS NULL OR projets IS NULL OR saisonniers <= projets)
);
CREATE INDEX ON trivoie.demande_locale (code_fap, code_departement);
CREATE INDEX ON trivoie.demande_locale (code_departement);

-- Demande par FAP et département (la demande locale se calcule au département :
-- aucun fichier ne relie une commune à un bassin). Les sommes ignorent les valeurs
-- masquées : si projets_exact est faux, projets_min est un minimum.
CREATE VIEW trivoie.v_demande_fap_departement AS
SELECT annee, code_fap, code_departement,
       COALESCE(sum(projets), 0)     AS projets_min,
       COALESCE(sum(difficiles), 0)  AS difficiles_min,
       COALESCE(sum(saisonniers), 0) AS saisonniers_min,
       count(*)                      AS nb_lignes,
       count(DISTINCT code_bassin)   AS nb_bassins,
       count(*) FILTER (WHERE projets_masque) AS nb_lignes_projets_masquees,
       NOT bool_or(projets_masque)   AS projets_exact
FROM trivoie.demande_locale
GROUP BY annee, code_fap, code_departement;

-- Note de demande : rang percentile (0-100) d'une FAP parmi les FAP du même département.
CREATE VIEW trivoie.v_note_demande AS
SELECT d.*,
       round((100 * percent_rank() OVER (PARTITION BY annee, code_departement
                                         ORDER BY projets_min))::numeric, 1) AS note
FROM trivoie.v_demande_fap_departement d;

-- Un salaire est soit net par FAP (Dares), soit brut par ROME (offres). Jamais les deux.
-- Net Dares : période 2023-2025 seulement, en euros par mois. Repli 341 -> 228 calculé à
-- l'import : code_fap est le code demandé, niveau_fap le niveau dont vient le montant.
CREATE TABLE trivoie.salaire (
    id         integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    code_fap   text    REFERENCES trivoie.fap,
    niveau_fap integer CHECK (niveau_fap IN (22, 86, 228, 341)),
    code_rome  text    REFERENCES trivoie.metier,
    nature     text    NOT NULL CHECK (nature IN ('net', 'brut')),
    type       text    NOT NULL CHECK (type IN ('median', 'min', 'max')),
    montant    numeric NOT NULL CHECK (montant > 0),   -- euros par mois
    periode    text    NOT NULL,
    methode    text    NOT NULL CHECK (methode IN ('directe', 'fap_parente')),
    source_id  text    NOT NULL REFERENCES trivoie.source,
    CHECK (num_nonnulls(code_fap, code_rome) = 1),
    CHECK ((nature = 'net') = (code_fap IS NOT NULL)),
    CHECK ((code_fap IS NULL) = (niveau_fap IS NULL)),
    CHECK (methode = 'directe' OR code_fap IS NOT NULL),
    UNIQUE NULLS NOT DISTINCT (code_fap, code_rome, nature, type, periode)
);
CREATE INDEX ON trivoie.salaire (code_fap, periode);
CREATE INDEX ON trivoie.salaire (code_rome);

-- Offre de formation (Mon Compte Formation). Grain réel : une formation par département.
CREATE TABLE trivoie.formation (
    id               integer GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    numero_formation text    NOT NULL,
    intitule         text    NOT NULL,
    organisme        text,
    code_rncp        text,
    code_departement text    REFERENCES trivoie.departement,  -- NULL si inconnu
    a_distance       boolean NOT NULL,         -- au moins une session à distance
    heures           numeric CHECK (heures > 0),               -- NULL quand la source donne 0
    prix_ttc         numeric NOT NULL CHECK (prix_ttc > 0),    -- euros TTC
    date_extraction  date    NOT NULL,
    source_id        text    NOT NULL REFERENCES trivoie.source,
    UNIQUE NULLS NOT DISTINCT (numero_formation, code_departement)
);
CREATE INDEX ON trivoie.formation (code_departement);

-- Lien formation -> métier. rang = position du code (1 à 5) dans la formation.
-- Replis calculés à l'import pour un métier pilote sans lien direct :
-- d'abord par Formacode (table ROME <-> Formacode), puis par la fiche parente.
CREATE TABLE trivoie.formation_metier (
    formation_id integer NOT NULL REFERENCES trivoie.formation,
    code_rome    text    NOT NULL REFERENCES trivoie.metier,
    rang         integer NOT NULL CHECK (rang BETWEEN 1 AND 5),
    methode      text    NOT NULL CHECK (methode IN ('directe', 'formacode', 'fiche_parente')),
    PRIMARY KEY (formation_id, code_rome)
);
CREATE INDEX ON trivoie.formation_metier (code_rome, rang);

-- Mots-clés de CV par métier : sert à lire un CV et à chercher un métier.
CREATE TABLE trivoie.mot_cle_metier (
    code_rome       text    NOT NULL REFERENCES trivoie.metier,
    mot_cle         text    NOT NULL,
    type            text    NOT NULL,      -- Compétence métier, Outil ou logiciel, Langue...
    coeur_de_metier boolean,               -- oui / non ; NULL si vide dans la source
    source_id       text    NOT NULL REFERENCES trivoie.source,
    PRIMARY KEY (code_rome, mot_cle)
);
CREATE INDEX ON trivoie.mot_cle_metier (mot_cle);
