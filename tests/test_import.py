"""Contrôles de l'import. Les valeurs attendues viennent des fichiers sources."""
import shutil

import psycopg
import pytest

from trivoie import demande, importer

# ------------------------------------------------------------------ ROME


def test_metiers(valeur):
    assert valeur("SELECT count(*) FROM trivoie.metier") == 1923


def test_appellations(valeur):
    assert valeur("SELECT count(*) FROM trivoie.appellation") == 14330


def test_competences_et_savoirs(valeur):
    assert valeur("SELECT count(*) FROM trivoie.competence WHERE type = 'competence'") == 20088
    assert valeur("SELECT count(*) FROM trivoie.competence WHERE type = 'savoir'") == 15699
    assert valeur("SELECT count(*) FROM trivoie.competence "
                  "WHERE nature = 'Macro-compétence'") == 506


def test_coherence_item_aucune_ligne_perdue(conn):
    lues, chargees, ecartees, raison = conn.execute(
        "SELECT lignes_lues, lignes_chargees, lignes_ecartees, raison "
        "FROM trivoie.journal_import WHERE etape = 'metier_competence'").fetchone()
    assert lues == 124910
    assert ecartees == 17335 and "contextes de travail" in raison
    assert chargees + ecartees == lues
    assert conn.execute("SELECT count(*) FROM trivoie.metier_competence").fetchone()[0] == chargees


def test_une_seule_macro_par_competence(valeur):
    assert valeur("SELECT count(*) FROM trivoie.arborescence_competence") == 506
    assert valeur("SELECT count(*) FROM trivoie.competence "
                  "WHERE nature = 'Compétence' AND code_ogr_macro IS NOT NULL") == 19582


def test_plusieurs_macros_font_echouer_import():
    ref = [{"code_ogr": "1", "nature": "Compétence", "code_ogr_macro_comp": "10"},
           {"code_ogr": "10", "nature": "Macro-compétence", "code_ogr_macro_comp": ""},
           {"code_ogr": "20", "nature": "Macro-compétence", "code_ogr_macro_comp": ""}]

    def ligne(comp, macro, objectif):
        return {"code_ogr_competence": comp, "code_ogr_macro_competence": macro,
                "code_macro_competence": "X" + macro, "libelle_macro_competence": "m",
                "code_objectif": objectif, "objectif": "o", "code_enjeu": "e", "enjeu": "e",
                "code_domaine_competence": "d", "domaine_competence": "d"}
    arbo = [ligne("1", "10", "A"), ligne("1", "20", "B")]
    with pytest.raises(importer.ErreurImport, match="plusieurs macro-compétences"):
        importer.construire_arborescence(ref, arbo)


def test_passerelles(valeur):
    assert valeur("SELECT count(*) FROM trivoie.passerelle") == 18601
    sql = ("SELECT count(*) FROM trivoie.passerelle "
           "WHERE code_rome = 'M1607' AND code_rome_cible = %s")
    assert valeur(sql, ("M1501",)) == 1
    assert valeur(sql, ("M1419",)) == 0


def test_formacode(valeur):
    assert valeur("SELECT count(*) FROM trivoie.metier_formacode") == 5958


def test_metiers_pilote(conn):
    pilotes = {r[0] for r in conn.execute("SELECT code_rome FROM trivoie.metier WHERE pilote")}
    assert pilotes == set(importer.METIERS_PILOTE)


# ------------------------------------------------------------------ BMO


def test_bmo_volumes(valeur):
    assert valeur("SELECT count(*) FROM trivoie.demande_locale") == 53786
    assert valeur("SELECT count(DISTINCT code_fap) FROM trivoie.demande_locale") == 217
    assert valeur("SELECT count(DISTINCT code_bassin) FROM trivoie.demande_locale") == 406
    assert valeur("SELECT count(DISTINCT code_region) FROM trivoie.demande_locale") == 18


@pytest.mark.parametrize("mesure, attendu",
                         [("projets", 13039), ("difficiles", 26130), ("saisonniers", 39908)])
def test_bmo_masques_null_jamais_zero(valeur, mesure, attendu):
    assert valeur(f"SELECT count(*) FROM trivoie.demande_locale WHERE {mesure}_masque") == attendu
    assert valeur(f"SELECT count(*) FROM trivoie.demande_locale "
                  f"WHERE {mesure}_masque AND {mesure} IS NULL") == attendu
    assert valeur(f"SELECT count(*) FROM trivoie.demande_locale "
                  f"WHERE {mesure} IS NULL AND NOT {mesure}_masque") == 0


def test_territoires(valeur):
    for niveau, n in (("region", 18), ("departement", 101), ("bassin", 406)):
        assert valeur("SELECT count(*) FROM trivoie.territoire WHERE niveau = %s", (niveau,)) == n
    assert valeur("SELECT string_agg(code, ',' ORDER BY code) FROM trivoie.territoire "
                  "WHERE niveau = 'region' AND pilote") == "11,84"


