"""Comparateur (module C) : les trois voies et leur classement.

Voies (cahier § « Choix des trois voies ») :
- rester : le métier actuel du profil ;
- evoluer : une passerelle ROME du métier actuel (par défaut la plus proche du profil,
  de préférence parmi les métiers pilotes, dont les données sont complètes) ;
- reconvertir : un métier hors passerelles et hors du domaine actuel (même règle).
L'utilisateur peut choisir un autre métier pour evoluer et reconvertir.

Cinq notes de 0 à 100 (100 = le plus favorable) :
- competences : proximité P entre le profil validé et le métier ;
- formation : 100 x (1 - min(h / H, 1)), h = durée médiane des formations du métier
  (région du profil, sinon France), H = 1 200 heures ;
- demande : rang percentile de la famille FAP parmi les FAP du département du profil
  (sinon de la France entière), projets BMO de l'année ;
- salaire : rang percentile du salaire net médian de la FAP parmi toutes les FAP (Dares) ;
- ia : 100 x (1 - e), e = rang percentile LIFT ramené entre 0 et 1.
Note d'une voie : N = somme(p_k x n_k) / somme(p_k), priorités p_k de 0 à 5.

Règles d'équité : un critère absent pour une voie est retiré pour les trois et signalé ;
deux voies à moins de 5 points sont « très proches ». Les notes comparent des options,
elles ne mesurent pas une chance de réussite.
"""
from trivoie import demande as dem
from trivoie import faisabilite
from trivoie import proximite as prox
from trivoie import salaire as sal
from trivoie import semantique
from trivoie.tableau.commun import ANNEE_BMO, citer, ligne, lignes, sources

CRITERES = ["competences", "formation", "demande", "salaire", "ia", "faisabilite"]
LIBELLES = {"competences": "Compétences", "formation": "Formation courte", "demande": "Demande locale",
            "salaire": "Salaire", "ia": "Faible exposition à l'IA", "faisabilite": "Transition réaliste"}
# Une transition jugée réaliste par le modèle (probabilité >= 0,5) compte comme « évoluer »,
# comme une passerelle du ROME.
SEUIL_EVOLUER = 0.5
PLAFOND_HEURES = 1200
PRIORITE_DEFAUT = 3
ECART_PROCHE = 5
NB_CANDIDATS = 10


class ErreurVoies(ValueError):
    def __init__(self, message, statut=400):
        super().__init__(message)
        self.statut = statut


def _metiers(conn):
    return {m["code_rome"]: m for m in lignes(conn, """
        SELECT code_rome, libelle, code_domaine, pilote, rang_ia_pct, ia_methode FROM trivoie.metier""")}


def sens_du_profil(conn, codes_ogr):
    """{code_ogr: cosinus max avec le profil} si le modèle d'embeddings est là, sinon None."""
    if not semantique.disponible():
        return None
    return semantique.proximite_max(conn, codes_ogr)


def proximites(conn, codes_ogr, sens=None):
    """Proximité du profil avec chaque métier du ROME : {code_rome: Proximite}."""
    src = prox.elements_profil(conn, codes_ogr)
    return {code: prox.proximite_profil(src, code, elements, sens)
            for code, elements in prox.elements_tous_metiers(conn).items()}


def metiers_complets(conn):
    """Métiers reliés à une famille FAP confirmée : demande et salaire disponibles."""
    return {r[0] for r in conn.execute(
        "SELECT DISTINCT code_rome FROM trivoie.metier_fap WHERE statut = ANY(%s)", (list(dem.STATUTS_RETENUS),))}


