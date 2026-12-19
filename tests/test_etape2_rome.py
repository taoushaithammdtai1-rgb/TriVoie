"""Étape 2 : metier, competence, metier_competence, passerelle (ROME v63).
La non-régression des notes de proximité est dans tests/test_proximite.py."""
import pytest

from trivoie import importer


def test_metiers(valeur):
    assert valeur("SELECT count(*) FROM trivoie.metier") == 1923


def test_metiers_pilote(conn):
    pilotes = {r[0] for r in conn.execute("SELECT code_rome FROM trivoie.metier WHERE pilote")}
    assert pilotes == set(importer.METIERS_PILOTE)


def test_fiche_parente_toujours_renseignee(valeur):
    assert valeur("SELECT count(*) FROM trivoie.metier WHERE code_rome_parent IS NULL") == 0
    assert valeur("SELECT count(DISTINCT code_rome_parent) FROM trivoie.metier") == 532


@pytest.mark.parametrize("fille, parent", [("M1419", "M1403"), ("M1405", "M1403"),
                                           ("M1811", "M1802")])
def test_metiers_data_fiches_filles(valeur, fille, parent):
    assert valeur("SELECT code_rome_parent FROM trivoie.metier WHERE code_rome = %s",
                  (fille,)) == parent


def test_emploi_cadre_null_si_non_renseigne(valeur):
    assert valeur("SELECT emploi_cadre FROM trivoie.metier WHERE code_rome = 'M1607'") is None
    assert valeur("SELECT emploi_cadre FROM trivoie.metier WHERE code_rome = 'M1502'") is False


def test_competences_et_macros(valeur):
    assert valeur("SELECT count(*) FROM trivoie.competence") == 20088
    assert valeur("SELECT count(*) FROM trivoie.competence WHERE type = 'macro'") == 506
    assert valeur("SELECT count(*) FROM trivoie.competence WHERE type = 'competence'") == 19582
    assert valeur("SELECT count(DISTINCT code_objectif) FROM trivoie.competence") == 84


def test_une_seule_macro_par_competence(valeur):
    assert valeur("SELECT count(*) FROM trivoie.competence "
                  "WHERE type = 'competence' AND code_ogr_macro IS NULL") == 0
    # la macro d'une compétence est bien une macro-compétence, et l'objectif est le sien
    assert valeur("SELECT count(*) FROM trivoie.competence c "
                  "JOIN trivoie.competence m ON m.code_ogr = c.code_ogr_macro "
                  "WHERE m.type <> 'macro' OR m.code_objectif <> c.code_objectif") == 0


def test_metier_competence_aucune_ligne_perdue(conn):
    lues, chargees, ecartees, raison = conn.execute(
        "SELECT lignes_lues, lignes_chargees, lignes_ecartees, raison "
        "FROM trivoie.journal_import WHERE etape = 'metier_competence'").fetchone()
    assert lues == 124910
    assert chargees == 66860
    assert ecartees == 40715 + 17335 and "savoirs" in raison and "contextes" in raison
    assert conn.execute("SELECT count(*) FROM trivoie.metier_competence").fetchone()[0] == chargees


def test_principale_depuis_coeur_metier(valeur):
    """coeur_metier vaut 'Principale' ou vide : vide = non principale."""
    assert valeur("SELECT count(*) FROM trivoie.metier_competence WHERE principale") > 0
    assert valeur("SELECT count(*) FROM trivoie.metier_competence WHERE NOT principale") > 0


def test_passerelles(valeur):
    assert valeur("SELECT count(*) FROM trivoie.passerelle") == 18601
    assert valeur("SELECT min(ordre) FROM trivoie.passerelle") == 1
    assert valeur("SELECT max(ordre) FROM trivoie.passerelle") <= 20
    sql = ("SELECT count(*) FROM trivoie.passerelle "
           "WHERE code_rome = 'M1607' AND code_rome_cible = %s")
    assert valeur(sql, ("M1501",)) == 1
    assert valeur(sql, ("M1419",)) == 0


def test_tables_retirees(valeur):
    for table in ("appellation", "arborescence_competence", "metier_formacode", "territoire",
                  "indicateur"):
        assert valeur("SELECT count(*) FROM information_schema.tables "
                      "WHERE table_schema = 'trivoie' AND table_name = %s", (table,)) == 0