def test_somme_regionale_signale_les_masques(conn):
    """Une somme contenant des valeurs masquées est un minimum, avec le nombre de bassins masqués."""
    code_fap, code_region = conn.execute(
        "SELECT code_fap, code_region FROM trivoie.v_demande_fap_region "
        "WHERE nb_bassins_projets_masques > 0 AND projets_min > 0 "
        "ORDER BY code_region, code_fap LIMIT 1").fetchone()
    d = demande.demande_fap_region(conn, code_fap, code_region)
    brut = conn.execute(
        "SELECT sum(projets), count(DISTINCT code_bassin) FILTER (WHERE projets_masque) "
        "FROM trivoie.demande_locale WHERE code_fap = %s AND code_region = %s",
        (code_fap, code_region)).fetchone()
    assert (d["projets_min"], d["nb_bassins_projets_masques"]) == brut
    assert d["projets_exact"] is False


def test_metier_fap_rien_de_valide_donc_rien_dans_les_calculs(valeur):
    assert valeur("SELECT count(*) FROM trivoie.metier_fap") > 0
    assert valeur("SELECT count(*) FROM trivoie.metier_fap WHERE statut <> 'a_valider'") == 0
    assert valeur("SELECT count(*) FROM trivoie.v_demande_metier_region") == 0


# ------------------------------------------------------------------ types, encodage, sources


def test_codes_en_texte(conn, valeur):
    non_texte = conn.execute(
        "SELECT table_name, column_name, data_type FROM information_schema.columns "
        "WHERE table_schema = 'trivoie' AND column_name LIKE 'code%%' "
        "AND data_type <> 'text'").fetchall()
    assert non_texte == []
    assert valeur("SELECT libelle FROM trivoie.territoire "
                  "WHERE niveau = 'region' AND code = '01'") == "Guadeloupe"


def test_accents(valeur):
    assert valeur("SHOW server_encoding") == "UTF8"
    assert valeur("SELECT libelle FROM trivoie.metier WHERE code_rome = 'M1609'") == \
        "Secrétaire médical / Secrétaire médicale"
    assert valeur("SELECT libelle FROM trivoie.territoire "
                  "WHERE niveau = 'region' AND code = '84'") == "Auvergne-Rhône-Alpes"
    assert valeur("SELECT libelle FROM trivoie.territoire "
                  "WHERE niveau = 'region' AND code = '11'") == "Île-de-France"
    for table, col in (("metier", "libelle"), ("competence", "libelle"),
                       ("appellation", "libelle_long"), ("fap", "libelle"),
                       ("territoire", "libelle"), ("metier_formacode", "libelle_formacode")):
        assert valeur(f"SELECT count(*) FROM trivoie.{table} "
                      f"WHERE {col} LIKE '%%�%%' OR {col} LIKE '%%Ã%%'") == 0, table


def test_sources(conn, valeur):
    sources = {r[0]: r[1:] for r in conn.execute(
        "SELECT source_id, licence, remarque, version FROM trivoie.source")}
    assert sources["rome"][0] == "Licence Ouverte, conditions propres au ROME (France Travail)"
    assert sources["rome"][2] == "63"
    for s in ("bmo", "formacode"):
        assert sources[s][0] is None and "à confirmer" in sources[s][1]
    for table in ("demande_locale", "metier_formacode", "metier_fap", "territoire", "fap"):
        assert valeur(f"SELECT count(*) FROM trivoie.{table} WHERE source_id IS NULL") == 0


def test_tables_vides_en_attente(valeur):
    assert valeur("SELECT count(*) FROM trivoie.formation") == 0
    assert valeur("SELECT count(*) FROM trivoie.indicateur") == 0


# ------------------------------------------------------------------ relance et transaction


def test_relance_sans_doublon(url_test, import_initial):
    _, avant = import_initial
    _, apres = importer.importer(url_test, afficher=False)
    assert apres == avant


def test_erreur_rien_n_est_enregistre(url_test, tmp_path, import_initial):
    _, avant = import_initial
    faux = tmp_path / "salaires.csv"
    shutil.copy(importer.MANUEL / "salaires.csv", faux)
    with open(faux, "a", encoding="utf-8") as f:
        f.write("Z9999,Inconnu,France,1,2,3,,,\n")
    with pytest.raises(importer.ErreurImport, match="code ROME inconnu"):
        importer.importer(url_test, fichiers={"salaires": faux}, afficher=False)
    # Erreur levée côté base, en cours de transaction : la base précédente est intacte.
    with pytest.raises(psycopg.Error):
        importer.importer(url_test, fichiers={"metier_fap": _fap_casse(tmp_path)},
                          afficher=False)
    with psycopg.connect(url_test) as c:
        assert c.execute("SELECT count(*) FROM trivoie.demande_locale").fetchone()[0] == \
            avant["demande_locale"]
        assert c.execute("SELECT count(*) FROM trivoie.metier").fetchone()[0] == avant["metier"]


def _fap_casse(tmp_path):
    """Copie de metier_fap.csv avec une ligne en double : la clé primaire échoue dans PostgreSQL."""
    chemin = tmp_path / "metier_fap.csv"
    lignes = (importer.MANUEL / "metier_fap.csv").read_text(encoding="utf-8").splitlines()
    chemin.write_text("\n".join(lignes + [lignes[1]]) + "\n", encoding="utf-8")
    return chemin
