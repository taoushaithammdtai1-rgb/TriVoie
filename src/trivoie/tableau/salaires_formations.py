"""Salaires et formations (R04, R06, R07).

Salaires : uniquement le net médian mensuel Dares 2023-2025, national, par code FAP.
Toutes les valeurs sont donc comparables entre elles ; il n'y a ni minimum, ni maximum,
ni découpage territorial. Formations : extrait Mon Compte Formation des métiers pilotes.
Un nombre de formations n'est ni un nombre de places ni un nombre d'apprenants.
"""
from trivoie.tableau.barometre import Introuvable
from trivoie.tableau.commun import ANNEE_BMO, citer, ligne, lignes, part, sources


def salaires(conn):
    src = sources(conn)
    resume = ligne(conn, """
        SELECT count(*) AS enregistrements, count(DISTINCT code_fap) AS familles,
               min(montant) AS minimum, max(montant) AS maximum,
               round(percentile_cont(0.5) WITHIN GROUP (ORDER BY montant)::numeric) AS mediane,
               count(*) FILTER (WHERE methode = 'directe') AS directs,
               count(*) FILTER (WHERE methode = 'fap_parente') AS replis
        FROM trivoie.salaire WHERE nature = 'net' AND type = 'median'""")
    par_niveau = lignes(conn, """
        SELECT s.niveau_fap AS niveau, count(*) AS enregistrements,
               min(s.montant) AS minimum, max(s.montant) AS maximum,
               round(percentile_cont(0.5) WITHIN GROUP (ORDER BY s.montant)::numeric) AS mediane
        FROM trivoie.salaire s WHERE s.nature = 'net' GROUP BY 1 ORDER BY 1""")
    # Niveau 228 : celui de la demande BMO, le plus fin qui couvre presque tout.
    familles = lignes(conn, """
        SELECT s.code_fap, f.libelle, s.montant, s.methode, s.periode,
               p22.code_fap AS code_famille, p22.libelle AS famille
        FROM trivoie.salaire s JOIN trivoie.fap f ON f.code_fap = s.code_fap
        LEFT JOIN trivoie.fap p86 ON p86.code_fap = f.code_parent
        LEFT JOIN trivoie.fap p22 ON p22.code_fap = p86.code_parent
        WHERE s.nature = 'net' AND s.type = 'median' AND f.niveau = 228
        ORDER BY s.montant DESC""")
    par_famille = {}
    for f in familles:
        par_famille.setdefault((f["code_famille"], f["famille"]), []).append(f["montant"])
    boites = []
    for (code, nom), valeurs in par_famille.items():
        v = sorted(valeurs)
        q = lambda x: v[min(len(v) - 1, round(x * (len(v) - 1)))]
        boites.append({"code_famille": code, "famille": nom, "n": len(v),
                       "min": v[0], "q1": q(.25), "mediane": q(.5), "q3": q(.75), "max": v[-1]})
    boites.sort(key=lambda b: -b["mediane"])
    pilotes = lignes(conn, """
        SELECT m.code_rome, m.libelle, mf.code_fap, f.libelle AS libelle_fap, s.montant, s.methode
        FROM trivoie.metier m
        JOIN trivoie.metier_fap mf ON mf.code_rome = m.code_rome AND mf.par_defaut
        JOIN trivoie.fap f ON f.code_fap = mf.code_fap
        LEFT JOIN trivoie.salaire s ON s.code_fap = mf.code_fap AND s.nature = 'net' AND s.type = 'median'
        ORDER BY s.montant DESC NULLS LAST""")
    return {"resume": resume, "par_niveau": par_niveau, "familles": familles,
            "boites": boites, "pilotes": pilotes,
            "source": citer(src, "dares_salaire", "France entière"),
            "limites": ["Net médian mensuel 2023-2025, national : pas de comparaison entre territoires.",
                        "Pas de minimum ni de maximum par métier : la variation salariale n'est pas mesurable.",
                        "Le salaire d'un métier est celui de sa famille FAP retenue.",
                        "Repli 341 -> 228 quand le code fin n'a pas de valeur (méthode « fap_parente »)."]}


def _histogramme(conn, colonne, bornes, ou="TRUE", p=None):
    """Effectifs par tranche [bornes[i], bornes[i+1]) ; la dernière tranche est ouverte."""
    cas = " ".join(f"WHEN f.{colonne} < {b} THEN {i}" for i, b in enumerate(bornes[1:]))
    rows = lignes(conn, f"""SELECT CASE {cas} ELSE {len(bornes) - 1} END AS i, count(*) AS n
        FROM trivoie.formation f WHERE f.{colonne} IS NOT NULL AND {ou} GROUP BY 1 ORDER BY 1""", p)
    comptes = {r["i"]: r["n"] for r in rows}
    libelles = [f"{a}–{b}" for a, b in zip(bornes, bornes[1:])] + [f"{bornes[-1]} et plus"]
    return [{"tranche": l, "n": comptes.get(i, 0)} for i, l in enumerate(libelles)]


