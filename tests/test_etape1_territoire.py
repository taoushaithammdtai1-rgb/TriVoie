"""Étape 1 : source, journal_import, region, departement, commune, bassin_emploi."""
import csv

import pytest

from trivoie import importer


def test_sources_presentes(conn):
    sources = {r[0]: r[1:] for r in conn.execute(
        "SELECT source_id, licence, licence_statut, date_telechargement FROM trivoie.source")}
    assert {"geo", "bmo", "rome"} <= set(sources)
    # Licence ROME vérifiée dans le PDF ; les autres restent à confirmer (NULL, jamais inventées).
    assert sources["rome"][1] == "verifiee"
    for s in ("geo", "bmo"):
        assert sources[s][0] is None and sources[s][1] == "a_confirmer"
    assert str(sources["geo"][2]) == "2026-12-16"  # data/raw/telechargements.txt


def test_journal_trace_chaque_etape(valeur):
    for etape in ("region", "departement", "commune", "bassin_emploi"):
        assert valeur("SELECT count(*) FROM trivoie.journal_import WHERE etape = %s",
                      (etape,)) == 1
    assert valeur("SELECT count(*) FROM trivoie.journal_import WHERE execute_le IS NULL") == 0


@pytest.mark.parametrize("table, attendu", [("region", 18), ("departement", 101),
                                            ("commune", 34875), ("bassin_emploi", 406)])
def test_volumes(valeur, table, attendu):
    assert valeur(f"SELECT count(*) FROM trivoie.{table}") == attendu


def test_communes_34969_lues_94_ecartees(conn):
    """communes.json compte 34 969 communes. Les 94 des collectivités d'outre-mer
    (975, 977, 978, 984, 986 à 989) n'ont ni département ni région dans l'API Géo :
    elles sont écartées et tracées dans le journal, jamais perdues en silence."""
    lues, chargees, ecartees, raison = conn.execute(
        "SELECT lignes_lues, lignes_chargees, lignes_ecartees, raison "
        "FROM trivoie.journal_import WHERE etape = 'commune'").fetchone()
    assert (lues, chargees, ecartees) == (34969, 34875, 94)
    assert "outre-mer" in raison


def test_commune_departement_region(conn):
    """La commune donne le département, qui donne la région."""
    lib, dep, reg = conn.execute(
        "SELECT c.libelle, d.code_departement, d.code_region FROM trivoie.commune c "
        "JOIN trivoie.departement d USING (code_departement) "
        "WHERE c.code_commune = '75056'").fetchone()
    assert (lib, dep, reg) == ("Paris", "75", "11")


def test_recherche_par_code_postal(valeur):
    assert valeur("SELECT count(*) FROM trivoie.commune "
                  "WHERE codes_postaux @> ARRAY['33000']") >= 1


def test_codes_departement_corses_et_outre_mer(valeur):
    assert valeur("SELECT count(*) FROM trivoie.departement "
                  "WHERE code_departement IN ('2A', '2B', '971', '976')") == 4


def test_tous_les_codes_bmo_trouves(conn):
    lignes = importer.lire_bmo_brut(importer.trouver(importer.FICHIERS["bmo"]))
    regions = {r[0] for r in conn.execute("SELECT code_region FROM trivoie.region")}
    deps = {r[0] for r in conn.execute("SELECT code_departement FROM trivoie.departement")}
    bassins = {r[0] for r in conn.execute("SELECT code_bassin FROM trivoie.bassin_emploi")}
    assert {r[5] for r in lignes} <= regions
    assert {r[7] for r in lignes} <= deps
    assert {str(r[9]) for r in lignes} == bassins


def test_tous_les_codes_formations_trouves(conn):
    chemin = importer.trouver(importer.FICHIERS["formations"])
    with open(chemin, encoding="utf-8-sig", newline="") as f:
        lignes = list(csv.DictReader(f, delimiter=";"))
    regions = {r[0] for r in conn.execute("SELECT code_region FROM trivoie.region")}
    deps = {r[0] for r in conn.execute("SELECT code_departement FROM trivoie.departement")}
    assert {r["code_region"] for r in lignes if r["code_region"]} <= regions
    assert {r["code_departement"] for r in lignes if r["code_departement"]} <= deps


def test_bassin_sur_plusieurs_departements(valeur):
    """19 bassins couvrent plusieurs départements : le bassin n'a qu'une région."""
    lignes = importer.lire_bmo_brut(importer.trouver(importer.FICHIERS["bmo"]))
    deps = {}
    for r in lignes:
        deps.setdefault(str(r[9]), set()).add(r[7])
    assert sum(1 for d in deps.values() if len(d) > 1) == 19
