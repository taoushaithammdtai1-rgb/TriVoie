"""Étape 8 : mot_cle_metier (mots-clés de CV par métier ROME)."""


def test_1911_codes_rome_tous_dans_metier(valeur):
    """Le fichier compte 1 912 valeurs distinctes de code_rome, dont une vide :
    1 911 vrais codes ROME, tous présents dans metier (clé étrangère)."""
    assert valeur("SELECT count(DISTINCT code_rome) FROM trivoie.mot_cle_metier") == 1911
    assert valeur("SELECT count(*) FROM (SELECT DISTINCT code_rome FROM trivoie.mot_cle_metier) k "
                  "LEFT JOIN trivoie.metier m USING (code_rome) WHERE m.code_rome IS NULL") == 0


def test_lignes_sans_code_ecartees_et_tracees(conn):
    lues, chargees, ecartees = conn.execute(
        "SELECT lignes_lues, lignes_chargees, lignes_ecartees FROM trivoie.journal_import "
        "WHERE etape = 'mot_cle_metier'").fetchone()
    assert (lues, chargees, ecartees) == (47769, 47769 - 1107, 1107)
    assert conn.execute("SELECT count(*) FROM trivoie.mot_cle_metier").fetchone()[0] == chargees


def test_coeur_de_metier(valeur):
    assert valeur("SELECT count(*) FROM trivoie.mot_cle_metier WHERE coeur_de_metier") == 2559
    assert valeur("SELECT count(*) FROM trivoie.mot_cle_metier "
                  "WHERE coeur_de_metier IS NULL") == 192


def test_recherche_par_mot_cle(conn):
    codes = {r[0] for r in conn.execute(
        "SELECT code_rome FROM trivoie.mot_cle_metier WHERE mot_cle = 'Engins agricoles'")}
    assert "A1101" in codes
