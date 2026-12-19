"""Étape 4 : demande_locale (BMO 2026) et demande.py, au département."""
import pytest

from trivoie import demande


def test_volumes(valeur):
    assert valeur("SELECT count(*) FROM trivoie.demande_locale") == 53786
    assert valeur("SELECT count(DISTINCT code_fap) FROM trivoie.demande_locale") == 217
    assert valeur("SELECT count(DISTINCT code_bassin) FROM trivoie.demande_locale") == 406
    assert valeur("SELECT count(DISTINCT code_departement) FROM trivoie.demande_locale") == 101
    assert valeur("SELECT count(*) FROM trivoie.demande_locale WHERE clpe IS NULL") == 100


@pytest.mark.parametrize("mesure, attendu",
                         [("projets", 13039), ("difficiles", 26130), ("saisonniers", 39908)])
def test_masques_null_jamais_zero(valeur, mesure, attendu):
    assert valeur(f"SELECT count(*) FROM trivoie.demande_locale WHERE {mesure}_masque") == attendu
    assert valeur(f"SELECT count(*) FROM trivoie.demande_locale "
                  f"WHERE {mesure}_masque AND {mesure} IS NULL") == attendu
    assert valeur(f"SELECT count(*) FROM trivoie.demande_locale "
                  f"WHERE {mesure} IS NULL AND NOT {mesure}_masque") == 0


def test_codes_fap_au_niveau_228(valeur):
    assert valeur("SELECT count(*) FROM trivoie.demande_locale d "
                  "JOIN trivoie.fap f USING (code_fap) WHERE f.niveau <> 228") == 0


def test_somme_avec_masques_est_un_minimum(conn):
    code_fap, dep, projets_min, exact = conn.execute(
        "SELECT code_fap, code_departement, projets_min, projets_exact "
        "FROM trivoie.v_demande_fap_departement "
        "WHERE nb_lignes_projets_masquees > 0 AND projets_min > 0 "
        "ORDER BY code_departement, code_fap LIMIT 1").fetchone()
    assert exact is False
    brut = conn.execute("SELECT sum(projets) FROM trivoie.demande_locale "
                        "WHERE code_fap = %s AND code_departement = %s", (code_fap, dep)
                        ).fetchone()[0]
    assert projets_min == brut


def test_note_entre_0_et_100(valeur):
    assert valeur("SELECT min(note) FROM trivoie.v_note_demande") == 0
    assert valeur("SELECT max(note) FROM trivoie.v_note_demande") == 100


@pytest.mark.parametrize("rome, qualification, fap", [
    ("M1607", None, "L0X60"), ("M1607", "employe", "L0X60"),
    ("M1607", "technicien", "L3X80"), ("M1607", "cadre", "L5X90"),
    ("M1502", "cadre", "L4X80"),       # L5X92 est « a_valider » : repli sur le lien par défaut
    ("M1419", "technicien", "L4X82"), ("M1419", None, "L5X93"),
    ("M1811", "employe", "M2X93"),     # qualification 'toutes'
])
def test_fap_retenue(conn, rome, qualification, fap):
    assert demande.fap_retenue(conn, rome, qualification)["code_fap"] == fap


def test_lien_infirme_jamais_retenu(conn):
    for q in (None, "employe", "technicien", "cadre"):
        assert demande.fap_retenue(conn, "M1607", q)["code_fap"] != "L2X61"


def test_metier_sans_lien(conn):
    assert demande.fap_retenue(conn, "A1101") is None
    assert demande.demande_metier_departement(conn, "A1101", "75") is None


def test_parcours_commune_departement_demande(conn):
    """Profil fictif « Sarah » : M1607 à Paris (code postal 75011)."""
    communes = demande.communes_du_code_postal(conn, "75011")
    assert communes and communes[0][2] == "75"
    dep, reg = demande.departement_de_commune(conn, communes[0][0])
    assert (dep, reg) == ("75", "11")
    r = demande.demande_metier_departement(conn, "M1607", dep)
    assert r["fap"]["code_fap"] == "L0X60" and r["fap"]["statut"] == "confirme"
    d = r["demande"]
    assert d["projets_min"] > 0 and 0 <= d["note"] <= 100
    assert d["bassins"] and sum(b["projets_min"] for b in d["bassins"]) == d["projets_min"]
