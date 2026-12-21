"""Métiers et compétences (R01, R02) : référentiel ROME, classification et compétences."""
from trivoie.tableau.barometre import Introuvable
from trivoie.tableau.commun import GRANDS_DOMAINES, citer, ligne, lignes, sources


def resume(conn):
    src = sources(conn)
    m = ligne(conn, """
        SELECT count(*) AS metiers,
               count(*) FILTER (WHERE emploi_cadre) AS cadres,
               count(*) FILTER (WHERE NOT emploi_cadre) AS non_cadres,
               count(*) FILTER (WHERE emploi_cadre IS NULL) AS cadre_inconnu,
               count(*) FILTER (WHERE pilote) AS pilotes,
               count(DISTINCT code_domaine) AS domaines,
               count(*) FILTER (WHERE EXISTS (SELECT 1 FROM trivoie.mot_cle_metier k
                                              WHERE k.code_rome = metier.code_rome)) AS avec_mots_cles,
               count(*) FILTER (WHERE EXISTS (SELECT 1 FROM trivoie.metier_fap f
                     WHERE f.code_rome = metier.code_rome
                       AND f.statut IN ('confirme', 'confirme_indirect'))) AS avec_fap,
               count(*) FILTER (WHERE rang_ia_pct IS NOT NULL) AS avec_ia
        FROM trivoie.metier""")
    par_grand_domaine = lignes(conn, """
        SELECT left(code_rome, 1) AS code, count(*) AS metiers,
               count(*) FILTER (WHERE emploi_cadre) AS cadres
        FROM trivoie.metier GROUP BY 1 ORDER BY 1""")
    for g in par_grand_domaine:
        g["libelle"] = GRANDS_DOMAINES.get(g["code"], g["code"])
    par_domaine = lignes(conn, """
        SELECT left(code_rome, 1) AS grand_domaine, code_domaine, libelle_domaine,
               count(*) AS metiers
        FROM trivoie.metier GROUP BY 1, 2, 3 ORDER BY 2""")

    c = ligne(conn, """
        SELECT (SELECT count(*) FROM trivoie.competence) AS total,
               (SELECT count(*) FROM trivoie.competence WHERE type = 'macro') AS macros,
               (SELECT count(*) FROM trivoie.competence WHERE type = 'competence') AS competences,
               count(DISTINCT code_rome) AS metiers_avec,
               count(*) AS liens,
               count(*) FILTER (WHERE principale) AS liens_principaux,
               count(DISTINCT code_ogr) AS utilisees
        FROM trivoie.metier_competence""")
    c["moyenne_par_metier"] = round(c["liens"] / c["metiers_avec"], 1) if c["metiers_avec"] else None
    c["uniques"] = ligne(conn, """SELECT count(*) AS n FROM (SELECT code_ogr FROM trivoie.metier_competence
                                  GROUP BY 1 HAVING count(*) = 1) x""")["n"]
    top = lignes(conn, """
        SELECT c.code_ogr, c.libelle, c.type, count(*) AS metiers,
               count(*) FILTER (WHERE mc.principale) AS principale,
               count(DISTINCT left(mc.code_rome, 1)) AS grands_domaines
        FROM trivoie.metier_competence mc JOIN trivoie.competence c USING (code_ogr)
        GROUP BY 1, 2, 3 ORDER BY metiers DESC, 1 LIMIT 20""")
    transversales = lignes(conn, """
        SELECT c.code_ogr, c.libelle, c.type, count(DISTINCT left(mc.code_rome, 1)) AS grands_domaines,
               count(DISTINCT m.code_domaine) AS domaines, count(*) AS metiers
        FROM trivoie.metier_competence mc JOIN trivoie.competence c USING (code_ogr)
        JOIN trivoie.metier m USING (code_rome)
        GROUP BY 1, 2, 3 ORDER BY grands_domaines DESC, domaines DESC, metiers DESC, 1 LIMIT 20""")
    par_objectif = lignes(conn, """
        SELECT c.objectif, count(DISTINCT c.code_ogr) AS competences, count(*) AS liens
        FROM trivoie.metier_competence mc JOIN trivoie.competence c USING (code_ogr)
        GROUP BY 1 ORDER BY liens DESC LIMIT 15""")
    return {"metiers": m, "par_grand_domaine": par_grand_domaine, "par_domaine": par_domaine,
            "competences": c, "top_competences": top, "transversales": transversales,
            "par_objectif": par_objectif,
            "source": citer(src, "rome"),
            "limites": ["Le statut cadre n'est pas renseigné pour une partie des fiches ROME.",
                        "Seuls les 8 métiers pilotes sont reliés à une famille FAP."]}


