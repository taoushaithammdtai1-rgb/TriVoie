"""Marché du travail (R03, R05, R08) : demande BMO par famille FAP et par territoire.

La demande BMO existe par famille FAP (niveau 228), pas par métier ROME. Les sommes
ignorent les valeurs masquées : ce sont des minimums quand des lignes sont masquées.
Une intention d'embauche n'est pas un poste vacant.
"""
from trivoie.tableau.barometre import Introuvable
from trivoie.tableau.commun import ANNEE_BMO, CLAUSE_FAP, citer, fap as lire_fap, ligne, lignes, part, sources

# Seuil de projets pour classer les familles « en tension » par la part difficile :
# sous ce seuil, une part calculée sur quelques projets n'a pas de sens.
SEUIL_TENSION = 100


def _filtre(code_region, code_departement):
    """Clause SQL sur l'alias de departement « d », et ses paramètres."""
    if code_departement:
        return "d.code_departement = %(dep)s", {"dep": code_departement}
    if code_region:
        return "d.code_region = %(reg)s", {"reg": code_region}
    return "TRUE", {}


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


def _ajouter_parts(rows):
    for r in rows:
        r["part_difficile"] = part(r["difficiles"], r["projets"])
        r["part_saisonnier"] = part(r["saisonniers"], r["projets"])
    return rows


