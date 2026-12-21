"""API du tableau de bord : une vérification par page, sur la base trivoie_test."""
import pytest
from fastapi.testclient import TestClient

from trivoie.api import app, connexion


@pytest.fixture(scope="module")
def client(conn):
    app.dependency_overrides[connexion] = lambda: conn
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_references(client):
    r = client.get("/api/references").json()
    assert len(r["regions"]) == 18
    assert len(r["departements"]) == 101
    assert len(r["metiers_pilotes"]) == 8


def test_barometre_assistant_administratif_ile_de_france(client, valeur):
    b = client.get("/api/barometre", params={"code_rome": "M1607", "code_region": "11"}).json()
    assert b["fap"]["code_fap"] == "L0X60"
    attendu = valeur("""SELECT sum(v.projets_min) FROM trivoie.v_demande_fap_departement v
        JOIN trivoie.departement d USING (code_departement)
        WHERE v.code_fap = 'L0X60' AND d.code_region = '11'""")
    assert b["demande"]["projets"] == attendu
    assert sum(d["projets"] for d in b["demande"]["departements"]) == attendu
    assert b["demande"]["source"]["territoire"] == "Île-de-France"
    assert {m["code_rome"] for m in b["meme_fap"]} >= {"M1608", "M1609"}
    assert b["salaire"]["montant"] > 0 and b["salaire"]["source"]["source_id"] == "dares_salaire"
    assert 0 <= b["ia"]["rang_pct"] <= 100
    assert b["passerelles"]["liste"] and b["competences"]["principales"] > 0


def test_barometre_sans_fap_signale_le_manque(client):
    b = client.get("/api/barometre", params={"code_rome": "A1101", "code_region": "84"}).json()
    assert b["fap"] is None and b["demande"] is None and b["salaire"] is None
    assert b["limites"]


def test_barometre_introuvable(client):
    assert client.get("/api/barometre", params={"code_rome": "Z9999", "code_region": "11"}).status_code == 404
    assert client.get("/api/barometre", params={"code_rome": "M1607", "code_region": "99"}).status_code == 404


def test_marche_france_et_region(client, valeur):
    m = client.get("/api/marche").json()
    total = valeur("SELECT COALESCE(sum(projets), 0) FROM trivoie.demande_locale")
    assert m["totaux"]["projets"] == total
    assert sum(d["projets"] for d in m["departements"]) == total
    assert sum(r["projets"] for r in m["regions"]) == total
    assert len(m["tension"]) <= 20
    assert all(f["projets"] >= m["seuil_tension"] for f in m["tension"])
    reg = client.get("/api/marche", params={"code_region": "84"}).json()
    assert reg["territoire"] == "Auvergne-Rhône-Alpes"
    assert reg["totaux"]["projets"] < total
    assert client.get("/api/marche", params={"code_departement": "XX"}).status_code == 404


def test_metiers(client):
    r = client.get("/api/metiers/resume").json()
    assert r["metiers"]["metiers"] == 1923
    assert r["competences"]["total"] == 20088
    assert len(r["top_competences"]) == 20
    liste = client.get("/api/metiers", params={"q": "data"}).json()
    assert "M1419" in {m["code_rome"] for m in liste}
    fiche = client.get("/api/metiers/M1607").json()
    assert fiche["competences"] and fiche["fap"]
    assert client.get("/api/metiers/Z9999").status_code == 404


def test_mobilite(client):
    p = client.get("/api/mobilite/M1607").json()
    assert "M1501" in {s["code_rome"] for s in p["sortantes"]}
    c = client.get("/api/mobilite/M1607/M1419").json()
    assert c["passerelle_rome"] is None  # vraie reconversion, hors passerelles du ROME
    assert 0 <= c["proximite"]["score"] <= 100
    assert c["communes"] or c["a_acquerir"]


