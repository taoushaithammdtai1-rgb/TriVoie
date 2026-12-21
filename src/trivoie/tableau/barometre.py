"""Baromètre : l'état du marché pour un métier ROME et une région (exigence A1).

La demande et le salaire viennent de la famille FAP retenue du métier (lien par défaut,
statut confirmé). Sans FAP retenue, ces blocs valent None avec une raison : jamais 0.
"""
from trivoie import demande as dem
from trivoie import salaire as sal
from trivoie.proximite import proximite
from trivoie.tableau.commun import ANNEE_BMO, STATUTS_RETENUS, citer, ligne, lignes, part, sources


class Introuvable(KeyError):
    pass


def _metier(conn, code_rome):
    m = ligne(conn, """
        SELECT m.code_rome, m.libelle, m.code_domaine, m.libelle_domaine, m.emploi_cadre,
               m.pilote, m.rang_ia_pct, m.ia_methode, m.ia_code_rome_origine,
               NULLIF(m.code_rome_parent, m.code_rome) AS code_rome_parent,
               p.libelle AS libelle_parent
        FROM trivoie.metier m LEFT JOIN trivoie.metier p ON p.code_rome = m.code_rome_parent
        WHERE m.code_rome = %s""", (code_rome,))
    if m is None:
        raise Introuvable(f"métier {code_rome}")
    if m["code_rome_parent"] is None:
        m["libelle_parent"] = None
    return m


def _region(conn, code_region):
    r = ligne(conn, "SELECT code_region, libelle FROM trivoie.region WHERE code_region = %s",
              (code_region,))
    if r is None:
        raise Introuvable(f"région {code_region}")
    return r


def demande_region(conn, code_fap, code_region, annee=ANNEE_BMO):
    """Demande d'une FAP dans une région (France entière si code_region est None) :
    total, détail par département, rang de la famille sur ce territoire."""
    p = {"a": annee, "fap": code_fap, "reg": code_region}
    sur_region = "d.code_region = %(reg)s" if code_region else "TRUE"
    deps = lignes(conn, f"""
        SELECT v.code_departement, d.libelle, d.code_region, v.projets_min AS projets,
               v.difficiles_min AS difficiles, v.saisonniers_min AS saisonniers,
               v.projets_exact, v.nb_lignes_projets_masquees, v.note
        FROM trivoie.v_note_demande v JOIN trivoie.departement d USING (code_departement)
        WHERE v.annee = %(a)s AND v.code_fap = %(fap)s AND {sur_region}
        ORDER BY v.projets_min DESC, v.code_departement""", p)
    if not deps:
        return None
    projets = sum(d["projets"] for d in deps)
    difficiles = sum(d["difficiles"] for d in deps)
    saisonniers = sum(d["saisonniers"] for d in deps)
    for d in deps:
        d["part_difficile"] = part(d["difficiles"], d["projets"])
    classement = lignes(conn, f"""
        SELECT v.code_fap, sum(v.projets_min) AS projets
        FROM trivoie.v_demande_fap_departement v
        JOIN trivoie.departement d USING (code_departement)
        WHERE v.annee = %(a)s AND {sur_region}
        GROUP BY v.code_fap ORDER BY 2 DESC, 1""", p)
    rang = next((i + 1 for i, c in enumerate(classement) if c["code_fap"] == code_fap), None)
    national = ligne(conn, """SELECT sum(projets_min) AS projets FROM trivoie.v_demande_fap_departement
                              WHERE annee = %s AND code_fap = %s""", (annee, code_fap))
    return {
        "annee": annee, "projets": projets, "difficiles": difficiles, "saisonniers": saisonniers,
        "part_difficile": part(difficiles, projets), "part_saisonnier": part(saisonniers, projets),
        "exact": all(d["projets_exact"] for d in deps),
        "rang_region": rang, "nb_fap_region": len(classement),
        "projets_france": national["projets"] if national else None,
        "departements": deps,
    }


def _formations_region(conn, code_rome, code_region):
    p = {"rome": code_rome, "reg": code_region}
    sur_region = "d.code_region = %(reg)s" if code_region else "TRUE"
    resume = ligne(conn, f"""
        SELECT count(*) AS nombre,
               count(*) FILTER (WHERE f.a_distance) AS a_distance,
               count(DISTINCT f.organisme) AS organismes,
               percentile_cont(0.5) WITHIN GROUP (ORDER BY f.prix_ttc) AS prix_median,
               percentile_cont(0.5) WITHIN GROUP (ORDER BY f.heures) AS heures_median,
               max(f.date_extraction) AS date_extraction
        FROM trivoie.formation_metier fm JOIN trivoie.formation f ON f.id = fm.formation_id
        JOIN trivoie.departement d ON d.code_departement = f.code_departement
        WHERE fm.code_rome = %(rome)s AND {sur_region}""", p)
    resume["sans_departement_france"] = ligne(conn, """
        SELECT count(*) AS n FROM trivoie.formation_metier fm
        JOIN trivoie.formation f ON f.id = fm.formation_id
        WHERE fm.code_rome = %s AND f.code_departement IS NULL""", (code_rome,))["n"]
    resume["methodes"] = [r["methode"] for r in lignes(conn, """
        SELECT DISTINCT fm.methode FROM trivoie.formation_metier fm
        WHERE fm.code_rome = %s ORDER BY 1""", (code_rome,))]
    resume["exemples"] = lignes(conn, f"""
        SELECT f.intitule, f.organisme, f.code_departement, f.heures, f.prix_ttc, f.a_distance
        FROM trivoie.formation_metier fm JOIN trivoie.formation f ON f.id = fm.formation_id
        JOIN trivoie.departement d ON d.code_departement = f.code_departement
        WHERE fm.code_rome = %(rome)s AND {sur_region}
        ORDER BY fm.rang, f.prix_ttc LIMIT 8""", p)
    for cle in ("prix_median", "heures_median"):
        if resume[cle] is not None:
            resume[cle] = round(resume[cle])
    return resume


