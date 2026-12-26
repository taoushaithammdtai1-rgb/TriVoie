-- Comptes utilisateurs de TriVoie (module B).
-- Schéma séparé de « trivoie » : l'import supprime et recrée « trivoie », jamais « compte ».
-- Script idempotent : il peut être rejoué sans perte.

CREATE SCHEMA IF NOT EXISTS compte;

CREATE TABLE IF NOT EXISTS compte.utilisateur (
    id                 bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email              text NOT NULL UNIQUE CHECK (email = lower(email) AND length(email) <= 254),
    nom                text CHECK (nom IS NULL OR length(nom) <= 80),
    mot_de_passe       text NOT NULL,                 -- empreinte scrypt, jamais le mot de passe
    date_creation      timestamptz NOT NULL DEFAULT now(),
    date_consentement  timestamptz NOT NULL,          -- accord donné à l'inscription
    derniere_connexion timestamptz,
    echecs             integer NOT NULL DEFAULT 0,    -- échecs de connexion consécutifs
    bloque_jusqu_a     timestamptz                    -- blocage temporaire après trop d'échecs
);

-- Une session = un jeton aléatoire remis dans un cookie ; seule son empreinte SHA-256 est gardée.
CREATE TABLE IF NOT EXISTS compte.session (
    empreinte      text PRIMARY KEY,
    utilisateur_id bigint NOT NULL REFERENCES compte.utilisateur(id) ON DELETE CASCADE,
    date_creation  timestamptz NOT NULL DEFAULT now(),
    expire_le      timestamptz NOT NULL
);

CREATE INDEX IF NOT EXISTS session_utilisateur ON compte.session (utilisateur_id);

-- ---------------------------------------------------------------- CV et profil (module B)
-- Un CV par utilisateur : un nouveau dépôt remplace l'ancien. Tout est effacé avec le compte.
-- Les codes ROME et OGR sont du texte simple (sans clé étrangère) : l'import recrée « trivoie ».
CREATE TABLE IF NOT EXISTS compte.cv (
    utilisateur_id bigint PRIMARY KEY REFERENCES compte.utilisateur(id) ON DELETE CASCADE,
    nom_fichier    text NOT NULL CHECK (length(nom_fichier) <= 200),
    type_fichier   text NOT NULL CHECK (type_fichier IN ('pdf', 'docx', 'texte')),
    contenu        bytea,                -- fichier d'origine ; NULL pour un texte collé
    texte          text NOT NULL,        -- texte extrait du fichier
    texte_masque   text NOT NULL,        -- sans contacts : seul texte envoyé au modèle de langage
    methode        text NOT NULL CHECK (methode IN ('local', 'llm')),
    modele         text,                 -- modèle de langage utilisé, NULL pour la méthode locale
    date_depot     timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS compte.profil (
    utilisateur_id   bigint PRIMARY KEY REFERENCES compte.utilisateur(id) ON DELETE CASCADE,
    code_rome_actuel text,               -- métier actuel, confirmé par l'utilisateur
    metiers_detectes jsonb NOT NULL DEFAULT '[]',   -- candidats proposés pour le métier actuel
    experiences      jsonb NOT NULL DEFAULT '[]',
    formations       jsonb NOT NULL DEFAULT '[]',
    mots_cles        jsonb NOT NULL DEFAULT '[]',   -- outils, langues, certifications reconnus
    code_departement text,               -- pour la demande locale et les formations
    qualification    text CHECK (qualification IN ('employe', 'technicien', 'cadre')),
    valide           boolean NOT NULL DEFAULT false,
    date_maj         timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS compte.profil_competence (
    utilisateur_id bigint NOT NULL REFERENCES compte.utilisateur(id) ON DELETE CASCADE,
    code_ogr       text NOT NULL,
    libelle        text NOT NULL,
    phrase         text,                 -- phrase d'origine dans le CV (NULL si ajoutée à la main)
    confiance      numeric CHECK (confiance BETWEEN 0 AND 1),
    origine        text NOT NULL CHECK (origine IN ('local', 'llm', 'utilisateur')),
    statut         text NOT NULL CHECK (statut IN ('detectee', 'confirmee', 'ajoutee', 'retiree')),
    PRIMARY KEY (utilisateur_id, code_ogr)
);
