"""Connexion à PostgreSQL. L'adresse est lue dans DATABASE_URL (fichier .env)."""
import os
from pathlib import Path

import psycopg
from dotenv import load_dotenv
from psycopg.conninfo import conninfo_to_dict, make_conninfo

RACINE = Path(__file__).resolve().parents[2]
BASE_TEST = "trivoie_test"


class ErreurConfiguration(RuntimeError):
    pass


def _charger_env():
    load_dotenv(RACINE / ".env", override=False)


def url_principale():
    _charger_env()
    url = os.environ.get("DATABASE_URL")
    if not url:
        raise ErreurConfiguration(
            "DATABASE_URL est absente. Copiez .env.example en .env et renseignez-le.")
    return url


def url_test():
    """Adresse de la base de test. Refuse toute base autre que trivoie_test."""
    _charger_env()
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        params = conninfo_to_dict(url_principale())
        params["dbname"] = BASE_TEST
        url = make_conninfo(**params)
    if conninfo_to_dict(url).get("dbname") != BASE_TEST:
        raise ErreurConfiguration(f"Les tests doivent viser la base {BASE_TEST}.")
    return url


def decrire(url):
    """Description sans mot de passe, pour les messages."""
    p = conninfo_to_dict(url)
    return f"base {p.get('dbname')} sur {p.get('host', 'localhost')}:{p.get('port', 5432)}"


def connecter(url=None):
    return psycopg.connect(url or url_principale())
