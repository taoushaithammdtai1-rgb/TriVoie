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

-- ================================================================ ROME (provisoire, refait à l'étape 2)
CREATE TABLE trivoie.metier (
    code_rome                     text PRIMARY KEY CHECK (code_rome ~ '^[A-N][0-9]{4}$'),
    code_ogr                      text NOT NULL UNIQUE,
    libelle                       text NOT NULL,
    code_fiche_metier             text,
    code_grand_domaine            text NOT NULL,
    libelle_grand_domaine         text NOT NULL,
    code_domaine_professionnel    text NOT NULL,
    libelle_domaine_professionnel text NOT NULL,
    code_rome_parent              text REFERENCES trivoie.metier (code_rome),
    transition_eco                text,
    transition_num                boolean,
    transition_demo               boolean,
    emploi_reglemente             boolean,
    emploi_cadre                  boolean,
    pilote                        boolean NOT NULL DEFAULT false,
    source_id                     text NOT NULL REFERENCES trivoie.source
);

CREATE TABLE trivoie.appellation (
    code_ogr          text PRIMARY KEY,
    code_rome         text NOT NULL REFERENCES trivoie.metier,
    libelle_long      text NOT NULL,
    libelle_court     text,
    code_rome_parent  text REFERENCES trivoie.metier (code_rome),
    classification    text NOT NULL CHECK (classification IN ('PRINCIPALE', 'SYNONYME')),
    origine           text,
    transition_eco    text,
    transition_num    boolean,
    transition_demo   boolean,
    emploi_reglemente boolean,
    emploi_cadre      boolean,
    peu_usite         boolean,
    source_id         text NOT NULL REFERENCES trivoie.source
);
CREATE INDEX ON trivoie.appellation (code_rome);

CREATE TABLE trivoie.arborescence_competence (
    code_ogr_macro  text PRIMARY KEY,
    code_macro      text NOT NULL,
    libelle_macro   text NOT NULL,
    code_objectif   text NOT NULL,
    objectif        text NOT NULL,
    code_enjeu      text NOT NULL,
    enjeu           text NOT NULL,
    code_domaine    text NOT NULL,
    domaine         text NOT NULL,
    source_id       text NOT NULL REFERENCES trivoie.source
);
CREATE INDEX ON trivoie.arborescence_competence (code_objectif);

CREATE TABLE trivoie.competence (
    code_ogr              text PRIMARY KEY,
    type                  text NOT NULL CHECK (type IN ('competence', 'savoir')),
    nature                text,
    libelle               text NOT NULL,
    definition            text,
    categorie             text,
    sous_categorie        text,
    code_ogr_macro        text REFERENCES trivoie.arborescence_competence,
    code_macro            text,
    transition_eco        boolean,
    transition_num        boolean,
    libelle_heterogeneite text,
    libelle_origine       text,
    source_id             text NOT NULL REFERENCES trivoie.source,
    CHECK ((type = 'competence' AND nature IN ('Compétence', 'Macro-compétence'))
        OR (type = 'savoir' AND nature IS NULL AND code_ogr_macro IS NULL)),
    CHECK (nature IS DISTINCT FROM 'Macro-compétence' OR code_ogr_macro IS NULL)
);
CREATE INDEX ON trivoie.competence (code_ogr_macro);

ALTER TABLE trivoie.arborescence_competence
    ADD FOREIGN KEY (code_ogr_macro) REFERENCES trivoie.competence (code_ogr)
    DEFERRABLE INITIALLY DEFERRED;

CREATE TABLE trivoie.metier_competence (
    code_rome  text    NOT NULL REFERENCES trivoie.metier,
    code_ogr   text    NOT NULL REFERENCES trivoie.competence,
    principale boolean NOT NULL,
    source_id  text    NOT NULL REFERENCES trivoie.source,
    PRIMARY KEY (code_rome, code_ogr)
);
CREATE INDEX ON trivoie.metier_competence (code_ogr);

CREATE TABLE trivoie.passerelle (
    code_rome       text    NOT NULL REFERENCES trivoie.metier,
    code_rome_cible text    NOT NULL REFERENCES trivoie.metier (code_rome),
    numero_ordre    integer NOT NULL CHECK (numero_ordre > 0),
    source_id       text    NOT NULL REFERENCES trivoie.source,
    PRIMARY KEY (code_rome, code_rome_cible),
    CHECK (code_rome <> code_rome_cible)
);
CREATE INDEX ON trivoie.passerelle (code_rome_cible);

CREATE TABLE trivoie.metier_formacode (
    code_rome          text NOT NULL REFERENCES trivoie.metier,
    code_formacode     text NOT NULL,
    libelle_formacode  text NOT NULL,
    code_ogr_rome_v62  text,
    libelle_rome_v62   text,
    source_id          text NOT NULL REFERENCES trivoie.source,
    PRIMARY KEY (code_rome, code_formacode)
);

CREATE VIEW trivoie.v_element_metier AS
SELECT mc.code_rome, mc.code_ogr, mc.principale, c.type, c.nature,
       COALESCE(c.code_ogr_macro,
                CASE WHEN c.nature = 'Macro-compétence' THEN c.code_ogr END) AS code_ogr_macro,
       a.code_objectif
FROM trivoie.metier_competence mc
JOIN trivoie.competence c USING (code_ogr)
LEFT JOIN trivoie.arborescence_competence a
       ON a.code_ogr_macro = COALESCE(c.code_ogr_macro,
                CASE WHEN c.nature = 'Macro-compétence' THEN c.code_ogr END);
