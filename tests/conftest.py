"""Les tests importent les données dans la base séparée trivoie_test, jamais dans trivoie."""
import psycopg
import pytest
from psycopg.conninfo import conninfo_to_dict

from trivoie import db, importer


@pytest.fixture(scope="session")
def url_test():
    url = db.url_test()
    assert conninfo_to_dict(url)["dbname"] == db.BASE_TEST
    return url


@pytest.fixture(scope="session")
def import_initial(url_test):
    journal, comptes = importer.importer(url_test, afficher=False)
    return journal, comptes


@pytest.fixture(scope="session")
def conn(url_test, import_initial):
    with psycopg.connect(url_test, autocommit=True) as c:
        yield c


@pytest.fixture
def valeur(conn):
    def _valeur(sql, params=None):
        return conn.execute(sql, params).fetchone()[0]
    return _valeur