def liste(conn, q=None, grand_domaine=None):
    """Catalogue des métiers ; q cherche dans le libellé, le code, le domaine et les mots-clés."""
    filtres, p = ["TRUE"], {}
    if q:
        p["q"] = f"%{q.strip()}%"
        filtres.append("""(m.libelle ILIKE %(q)s OR m.code_rome ILIKE %(q)s
            OR m.libelle_domaine ILIKE %(q)s
            OR EXISTS (SELECT 1 FROM trivoie.mot_cle_metier k
                       WHERE k.code_rome = m.code_rome AND k.mot_cle ILIKE %(q)s))""")
    if grand_domaine:
        p["gd"] = grand_domaine
        filtres.append("left(m.code_rome, 1) = %(gd)s")
    rows = lignes(conn, f"""
        SELECT m.code_rome, m.libelle, m.code_domaine, m.libelle_domaine, m.emploi_cadre,
               m.pilote, round(m.rang_ia_pct, 1) AS rang_ia_pct,
               NULLIF(m.code_rome_parent, m.code_rome) AS code_rome_parent,
               (SELECT string_agg(DISTINCT f.code_fap, ', ') FROM trivoie.metier_fap f
                WHERE f.code_rome = m.code_rome AND f.statut IN ('confirme', 'confirme_indirect')) AS fap,
               (SELECT count(*) FROM trivoie.metier_competence mc WHERE mc.code_rome = m.code_rome) AS competences,
               (SELECT count(*) FROM trivoie.mot_cle_metier k WHERE k.code_rome = m.code_rome) AS mots_cles
        FROM trivoie.metier m WHERE {' AND '.join(filtres)} ORDER BY m.code_rome""", p)
    return rows


def fiche(conn, code_rome):
    src = sources(conn)
    m = ligne(conn, """
        SELECT m.code_rome, m.libelle, m.code_domaine, m.libelle_domaine, m.emploi_cadre, m.pilote,
               m.rang_ia_pct, m.ia_methode, m.ia_code_rome_origine,
               NULLIF(m.code_rome_parent, m.code_rome) AS code_rome_parent, p.libelle AS libelle_parent
        FROM trivoie.metier m LEFT JOIN trivoie.metier p ON p.code_rome = m.code_rome_parent
        WHERE m.code_rome = %s""", (code_rome,))
    if m is None:
        raise Introuvable(code_rome)
    if m["code_rome_parent"] is None:
        m["libelle_parent"] = None
    m["grand_domaine"] = GRANDS_DOMAINES.get(code_rome[0])
    m["enfants"] = lignes(conn, """SELECT code_rome, libelle FROM trivoie.metier
        WHERE code_rome_parent = %s AND code_rome <> %s ORDER BY 1""", (code_rome, code_rome))
    m["fap"] = lignes(conn, """
        SELECT mf.code_fap, f.libelle, f.niveau, mf.qualification, mf.statut, mf.methode, mf.par_defaut
        FROM trivoie.metier_fap mf JOIN trivoie.fap f USING (code_fap)
        WHERE mf.code_rome = %s ORDER BY mf.par_defaut DESC, mf.qualification""", (code_rome,))
    m["competences"] = lignes(conn, """
        SELECT c.code_ogr, c.libelle, c.type, mc.principale, macro.libelle AS macro, c.objectif
        FROM trivoie.metier_competence mc JOIN trivoie.competence c USING (code_ogr)
        LEFT JOIN trivoie.competence macro ON macro.code_ogr = c.code_ogr_macro
        WHERE mc.code_rome = %s ORDER BY mc.principale DESC, c.objectif, c.libelle""", (code_rome,))
    m["mots_cles"] = lignes(conn, """
        SELECT type, mot_cle, coeur_de_metier FROM trivoie.mot_cle_metier
        WHERE code_rome = %s ORDER BY type, coeur_de_metier DESC NULLS LAST, mot_cle""", (code_rome,))
    m["passerelles"] = ligne(conn, """
        SELECT (SELECT count(*) FROM trivoie.passerelle WHERE code_rome = %(c)s) AS sortantes,
               (SELECT count(*) FROM trivoie.passerelle WHERE code_rome_cible = %(c)s) AS entrantes""",
        {"c": code_rome})
    m["formations"] = ligne(conn, """SELECT count(*) AS n FROM trivoie.formation_metier
                                     WHERE code_rome = %s""", (code_rome,))["n"]
    m["sources"] = {k: citer(src, k) for k in ("rome", "lift", "metier_fap", "mots_cles", "formations")}
    return m
