"""Étape 7 : formation et formation_metier (Mon Compte Formation, replis à l'import)."""
import pytest


def test_4707_formations(valeur):
    assert valeur("SELECT count(*) FROM trivoie.formation") == 4707


def test_2129_durees_null(valeur):
    """Une durée de 0 heure devient NULL (durée inconnue), jamais 0."""
    assert valeur("SELECT count(*) FROM trivoie.formation WHERE heures IS NULL") == 2129
    assert valeur("SELECT count(*) FROM trivoie.formation WHERE heures = 0") == 0


def test_prix_positifs(valeur):
    assert valeur("SELECT count(*) FROM trivoie.formation WHERE prix_ttc <= 0") == 0


def test_cle_numero_departement(valeur):
    """numero_formation n'est pas unique ; (numero_formation, code_departement) l'est."""
    assert valeur("SELECT count(DISTINCT numero_formation) FROM trivoie.formation") == 3322
    assert valeur("SELECT count(*) FROM (SELECT DISTINCT numero_formation, code_departement "
                  "FROM trivoie.formation) x") == 4707


def test_sans_departement_et_a_distance(valeur):
    assert valeur("SELECT count(*) FROM trivoie.formation WHERE code_departement IS NULL") == 1170
    assert valeur("SELECT count(*) FROM trivoie.formation "
                  "WHERE code_departement IS NULL AND a_distance") == 1141


def test_liens_directs(valeur):
    assert valeur("SELECT count(*) FROM trivoie.formation_metier WHERE methode = 'directe'") \
        == 11121
    # M1607 : jamais au rang 1, mais présent dans 664 formations, tous rangs confondus
    assert valeur("SELECT count(*) FROM trivoie.formation_metier "
                  "WHERE code_rome = 'M1607' AND methode = 'directe'") == 664
    assert valeur("SELECT count(*) FROM trivoie.formation_metier "
                  "WHERE code_rome = 'M1607' AND rang = 1") == 0


@pytest.mark.parametrize("metier, formacode, parente", [("M1419", 0, 3), ("M1405", 0, 3),
                                                        ("M1811", 0, 0)])
def test_replis_metiers_data(conn, metier, formacode, parente):
    """Conception § 8 : directe et Formacode 0 ; fiche parente 3, 3 et 0."""
    comptes = dict(conn.execute("SELECT methode, count(*) FROM trivoie.formation_metier "
                                "WHERE code_rome = %s GROUP BY methode", (metier,)).fetchall())
    assert comptes.get("directe", 0) == 0
    assert comptes.get("formacode", 0) == formacode
    assert comptes.get("fiche_parente", 0) == parente


def test_repli_fiche_parente_pointe_vers_m1403(conn):
    """Les 3 formations de M1419 sont celles de sa fiche parente M1403."""
    assert conn.execute("""
        SELECT count(*) FROM trivoie.formation_metier f
        JOIN trivoie.formation_metier p ON p.formation_id = f.formation_id
                                       AND p.code_rome = 'M1403' AND p.rang = f.rang
        WHERE f.code_rome = 'M1419' AND f.methode = 'fiche_parente'""").fetchone()[0] == 3


def test_journal_signale_m1811_sans_formation(valeur):
    assert "M1811" in valeur("SELECT raison FROM trivoie.journal_import "
                             "WHERE etape = 'formation_metier (replis)'")


def test_nouvel_id_apres_import(conn):
    """La séquence reprend après les id fournis à l'import."""
    with conn.transaction():
        nouvel_id = conn.execute(
            "INSERT INTO trivoie.formation (numero_formation, intitule, a_distance, prix_ttc, "
            "date_extraction, source_id) VALUES ('essai', 'essai', false, 1, '2026-12-14', "
            "'formations') RETURNING id").fetchone()[0]
        assert nouvel_id == 4708
        conn.execute("DELETE FROM trivoie.formation WHERE id = %s", (nouvel_id,))
