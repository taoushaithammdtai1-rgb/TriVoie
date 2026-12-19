"""Étape 5 : salaire (net Dares 2023-2025, repli 341 -> 228 ; brut des offres à part)."""
import psycopg
import pytest

from trivoie import salaire


def test_volumes(valeur):
    assert valeur("SELECT count(*) FROM trivoie.salaire WHERE methode = 'directe'") == 310
    assert valeur("SELECT count(*) FROM trivoie.salaire WHERE methode = 'fap_parente'") == 85


def test_periode_2023_2025_seulement(conn):
    assert {r[0] for r in conn.execute("SELECT DISTINCT periode FROM trivoie.salaire "
                                       "WHERE nature = 'net'")} == {"2023-2025"}
    lues, chargees, ecartees = conn.execute(
        "SELECT lignes_lues, lignes_chargees, lignes_ecartees FROM trivoie.journal_import "
        "WHERE etape = 'salaire (net Dares)'").fetchone()
    assert (lues, chargees, ecartees) == (597, 310, 287)


def test_repli_l0x60c_vers_l0x60(conn):
    """L0X60c (secrétaires comptables) n'a pas de valeur 2023-2025 : on prend L0X60."""
    parent = salaire.salaire_net_median(conn, "L0X60")
    fille = salaire.salaire_net_median(conn, "L0X60c")
    assert parent["methode"] == "directe" and parent["niveau_fap"] == 228
    assert fille["methode"] == "fap_parente" and fille["niveau_fap"] == 228
    assert fille["montant"] == parent["montant"] == 1725


def test_code_341_avec_valeur_propre(conn):
    s = salaire.salaire_net_median(conn, "L0X60a")
    assert (s["niveau_fap"], s["methode"], s["montant"]) == (341, "directe", 1725)


@pytest.mark.parametrize("code", ["L3X80c", "L3X80d"])
def test_autres_replis_connus(conn, code):
    assert salaire.salaire_net_median(conn, code)["methode"] == "fap_parente"


def test_l4x82_sans_valeur(conn):
    """L4X82 est un code 228 sans valeur 2023-2025 : pas de repli plus haut (à confirmer)."""
    assert salaire.salaire_net_median(conn, "L4X82") is None


def test_salaire_d_un_metier(conn):
    assert salaire.salaire_metier(conn, "M1607")["montant"] == 1725       # L0X60
    assert salaire.salaire_metier(conn, "M1419")["code_fap"] == "L5X93"
    assert salaire.salaire_metier(conn, "M1419", "technicien") is None    # L4X82


def test_brut_offres_vide_et_separe(conn, valeur):
    assert valeur("SELECT count(*) FROM trivoie.salaire WHERE nature = 'brut'") == 0
    assert salaire.salaires_bruts_offres(conn, "M1607") == []
    assert valeur("SELECT lignes_ecartees FROM trivoie.journal_import "
                  "WHERE etape = 'salaire (brut offres)'") == 8


def test_base_refuse_net_et_brut_melanges(conn):
    with pytest.raises(psycopg.errors.CheckViolation):
        with conn.transaction():
            conn.execute("INSERT INTO trivoie.salaire (code_fap, niveau_fap, code_rome, nature, "
                         "type, montant, periode, methode, source_id) VALUES "
                         "('L0X60', 228, 'M1607', 'net', 'median', 1, 'x', 'directe', "
                         "'dares_salaire')")
