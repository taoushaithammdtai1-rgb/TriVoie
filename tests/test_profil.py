"""Lecture du CV, profil et trois voies, sur la base trivoie_test.

Seul le profil fictif « Sarah » est utilisé (tests/donnees/cv_sarah.txt : coordonnées
inventées, domaine exemple.test, numéro 06 00 00 00 00)."""
import io
import secrets
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from trivoie import comptes, cv, detection, proximite, voies
from trivoie.api import app, connexion, connexion_ecriture

CV_SARAH = (Path(__file__).parent / "donnees" / "cv_sarah.txt").read_text(encoding="utf-8")
EMAIL = "sarah.profil@exemple.test"
# Compétences du ROME écrites presque mot pour mot dans le CV de Sarah.
ATTENDUES = {"120722": "Gérer les agendas et planifier des rendez-vous",
             "120715": "Organiser des déplacements professionnels",
             "121718": "Classer des documents"}


# --- Lecture et masquage -----------------------------------------------------------------
def test_masquage_retire_contacts_et_nom():
    m = cv.masquer(CV_SARAH, ["Sarah Exemple"])
    for interdit in ("sarah.exemple@exemple.test", "06 00 00 00 00", "rue des Lilas", "75011", "linkedin", "Sarah"):
        assert interdit.lower() not in m.lower()
    assert "Assistante administrative" in m and "Gérer les agendas" in m
    assert "2019 - 2026" in m  # les années ne sont pas prises pour un téléphone


def _pdf(texte):
    """Petit PDF d'une page écrit à la main (sans bibliothèque)."""
    lignes = "".join(f"({l.replace('(', '').replace(')', '')}) Tj T* " for l in texte.splitlines())
    flux = f"BT /F1 10 Tf 12 TL 40 800 Td {lignes}ET".encode("latin-1", "replace")
    objets = [b"<< /Type /Catalog /Pages 2 0 R >>",
              b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
              b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R "
              b"/Resources << /Font << /F1 5 0 R >> >> >>",
              b"<< /Length %d >>\nstream\n" % len(flux) + flux + b"\nendstream",
              b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    sortie, positions = io.BytesIO(), []
    sortie.write(b"%PDF-1.4\n")
    for i, o in enumerate(objets, 1):
        positions.append(sortie.tell())
        sortie.write(b"%d 0 obj\n" % i + o + b"\nendobj\n")
    xref = sortie.tell()
    sortie.write(b"xref\n0 %d\n0000000000 65535 f \n" % (len(objets) + 1))
    for p in positions:
        sortie.write(b"%010d 00000 n \n" % p)
    sortie.write(b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objets) + 1, xref))
    return sortie.getvalue()


def _docx(texte):
    import docx
    d = docx.Document()
    for ligne in texte.splitlines():
        d.add_paragraph(ligne)
    b = io.BytesIO()
    d.save(b)
    return b.getvalue()


def test_extraction_pdf_et_word():
    texte, genre = cv.extraire_texte(_pdf(CV_SARAH), "cv.pdf")
    assert genre == "pdf" and "agendas" in texte
    texte, genre = cv.extraire_texte(_docx(CV_SARAH), "CV Sarah.DOCX")
    assert genre == "docx" and "Organiser les déplacements" in texte


def test_extraction_refusee():
    with pytest.raises(cv.ErreurCV) as e:
        cv.extraire_texte(_pdf(""), "scan.pdf")  # PDF sans texte, comme un CV scanné
    assert e.value.statut == 422 and "Collez" in str(e.value)
    with pytest.raises(cv.ErreurCV):
        cv.extraire_texte(b"abc", "cv.odt")
    with pytest.raises(cv.ErreurCV):
        cv.extraire_texte(b"pas un pdf" * 20, "cv.pdf")
    with pytest.raises(cv.ErreurCV) as e:
        cv.extraire_texte(b"%PDF" + b"0" * cv.TAILLE_MAX, "gros.pdf")
    assert e.value.statut == 413


