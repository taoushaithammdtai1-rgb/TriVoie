"""Proximité de compétences entre deux métiers ROME.

    python src/trivoie/proximite.py [M1607]

Pour chaque compétence du métier cible (macro-compétences comprises ; les savoirs
ne sont pas chargés dans la base) :
poids 2 si principale, 1 sinon ; valeur 1 si le même code existe dans le métier
source, 0,5 si une macro-compétence est commune, 0,25 si un objectif est commun,
0 sinon. Proximité = 100 x somme(poids x valeur) / somme(poids).
"""
import sys
from dataclasses import dataclass
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from trivoie import db

VALEURS = {"acquise": 1.0, "macro": 0.5, "objectif": 0.25, "a_developper": 0.0}


@dataclass
class Proximite:
    source: str
    cible: str
    score: float
    acquises: int
    proches: int
    a_developper: int

    @property
    def arrondi(self):
        return round(self.score)


def _elements(conn, code_rome):
    lignes = conn.execute(
        "SELECT code_ogr, principale, type, code_ogr_macro, code_objectif "
        "FROM trivoie.v_element_metier WHERE code_rome = %s", (code_rome,)).fetchall()
    if not lignes:
        raise ValueError(f"Aucun élément pour le métier {code_rome}")
    return lignes


# Niveaux par le sens (cosinus du modèle d'embeddings, voir semantique.py).
NIVEAUX_SENS = ((0.88, 1.0), (0.78, 0.5), (0.70, 0.25))


def valeur_sens(cos):
    for seuil, valeur in NIVEAUX_SENS:
        if cos >= seuil:
            return valeur
    return 0.0


def valeur_element(code, macro, objectif, codes, macros, objectifs, sens=None):
    """Valeur d'une compétence du métier visé : arborescence du ROME (1 / 0,5 / 0,25 / 0),
    ou, si `sens` est donné ({code: cosinus max avec le profil}), la meilleure des deux."""
    if code in codes:
        v = VALEURS["acquise"]
    elif macro in macros:
        v = VALEURS["macro"]
    elif objectif in objectifs:
        v = VALEURS["objectif"]
    else:
        v = 0.0
    if sens is not None:
        v = max(v, valeur_sens(sens.get(code, 0.0)))
    return v


def _score(source, cible, src, elements_cible, sens=None):
    """src : éléments du côté « source » (métier ou profil) ; elements_cible : ceux du métier visé."""
    codes = {e[0] for e in src}
    macros = {e[3] for e in src if e[3]}
    objectifs = {e[4] for e in src if e[4]}
    num = den = 0.0
    compte = {"acquise": 0, "proche": 0, "a_developper": 0}
    for code, principale, _type, macro, objectif in elements_cible:
        poids = 2 if principale else 1
        v = valeur_element(code, macro, objectif, codes, macros, objectifs, sens)
        cat = "acquise" if v >= 1 else "proche" if v > 0 else "a_developper"
        num += poids * v
        den += poids
        compte[cat] += 1
    return Proximite(source, cible, 100 * num / den if den else 0.0,
                     compte["acquise"], compte["proche"], compte["a_developper"])


def proximite(conn, source, cible):
    return _score(source, cible, _elements(conn, source), _elements(conn, cible))


def elements_profil(conn, codes_ogr):
    """Éléments d'un profil (codes de compétences validés), au même format que _elements."""
    return conn.execute(
        "SELECT code_ogr, false, type, COALESCE(code_ogr_macro, code_ogr), code_objectif "
        "FROM trivoie.competence WHERE code_ogr = ANY(%s)", (list(codes_ogr),)).fetchall()


def elements_tous_metiers(conn):
    """Éléments de tous les métiers, par code ROME (une seule requête)."""
    par_metier = {}
    for code_rome, *e in conn.execute(
            "SELECT code_rome, code_ogr, principale, type, code_ogr_macro, code_objectif "
            "FROM trivoie.v_element_metier"):
        par_metier.setdefault(code_rome, []).append(tuple(e))
    return par_metier


def proximite_profil(src, cible, elements_cible, sens=None):
    """Proximité entre un profil (éléments de elements_profil) et un métier.
    sens : {code_ogr: cosinus max avec le profil} pour ajouter la proximité de sens."""
    return _score("profil", cible, src, elements_cible, sens)


def main(source="M1607"):
    with db.connecter() as conn:
        pilotes = [r[0] for r in conn.execute(
            "SELECT code_rome FROM trivoie.metier WHERE pilote ORDER BY code_rome")]
        passerelles = {r[0] for r in conn.execute(
            "SELECT code_rome_cible FROM trivoie.passerelle WHERE code_rome = %s", (source,))}
        resultats = sorted((proximite(conn, source, c) for c in pilotes if c != source),
                           key=lambda p: -p.score)
    print(f"Proximité depuis {source}")
    print(f"{'cible':6} {'passerelle':>10} {'score':>7} {'acquises':>9} {'proches':>8} {'à dév.':>7}")
    for p in resultats:
        print(f"{p.cible:6} {'oui' if p.cible in passerelles else 'non':>10} {p.score:7.1f} "
              f"{p.acquises:>9} {p.proches:>8} {p.a_developper:>7}")


if __name__ == "__main__":
    main(*sys.argv[1:2])