def _territoire(conn, code_region, code_departement):
    if code_departement:
        t = ligne(conn, "SELECT libelle FROM trivoie.departement WHERE code_departement = %s",
                  (code_departement,))
    elif code_region:
        t = ligne(conn, "SELECT libelle FROM trivoie.region WHERE code_region = %s", (code_region,))
    else:
        return "France entière"
    if t is None:
        raise Introuvable(code_departement or code_region)
    return t["libelle"]


def _filtres_formation(code_rome, code_departement, code_region):
    """Clause SQL sur la formation « f » et ses paramètres. Un filtre territorial écarte
    les formations sans département (souvent à distance)."""
    filtres, p = ["TRUE"], {}
    if code_rome:
        filtres.append("EXISTS (SELECT 1 FROM trivoie.formation_metier x "
                       "WHERE x.formation_id = f.id AND x.code_rome = %(rome)s)")
        p["rome"] = code_rome
    if code_departement:
        filtres.append("f.code_departement = %(dep)s")
        p["dep"] = code_departement
    elif code_region:
        filtres.append("f.code_departement IN (SELECT code_departement FROM trivoie.departement "
                       "WHERE code_region = %(reg)s)")
        p["reg"] = code_region
    return " AND ".join(filtres), p


def formations(conn, code_rome=None, code_departement=None, code_region=None):
    """Offre de formation. Les filtres (métier, département ou région) s'appliquent à tous
    les blocs, sauf la carte : elle garde tous les départements, filtrée par métier seulement."""
    src = sources(conn)
    territoire = _territoire(conn, code_region, code_departement)
    ou, p = _filtres_formation(code_rome, code_departement, code_region)
    resume = ligne(conn, f"""
        SELECT count(*) AS formations,
               count(*) FILTER (WHERE EXISTS (SELECT 1 FROM trivoie.formation_metier fm
                                              WHERE fm.formation_id = f.id)) AS liees_metier,
               count(DISTINCT organisme) AS organismes,
               count(*) FILTER (WHERE a_distance) AS a_distance,
               count(*) FILTER (WHERE code_departement IS NULL) AS sans_departement,
               count(*) FILTER (WHERE heures IS NULL) AS sans_duree,
               round(percentile_cont(0.5) WITHIN GROUP (ORDER BY prix_ttc)::numeric) AS prix_median,
               round(percentile_cont(0.5) WITHIN GROUP (ORDER BY heures)::numeric) AS heures_median,
               max(date_extraction) AS date_extraction
        FROM trivoie.formation f WHERE {ou}""", p)
    resume["part_distance"] = part(resume["a_distance"], resume["formations"])
    resume["metiers"] = ligne(conn, f"""SELECT count(DISTINCT fm.code_rome) AS n
        FROM trivoie.formation_metier fm JOIN trivoie.formation f ON f.id = fm.formation_id
        WHERE {ou}""", p)["n"]
    par_metier = lignes(conn, f"""
        SELECT m.code_rome, m.libelle, m.pilote, count(*) AS formations,
               count(*) FILTER (WHERE f.a_distance) AS a_distance,
               count(DISTINCT f.organisme) AS organismes,
               round(percentile_cont(0.5) WITHIN GROUP (ORDER BY f.prix_ttc)::numeric) AS prix_median,
               round(percentile_cont(0.5) WITHIN GROUP (ORDER BY f.heures)::numeric) AS heures_median,
               string_agg(DISTINCT fm.methode, ', ') AS methodes
        FROM trivoie.formation_metier fm JOIN trivoie.formation f ON f.id = fm.formation_id
        JOIN trivoie.metier m ON m.code_rome = fm.code_rome
        WHERE {ou}
        GROUP BY 1, 2, 3 ORDER BY formations DESC""", p)
    carte, pc = _filtres_formation(code_rome, None, None)
    par_departement = lignes(conn, f"""
        SELECT d.code_departement, d.libelle, d.code_region, count(f.id) AS formations
        FROM trivoie.departement d
        LEFT JOIN trivoie.formation f ON f.code_departement = d.code_departement AND {carte}
        GROUP BY 1, 2, 3 ORDER BY formations DESC, 1""", pc)
    organismes = lignes(conn, f"""
        SELECT organisme, count(*) AS formations FROM trivoie.formation f
        WHERE organisme IS NOT NULL AND {ou} GROUP BY 1 ORDER BY 2 DESC, 1 LIMIT 15""", p)
    catalogue = lignes(conn, f"""
        SELECT f.id, f.numero_formation, f.intitule, f.organisme, f.code_departement,
               f.heures, f.prix_ttc, f.a_distance, f.date_extraction,
               (SELECT string_agg(fm.code_rome, ', ' ORDER BY fm.rang) FROM trivoie.formation_metier fm
                WHERE fm.formation_id = f.id) AS metiers
        FROM trivoie.formation f WHERE {ou}
        ORDER BY f.intitule, f.code_departement NULLS LAST LIMIT 500""", p)
    limites = ["Extrait limité aux formations des 8 métiers pilotes (et métiers liés).",
               "Un nombre de formations n'est ni un nombre de places ni un nombre d'apprenants.",
               "Durée de 0 heure dans la source : durée inconnue.",
               "Une formation sans département est souvent proposée à distance."]
    if code_region or code_departement:
        limites.append("Filtre territorial : les formations sans département ne sont pas comptées.")
    return {"territoire": territoire, "code_rome": code_rome,
            "resume": resume, "par_metier": par_metier, "par_departement": par_departement,
            "organismes": organismes,
            "durees": _histogramme(conn, "heures", [0, 35, 70, 150, 300, 600], ou, p),
            "prix": _histogramme(conn, "prix_ttc", [0, 500, 1000, 2000, 4000, 8000], ou, p),
            "catalogue": catalogue, "catalogue_total": resume["formations"],
            "source": citer(src, "formations", territoire),
            "limites": limites}