# --- Détection ---------------------------------------------------------------------------
@pytest.fixture
def sans_llm(monkeypatch):
    monkeypatch.setattr(detection, "config_llm", lambda: None)


def test_detection_locale(conn, sans_llm):
    d = detection.detecter(conn, cv.masquer(CV_SARAH, ["Sarah Exemple"]))
    codes = {c["code_ogr"]: c for c in d.competences}
    for code, libelle in ATTENDUES.items():
        assert code in codes and codes[code]["libelle"] == libelle
        assert codes[code]["phrase"] in CV_SARAH  # la phrase d'origine vient du CV
    assert d.methode == "local" and d.modele is None
    assert d.metiers[0]["code_rome"] == "M1607"
    assert {"Excel", "Anglais"} <= {m["mot_cle"] for m in d.mots_cles}


def test_detection_par_modele_controle_les_phrases(conn, monkeypatch):
    monkeypatch.setattr(detection, "config_llm", lambda: ("http://modele.exemple.test/v1", "modele-test", None))
    recu = {}

    def faux_modele(texte, config):
        recu["texte"] = texte
        return {"metier_actuel": "Assistante administrative",
                "experiences": [{"intitule": "Assistante administrative", "employeur": "Société Fictive SA",
                                 "debut": "2019", "fin": "2026"}],
                "formations": [{"intitule": "BTS SAM", "etablissement": "Lycée Fictif", "annee": "2016"}],
                "competences": [
                    {"libelle": "Saisir des factures", "phrase": "Saisie de factures et suivi des règlements"},
                    {"libelle": "Piloter un budget", "phrase": "Pilotage du budget annuel de 2 M€"}]}

    d = detection.detecter(conn, cv.masquer(CV_SARAH, ["Sarah Exemple"]), llm=faux_modele)
    assert "sarah.exemple@exemple.test" not in recu["texte"]  # seul le texte masqué part
    assert d.methode == "llm" and d.modele == "modele-test"
    assert d.experiences[0]["employeur"] == "Société Fictive SA" and d.formations[0]["annee"] == "2016"
    assert any("rejetée" in r for r in d.remarques)  # la phrase inventée est refusée
    phrases = {c["phrase"] for c in d.competences if c["origine"] == "llm"}
    assert "Pilotage du budget annuel de 2 M€" not in phrases
    assert d.metiers[0]["code_rome"] == "M1607"


def test_modele_indisponible_repli_local(conn, monkeypatch):
    monkeypatch.setattr(detection, "config_llm", lambda: ("http://127.0.0.1:9/v1", "modele-test", None))

    def en_panne(texte, config):
        raise httpx.ConnectError("refusé")

    d = detection.detecter(conn, cv.masquer(CV_SARAH), llm=en_panne)
    assert d.methode == "local" and any("indisponible" in r for r in d.remarques)
    assert set(ATTENDUES) <= {c["code_ogr"] for c in d.competences}


def test_phrase_presente():
    t = detection.normaliser(CV_SARAH)
    assert detection.phrase_presente("Gérer les agendas de la direction", t)
    assert not detection.phrase_presente("Négocier des contrats internationaux", t)


# --- Proximité et classement -------------------------------------------------------------
def test_profil_identique_au_metier_donne_la_meme_proximite(conn):
    """Un profil qui a toutes les compétences de M1607 a la proximité du métier M1607."""
    codes = [r[0] for r in conn.execute("SELECT code_ogr FROM trivoie.metier_competence WHERE code_rome = 'M1607'")]
    src = proximite.elements_profil(conn, codes)
    tous = proximite.elements_tous_metiers(conn)
    for cible in ("M1609", "M1608", "M1501", "M1419"):
        assert proximite.proximite_profil(src, cible, tous[cible]).arrondi == \
            proximite.proximite(conn, "M1607", cible).arrondi
    assert proximite.proximite_profil(src, "M1607", tous["M1607"]).score == 100


def _voie(nom, **notes):
    return {"voie": nom, "libelle": nom, "notes": notes, "manques": {k: "absent" for k in voies.CRITERES if k not in notes}}


