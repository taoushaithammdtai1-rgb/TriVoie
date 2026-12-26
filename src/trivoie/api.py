"""API de TriVoie : tableau de bord (lecture seule), comptes, profil et trois voies.

    .\\.venv\\Scripts\\python -m uvicorn trivoie.api:app --app-dir src --port 8000

La connexion vient de DATABASE_URL (.env). Chaque requête ouvre une connexion en
lecture seule. Si web/dist existe (interface construite), elle est servie sur « / ».
"""
from pathlib import Path
from urllib.parse import quote

import os
import threading

from fastapi import Body, Cookie, Depends, FastAPI, File, Form, HTTPException, Query, Response, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from trivoie import comptes, cv, db, detection, faisabilite, profil, voies
from trivoie.tableau import barometre, marche, metiers, mobilite, qualite, salaires_formations
from trivoie.tableau.barometre import Introuvable
from trivoie.tableau.commun import ANNEE_BMO, GRANDS_DOMAINES, lignes

app = FastAPI(title="TriVoie : tableau de bord", version="1.0")


def _prechauffer():
    """Charge le modèle de faisabilité et les vecteurs une fois, pour que la première
    comparaison des voies ne prenne pas une minute."""
    try:
        with db.connecter() as c:
            actuel = c.execute("SELECT code_rome FROM trivoie.passerelle LIMIT 1").fetchone()
            if actuel:
                faisabilite.predire(c, actuel[0], [actuel[0]])
    except Exception:  # le serveur doit démarrer même sans base ni modèle
        pass


@app.on_event("startup")
def prechauffer():
    if os.environ.get("TRIVOIE_SANS_PRECHAUFFAGE") != "1":
        threading.Thread(target=_prechauffer, daemon=True).start()
# Serveur de développement de l'interface (Vite).
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
                   allow_methods=["GET"], allow_headers=["*"])


def connexion():
    with db.connecter() as conn:
        conn.autocommit = True
        conn.execute("SET default_transaction_read_only = on")
        yield conn


def connexion_ecriture():
    """Connexion avec écriture, réservée aux comptes (schéma « compte »)."""
    with db.connecter() as conn:
        conn.autocommit = True
        comptes.preparer(conn)
        yield conn


# --- Comptes ---------------------------------------------------------------------------
COOKIE = "trivoie_session"


def _cookie_securise():
    """En production (HTTPS), COOKIE_SECURE=1 dans .env : le cookie ne circule qu'en HTTPS."""
    db.url_principale()  # charge .env
    return os.environ.get("COOKIE_SECURE", "0") == "1"


def _poser_cookie(reponse, jeton):
    reponse.set_cookie(COOKIE, jeton, max_age=int(comptes.DUREE_SESSION.total_seconds()),
                       httponly=True, samesite="lax", secure=_cookie_securise(), path="/")


def _erreur(e):
    return HTTPException(status_code=e.statut, detail=str(e))


def utilisateur_courant(conn=Depends(connexion_ecriture), trivoie_session: str | None = Cookie(None)):
    u = comptes.utilisateur_de_session(conn, trivoie_session)
    if u is None:
        raise HTTPException(status_code=401, detail="Connexion nécessaire.")
    return u


@app.post("/api/compte/inscription", status_code=201)
def inscription(reponse: Response, email: str = Body(..., max_length=254),
                mot_de_passe: str = Body(..., max_length=comptes.LONGUEUR_MAX),
                nom: str | None = Body(None, max_length=80), consentement: bool = Body(False),
                conn=Depends(connexion_ecriture)):
    try:
        u = comptes.inscrire(conn, email, mot_de_passe, nom, consentement)
    except comptes.ErreurCompte as e:
        raise _erreur(e) from None
    _poser_cookie(reponse, comptes.ouvrir_session(conn, u["id"]))
    return u


@app.post("/api/compte/connexion")
def connexion_compte(reponse: Response, email: str = Body(..., max_length=254),
                     mot_de_passe: str = Body(..., max_length=comptes.LONGUEUR_MAX),
                     conn=Depends(connexion_ecriture)):
    try:
        u = comptes.authentifier(conn, email, mot_de_passe)
    except comptes.ErreurCompte as e:
        raise _erreur(e) from None
    _poser_cookie(reponse, comptes.ouvrir_session(conn, u["id"]))
    return u


@app.post("/api/compte/deconnexion", status_code=204)
def deconnexion(reponse: Response, conn=Depends(connexion_ecriture),
                trivoie_session: str | None = Cookie(None)):
    comptes.fermer_session(conn, trivoie_session)
    reponse.delete_cookie(COOKIE, path="/")


