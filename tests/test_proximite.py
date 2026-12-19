"""Proximité depuis M1607 (assistant administratif), compétences seules."""
import pytest

from trivoie.proximite import proximite

ATTENDU = {"M1609": 36, "M1608": 34, "M1501": 29, "M1419": 14,
           "M1405": 13, "M1811": 13, "M1502": 13}


@pytest.mark.parametrize("cible, attendu", ATTENDU.items())
def test_proximite_depuis_m1607(conn, cible, attendu):
    assert proximite(conn, "M1607", cible).arrondi == attendu


def test_metier_identique(conn):
    p = proximite(conn, "M1607", "M1607")
    assert p.score == 100 and p.proches == 0 and p.a_developper == 0