def test_classement_priorites_et_equite():
    v = [_voie("rester", competences=85, formation=90, demande=40, salaire=45, ia=25),
         _voie("evoluer", competences=65, formation=70, demande=65, salaire=60, ia=50),
         _voie("reconvertir", competences=30, formation=25, demande=85, salaire=80, ia=70)]
    r = voies.classer(v, voies.lire_priorites({}))
    assert [x["note"] for x in v] == [57.0, 62.0, 58.0]  # exemple du cahier des charges
    assert v[1]["rang"] == 1 and r["voies_tres_proches"] == [["evoluer", "reconvertir"], ["reconvertir", "rester"]]
    voies.classer(v, voies.lire_priorites({"competences": 1, "formation": 3, "demande": 1, "salaire": 1, "ia": 1}))
    assert [round(x["note"]) for x in v] == [66, 64, 49]  # « formation courte x 3 » du cahier
    assert v[0]["rang"] == 1  # rester passe devant

    v[2]["notes"].pop("salaire")
    v[2]["manques"]["salaire"] = "pas de salaire"
    r = voies.classer(v, voies.lire_priorites({}))
    # « faisabilite » est aussi retiré : les voies de cet exemple du cahier n'ont que 5 critères.
    assert r["criteres_retires"] == ["salaire", "faisabilite"] and "salaire" not in r["criteres_retenus"]
    assert v[0]["note"] == round((85 + 90 + 40 + 25) / 4, 1)  # retiré pour les trois voies
    assert "Salaire" in r["limites"][0]


def test_priorites_invalides():
    with pytest.raises(voies.ErreurVoies):
        voies.lire_priorites({"ia": 6})
    with pytest.raises(voies.ErreurVoies):
        voies.lire_priorites({k: 0 for k in voies.CRITERES})


# --- Parcours complet par l'API ----------------------------------------------------------
@pytest.fixture
def client(conn, sans_llm):
    comptes.preparer(conn)
    conn.execute("DELETE FROM compte.utilisateur WHERE email LIKE '%%@exemple.test'")
    app.dependency_overrides[connexion] = lambda: conn
    app.dependency_overrides[connexion_ecriture] = lambda: conn
    c = TestClient(app)
    r = c.post("/api/compte/inscription", json={"email": EMAIL, "mot_de_passe": secrets.token_urlsafe(18),
                                                "nom": "Sarah Exemple", "consentement": True})
    assert r.status_code == 201
    yield c
    app.dependency_overrides.clear()
    conn.execute("DELETE FROM compte.utilisateur WHERE email LIKE '%%@exemple.test'")