def _passerelles(conn, code_rome, limite=6):
    cibles = lignes(conn, """
        SELECT p.code_rome_cible AS code_rome, m.libelle, p.ordre
        FROM trivoie.passerelle p JOIN trivoie.metier m ON m.code_rome = p.code_rome_cible
        WHERE p.code_rome = %s ORDER BY p.ordre LIMIT %s""", (code_rome, limite))
    for c in cibles:
        try:
            c["proximite"] = proximite(conn, code_rome, c["code_rome"]).arrondi
        except ValueError:
            c["proximite"] = None
    return cibles


def _competences(conn, code_rome, limite=12):
    compte = ligne(conn, """SELECT count(*) AS total, count(*) FILTER (WHERE principale) AS principales
                            FROM trivoie.metier_competence WHERE code_rome = %s""", (code_rome,))
    compte["principales_liste"] = lignes(conn, """
        SELECT c.code_ogr, c.libelle, c.type, c.objectif
        FROM trivoie.metier_competence mc JOIN trivoie.competence c USING (code_ogr)
        WHERE mc.code_rome = %s AND mc.principale ORDER BY c.libelle LIMIT %s""",
        (code_rome, limite))
    return compte


def barometre(conn, code_rome, code_region=None):
    """Sans code_region : France entière (la région vaut alors None)."""
    src = sources(conn)
    metier = _metier(conn, code_rome)
    region = _region(conn, code_region) if code_region else None
    territoire = region["libelle"] if region else "France entière"
    fap = dem.fap_retenue(conn, code_rome)
    res = {"metier": metier, "region": region, "territoire": territoire, "fap": None, "demande": None, "salaire": None,
           "meme_fap": [], "limites": []}

    if fap is None:
        res["limites"].append("Ce métier n'est relié à aucune famille FAP confirmée : "
                              "demande et salaire non disponibles.")
    else:
        res["fap"] = ligne(conn, """SELECT f.code_fap, f.libelle, f.niveau, p.libelle AS famille
            FROM trivoie.fap f LEFT JOIN trivoie.fap p86 ON p86.code_fap = f.code_parent
            LEFT JOIN trivoie.fap p ON p.code_fap = p86.code_parent
            WHERE f.code_fap = %s""", (fap["code_fap"],))
        res["fap"].update({k: fap[k] for k in ("qualification", "statut", "methode")})
        res["fap"]["source"] = citer(src, "metier_fap")
        res["meme_fap"] = lignes(conn, """
            SELECT DISTINCT m.code_rome, m.libelle FROM trivoie.metier_fap mf
            JOIN trivoie.metier m USING (code_rome)
            WHERE mf.code_fap = %s AND mf.statut = ANY(%s) AND mf.code_rome <> %s
            ORDER BY 1""", (fap["code_fap"], list(STATUTS_RETENUS), code_rome))
        d = demande_region(conn, fap["code_fap"], code_region)
        if d is None:
            res["limites"].append(f"Aucun projet BMO {ANNEE_BMO} pour cette famille en {territoire}.")
        else:
            d["source"] = citer(src, "bmo", territoire)
            res["demande"] = d
            if not d["exact"]:
                res["limites"].append("Certaines valeurs BMO sont masquées : les totaux sont des minimums.")
        s = sal.salaire_net_median(conn, fap["code_fap"])
        if s is None:
            res["limites"].append("Pas de salaire net médian Dares pour cette famille.")
        else:
            s["montant"] = float(s["montant"])
            s["source"] = citer(src, "dares_salaire", "France entière")
            res["salaire"] = s

    res["ia"] = None
    if metier["rang_ia_pct"] is not None:
        res["ia"] = {"rang_pct": round(float(metier["rang_ia_pct"]), 1),
                     "methode": metier["ia_methode"],
                     "code_rome_origine": metier["ia_code_rome_origine"],
                     "source": citer(src, "lift", "France")}
    f = _formations_region(conn, code_rome, code_region)
    f["source"] = citer(src, "formations", territoire)
    res["formations"] = f
    res["passerelles"] = {"liste": _passerelles(conn, code_rome), "source": citer(src, "rome")}
    c = _competences(conn, code_rome)
    c["source"] = citer(src, "rome")
    res["competences"] = c
    return res
