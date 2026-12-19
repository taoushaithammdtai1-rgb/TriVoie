"""Étape 6 : colonnes d'exposition à l'IA de metier (LIFT, data/lift/rome_metiers.csv)."""
import pytest


def test_1584_directes_339_fiche_parente(valeur):
    assert valeur("SELECT count(*) FROM trivoie.metier WHERE ia_methode = 'directe'") == 1584
    assert valeur("SELECT count(*) FROM trivoie.metier WHERE ia_methode = 'fiche_parente'") == 339
    assert valeur("SELECT count(*) FROM trivoie.metier WHERE rang_ia_pct IS NULL") == 0


def test_repli_prend_la_valeur_de_la_fiche_parente(valeur):
    assert valeur("""SELECT count(*) FROM trivoie.metier m
                     JOIN trivoie.metier p ON p.code_rome = m.code_rome_parent
                     WHERE m.ia_methode = 'fiche_parente'
                       AND (m.ia_code_rome_origine <> p.code_rome
                            OR m.rang_ia_pct <> p.rang_ia_pct OR p.ia_methode <> 'directe')
                  """) == 0


@pytest.mark.parametrize("code, rang", [("M1607", 99.7), ("M1608", 99.5), ("M1609", 86.0),
                                        ("M1501", 95.7), ("M1502", 57.4), ("M1419", 96.2),
                                        ("M1405", 87.5), ("M1811", 84.2)])
def test_rang_des_metiers_pilotes(conn, code, rang):
    """Valeurs de docs/sources_de_donnees.md § 2.8, arrondies à 0,1."""
    r, methode = conn.execute("SELECT rang_ia_pct, ia_methode FROM trivoie.metier "
                              "WHERE code_rome = %s", (code,)).fetchone()
    assert round(float(r), 1) == rang and methode == "directe"


def test_note_ia(valeur):
    """Note = 100 - rang_ia_pct (exposition théorique)."""
    assert float(valeur("SELECT 100 - rang_ia_pct FROM trivoie.metier "
                        "WHERE code_rome = 'M1502'")) == pytest.approx(42.6, abs=0.1)


def test_source_lift_licence_verifiee(conn):
    licence, statut, version, publication = conn.execute(
        "SELECT licence, licence_statut, version, date_publication FROM trivoie.source "
        "WHERE source_id = 'lift'").fetchone()
    assert (licence, statut) == ("CC BY 4.0", "verifiee")
    assert version == "commit 71810aee" and str(publication) == "2026-12-15"
    assert conn.execute("SELECT count(*) FROM trivoie.metier WHERE ia_source_id <> 'lift'"
                        ).fetchone()[0] == 0