def marche(conn, code_region=None, code_departement=None, code_fap=None, annee=ANNEE_BMO):
    """Demande BMO d'un territoire. Avec code_fap (tout niveau), les totaux, la carte,
    les bassins et les régions ne comptent que cette famille ; les listes de familles
    restent celles du territoire, pour pouvoir en choisir une autre."""
    territoire = _territoire(conn, code_region, code_departement)
    clause, p = _filtre(code_region, code_departement)
    p["annee"] = annee
    famille = None
    clause_fap = "TRUE"
    if code_fap:
        famille = lire_fap(conn, code_fap)
        if famille is None:
            raise Introuvable(f"famille {code_fap}")
        p["fap"] = code_fap
        clause_fap = f"dl.code_fap {CLAUSE_FAP}"

    totaux = ligne(conn, f"""
        SELECT COALESCE(sum(dl.projets), 0) AS projets,
               COALESCE(sum(dl.difficiles), 0) AS difficiles,
               COALESCE(sum(dl.saisonniers), 0) AS saisonniers,
               count(DISTINCT dl.code_fap) FILTER (WHERE dl.projets > 0) AS familles,
               count(DISTINCT dl.code_departement) AS departements,
               count(DISTINCT dl.code_bassin) AS bassins,
               count(*) FILTER (WHERE dl.projets_masque) AS lignes_masquees,
               count(*) AS lignes
        FROM trivoie.demande_locale dl JOIN trivoie.departement d USING (code_departement)
        WHERE dl.annee = %(annee)s AND {clause} AND {clause_fap}""", p)
    _ajouter_parts([totaux])

    familles = _ajouter_parts(lignes(conn, f"""
        SELECT v.code_fap, f.libelle, p22.code_fap AS code_famille, p22.libelle AS famille,
               sum(v.projets_min) AS projets, sum(v.difficiles_min) AS difficiles,
               sum(v.saisonniers_min) AS saisonniers, bool_and(v.projets_exact) AS exact,
               count(DISTINCT v.code_departement) AS departements
        FROM trivoie.v_demande_fap_departement v
        JOIN trivoie.departement d USING (code_departement)
        JOIN trivoie.fap f ON f.code_fap = v.code_fap
        LEFT JOIN trivoie.fap p86 ON p86.code_fap = f.code_parent
        LEFT JOIN trivoie.fap p22 ON p22.code_fap = p86.code_parent
        WHERE v.annee = %(annee)s AND {clause}
        GROUP BY v.code_fap, f.libelle, p22.code_fap, p22.libelle
        HAVING sum(v.projets_min) > 0
        ORDER BY projets DESC, v.code_fap""", p))
    metiers = lignes(conn, """
        SELECT mf.code_fap, m.code_rome, m.libelle FROM trivoie.metier_fap mf
        JOIN trivoie.metier m USING (code_rome)
        WHERE mf.statut IN ('confirme', 'confirme_indirect') ORDER BY 2""")
    for f in familles:
        f["metiers_pilotes"] = [{"code_rome": m["code_rome"], "libelle": m["libelle"]}
                                for m in metiers if m["code_fap"] == f["code_fap"]]

    grandes_familles = {}
    for f in familles:
        g = grandes_familles.setdefault(f["code_famille"], {
            "code_famille": f["code_famille"], "famille": f["famille"],
            "projets": 0, "difficiles": 0, "saisonniers": 0})
        for k in ("projets", "difficiles", "saisonniers"):
            g[k] += f[k]
    grandes_familles = _ajouter_parts(sorted(grandes_familles.values(), key=lambda g: -g["projets"]))

    # La carte et le tableau des départements montrent toute la région du département
    # choisi (il y est mis en évidence par l'interface), pas ce seul département.
    clause_carte, p_carte = _filtre(code_region, None) if code_region else (clause, {})
    p_carte = {**p, **p_carte}
    departements = _ajouter_parts(lignes(conn, f"""
        SELECT d.code_departement, d.libelle, d.code_region,
               COALESCE(sum(dl.projets), 0) AS projets,
               COALESCE(sum(dl.difficiles), 0) AS difficiles,
               COALESCE(sum(dl.saisonniers), 0) AS saisonniers,
               count(DISTINCT dl.code_fap) FILTER (WHERE dl.projets > 0) AS familles
        FROM trivoie.demande_locale dl JOIN trivoie.departement d USING (code_departement)
        WHERE dl.annee = %(annee)s AND {clause_carte} AND {clause_fap}
        GROUP BY d.code_departement, d.libelle, d.code_region ORDER BY projets DESC""", p_carte))

    bassins = _ajouter_parts(lignes(conn, f"""
        SELECT b.code_bassin, b.libelle,
               COALESCE(sum(dl.projets), 0) AS projets,
               COALESCE(sum(dl.difficiles), 0) AS difficiles,
               COALESCE(sum(dl.saisonniers), 0) AS saisonniers,
               count(DISTINCT dl.code_fap) FILTER (WHERE dl.projets > 0) AS familles
        FROM trivoie.demande_locale dl JOIN trivoie.departement d USING (code_departement)
        JOIN trivoie.bassin_emploi b USING (code_bassin)
        WHERE dl.annee = %(annee)s AND {clause} AND {clause_fap}
        GROUP BY b.code_bassin, b.libelle ORDER BY projets DESC""", p))

    regions = _ajouter_parts(lignes(conn, f"""
        SELECT r.code_region, r.libelle,
               COALESCE(sum(dl.projets), 0) AS projets,
               COALESCE(sum(dl.difficiles), 0) AS difficiles,
               COALESCE(sum(dl.saisonniers), 0) AS saisonniers,
               count(DISTINCT dl.code_fap) FILTER (WHERE dl.projets > 0) AS familles
        FROM trivoie.demande_locale dl JOIN trivoie.departement d USING (code_departement)
        JOIN trivoie.region r USING (code_region)
        WHERE dl.annee = %(annee)s AND {clause_fap}
        GROUP BY r.code_region, r.libelle ORDER BY projets DESC""", {"annee": annee, "fap": code_fap}))

    tension = sorted((f for f in familles if f["projets"] >= SEUIL_TENSION),
                     key=lambda f: (-f["part_difficile"], -f["projets"]))
    saisonnieres = sorted((f for f in familles if f["saisonniers"] > 0),
                          key=lambda f: (-f["saisonniers"], f["code_fap"]))
    return {
        "annee": annee, "territoire": territoire,
        "code_region": code_region, "code_departement": code_departement, "fap": famille,
        "totaux": totaux, "familles": familles,
        "tension": tension[:20], "seuil_tension": SEUIL_TENSION,
        "saisonnieres": saisonnieres[:20],
        "grandes_familles": grandes_familles,
        "departements": departements, "bassins": bassins, "regions": regions,
        "source": citer(sources(conn), "bmo", territoire),
        "source_france": citer(sources(conn), "bmo", "France entière"),
        "limites": [
            "BMO mesure des intentions d'embauche déclarées, pas des postes vacants.",
            "Une seule année disponible (BMO 2026) : pas d'évolution dans le temps.",
            "La saisonnalité est un total annuel : les mois de recrutement ne sont pas connus.",
            "Les valeurs masquées par France Travail sont exclues des sommes (minimums).",
        ],
    }