def candidats(conn, code_rome_actuel, scores, metiers=None, proba=None):
    """Métiers proposés pour « évoluer » et « se reconvertir ».

    - evoluer : passerelles du ROME et transitions jugées réalistes par le modèle ;
    - reconvertir : les autres métiers, hors du domaine actuel.
    Les métiers aux données complètes (demande, salaire) passent en premier : sinon la règle
    d'équité retirerait ces critères pour les trois voies."""
    metiers = metiers or _metiers(conn)
    if code_rome_actuel not in metiers:
        raise ErreurVoies("Métier actuel inconnu : choisissez-le dans votre profil.")
    passerelles = {r[0] for r in conn.execute(
        "SELECT code_rome_cible FROM trivoie.passerelle WHERE code_rome = %s", (code_rome_actuel,))}
    domaine = metiers[code_rome_actuel]["code_domaine"]
    complets = metiers_complets(conn)
    proba = proba or {}

    def fiche(code):
        p = scores[code]
        m = metiers[code]
        return {"code_rome": code, "libelle": m["libelle"], "pilote": m["pilote"], "complet": code in complets,
                "passerelle": code in passerelles,
                "faisabilite": round(100 * proba[code]) if code in proba else None,
                "proximite": p.arrondi, "acquises": p.acquises, "proches": p.proches, "a_developper": p.a_developper}

    autres = [c for c in scores if c != code_rome_actuel]
    proches = {c for c in autres if c in passerelles or proba.get(c, 0) >= SEUIL_EVOLUER}
    evoluer = sorted(proches, key=lambda c: (c not in complets, -proba.get(c, 0), -scores[c].score, c))
    reconvertir = sorted((c for c in autres if c not in proches and metiers[c]["code_domaine"] != domaine),
                         key=lambda c: (c not in complets, -scores[c].score, c))

    def couper(liste):
        avec = [c for c in liste if c in complets]
        sans = [c for c in liste if c not in complets]
        return [fiche(c) for c in avec + sans[:max(0, NB_CANDIDATS - len(avec))]]
    return {"evoluer": couper(evoluer), "reconvertir": couper(reconvertir)}


# --- Notes -------------------------------------------------------------------------------
def _region_du_departement(conn, code_departement):
    if not code_departement:
        return None
    r = conn.execute("SELECT code_region FROM trivoie.departement WHERE code_departement = %s",
                     (code_departement,)).fetchone()
    return r[0] if r else None


def note_formation(conn, code_rome, code_region):
    """(note, détail) ou (None, raison)."""
    filtre = "AND d.code_region = %(reg)s" if code_region else ""
    d = ligne(conn, f"""
        SELECT count(*) AS nombre, count(f.heures) AS avec_duree,
               percentile_cont(0.5) WITHIN GROUP (ORDER BY f.heures) AS heures_median,
               percentile_cont(0.5) WITHIN GROUP (ORDER BY f.prix_ttc) AS prix_median
        FROM trivoie.formation_metier fm JOIN trivoie.formation f ON f.id = fm.formation_id
        LEFT JOIN trivoie.departement d ON d.code_departement = f.code_departement
        WHERE fm.code_rome = %(rome)s {filtre}""", {"rome": code_rome, "reg": code_region})
    if not d["avec_duree"] and code_region:
        return note_formation(conn, code_rome, None)
    if not d["avec_duree"]:
        return None, "aucune formation avec une durée connue"
    h = float(d["heures_median"])
    d["heures_median"] = round(h)
    d["prix_median"] = round(float(d["prix_median"])) if d["prix_median"] is not None else None
    d["territoire"] = "région" if code_region else "France"
    d["exemples"] = lignes(conn, f"""
        SELECT f.intitule, f.organisme, f.heures, f.prix_ttc, f.a_distance
        FROM trivoie.formation_metier fm JOIN trivoie.formation f ON f.id = fm.formation_id
        LEFT JOIN trivoie.departement d ON d.code_departement = f.code_departement
        WHERE fm.code_rome = %(rome)s AND f.heures IS NOT NULL {filtre}
        ORDER BY fm.rang, f.heures, f.prix_ttc LIMIT 3""", {"rome": code_rome, "reg": code_region})
    return round(100 * (1 - min(h / PLAFOND_HEURES, 1)), 1), d


def note_demande(conn, fap, code_departement):
    if fap is None:
        return None, "métier relié à aucune famille FAP confirmée"
    if code_departement:
        d = dem.demande_fap_departement(conn, fap["code_fap"], code_departement)
        if d is None:
            return None, f"aucun projet BMO {ANNEE_BMO} dans le département"
        return float(d["note"]), {"code_fap": fap["code_fap"], "projets": d["projets_min"],
                                  "exact": d["projets_exact"], "territoire": f"département {code_departement}"}
    rangs = lignes(conn, """
        SELECT code_fap, sum(projets_min) AS projets,
               round((100 * percent_rank() OVER (ORDER BY sum(projets_min)))::numeric, 1) AS note
        FROM trivoie.v_demande_fap_departement WHERE annee = %s GROUP BY code_fap""", (ANNEE_BMO,))
    r = next((x for x in rangs if x["code_fap"] == fap["code_fap"]), None)
    if r is None:
        return None, f"aucun projet BMO {ANNEE_BMO} pour cette famille"
    return float(r["note"]), {"code_fap": fap["code_fap"], "projets": r["projets"], "territoire": "France entière"}


