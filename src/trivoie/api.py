"""API du tableau de bord TriVoie (lecture seule).

    .\\.venv\\Scripts\\python -m uvicorn trivoie.api:app --app-dir src --port 8000

La connexion vient de DATABASE_URL (.env). Chaque requête ouvre une connexion en
lecture seule. Si web/dist existe (interface construite), elle est servie sur « / ».
"""
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from trivoie import db
from trivoie.tableau import barometre, marche, metiers, mobilite, qualite, salaires_formations
from trivoie.tableau.barometre import Introuvable
from trivoie.tableau.commun import ANNEE_BMO, GRANDS_DOMAINES, lignes

app = FastAPI(title="TriVoie : tableau de bord", version="1.0")
# Serveur de développement de l'interface (Vite).
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
                   allow_methods=["GET"], allow_headers=["*"])


def connexion():
    with db.connecter() as conn:
        conn.autocommit = True
        conn.execute("SET default_transaction_read_only = on")
        yield conn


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