def test_salaires_formations_adequation(client):
    s = client.get("/api/salaires").json()
    assert s["resume"]["enregistrements"] == 395
    assert s["boites"] and all(b["min"] <= b["mediane"] <= b["max"] for b in s["boites"])
    assert client.get("/api/formations").json()["resume"]["formations"] == 4707
    f = client.get("/api/formations", params={"code_rome": "M1607"}).json()
    # Le filtre métier s'applique aussi au résumé, pas seulement au catalogue.
    assert f["resume"]["formations"] == f["catalogue_total"] < 4707
    assert all("M1607" in x["metiers"] for x in f["catalogue"])
    a = client.get("/api/adequation").json()
    assert len(a["metiers"]) == 8


def test_qualite(client):
    q = client.get("/api/qualite").json()
    assert q["totaux"]["etapes"] == 21
    assert q["totaux"]["sources"] == 11
    assert all(j["chargees"] + j["ecartees"] <= j["lues"] for j in q["journal"])


def test_references_pour_les_filtres(client):
    r = client.get("/api/references").json()
    assert len(r["metiers"]) == 1923  # un métier par ligne : un seul lien FAP par défaut
    avec_fap = {m["code_rome"]: m["code_fap"] for m in r["metiers"] if m["code_fap"]}
    assert set(avec_fap) == {m["code_rome"] for m in r["metiers_pilotes"]}
    assert avec_fap["M1607"] == "L0X60"
    niveaux = {f["niveau"] for f in r["faps"]}
    assert niveaux == {22, 228}
    assert all(f["code_domaine"] for f in r["faps"])


def test_marche_filtre_par_famille(client, valeur):
    # Une famille fine, puis son grand domaine (niveau 22) qui la contient.
    fine = client.get("/api/marche", params={"code_fap": "L0X60"}).json()
    attendu = valeur("SELECT COALESCE(sum(projets), 0) FROM trivoie.demande_locale WHERE code_fap = 'L0X60'")
    assert fine["fap"]["code_fap"] == "L0X60"
    assert fine["totaux"]["projets"] == attendu
    assert sum(r["projets"] for r in fine["regions"]) == attendu
    domaine = client.get("/api/marche", params={"code_fap": "L"}).json()
    assert domaine["totaux"]["projets"] >= attendu
    # Les listes de familles restent celles du territoire, pour choisir une autre famille.
    assert len(fine["familles"]) > 1
    croise = client.get("/api/marche", params={"code_fap": "L0X60", "code_region": "11"}).json()
    assert croise["totaux"]["projets"] < attendu
    assert client.get("/api/marche", params={"code_fap": "ZZZ"}).status_code == 404


def test_barometre_france_entiere(client):
    b = client.get("/api/barometre", params={"code_rome": "M1607"}).json()
    assert b["region"] is None and b["territoire"] == "France entière"
    assert b["demande"]["projets"] == b["demande"]["projets_france"]
    assert len(b["demande"]["departements"]) > 13


def test_formations_et_adequation_par_region(client):
    france = client.get("/api/formations", params={"code_rome": "M1607"}).json()
    idf = client.get("/api/formations", params={"code_rome": "M1607", "code_region": "11"}).json()
    assert idf["territoire"] == "Île-de-France"
    assert 0 < idf["resume"]["formations"] < france["resume"]["formations"]
    assert sum(m["formations"] for m in idf["par_metier"] if m["code_rome"] == "M1607") == idf["resume"]["formations"]
    # La carte garde tous les départements.
    assert len(idf["par_departement"]) == 101
    a = client.get("/api/adequation", params={"code_region": "11"}).json()
    nat = {m["code_rome"]: m for m in client.get("/api/adequation").json()["metiers"]}
    assert a["territoire"] == "Île-de-France" and len(a["metiers"]) == 8
    assert all((m["projets"] or 0) <= (nat[m["code_rome"]]["projets"] or 0) for m in a["metiers"])
    assert client.get("/api/adequation", params={"code_region": "99"}).status_code == 404


def test_marche_departement_garde_la_carte_de_sa_region(client):
    m = client.get("/api/marche", params={"code_region": "75", "code_departement": "33"}).json()
    assert m["territoire"] == "Gironde"
    assert len(m["departements"]) > 1 and {d["code_region"] for d in m["departements"]} == {"75"}
    g = next(d for d in m["departements"] if d["code_departement"] == "33")
    assert g["projets"] == m["totaux"]["projets"]
