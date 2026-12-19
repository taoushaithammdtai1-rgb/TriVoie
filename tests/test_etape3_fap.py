"""Étape 3 : fap (nomenclature FAP-2021) et metier_fap (data/manuel/metier_fap_v2.csv)."""
import shutil

import psycopg
import pytest

from trivoie import importer


def test_515_codes_fap(valeur):
    assert valeur("SELECT count(*) FROM trivoie.fap") == 515


@pytest.mark.parametrize("niveau, attendu", [(22, 22), (86, 86), (228, 228), (341, 341 - 162)])
def test_codes_par_niveau(valeur, niveau, attendu):
    """162 codes 341 sont identiques à leur code 228 : stockés une seule fois, au niveau 228."""
    assert valeur("SELECT count(*) FROM trivoie.fap WHERE niveau = %s", (niveau,)) == attendu


def test_hierarchie(conn):
    assert conn.execute("SELECT code_parent FROM trivoie.fap WHERE code_fap = 'L0X60c'"
                        ).fetchone()[0] == "L0X60"
    chaine = conn.execute("""
        SELECT f341.niveau, f228.code_fap, f86.code_fap, f22.code_fap, f22.code_parent
        FROM trivoie.fap f341
        JOIN trivoie.fap f228 ON f228.code_fap = f341.code_parent
        JOIN trivoie.fap f86 ON f86.code_fap = f228.code_parent
        JOIN trivoie.fap f22 ON f22.code_fap = f86.code_parent
        WHERE f341.code_fap = 'L0X60c'""").fetchone()
    assert chaine == (341, "L0X60", "L0X", "L", None)
    # B0X30 : famille non subdivisée, un seul code au niveau 228
    assert conn.execute("SELECT niveau FROM trivoie.fap WHERE code_fap = 'B0X30'"
                        ).fetchone()[0] == 228


def test_codes_bmo_tous_au_niveau_228(conn):
    lignes = importer.lire_bmo_brut(importer.trouver(importer.FICHIERS["bmo"]))
    codes = {r[1] for r in lignes}
    assert len(codes) == 217
    niveaux = dict(conn.execute("SELECT code_fap, niveau FROM trivoie.fap "
                                "WHERE code_fap = ANY(%s)", (list(codes),)).fetchall())
    assert set(niveaux) == codes and set(niveaux.values()) == {228}


def test_metier_fap_volumes(valeur):
    assert valeur("SELECT count(*) FROM trivoie.metier_fap") == 27
    assert valeur("SELECT count(*) FROM trivoie.metier_fap WHERE statut = 'infirme'") == 5
    assert valeur("SELECT count(*) FROM trivoie.metier_fap WHERE statut = 'a_valider'") == 1


def test_un_seul_par_defaut_par_metier(conn):
    comptes = dict(conn.execute("SELECT code_rome, count(*) FILTER (WHERE par_defaut) "
                                "FROM trivoie.metier_fap GROUP BY code_rome").fetchall())
    assert set(comptes) == set(importer.METIERS_PILOTE)
    assert set(comptes.values()) == {1}


@pytest.mark.parametrize("rome, fap, statut", [
    ("M1607", "L0X60", "confirme"), ("M1608", "L0X60", "confirme"),
    ("M1609", "L0X60", "confirme"), ("M1501", "L4X80", "confirme"),
    ("M1502", "L4X80", "confirme"), ("M1419", "L5X93", "confirme_indirect"),
    ("M1405", "L5X93", "confirme_indirect"), ("M1811", "M2X93", "confirme_indirect")])
def test_liens_par_defaut_de_la_conception(conn, rome, fap, statut):
    """Conception § 7, tableau « Liens proposés par défaut »."""
    assert conn.execute("SELECT code_fap, statut FROM trivoie.metier_fap "
                        "WHERE code_rome = %s AND par_defaut", (rome,)).fetchone() == (fap, statut)


@pytest.mark.parametrize("rome, fap", [("M1607", "L2X61"), ("M1608", "L1X60"),
                                       ("M1419", "M2X90"), ("M1405", "M2X90"),
                                       ("M1811", "M2X90")])
def test_liens_infirmes(valeur, rome, fap):
    assert valeur("SELECT statut FROM trivoie.metier_fap WHERE code_rome = %s AND code_fap = %s",
                  (rome, fap)) == "infirme"


def test_m1502_l5x92_reste_a_valider(valeur):
    assert valeur("SELECT statut FROM trivoie.metier_fap "
                  "WHERE code_rome = 'M1502' AND code_fap = 'L5X92'") == "a_valider"


def test_methode_fiche_parente_pour_les_metiers_data(valeur):
    assert valeur("SELECT count(*) FROM trivoie.metier_fap WHERE code_rome IN "
                  "('M1419', 'M1405', 'M1811') AND methode <> 'fiche_parente'") == 0


def test_base_refuse_un_deuxieme_par_defaut(conn):
    with pytest.raises(psycopg.errors.UniqueViolation):
        with conn.transaction():
            conn.execute("UPDATE trivoie.metier_fap SET par_defaut = true "
                         "WHERE code_rome = 'M1607' AND code_fap = 'L3X80'")


def test_csv_deux_par_defaut_refuse(url_test, tmp_path, import_initial):
    """Un fichier avec deux liens par défaut pour un métier fait échouer tout l'import."""
    _, avant = import_initial
    faux = tmp_path / "metier_fap_v2.csv"
    shutil.copy(importer.MANUEL / "metier_fap_v2.csv", faux)
    texte = faux.read_text(encoding="utf-8").replace(
        "M1607,L3X80,technicien,confirme,directe,non", "M1607,L3X80,technicien,confirme,directe,oui")
    faux.write_text(texte, encoding="utf-8")
    with pytest.raises(psycopg.errors.UniqueViolation):
        importer.importer(url_test, fichiers={"metier_fap": faux}, afficher=False)
    with psycopg.connect(url_test) as c:
        assert c.execute("SELECT count(*) FROM trivoie.metier_fap").fetchone()[0] == \
            avant["metier_fap"]
