-- Schéma de la base TriVoie (PostgreSQL 18).
-- Toutes les tables vivent dans le schéma "trivoie". L'import (importer.py) supprime
-- et recrée ce schéma, et lui seul, dans une transaction unique.
-- Conventions : text pour les codes, integer pour les effectifs, numeric pour les
-- montants, date pour les dates, boolean pour les indicateurs.

CREATE SCHEMA trivoie;

-- ---------------------------------------------------------------- Sources
CREATE TABLE trivoie.source (
    source_id        text PRIMARY KEY,
    nom              text NOT NULL,
    version          text,
    date_publication date,
    licence          text,             -- NULL tant qu'elle n'est pas confirmée
    url              text,
    fichier          text,
    remarque         text
);

-- Bilan de chaque étape d'import : aucune ligne n'est écartée en silence.
CREATE TABLE trivoie.journal_import (
    id              integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    etape           text    NOT NULL,
    fichier         text,
    lignes_lues     integer NOT NULL CHECK (lignes_lues >= 0),
    lignes_chargees integer NOT NULL CHECK (lignes_chargees >= 0),
    lignes_ecartees integer NOT NULL CHECK (lignes_ecartees >= 0),
    raison          text,
    CHECK (lignes_chargees + lignes_ecartees <= lignes_lues)
);

-- ---------------------------------------------------------------- ROME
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

-- Une ligne par macro-compétence, avec sa place dans l'arborescence.
-- La clé étrangère vers competence est différée : les deux tables se référencent.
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

