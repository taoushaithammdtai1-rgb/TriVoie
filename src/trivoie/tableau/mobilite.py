"""Mobilité (R09) : passerelles du ROME et comparaison des référentiels de compétences.

Il s'agit d'une comparaison de référentiels, pas d'une validation des compétences
réellement maîtrisées par une personne.
"""
from trivoie.proximite import proximite
from trivoie.tableau.barometre import Introuvable
from trivoie.tableau.commun import citer, ligne, lignes, sources


def _metier(conn, code_rome):
    m = ligne(conn, "SELECT code_rome, libelle, libelle_domaine FROM trivoie.metier "
                    "WHERE code_rome = %s", (code_rome,))
    if m is None:
        raise Introuvable(code_rome)
    return m


def _score(conn, source, cible):
    try:
        p = proximite(conn, source, cible)
    except ValueError:
        return None
    return {"score": p.arrondi, "acquises": p.acquises, "proches": p.proches,
            "a_developper": p.a_developper}


def passerelles(conn, code_rome):
    src = sources(conn)
    origine = _metier(conn, code_rome)
    sortantes = lignes(conn, """
        SELECT p.code_rome_cible AS code_rome, m.libelle, m.libelle_domaine, p.ordre,
               (SELECT count(*) FROM trivoie.formation_metier fm WHERE fm.code_rome = m.code_rome) AS formations
        FROM trivoie.passerelle p JOIN trivoie.metier m ON m.code_rome = p.code_rome_cible
        WHERE p.code_rome = %s ORDER BY p.ordre""", (code_rome,))
    for s in sortantes:
        s["proximite"] = _score(conn, code_rome, s["code_rome"])
    entrantes = lignes(conn, """
        SELECT p.code_rome, m.libelle, p.ordre FROM trivoie.passerelle p
        JOIN trivoie.metier m ON m.code_rome = p.code_rome
        WHERE p.code_rome_cible = %s ORDER BY m.libelle""", (code_rome,))
    stats = ligne(conn, """
        SELECT count(*) AS passerelles, count(DISTINCT code_rome) AS origines,
               count(DISTINCT code_rome_cible) AS destinations
        FROM trivoie.passerelle""")
    return {"origine": origine, "sortantes": sortantes, "entrantes": entrantes,
            "stats": stats, "source": citer(src, "rome"),
            "limites": ["Comparaison des référentiels ROME, pas des compétences réelles d'une personne.",
                        "L'ordre des passerelles est celui du ROME (1 = première proposée)."]}


def comparer(conn, source, cible):
    src = sources(conn)
    a, b = _metier(conn, source), _metier(conn, cible)
    elements = lignes(conn, """
        SELECT mc.code_rome, c.code_ogr, c.libelle, c.type, mc.principale,
               COALESCE(c.code_ogr_macro, c.code_ogr) AS macro, c.objectif
        FROM trivoie.metier_competence mc JOIN trivoie.competence c USING (code_ogr)
        WHERE mc.code_rome IN (%s, %s)""", (source, cible))
    de_a = {e["code_ogr"]: e for e in elements if e["code_rome"] == source}
    de_b = {e["code_ogr"]: e for e in elements if e["code_rome"] == cible}
    macros_a = {e["macro"] for e in de_a.values()}
    communes = sorted((de_b[k] for k in de_b.keys() & de_a.keys()), key=lambda e: e["libelle"])
    a_acquerir = sorted((e for k, e in de_b.items() if k not in de_a),
                        key=lambda e: (not e["principale"], e["libelle"]))
    for e in a_acquerir:
        e["proche"] = e["macro"] in macros_a
    seulement_origine = sorted((e for k, e in de_a.items() if k not in de_b), key=lambda e: e["libelle"])
    formations = lignes(conn, """
        SELECT f.intitule, f.organisme, f.code_departement, f.heures, f.prix_ttc, f.a_distance, fm.methode
        FROM trivoie.formation_metier fm JOIN trivoie.formation f ON f.id = fm.formation_id
        WHERE fm.code_rome = %s ORDER BY fm.rang, f.prix_ttc LIMIT 25""", (cible,))
    nb_formations = ligne(conn, "SELECT count(*) AS n FROM trivoie.formation_metier WHERE code_rome = %s",
                          (cible,))["n"]
    passerelle = ligne(conn, "SELECT ordre FROM trivoie.passerelle WHERE code_rome = %s "
                             "AND code_rome_cible = %s", (source, cible))
    return {"source": a, "cible": b, "proximite": _score(conn, source, cible),
            "passerelle_rome": passerelle["ordre"] if passerelle else None,
            "communes": communes, "a_acquerir": a_acquerir, "seulement_origine": seulement_origine,
            "formations": formations, "nb_formations": nb_formations,
            "sources": {"rome": citer(src, "rome"), "formations": citer(src, "formations")}}