def test_parcours_cv_profil_voies(client, conn):
    assert client.get("/api/profil").json()["cv"] is None
    assert client.get("/api/voies").status_code == 409
    # Sans accord : refus.
    assert client.post("/api/profil/cv", data={"texte": CV_SARAH}).status_code == 400

    r = client.post("/api/profil/cv", data={"consentement": "true"},
                    files={"fichier": ("CV Sarah.docx", _docx(CV_SARAH), "application/octet-stream")})
    assert r.status_code == 200, r.text
    p = r.json()
    assert p["cv"]["type_fichier"] == "docx" and p["cv"]["fichier_disponible"] and not p["valide"]
    assert p["code_rome_actuel"] == "M1607"
    codes = {c["code_ogr"] for c in p["competences"]}
    assert set(ATTENDUES) <= codes and all(c["statut"] == "detectee" for c in p["competences"])
    masque = conn.execute("SELECT texte_masque FROM compte.cv cv JOIN compte.utilisateur u ON u.id = cv.utilisateur_id "
                          "WHERE u.email = %s", (EMAIL,)).fetchone()[0]
    assert "exemple.test" not in masque and "Sarah" not in masque

    # Rien n'est calculé avant la validation.
    assert client.get("/api/voies").status_code == 409

    retiree = next(c for c in codes if c not in ATTENDUES)
    ajout = client.get("/api/competences/recherche", params={"q": "facturation"}).json()[0]["code_ogr"]
    statuts = {c: "confirmee" for c in codes}
    statuts[retiree] = "retiree"
    r = client.put("/api/profil", json={"code_rome_actuel": "M1607", "competences": statuts, "ajouts": [ajout],
                                        "code_departement": "69", "qualification": "employe"})
    assert r.status_code == 200, r.text
    p = r.json()
    assert p["valide"] and p["code_departement"] == "69"
    par_code = {c["code_ogr"]: c["statut"] for c in p["competences"]}
    assert par_code[retiree] == "retiree" and par_code[ajout] == "ajoutee"

    r = client.get("/api/voies")
    assert r.status_code == 200, r.text
    v = r.json()
    assert [x["voie"] for x in v["voies"]] == ["rester", "evoluer", "reconvertir"]
    assert v["voies"][0]["code_rome"] == "M1607"
    passerelles = {x[0] for x in conn.execute("SELECT code_rome_cible FROM trivoie.passerelle WHERE code_rome = 'M1607'")}
    assert v["voies"][1]["code_rome"] in passerelles and v["voies"][2]["code_rome"] not in passerelles
    assert sorted(x["rang"] for x in v["voies"]) == [1, 2, 3]
    for x in v["voies"]:
        assert 0 <= x["note"] <= 100 and all(0 <= n <= 100 for n in x["notes"].values())
        assert x["sources"]["competences"]["producteur"]

    # Autre métier choisi pour « se reconvertir », formation courte prioritaire.
    r = client.get("/api/voies", params={"reconvertir": "M1419", "formation": 5, "ia": 0})
    v2 = r.json()
    assert v2["voies"][2]["code_rome"] == "M1419" and v2["priorites"]["ia"] == 0
    assert client.get("/api/voies", params={"ia": 9}).status_code == 400

    # Le fichier d'origine se retélécharge ; « Mon compte » le mentionne.
    f = client.get("/api/profil/cv/fichier")
    assert f.status_code == 200 and f.content[:2] == b"PK"
    assert "CV%20Sarah.docx" in f.headers["content-disposition"]
    assert client.get("/api/compte/moi").json()["cv"]["competences"] >= len(ATTENDUES)


def test_texte_colle_et_suppression(client, conn):
    r = client.post("/api/profil/cv", data={"texte": CV_SARAH, "consentement": "true"})
    assert r.status_code == 200 and r.json()["cv"]["type_fichier"] == "texte"
    assert client.get("/api/profil/cv/fichier").status_code == 404  # pas de fichier pour un texte collé
    assert client.delete("/api/profil/cv").status_code == 204
    assert client.get("/api/profil").json()["cv"] is None


def test_suppression_du_compte_efface_le_cv(client, conn):
    client.post("/api/profil/cv", data={"texte": CV_SARAH, "consentement": "true"})
    uid = client.get("/api/compte/moi").json()["id"]
    conn.execute("DELETE FROM compte.utilisateur WHERE id = %s", (uid,))
    for table in ("cv", "profil", "profil_competence"):
        assert conn.execute(f"SELECT count(*) FROM compte.{table} WHERE utilisateur_id = %s", (uid,)).fetchone()[0] == 0


def test_raison_echec_lisible(conn, monkeypatch):
    """Un fournisseur sans crédits (402) donne un message clair, et la méthode locale prend le relais."""
    monkeypatch.setattr(detection, "config_llm", lambda: ("https://modele.exemple.test/v1", "modele-test", "cle-test"))
    requete = httpx.Request("POST", "https://modele.exemple.test/v1/chat/completions")

    def sans_credits(texte, config):
        raise httpx.HTTPStatusError("402", request=requete, response=httpx.Response(402, request=requete))

    d = detection.detecter(conn, cv.masquer(CV_SARAH), llm=sans_credits)
    assert d.methode == "local"
    assert any("crédits du fournisseur épuisés" in r for r in d.remarques)
    assert not any("cle-test" in r for r in d.remarques)
