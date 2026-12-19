"""Contrôles généraux de l'import : ROME, relance sans doublon, transaction unique.
Les contrôles propres à chaque étape sont dans tests/test_etapeN_*.py."""
import json

import psycopg
import pytest

from trivoie import importer

# ------------------------------------------------------------------ ROME


def test_metiers(valeur):
    assert valeur("SELECT count(*) FROM trivoie.metier") == 1923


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


def test_metiers_pilote(conn):
    pilotes = {r[0] for r in conn.execute("SELECT code_rome FROM trivoie.metier WHERE pilote")}
    assert pilotes == set(importer.METIERS_PILOTE)


def test_source_id_toujours_rempli(conn, valeur):
    tables = [r[0] for r in conn.execute(
        "SELECT table_name FROM information_schema.columns "
        "WHERE table_schema = 'trivoie' AND column_name = 'source_id'")]
    assert tables
    for table in tables:
        assert valeur(f"SELECT count(*) FROM trivoie.{table} WHERE source_id IS NULL") == 0


# ------------------------------------------------------------------ relance et transaction


def test_relance_sans_doublon(url_test, import_initial):
    _, avant = import_initial
    _, apres = importer.importer(url_test, afficher=False)
    assert apres == avant


def _communes(tmp_path, modifier):
    """Copie de communes.json modifiée par la fonction donnée."""
    origine = importer.trouver(importer.FICHIERS["geo_communes"])
    communes = json.loads(origine.read_text(encoding="utf-8"))
    modifier(communes)
    chemin = tmp_path / "communes.json"
    chemin.write_text(json.dumps(communes, ensure_ascii=False), encoding="utf-8")
    return chemin


def test_erreur_rien_n_est_enregistre(url_test, tmp_path, import_initial):
    _, avant = import_initial
    # Erreur détectée en Python : département inconnu.
    faux = _communes(tmp_path, lambda c: c.append({**c[0], "code": "99999",
                                                   "codeDepartement": "00"}))
    with pytest.raises(importer.ErreurImport, match="département inconnu"):
        importer.importer(url_test, fichiers={"geo_communes": faux}, afficher=False)
    # Erreur levée côté base, en cours de transaction (clé primaire en double) :
    # la base précédente reste intacte.
    double = _communes(tmp_path, lambda c: c.append(dict(c[0])))
    with pytest.raises(psycopg.Error):
        importer.importer(url_test, fichiers={"geo_communes": double}, afficher=False)
    with psycopg.connect(url_test) as c:
        for table in ("commune", "metier"):
            assert c.execute(f"SELECT count(*) FROM trivoie.{table}").fetchone()[0] == \
                avant[table]


def test_fichier_absent(tmp_path):
    with pytest.raises(importer.ErreurImport, match="introuvable"):
        importer.localiser({"geo_communes": tmp_path / "absent.json"})