def note_salaire(conn, fap):
    if fap is None:
        return None, "métier relié à aucune famille FAP confirmée"
    s = sal.salaire_net_median(conn, fap["code_fap"])
    if s is None:
        return None, "pas de salaire net médian Dares pour cette famille"
    rang = ligne(conn, """
        SELECT round((100 * (count(*) FILTER (WHERE montant < %(m)s))::numeric
                      / NULLIF(count(*) - 1, 0)), 1) AS note
        FROM trivoie.salaire WHERE nature = 'net' AND type = 'median' AND periode = %(p)s""",
                 {"m": s["montant"], "p": sal.PERIODE})
    return float(min(rang["note"] or 0, 100)), {"code_fap": fap["code_fap"], "montant": float(s["montant"]),
                                               "methode": s["methode"], "periode": s["periode"]}


def note_ia(metier):
    if metier["rang_ia_pct"] is None:
        return None, "métier absent de l'indice LIFT"
    e = float(metier["rang_ia_pct"]) / 100
    return round(100 * (1 - e), 1), {"rang_pct": round(float(metier["rang_ia_pct"]), 1),
                                     "methode": metier["ia_methode"]}


def _ecarts(conn, codes_ogr, code_rome, sens=None, limite=8):
    """Compétences principales du métier, réparties en acquises / proches / à développer."""
    src = prox.elements_profil(conn, codes_ogr)
    codes = {e[0] for e in src}
    macros = {e[3] for e in src if e[3]}
    objectifs = {e[4] for e in src if e[4]}
    res = {"acquises": [], "proches": [], "a_developper": []}
    for e in lignes(conn, """
            SELECT v.code_ogr, c.libelle, v.code_ogr_macro, v.code_objectif FROM trivoie.v_element_metier v
            JOIN trivoie.competence c USING (code_ogr)
            WHERE v.code_rome = %s AND v.principale ORDER BY c.libelle""", (code_rome,)):
        v = prox.valeur_element(e["code_ogr"], e["code_ogr_macro"], e["code_objectif"], codes, macros,
                                objectifs, sens)
        cat = "acquises" if v >= 1 else "proches" if v > 0 else "a_developper"
        if len(res[cat]) < limite:
            res[cat].append({"code_ogr": e["code_ogr"], "libelle": e["libelle"]})
    return res


def note_faisabilite(nom, code_rome, proba):
    if nom == "rester":
        return 100.0, {"texte": "pas de changement de métier"}
    if proba is None:
        return None, "modèle de faisabilité non entraîné"
    if code_rome not in proba:
        return None, "métier sans compétences dans le ROME"
    return round(100 * proba[code_rome], 1), {"probabilite": round(proba[code_rome], 3)}


def evaluer_voie(conn, nom, code_rome, codes_ogr, scores, metiers, profil, src, sens=None, proba=None):
    m = metiers[code_rome]
    region = _region_du_departement(conn, profil.get("code_departement"))
    fap = dem.fap_retenue(conn, code_rome, profil.get("qualification"))
    p = scores[code_rome]
    notes, details, manques = {}, {}, {}
    notes["competences"] = round(p.score, 1)
    details["competences"] = {"acquises": p.acquises, "proches": p.proches, "a_developper": p.a_developper,
                              "sens": sens is not None,
                              "ecarts": _ecarts(conn, codes_ogr, code_rome, sens)}
    for critere, (n, d) in (("formation", note_formation(conn, code_rome, region)),
                            ("demande", note_demande(conn, fap, profil.get("code_departement"))),
                            ("salaire", note_salaire(conn, fap)),
                            ("ia", note_ia(m)),
                            ("faisabilite", note_faisabilite(nom, code_rome, proba))):
        if n is None:
            manques[critere] = d
        else:
            notes[critere], details[critere] = n, d
    return {"voie": nom, "code_rome": code_rome, "libelle": m["libelle"], "pilote": m["pilote"],
            "fap": fap["code_fap"] if fap else None, "notes": notes, "details": details, "manques": manques,
            "sources": {"competences": citer(src, "rome"), "formation": citer(src, "formations"),
                        "demande": citer(src, "bmo"), "salaire": citer(src, "dares_salaire", "France entière"),
                        "ia": citer(src, "lift"),
                        "faisabilite": {"nom": "Modèle appris sur les passerelles du ROME", "producteur": "TriVoie "
                                        "(apprentissage sur les passerelles France Travail)", "version": None,
                                        "date": None, "territoire": "France"}}}