-- Compétences (dont macro-compétences, colonne nature) et savoirs.
CREATE TABLE trivoie.competence (
    code_ogr              text PRIMARY KEY,
    type                  text NOT NULL CHECK (type IN ('competence', 'savoir')),
    nature                text,          -- colonne "nature" de la source (compétences seulement)
    libelle               text NOT NULL,
    definition            text,
    categorie             text,
    sous_categorie        text,
    code_ogr_macro        text REFERENCES trivoie.arborescence_competence,
    code_macro            text,          -- code arborescent, renseigné pour les macro-compétences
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
CREATE INDEX ON trivoie.metier_formacode (code_formacode);

-- ---------------------------------------------------------------- Territoires (issus de BMO)
CREATE TABLE trivoie.territoire (
    niveau        text NOT NULL CHECK (niveau IN ('region', 'departement', 'bassin')),
    code          text NOT NULL,
    libelle       text NOT NULL,
    niveau_parent text,
    code_parent   text,
    pilote        boolean NOT NULL DEFAULT false,
    source_id     text NOT NULL REFERENCES trivoie.source,
    PRIMARY KEY (niveau, code),
    FOREIGN KEY (niveau_parent, code_parent) REFERENCES trivoie.territoire (niveau, code),
    CHECK ((niveau = 'region' AND niveau_parent IS NULL)
        OR (niveau <> 'region' AND niveau_parent = 'region' AND code_parent IS NOT NULL))
);

-- ---------------------------------------------------------------- BMO
-- Métiers BMO (nomenclature FAP)
CREATE TABLE trivoie.fap (
    code_fap        text PRIMARY KEY,
    libelle         text NOT NULL,
    code_famille    text NOT NULL,
    libelle_famille text NOT NULL,
    source_id       text NOT NULL REFERENCES trivoie.source
);

-- Lien ROME - FAP saisi à la main (data/manuel/metier_fap.csv).
-- Seules les lignes au statut 'valide' servent dans les calculs.
CREATE TABLE trivoie.metier_fap (
    code_rome     text NOT NULL REFERENCES trivoie.metier,
    code_fap      text NOT NULL REFERENCES trivoie.fap,
    statut        text NOT NULL CHECK (statut IN ('a_valider', 'valide', 'rejete')),
    justification text NOT NULL,
    source_id     text NOT NULL REFERENCES trivoie.source,
    PRIMARY KEY (code_rome, code_fap)
);
CREATE INDEX ON trivoie.metier_fap (code_fap);

-- Une ligne BMO = un métier FAP x bassin x département x CLPE.
-- "*" dans la source = valeur non diffusée : NULL + indicateur *_masque, jamais 0.
CREATE TABLE trivoie.demande_locale (
    id                 integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    annee              integer NOT NULL,
    code_fap           text    NOT NULL REFERENCES trivoie.fap,
    code_region        text    NOT NULL,
    code_departement   text    NOT NULL,
    code_bassin        text    NOT NULL,
    clpe               text,
    projets            integer CHECK (projets >= 0),
    projets_masque     boolean NOT NULL,
    difficiles         integer CHECK (difficiles >= 0),
    difficiles_masque  boolean NOT NULL,
    saisonniers        integer CHECK (saisonniers >= 0),
    saisonniers_masque boolean NOT NULL,
    source_id          text    NOT NULL REFERENCES trivoie.source,
    -- colonnes constantes servant aux clés étrangères vers territoire
    niveau_region      text GENERATED ALWAYS AS ('region') STORED,
    niveau_departement text GENERATED ALWAYS AS ('departement') STORED,
    niveau_bassin      text GENERATED ALWAYS AS ('bassin') STORED,
    FOREIGN KEY (niveau_region, code_region)           REFERENCES trivoie.territoire (niveau, code),
    FOREIGN KEY (niveau_departement, code_departement) REFERENCES trivoie.territoire (niveau, code),
    FOREIGN KEY (niveau_bassin, code_bassin)           REFERENCES trivoie.territoire (niveau, code),
    UNIQUE NULLS NOT DISTINCT (annee, code_fap, code_bassin, code_departement, clpe),
    CHECK (projets_masque     = (projets IS NULL)),
    CHECK (difficiles_masque  = (difficiles IS NULL)),
    CHECK (saisonniers_masque = (saisonniers IS NULL)),
    CHECK (difficiles  IS NULL OR projets IS NULL OR difficiles  <= projets),
    CHECK (saisonniers IS NULL OR projets IS NULL OR saisonniers <= projets)
);
CREATE INDEX ON trivoie.demande_locale (code_fap, code_region);
CREATE INDEX ON trivoie.demande_locale (code_bassin);
CREATE INDEX ON trivoie.demande_locale (code_departement);

-- ---------------------------------------------------------------- Données à venir
CREATE TABLE trivoie.formation (
    id            integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    code_rome     text    NOT NULL REFERENCES trivoie.metier,
    intitule      text    NOT NULL,
    organisme     text,
    heures        numeric CHECK (heures >= 0),
    prix          numeric CHECK (prix >= 0),
    code_region   text,
    source_id     text    NOT NULL REFERENCES trivoie.source
);
CREATE INDEX ON trivoie.formation (code_rome);

CREATE TABLE trivoie.indicateur (
    id                integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    code_rome         text    NOT NULL REFERENCES trivoie.metier,
    territoire        text    NOT NULL,
    type              text    NOT NULL CHECK (type IN ('salaire_min', 'salaire_max',
                                                       'salaire_median', 'exposition_ia')),
    valeur            numeric NOT NULL,
    unite             text,
    periode           text,
    date_consultation date,
    url               text,
    source_id         text    NOT NULL REFERENCES trivoie.source,
    CHECK (type NOT LIKE 'salaire%' OR valeur >= 0)
);
CREATE INDEX ON trivoie.indicateur (code_rome, type);

-- ---------------------------------------------------------------- Vues
-- Demande par métier FAP et bassin (un bassin peut couvrir plusieurs lignes BMO).
-- Les sommes ignorent les valeurs masquées : si nb_lignes_*_masquees > 0,
-- le total est un minimum, pas une valeur exacte.
CREATE VIEW trivoie.v_demande_fap_region AS
SELECT annee, code_fap, code_region,
       sum(projets)     AS projets_min,
       sum(difficiles)  AS difficiles_min,
       sum(saisonniers) AS saisonniers_min,
       count(*)         AS nb_lignes,
       count(DISTINCT code_bassin) AS nb_bassins,
       count(*) FILTER (WHERE projets_masque)                     AS nb_lignes_projets_masquees,
       count(DISTINCT code_bassin) FILTER (WHERE projets_masque)     AS nb_bassins_projets_masques,
       count(DISTINCT code_bassin) FILTER (WHERE difficiles_masque)  AS nb_bassins_difficiles_masques,
       count(DISTINCT code_bassin) FILTER (WHERE saisonniers_masque) AS nb_bassins_saisonniers_masques,
       NOT bool_or(projets_masque) AS projets_exact
FROM trivoie.demande_locale
GROUP BY annee, code_fap, code_region;

-- Même chose rattachée aux métiers ROME, uniquement par les liens validés.
CREATE VIEW trivoie.v_demande_metier_region AS
SELECT mf.code_rome, d.*
FROM trivoie.metier_fap mf
JOIN trivoie.v_demande_fap_region d USING (code_fap)
WHERE mf.statut = 'valide';

-- Éléments d'un métier avec leur macro-compétence et leur objectif.
-- Une macro-compétence est sa propre macro.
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
