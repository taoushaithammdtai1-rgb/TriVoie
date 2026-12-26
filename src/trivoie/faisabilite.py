"""Faisabilité d'une transition entre deux métiers (machine learning supervisé).

    python -m trivoie.faisabilite        (depuis src/ ; ou .venv\\Scripts\\python src\\trivoie\\faisabilite.py)

Question apprise : « passer du métier A au métier B est-il une transition réaliste ? »

- Exemples positifs : les 18 601 passerelles du ROME (transitions reconnues par France Travail).
- Exemples négatifs : des couples (A, B) sans passerelle, tirés au hasard, pour moitié dans
  le même grand domaine que A (exemples « difficiles »), 3 négatifs par positif.
- Variables (aucune n'utilise les passerelles) : proximité des compétences par l'arborescence
  du ROME et par le sens (embeddings), mots-clés de CV communs, même domaine, même fiche
  parente, écart d'exposition à l'IA, passage cadre / non cadre, taille des fiches.
- Modèle : HistGradientBoostingClassifier (scikit-learn).
- Évaluation : validation croisée groupée par métier de départ (GroupKFold, 5 plis) : un
  métier de départ n'est jamais à la fois en apprentissage et en test. Comparaison avec
  la proximité seule (référence).

Le modèle ne dit pas si une personne réussira : il estime si la transition ressemble à celles
que le ROME reconnaît. Sa note est un critère parmi d'autres, réglable par l'utilisateur.
"""
import datetime as dt
import json
import random
import sys
from pathlib import Path

import numpy as np

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from trivoie import db, semantique
from trivoie import proximite as prox

FICHIER = db.RACINE / "data" / "processed" / "modeles" / "faisabilite.joblib"
RAPPORT = db.RACINE / "docs" / "faisabilite_modele.json"
NEGATIFS_PAR_POSITIF = 3
GRAINE = 2026
VARIABLES = ["prox_arbre", "prox_sens", "acquises_part", "a_developper_part", "mots_cles_jaccard",
             "meme_grand_domaine", "meme_domaine", "meme_parent", "ecart_ia", "ecart_ia_abs",
             "cadre_source", "cadre_cible", "taille_ratio"]


class Contexte:
    """Données des métiers chargées une fois (une requête par table)."""

    def __init__(self, conn):
        self.conn = conn
        self.metiers = {r[0]: {"domaine": r[1], "parent": r[2], "ia": float(r[3]) if r[3] is not None else None,
                               "cadre": r[4]}
                        for r in conn.execute("SELECT code_rome, code_domaine, code_rome_parent, rang_ia_pct, "
                                              "emploi_cadre FROM trivoie.metier")}
        self.elements = prox.elements_tous_metiers(conn)
        self.mots = {}
        for code_rome, mot in conn.execute("SELECT code_rome, lower(mot_cle) FROM trivoie.mot_cle_metier"):
            self.mots.setdefault(code_rome, set()).add(mot)
        self.passerelles = {}
        for a, b in conn.execute("SELECT code_rome, code_rome_cible FROM trivoie.passerelle"):
            self.passerelles.setdefault(a, set()).add(b)
        self.sem = semantique.disponible()

    def sens_de(self, code_rome):
        if not self.sem:
            return None
        return semantique.proximite_max(self.conn, [e[0] for e in self.elements.get(code_rome, [])])


def _cadre(v):
    return -1.0 if v is None else float(v)


def variables(ctx, source, cibles, sens=None):
    """Matrice des variables pour les couples (source, cible) : liste de listes."""
    src = ctx.elements.get(source, [])
    m_a = ctx.metiers[source]
    mots_a = ctx.mots.get(source, set())
    lignes = []
    for cible in cibles:
        el = ctx.elements.get(cible, [])
        m_b = ctx.metiers[cible]
        arbre = prox._score(source, cible, src, el) if src and el else None
        avec_sens = prox._score(source, cible, src, el, sens) if (src and el and sens is not None) else arbre
        n = max(len(el), 1)
        mots_b = ctx.mots.get(cible, set())
        union = len(mots_a | mots_b)
        ia_a, ia_b = m_a["ia"], m_b["ia"]
        ecart = (ia_b - ia_a) if ia_a is not None and ia_b is not None else 0.0
        lignes.append([
            arbre.score if arbre else 0.0,
            avec_sens.score if avec_sens else 0.0,
            (arbre.acquises / n) if arbre else 0.0,
            (avec_sens.a_developper / n) if avec_sens else 1.0,
            len(mots_a & mots_b) / union if union else 0.0,
            float(source[0] == cible[0]),
            float(m_a["domaine"] == m_b["domaine"]),
            float(m_a["parent"] == m_b["parent"] or m_a["parent"] == cible or m_b["parent"] == source),
            ecart, abs(ecart),
            _cadre(m_a["cadre"]), _cadre(m_b["cadre"]),
            len(el) / max(len(src), 1),
        ])
    return lignes


