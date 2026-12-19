"""Proximité de compétences entre deux métiers ROME.

    python src/trivoie/proximite.py [M1607]

Pour chaque compétence du métier cible (macro-compétences comprises, savoirs exclus) :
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


def proximite(conn, source, cible):
    src = _elements(conn, source)
    codes = {e[0] for e in src}
    macros = {e[3] for e in src if e[2] == "competence" and e[3]}
    objectifs = {e[4] for e in src if e[2] == "competence" and e[4]}
    num = den = 0.0
    compte = {"acquise": 0, "proche": 0, "a_developper": 0}
    for code, principale, type_, macro, objectif in _elements(conn, cible):
        if type_ != "competence":
            continue
        poids = 2 if principale else 1
        if code in codes:
            niveau, cat = "acquise", "acquise"
        elif macro in macros:
            niveau, cat = "macro", "proche"
        elif objectif in objectifs:
            niveau, cat = "objectif", "proche"
        else:
            niveau, cat = "a_developper", "a_developper"
        num += poids * VALEURS[niveau]
        den += poids
        compte[cat] += 1
    return Proximite(source, cible, 100 * num / den if den else 0.0,
                     compte["acquise"], compte["proche"], compte["a_developper"])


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
