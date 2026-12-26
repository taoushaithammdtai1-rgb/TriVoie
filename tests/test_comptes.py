"""Comptes utilisateurs, sur la base trivoie_test. Seul le profil fictif « Sarah » est utilisé."""
import secrets

import pytest
from fastapi.testclient import TestClient

from trivoie import comptes
from trivoie.api import app, connexion, connexion_ecriture

EMAIL = "sarah.test@exemple.test"


@pytest.fixture
def client(conn):
    comptes.preparer(conn)
    conn.execute("DELETE FROM compte.utilisateur WHERE email LIKE '%%@exemple.test'")
    app.dependency_overrides[connexion] = lambda: conn
    app.dependency_overrides[connexion_ecriture] = lambda: conn
    yield TestClient(app)
    app.dependency_overrides.clear()
    conn.execute("DELETE FROM compte.utilisateur WHERE email LIKE '%%@exemple.test'")


def mdp():
    """Mot de passe de test généré à chaque essai (jamais écrit en dur)."""
    return secrets.token_urlsafe(18)


def inscrire(client, email=EMAIL, motdepasse=None, **autres):
    corps = {"email": email, "mot_de_passe": motdepasse or mdp(), "nom": "Sarah", "consentement": True, **autres}
    return client.post("/api/compte/inscription", json=corps)


def test_chiffrement_scrypt():
    m = mdp()
    e = comptes.chiffrer(m)
    assert e.startswith("scrypt$") and m not in e
    assert comptes.verifier(m, e) and not comptes.verifier(m + "x", e)
    assert comptes.chiffrer(m) != e  # sel aléatoire


def test_inscription_connexion_deconnexion(client, conn):
    m = mdp()
    r = inscrire(client, "Sarah.Test@Exemple.test", m)
    assert r.status_code == 201
    assert r.json()["email"] == EMAIL and "mot_de_passe" not in r.json()
    assert client.get("/api/compte/moi").json()["nom"] == "Sarah"  # session ouverte à l'inscription
    stocke = conn.execute("SELECT mot_de_passe FROM compte.utilisateur WHERE email = %s", (EMAIL,)).fetchone()[0]
    assert m not in stocke
    jeton = client.cookies.get("trivoie_session")
    assert conn.execute("SELECT count(*) FROM compte.session WHERE empreinte = %s", (jeton,)).fetchone()[0] == 0

    assert client.post("/api/compte/deconnexion").status_code == 204
    client.cookies.clear()
    assert client.get("/api/compte/moi").status_code == 401
    r = client.post("/api/compte/connexion", json={"email": EMAIL, "mot_de_passe": m})
    assert r.status_code == 200 and r.json()["derniere_connexion"]
    assert client.get("/api/compte/moi").status_code == 200


def test_inscription_refusee(client):
    assert inscrire(client, consentement=False).status_code == 400
    assert inscrire(client, motdepasse="court").status_code == 400
    assert inscrire(client, email="pas-une-adresse").status_code == 400
    assert inscrire(client).status_code == 201
    assert inscrire(client).status_code == 409  # adresse déjà utilisée


def test_message_identique_et_blocage(client):
    m = mdp()
    inscrire(client, motdepasse=m)
    client.cookies.clear()
    inconnu = client.post("/api/compte/connexion", json={"email": "personne@exemple.test", "mot_de_passe": m})
    mauvais = client.post("/api/compte/connexion", json={"email": EMAIL, "mot_de_passe": m + "x"})
    assert inconnu.status_code == mauvais.status_code == 401
    assert inconnu.json()["detail"] == mauvais.json()["detail"]
    for _ in range(comptes.ECHECS_MAX - 2):
        client.post("/api/compte/connexion", json={"email": EMAIL, "mot_de_passe": m + "x"})
    assert client.post("/api/compte/connexion", json={"email": EMAIL, "mot_de_passe": m + "x"}).status_code == 429
    # Même le bon mot de passe est refusé pendant le blocage.
    assert client.post("/api/compte/connexion", json={"email": EMAIL, "mot_de_passe": m}).status_code == 429


def test_changer_mot_de_passe_ferme_les_autres_sessions(client):
    ancien, nouveau = mdp(), mdp()
    inscrire(client, motdepasse=ancien)
    autre = TestClient(app)
    assert autre.post("/api/compte/connexion", json={"email": EMAIL, "mot_de_passe": ancien}).status_code == 200
    assert client.post("/api/compte/mot-de-passe", json={"actuel": "faux-mot-de-passe", "nouveau": nouveau}).status_code == 403
    assert client.post("/api/compte/mot-de-passe", json={"actuel": ancien, "nouveau": nouveau}).status_code == 204
    assert client.get("/api/compte/moi").status_code == 200
    assert autre.get("/api/compte/moi").status_code == 401
    client.cookies.clear()
    assert client.post("/api/compte/connexion", json={"email": EMAIL, "mot_de_passe": nouveau}).status_code == 200


def test_suppression_reelle(client, conn):
    m = mdp()
    inscrire(client, motdepasse=m)
    assert client.post("/api/compte/suppression", json={"mot_de_passe": "faux-mot-de-passe"}).status_code == 403
    assert client.post("/api/compte/suppression", json={"mot_de_passe": m}).status_code == 204
    assert conn.execute("SELECT count(*) FROM compte.utilisateur WHERE email = %s", (EMAIL,)).fetchone()[0] == 0
    assert conn.execute("SELECT count(*) FROM compte.session s LEFT JOIN compte.utilisateur u ON u.id = s.utilisateur_id WHERE u.id IS NULL").fetchone()[0] == 0
    assert client.get("/api/compte/moi").status_code == 401


def test_le_schema_compte_survit_a_l_import(conn):
    comptes.preparer(conn)
    # L'import supprime le schéma « trivoie » seulement.
    from trivoie import importer
    assert importer.SCHEMA == "trivoie"