@app.get("/api/compte/moi")
def moi(u=Depends(utilisateur_courant), conn=Depends(connexion_ecriture)):
    """Toutes les données gardées sur l'utilisateur (droit d'accès), sauf l'empreinte du mot de passe.
    Le détail du CV et du profil est donné par GET /api/profil."""
    return {**u, "cv": profil.resume_pour_compte(conn, u["id"])}


@app.post("/api/compte/mot-de-passe", status_code=204)
def mot_de_passe(actuel: str = Body(..., max_length=comptes.LONGUEUR_MAX),
                 nouveau: str = Body(..., max_length=comptes.LONGUEUR_MAX),
                 u=Depends(utilisateur_courant), conn=Depends(connexion_ecriture),
                 trivoie_session: str | None = Cookie(None)):
    try:
        comptes.changer_mot_de_passe(conn, u, actuel, nouveau, trivoie_session)
    except comptes.ErreurCompte as e:
        raise _erreur(e) from None


@app.post("/api/compte/suppression", status_code=204)
def suppression(reponse: Response, mot_de_passe: str = Body(..., embed=True, max_length=comptes.LONGUEUR_MAX),
                u=Depends(utilisateur_courant), conn=Depends(connexion_ecriture)):
    try:
        comptes.supprimer(conn, u, mot_de_passe)
    except comptes.ErreurCompte as e:
        raise _erreur(e) from None
    reponse.delete_cookie(COOKIE, path="/")


# --- Profil (module B) et trois voies (module C) -------------------------------------------
@app.get("/api/profil")
def get_profil(u=Depends(utilisateur_courant), conn=Depends(connexion_ecriture)):
    res = profil.lire(conn, u["id"])
    res["llm_configure"] = detection.config_llm() is not None
    return res


@app.post("/api/profil/cv")
async def post_cv(fichier: UploadFile | None = File(None), texte: str | None = Form(None, max_length=60_000),
                  consentement: bool = Form(False), u=Depends(utilisateur_courant),
                  conn=Depends(connexion_ecriture)):
    contenu, nom = None, None
    if fichier is not None and fichier.filename:
        contenu = await fichier.read(cv.TAILLE_MAX + 1)
        nom = fichier.filename
    try:
        return profil.deposer(conn, u, contenu, nom, texte, consentement)
    except cv.ErreurCV as e:
        raise _erreur(e) from None


@app.put("/api/profil")
def put_profil(code_rome_actuel: str = Body(..., max_length=5),
               competences: dict[str, str] = Body(default_factory=dict),
               ajouts: list[str] = Body(default_factory=list, max_length=100),
               code_departement: str | None = Body(None, max_length=3),
               qualification: str | None = Body(None, max_length=20),
               u=Depends(utilisateur_courant), conn=Depends(connexion_ecriture)):
    try:
        return profil.valider(conn, u["id"], code_rome_actuel, competences, ajouts, code_departement, qualification)
    except cv.ErreurCV as e:
        raise _erreur(e) from None


@app.get("/api/profil/cv/fichier")
def get_fichier_cv(u=Depends(utilisateur_courant), conn=Depends(connexion_ecriture)):
    f = profil.fichier(conn, u["id"])
    if f is None or f[2] is None:
        raise HTTPException(status_code=404, detail="Aucun fichier de CV enregistré.")
    nom, genre, contenu = f
    types = {"pdf": "application/pdf",
             "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
             "texte": "text/plain; charset=utf-8"}
    return Response(bytes(contenu), media_type=types[genre],
                    headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(nom)}"})


@app.delete("/api/profil/cv", status_code=204)
def delete_cv(u=Depends(utilisateur_courant), conn=Depends(connexion_ecriture)):
    profil.supprimer(conn, u["id"])


@app.get("/api/competences/recherche")
def recherche_competences(q: str = Query(..., min_length=3, max_length=80), u=Depends(utilisateur_courant),
                          conn=Depends(connexion_ecriture)):
    return detection.chercher_competences(conn, q)


@app.get("/api/voies")
def get_voies(evoluer: str | None = Query(None, max_length=5), reconvertir: str | None = Query(None, max_length=5),
              competences: int = 3, formation: int = 3, demande: int = 3, salaire: int = 3, ia: int = 3,
              faisabilite: int = 3,
              u=Depends(utilisateur_courant), conn=Depends(connexion_ecriture)):
    p = profil.lire(conn, u["id"])
    if p["cv"] is None:
        raise HTTPException(status_code=409, detail="Déposez d'abord votre CV.")
    prio = {"competences": competences, "formation": formation, "demande": demande, "salaire": salaire, "ia": ia,
            "faisabilite": faisabilite}
    try:
        return voies.comparer(conn, p, profil.codes_valides(conn, u["id"]), evoluer, reconvertir, prio)
    except voies.ErreurVoies as e:
        raise _erreur(e) from None