def jeu_de_donnees(ctx, graine=GRAINE, limite_sources=None):
    """(X, y, groupes) : positifs = passerelles, négatifs tirés au hasard."""
    alea = random.Random(graine)
    tous = sorted(ctx.metiers)
    par_lettre = {}
    for c in tous:
        par_lettre.setdefault(c[0], []).append(c)
    sources = sorted(a for a in ctx.passerelles if a in ctx.elements)
    if limite_sources:
        sources = alea.sample(sources, min(limite_sources, len(sources)))
    X, y, groupes = [], [], []
    for a in sources:
        positifs = sorted(b for b in ctx.passerelles[a] if b in ctx.elements and b != a)
        exclus = ctx.passerelles[a] | {a}
        negatifs = set()
        voisins = [c for c in par_lettre[a[0]] if c not in exclus and c in ctx.elements]
        autres = [c for c in tous if c not in exclus and c in ctx.elements]
        voulu = min(NEGATIFS_PAR_POSITIF * len(positifs), len(set(voisins) | set(autres)))
        essais = 0
        while len(negatifs) < voulu and essais < 20 * voulu:
            liste = voisins if (essais % 2 == 0 and voisins) else autres
            negatifs.add(alea.choice(liste))
            essais += 1
        cibles = positifs + sorted(negatifs)
        X.extend(variables(ctx, a, cibles, ctx.sens_de(a)))
        y.extend([1] * len(positifs) + [0] * len(negatifs))
        groupes.extend([a] * len(cibles))
    return np.asarray(X, dtype=np.float64), np.asarray(y), np.asarray(groupes)


def _modele():
    from sklearn.ensemble import HistGradientBoostingClassifier
    return HistGradientBoostingClassifier(max_iter=300, learning_rate=0.06, max_leaf_nodes=31,
                                          l2_regularization=1.0, random_state=GRAINE)


def evaluer(X, y, groupes, plis=5):
    """Validation croisée groupée : AUC et précision moyenne, modèle et référence."""
    from sklearn.metrics import average_precision_score, roc_auc_score
    from sklearn.model_selection import GroupKFold
    proba = np.zeros(len(y))
    for app, test in GroupKFold(n_splits=plis).split(X, y, groupes):
        m = _modele().fit(X[app], y[app])
        proba[test] = m.predict_proba(X[test])[:, 1]
    reference = X[:, VARIABLES.index("prox_arbre")]
    # Précision dans les 10 premiers : pour chaque métier de départ, part de vraies passerelles
    # parmi les 10 cibles les mieux notées.
    p10 = []
    for g in np.unique(groupes):
        i = np.where(groupes == g)[0]
        haut = i[np.argsort(-proba[i])[:10]]
        p10.append(y[haut].mean())
    return {"auc": round(float(roc_auc_score(y, proba)), 4),
            "precision_moyenne": round(float(average_precision_score(y, proba)), 4),
            "precision_10_premiers": round(float(np.mean(p10)), 4),
            "auc_reference_proximite": round(float(roc_auc_score(y, reference)), 4),
            "precision_moyenne_reference": round(float(average_precision_score(y, reference)), 4)}


def entrainer(conn, limite_sources=None, enregistrer=True, afficher=True):
    import joblib
    ctx = Contexte(conn)
    X, y, groupes = jeu_de_donnees(ctx, limite_sources=limite_sources)
    if afficher:
        print(f"{len(y)} couples ({int(y.sum())} passerelles), {len(set(groupes))} métiers de départ ; "
              f"proximité par le sens : {'oui' if ctx.sem else 'non'}")
    mesures = evaluer(X, y, groupes)
    modele = _modele().fit(X, y)
    rapport = {"date": dt.date.today().isoformat(), "couples": int(len(y)), "positifs": int(y.sum()),
               "metiers_depart": int(len(set(groupes))), "variables": VARIABLES, "sens": ctx.sem,
               "negatifs_par_positif": NEGATIFS_PAR_POSITIF, "validation": "GroupKFold 5 plis par métier de départ",
               **mesures}
    if enregistrer:
        FICHIER.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump({"modele": modele, "variables": VARIABLES, "sens": ctx.sem, "rapport": rapport}, FICHIER)
        RAPPORT.write_text(json.dumps(rapport, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if afficher:
        print(json.dumps(mesures, ensure_ascii=False, indent=2))
    return modele, rapport


_charge = None
_contextes = {}


def charger():
    """Modèle enregistré, ou None s'il n'a pas encore été entraîné."""
    global _charge
    if _charge is None and FICHIER.exists():
        import joblib
        _charge = joblib.load(FICHIER)
    return _charge


def predire(conn, source, cibles, ctx=None):
    """{cible: probabilité} que la transition source -> cible soit réaliste, ou None sans modèle."""
    m = charger()
    if m is None:
        return None
    if ctx is None:
        cle = conn.info.dbname
        if cle not in _contextes:
            _contextes[cle] = Contexte(conn)
        ctx = _contextes[cle]
    ctx.conn = conn
    if source not in ctx.elements:
        return None
    cibles = [c for c in cibles if c in ctx.elements and c != source]
    if not cibles:
        return {}
    sens = ctx.sens_de(source) if m["sens"] else None
    p = m["modele"].predict_proba(np.asarray(variables(ctx, source, cibles, sens)))[:, 1]
    return dict(zip(cibles, p.tolist()))


if __name__ == "__main__":
    with db.connecter() as c:
        entrainer(c)
