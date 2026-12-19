#!/bin/bash
# Exécuté une seule fois, au premier démarrage d'un volume vide.
# Crée l'utilisateur dédié "trivoie" (non superutilisateur) et les bases
# "trivoie" (principale) et "trivoie_test" (tests automatiques).
set -euo pipefail

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname postgres \
     -v mdp="$TRIVOIE_DB_PASSWORD" <<'EOSQL'
CREATE ROLE trivoie LOGIN PASSWORD :'mdp' NOSUPERUSER NOCREATEDB NOCREATEROLE;
CREATE DATABASE trivoie      OWNER trivoie ENCODING 'UTF8' TEMPLATE template0;
CREATE DATABASE trivoie_test OWNER trivoie ENCODING 'UTF8' TEMPLATE template0;
REVOKE ALL ON DATABASE trivoie      FROM PUBLIC;
REVOKE ALL ON DATABASE trivoie_test FROM PUBLIC;
EOSQL