def _ou_404(fonction, *args, **kwargs):
    try:
        return fonction(*args, **kwargs)
    except Introuvable as e:
        raise HTTPException(status_code=404, detail=f"Introuvable : {e.args[0]}") from None


@app.get("/api/references")
def references(conn=Depends(connexion)):
    return {
        "annee_bmo": ANNEE_BMO,
        "regions": lignes(conn, "SELECT code_region, libelle FROM trivoie.region ORDER BY libelle"),
        "departements": lignes(conn, "SELECT code_departement, libelle, code_region "
                                     "FROM trivoie.departement ORDER BY code_departement"),
        "metiers_pilotes": lignes(conn, "SELECT code_rome, libelle FROM trivoie.metier "
                                        "WHERE pilote ORDER BY libelle"),
        # Pour les filtres communs : tous les métiers, avec leur famille FAP par défaut
        # (seuls les métiers pilotes en ont une), et les familles des niveaux 22 et 228.
        "metiers": lignes(conn, """
            SELECT m.code_rome, m.libelle, m.pilote, mf.code_fap FROM trivoie.metier m
            LEFT JOIN trivoie.metier_fap mf ON mf.code_rome = m.code_rome AND mf.par_defaut
                 AND mf.statut IN ('confirme', 'confirme_indirect')
            ORDER BY m.libelle"""),
        "faps": lignes(conn, """
            SELECT f.code_fap, f.libelle, f.niveau,
                   CASE WHEN f.niveau = 22 THEN f.code_fap ELSE p.code_parent END AS code_domaine
            FROM trivoie.fap f LEFT JOIN trivoie.fap p ON p.code_fap = f.code_parent
            WHERE f.niveau IN (22, 228) ORDER BY f.code_fap"""),
        "grands_domaines": [{"code": k, "libelle": v} for k, v in GRANDS_DOMAINES.items()],
    }


@app.get("/api/barometre")
def get_barometre(code_rome: str, code_region: str | None = None, conn=Depends(connexion)):
    return _ou_404(barometre.barometre, conn, code_rome, code_region)


@app.get("/api/marche")
def get_marche(code_region: str | None = None, code_departement: str | None = None,
               code_fap: str | None = None, conn=Depends(connexion)):
    return _ou_404(marche.marche, conn, code_region, code_departement, code_fap)


@app.get("/api/metiers/resume")
def get_metiers_resume(conn=Depends(connexion)):
    return metiers.resume(conn)


@app.get("/api/metiers")
def get_metiers(q: str | None = Query(None, max_length=80), grand_domaine: str | None = None,
                conn=Depends(connexion)):
    return metiers.liste(conn, q, grand_domaine)


@app.get("/api/metiers/{code_rome}")
def get_fiche(code_rome: str, conn=Depends(connexion)):
    return _ou_404(metiers.fiche, conn, code_rome)


@app.get("/api/mobilite/{code_rome}")
def get_passerelles(code_rome: str, conn=Depends(connexion)):
    return _ou_404(mobilite.passerelles, conn, code_rome)


@app.get("/api/mobilite/{source}/{cible}")
def get_comparaison(source: str, cible: str, conn=Depends(connexion)):
    return _ou_404(mobilite.comparer, conn, source, cible)


@app.get("/api/salaires")
def get_salaires(conn=Depends(connexion)):
    return salaires_formations.salaires(conn)


@app.get("/api/formations")
def get_formations(code_rome: str | None = None, code_departement: str | None = None,
                   code_region: str | None = None, conn=Depends(connexion)):
    return _ou_404(salaires_formations.formations, conn, code_rome, code_departement, code_region)


@app.get("/api/adequation")
def get_adequation(code_region: str | None = None, conn=Depends(connexion)):
    return _ou_404(salaires_formations.adequation, conn, code_region)


@app.get("/api/qualite")
def get_qualite(conn=Depends(connexion)):
    return qualite.qualite(conn)


_WEB = Path(__file__).resolve().parents[2] / "web" / "dist"
if _WEB.is_dir():
    app.mount("/assets", StaticFiles(directory=_WEB / "assets"), name="assets")
    app.mount("/geo", StaticFiles(directory=_WEB / "geo"), name="geo")

    @app.get("/{chemin:path}", include_in_schema=False)
    def interface(chemin: str):
        """Toute adresse hors /api affiche l'interface (navigation gérée par React)."""
        if chemin.startswith("api/"):
            raise HTTPException(status_code=404, detail="Introuvable")
        return FileResponse(_WEB / "index.html")