def lire_priorites(priorites):
    res = {}
    for k in CRITERES:
        v = (priorites or {}).get(k, PRIORITE_DEFAUT)
        try:
            v = int(v)
        except (TypeError, ValueError):
            raise ErreurVoies(f"Priorité invalide pour {k}.") from None
        if not 0 <= v <= 5:
            raise ErreurVoies("Chaque priorité va de 0 à 5.")
        res[k] = v
    if not any(res.values()):
        raise ErreurVoies("Donnez une priorité d'au moins 1 à un critère.")
    return res


def classer(voies, priorites):
    """Applique les priorités et les règles d'équité ; trie les voies (modifie les dicts)."""
    retires = sorted({k for v in voies for k in CRITERES if k not in v["notes"]}, key=CRITERES.index)
    retenus = [k for k in CRITERES if k not in retires and priorites[k] > 0]
    limites = []
    for k in retires:
        quelles = [f"{v['libelle']} ({v['manques'][k]})" for v in voies if k in v["manques"]]
        limites.append(f"Critère « {LIBELLES[k]} » retiré pour les trois voies : donnée absente pour "
                       + " ; ".join(quelles) + ".")
    somme = sum(priorites[k] for k in retenus)
    for v in voies:
        v["note"] = round(sum(priorites[k] * v["notes"][k] for k in retenus) / somme, 1) if somme else None
    ordre = sorted(voies, key=lambda v: -(v["note"] or 0))
    for i, v in enumerate(ordre):
        v["rang"] = i + 1
    proches = []
    for a, b in zip(ordre, ordre[1:]):
        if a["note"] is not None and b["note"] is not None and a["note"] - b["note"] < ECART_PROCHE:
            proches.append([a["voie"], b["voie"]])
    if not somme:
        limites.append("Aucun critère commun aux trois voies avec une priorité non nulle.")
    return {"criteres_retenus": retenus, "criteres_retires": retires, "voies_tres_proches": proches,
            "limites": limites}


def comparer(conn, profil, codes_ogr, evoluer=None, reconvertir=None, priorites=None):
    """Les trois voies d'un profil validé, notées et classées."""
    if not profil.get("valide"):
        raise ErreurVoies("Validez d'abord votre profil.", 409)
    actuel = profil.get("code_rome_actuel")
    if not actuel:
        raise ErreurVoies("Indiquez votre métier actuel dans votre profil.", 409)
    if not codes_ogr:
        raise ErreurVoies("Votre profil ne contient aucune compétence validée.", 409)
    prio = lire_priorites(priorites)
    metiers = _metiers(conn)
    sens = sens_du_profil(conn, codes_ogr)
    scores = proximites(conn, codes_ogr, sens)
    proba = faisabilite.predire(conn, actuel, list(metiers))
    cands = candidats(conn, actuel, scores, metiers, proba)
    choix = {}
    for nom, code, liste in (("evoluer", evoluer, cands["evoluer"]), ("reconvertir", reconvertir, cands["reconvertir"])):
        if code:
            if code not in metiers or code == actuel:
                raise ErreurVoies(f"Métier {code} impossible pour « {nom} ».")
            choix[nom] = code
        elif liste:
            choix[nom] = liste[0]["code_rome"]
    src = sources(conn)
    voies = [evaluer_voie(conn, "rester", actuel, codes_ogr, scores, metiers, profil, src, sens, proba)]
    for nom in ("evoluer", "reconvertir"):
        if nom in choix:
            voies.append(evaluer_voie(conn, nom, choix[nom], codes_ogr, scores, metiers, profil, src, sens, proba))
    classement = classer(voies, prio)
    modele = faisabilite.charger()
    return {"voies": voies, "priorites": prio, "candidats": cands, "libelles": LIBELLES,
            "methodes": {"sens": sens is not None,
                         "faisabilite": modele["rapport"] if modele else None},
            "plafond_heures": PLAFOND_HEURES, **classement,
            "avertissement": "Ces notes comparent trois options entre elles. "
                             "Elles ne mesurent pas une chance de réussite."}