def adequation(conn, code_region=None, annee=ANNEE_BMO):
    """Matrice demande / formations pour les métiers pilotes (R07).

    Demande = projets BMO de la FAP par défaut ; offre = formations référencées. Avec une
    région, les deux sont limités à ses départements. Les seuils « élevé / faible » sont
    les médianes des métiers pilotes."""
    src = sources(conn)
    territoire = _territoire(conn, code_region, None)
    sur_v = ("AND v.code_departement IN (SELECT code_departement FROM trivoie.departement "
             "WHERE code_region = %(reg)s)") if code_region else ""
    sur_f = ("AND f.code_departement IN (SELECT code_departement FROM trivoie.departement "
             "WHERE code_region = %(reg)s)") if code_region else ""
    rows = lignes(conn, f"""
        SELECT m.code_rome, m.libelle, mf.code_fap,
               (SELECT sum(projets_min) FROM trivoie.v_demande_fap_departement v
                WHERE v.code_fap = mf.code_fap AND v.annee = %(a)s {sur_v}) AS projets,
               (SELECT sum(difficiles_min) FROM trivoie.v_demande_fap_departement v
                WHERE v.code_fap = mf.code_fap AND v.annee = %(a)s {sur_v}) AS difficiles,
               (SELECT sum(saisonniers_min) FROM trivoie.v_demande_fap_departement v
                WHERE v.code_fap = mf.code_fap AND v.annee = %(a)s {sur_v}) AS saisonniers,
               (SELECT count(*) FROM trivoie.formation_metier fm JOIN trivoie.formation f ON f.id = fm.formation_id
                WHERE fm.code_rome = m.code_rome {sur_f}) AS formations,
               (SELECT count(*) FROM trivoie.metier_competence mc WHERE mc.code_rome = m.code_rome) AS competences
        FROM trivoie.metier m JOIN trivoie.metier_fap mf ON mf.code_rome = m.code_rome AND mf.par_defaut
        WHERE m.pilote ORDER BY m.code_rome""", {"a": annee, "reg": code_region})
    def mediane(vals):
        v = sorted(vals)
        n = len(v)
        return (v[n // 2] + v[(n - 1) // 2]) / 2 if n else None
    seuil_d = mediane([r["projets"] or 0 for r in rows])
    seuil_o = mediane([r["formations"] for r in rows])
    for r in rows:
        r["part_difficile"] = part(r["difficiles"], r["projets"])
        r["par_projet"] = round(r["formations"] / r["projets"], 2) if r["projets"] else None
        d = "elevee" if (r["projets"] or 0) > seuil_d else "faible"
        o = "elevee" if r["formations"] > seuil_o else "faible"
        r["situation"] = f"demande_{d}_offre_{o}"
    return {"territoire": territoire, "metiers": rows, "seuil_demande": seuil_d, "seuil_offre": seuil_o,
            "sources": {"bmo": citer(src, "bmo", territoire), "formations": citer(src, "formations", territoire)},
            "limites": ["Comparaison limitée aux 8 métiers pilotes : seuls métiers reliés à la fois à une FAP et aux formations.",
                        "Plusieurs métiers pilotes partagent la même famille FAP, donc la même demande.",
                        "Seuils « élevé / faible » : médianes des métiers pilotes, pas une norme.",
                        "Mesure une couverture du référentiel, pas les capacités réelles de formation.",
                        "Les compétences enseignées par les formations ne sont pas dans la base : pas d'analyse des compétences manquantes."]
            + (["Filtre régional : les formations sans département (souvent à distance) ne sont pas comptées."]
               if code_region else [])}
