"""Détection du profil dans un CV (étapes 4 à 6 du cahier).

Deux méthodes, la première toujours disponible :
- **locale** : chaque phrase du CV est comparée aux libellés des compétences du ROME
  (racines de mots communes) ; le métier actuel est cherché dans les intitulés du ROME,
  les mots-clés de CV et les compétences trouvées ;
- **modèle de langage** (si LLM_URL et LLM_MODELE sont dans .env) : un modèle
  compatible OpenAI (Ollama, Groq, Mistral, Hugging Face...) lit le texte **masqué** et
  rend expériences, formations et compétences avec leur phrase d'origine.

Le modèle n'attribue aucun code ni aucune note : chaque compétence qu'il propose est
contrôlée (sa phrase doit exister dans le CV), puis reliée au ROME par la méthode locale.
"""
import json
import math
import os
import re
import unicodedata
from dataclasses import dataclass, field

import httpx
from rapidfuzz import fuzz, process

from trivoie import db, semantique

MAX_COMPETENCES = 40
NB_METIERS = 5
DELAI_LLM = 120  # secondes
JETONS_MAX = 8000

MOTS_VIDES = set("""
a au aux avec ce ces chez d dans de des du elle en et etc il ils je la le les leur leurs
mes mon nos notre ou par pas plus pour qu que qui sa se ses son sur ta te tes ton un une
vos votre l n s y afin ainsi entre selon lors sous vers tout tous toute toutes
faire preuve etre avoir mettre ensemble differents differentes divers diverses type types
""".split())
# Racines voisines ramenées à une seule (5 premières lettres sans accents).
SYNONYMES = {"gesti": "gerer", "gere": "gerer", "geree": "gerer", "geran": "gerer",
             "suivr": "suivi", "redig": "redac", "tenue": "tenir", "tenu": "tenir",
             "commu": "commu", "plann": "plani", "agend": "agend"}
# Débuts de mots trop ambigus sur 5 lettres (interpellation / interrogation,
# reprographie / reproductible...) : on garde alors 7 lettres.
AMBIGUS = {"inter", "repro", "trans", "conce", "conso", "prote", "prese", "contr", "conte",
           "compt", "commu", "const", "diffe", "repre", "resti", "colle"}
# Racines trop banales : elles ne suffisent pas à relier une phrase à une compétence.
GENERIQUES = {"reali", "assur", "effec", "gerer", "propo", "parti", "utili", "trava", "equip",
              "activ", "ensem", "fonct", "syste", "mettr", "suivi", "faire"}
SEUIL_LOCAL = 0.75          # part des racines de la compétence retrouvées dans la phrase
RACINES_MIN_PHRASE = 3      # une phrase plus courte (titre de rubrique) n'est pas analysée
TYPES_MOTS_CLES = ("Outil ou logiciel", "Langue", "Langage ou technologie", "Certification ou diplôme")


def normaliser(texte):
    t = unicodedata.normalize("NFKD", (texte or "").lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9+#]+", " ", t).strip()


def racines(texte):
    res = set()
    for mot in normaliser(texte).split():
        if mot in MOTS_VIDES or len(mot) < 3:
            continue
        r = mot[:5]
        if r in AMBIGUS:
            r = mot[:8] if r == "colle" else mot[:7]
        res.add(SYNONYMES.get(r, r))
    return res


def segments(texte):
    """Phrases du CV : lignes, puces et phrases, de 8 à 300 caractères."""
    morceaux = re.split(r"[\n;•▪●◦►✓]|(?<=[.!?])\s+|\s[-–—]\s", texte)
    res = []
    for m in morceaux:
        m = m.strip(" \t-–—*·|:")
        if 8 <= len(m) <= 300:
            res.append(m)
        elif len(m) > 300:
            res.extend(x.strip() for x in m.split(",") if 8 <= len(x.strip()) <= 300)
    return res


# --- Catalogue du ROME (chargé une fois par base) ----------------------------------------
@dataclass
class Catalogue:
    codes: list
    libelles: list
    racines: list
    index: dict
    metiers: list           # (code_rome, libelle)
    metiers_norm: list
    mots_cles: dict         # mot normalisé -> (libellé d'origine, type, [(code_rome, coeur)])
    poids_metier: dict      # code_rome -> [(code_ogr, poids)]
    position: dict = field(default_factory=dict)   # code_ogr -> indice dans codes
    tous: dict = field(default_factory=dict)       # code_ogr -> libellé (toutes les compétences)


_catalogues = {}


def catalogue(conn):
    cle = conn.info.dbname
    if cle not in _catalogues:
        codes, libelles, rac, index, tous = [], [], [], {}, {}
        for code, libelle in conn.execute("SELECT code_ogr, libelle FROM trivoie.competence ORDER BY code_ogr"):
            tous[code] = libelle
            r = racines(libelle)
            if len(r) < 2:
                continue
            i = len(codes)
            codes.append(code); libelles.append(libelle); rac.append(r)
            for x in r:
                index.setdefault(x, []).append(i)
        metiers = conn.execute("SELECT code_rome, libelle FROM trivoie.metier ORDER BY code_rome").fetchall()
        mots = {}
        for code_rome, mot, genre, coeur in conn.execute(
                "SELECT code_rome, mot_cle, type, coeur_de_metier FROM trivoie.mot_cle_metier"):
            n = normaliser(mot)
            if len(n) < 3:
                continue
            mots.setdefault(n, (mot, genre, []))[2].append((code_rome, bool(coeur)))
        poids = {}
        for code_rome, code_ogr, principale in conn.execute(
                "SELECT code_rome, code_ogr, principale FROM trivoie.metier_competence"):
            poids.setdefault(code_rome, []).append((code_ogr, 2 if principale else 1))
        _catalogues[cle] = Catalogue(codes, libelles, rac, index, metiers,
                                     [normaliser(l) for _, l in metiers], mots, poids,
                                     {c: i for i, c in enumerate(codes)}, tous)
    return _catalogues[cle]


def oublier_catalogue():
    """À appeler après un nouvel import."""
    _catalogues.clear()


def rapprocher(cat, texte, seuil=SEUIL_LOCAL, nombre=2, permis=None):
    """Compétences du ROME les plus proches d'un texte : [(indice, couverture)].

    Il faut au moins 2 racines communes non banales, et qu'une part `seuil` des racines
    de la compétence soit présente dans le texte."""
    r = racines(texte)
    candidats = {}
    for x in r:
        for i in cat.index.get(x, ()):
            candidats[i] = candidats.get(i, 0) + 1
    res = []
    for i, communes in candidats.items():
        if permis is not None and i not in permis:
            continue
        if communes < 2 or len((cat.racines[i] & r) - GENERIQUES) < 2:
            continue
        couverture = communes / len(cat.racines[i])
        if couverture >= seuil:
            res.append((i, couverture, communes))
    res.sort(key=lambda t: (-t[1], -t[2], cat.libelles[t[0]]))
    return [(i, c) for i, c, _ in res[:nombre]]


# --- Résultat ----------------------------------------------------------------------------
@dataclass
class Detection:
    competences: list = field(default_factory=list)   # dicts code_ogr, libelle, phrase, confiance, origine
    metiers: list = field(default_factory=list)       # dicts code_rome, libelle, score
    experiences: list = field(default_factory=list)
    formations: list = field(default_factory=list)
    mots_cles: list = field(default_factory=list)
    methode: str = "local"
    modele: str | None = None
    remarques: list = field(default_factory=list)


def _ajouter(trouvees, cat, code, phrase, confiance, origine):
    actuelle = trouvees.get(code)
    if actuelle is None or (origine == "llm" and actuelle["origine"] == "local") or confiance > actuelle["confiance"]:
        trouvees[code] = {"code_ogr": code, "libelle": cat.tous[code], "phrase": phrase[:300],
                          "confiance": round(min(confiance, 1.0), 2),
                          "origine": "llm" if origine == "llm" or (actuelle and actuelle["origine"] == "llm") else "local"}


def competences_locales(cat, texte):
    trouvees = {}
    for phrase in segments(texte):
        if len(racines(phrase)) < RACINES_MIN_PHRASE:
            continue
        for i, couverture in rapprocher(cat, phrase):
            _ajouter(trouvees, cat, cat.codes[i], phrase, couverture, "local")
    return trouvees


def _mots_cles_presents(cat, texte):
    t = f" {normaliser(texte)} "
    return [n for n in cat.mots_cles if f" {n} " in t]


def metiers_probables(cat, texte, competences, indice_llm=None):
    """Métiers candidats pour le métier actuel, du plus au moins probable."""
    titres = {}
    for rang, phrase in enumerate(segments(texte)[:80]):
        n = normaliser(phrase)
        if len(n.split()) < 2 or len(n) > 120:
            continue
        facteur = 1.0 if rang < 12 else 0.85
        for _, score, j in process.extract(n, cat.metiers_norm, scorer=fuzz.token_set_ratio,
                                           limit=5, score_cutoff=86):
            titres[j] = max(titres.get(j, 0), facteur * score / 100)

    votes = {}
    for n in _mots_cles_presents(cat, texte):
        for code_rome, coeur in cat.mots_cles[n][2]:
            votes[code_rome] = votes.get(code_rome, 0) + (2 if coeur else 1)
    max_votes = max(votes.values(), default=0) or 1

    codes = set(competences)
    couverture = {}
    for code_rome, liste in cat.poids_metier.items():
        total = sum(p for _, p in liste)
        trouve = sum(p for c, p in liste if c in codes)
        if trouve:
            couverture[code_rome] = trouve / total
    max_couv = max(couverture.values(), default=0) or 1

    scores = {}
    for j, (code_rome, _) in enumerate(cat.metiers):
        s = (0.5 * titres.get(j, 0) + 0.25 * math.sqrt(votes.get(code_rome, 0) / max_votes)
             + 0.25 * couverture.get(code_rome, 0) / max_couv)
        if indice_llm is not None and j == indice_llm:
            s += 0.3
        if s > 0.05:
            scores[j] = s
    meilleurs = sorted(scores.items(), key=lambda t: -t[1])[:NB_METIERS]
    return [{"code_rome": cat.metiers[j][0], "libelle": cat.metiers[j][1], "score": round(100 * min(s, 1))}
            for j, s in meilleurs]


def mots_cles_reconnus(cat, texte, limite=30):
    res = []
    for n in _mots_cles_presents(cat, texte):
        mot, genre, _ = cat.mots_cles[n]
        if genre in TYPES_MOTS_CLES:
            res.append({"mot_cle": mot, "type": genre})
    res.sort(key=lambda m: (TYPES_MOTS_CLES.index(m["type"]), m["mot_cle"].lower()))
    return res[:limite]


# --- Modèle de langage ---------------------------------------------------------------------
CONSIGNE = """Tu lis un CV en français. Les contacts ont été remplacés par [masqué].
Réponds uniquement par un objet JSON, sans texte autour, de la forme :
{"metier_actuel": "intitulé du poste le plus récent ou null",
 "experiences": [{"intitule": "...", "employeur": "...", "debut": "...", "fin": "..."}],
 "formations": [{"intitule": "...", "etablissement": "...", "annee": "..."}],
 "competences": [{"libelle": "savoir-faire, verbe à l'infinitif", "phrase": "extrait copié mot pour mot du CV"}]}
Règles :
- parcours tout le CV : chaque mission ou tâche décrite dans les expériences donne au moins une
  compétence (ex. « Gestion du courrier entrant » -> « Traiter le courrier ») ; ajoute aussi les
  outils, langues et savoir-faire des autres rubriques ; vise 10 à 40 compétences ;
- "phrase" est recopiée exactement depuis le CV (une ligne ou un morceau de ligne) ;
- n'invente rien ; pas de qualités personnelles seules (ex. « dynamique ») ;
- aucun nom, contact ni âge."""


def config_llm():
    """(url, modele, cle) si un modèle de langage est configuré dans .env, sinon None."""
    db._charger_env()
    url, modele = os.environ.get("LLM_URL", "").strip(), os.environ.get("LLM_MODELE", "").strip()
    if not url or not modele:
        return None
    return url.rstrip("/"), modele, os.environ.get("LLM_CLE", "").strip() or None


def _lire_json(contenu):
    contenu = contenu.strip()
    m = re.search(r"\{.*\}", contenu, re.S)
    if not m:
        raise ValueError("réponse sans JSON")
    return json.loads(m.group(0))


def appeler_llm(texte_masque, config):
    """Envoie le texte masqué au modèle (API compatible OpenAI) ; renvoie le JSON lu."""
    url, modele, cle = config
    entetes = {"Authorization": f"Bearer {cle}"} if cle else {}
    corps = {"model": modele, "temperature": 0, "max_tokens": JETONS_MAX,
             "messages": [{"role": "system", "content": CONSIGNE},
                          {"role": "user", "content": texte_masque}],
             "response_format": {"type": "json_object"}}
    if "gpt-oss" in modele:
        # Modèles qui « réfléchissent » avant de répondre : réflexion courte, sinon la
        # réponse JSON est coupée par la limite de jetons.
        corps["reasoning_effort"] = "low"
    r = httpx.post(f"{url}/chat/completions", json=corps, headers=entetes, timeout=DELAI_LLM)
    if r.status_code in (400, 422):  # options refusées par certains fournisseurs
        for option in ("response_format", "reasoning_effort"):
            corps.pop(option, None)
        r = httpx.post(f"{url}/chat/completions", json=corps, headers=entetes, timeout=DELAI_LLM)
    r.raise_for_status()
    choix = r.json()["choices"][0]
    if choix.get("finish_reason") == "length":
        raise ValueError("réponse coupée")
    return _lire_json(choix["message"]["content"])


RAISONS_HTTP = {401: "clé refusée", 403: "accès refusé au modèle", 402: "crédits du fournisseur épuisés",
                404: "modèle introuvable", 429: "trop de demandes, réessayez plus tard"}


def raison_echec(e):
    """Cause d'un échec d'appel, en français simple (jamais la clé ni la réponse complète)."""
    if isinstance(e, httpx.HTTPStatusError):
        code = e.response.status_code
        return RAISONS_HTTP.get(code, "service en panne" if code >= 500 else f"erreur {code}")
    if isinstance(e, httpx.TimeoutException):
        return "délai dépassé"
    if isinstance(e, httpx.HTTPError):
        return "service injoignable"
    if str(e) == "réponse coupée":
        return "réponse trop longue, coupée"
    return "réponse illisible"


def phrase_presente(phrase, texte_norm):
    """Étape 5 : la phrase donnée par le modèle existe-t-elle dans le CV ?"""
    p = normaliser(phrase)
    if len(p) < 6:
        return False
    if p in texte_norm:
        return True
    return len(p) >= 15 and fuzz.partial_ratio(p, texte_norm) >= 92


def _textes(liste, champs):
    res = []
    for e in liste if isinstance(liste, list) else []:
        if isinstance(e, dict):
            d = {c: str(e.get(c) or "").strip()[:150] for c in champs}
            if any(d.values()):
                res.append(d)
    return res[:20]


NB_METIERS_PROCHES = 12


def competences_des_metiers_proches(cat, texte, trouvees, indice_llm, reponse):
    """Indices des compétences des métiers les plus probables pour ce CV : métier actuel,
    intitulés des expériences, puis métiers les mieux classés."""
    metiers = {m["code_rome"] for m in metiers_probables(cat, texte, set(trouvees), indice_llm)}
    if indice_llm is not None:
        metiers.add(cat.metiers[indice_llm][0])
    for e in reponse.get("experiences") or []:
        if isinstance(e, dict) and e.get("intitule"):
            for _, _, j in process.extract(normaliser(str(e["intitule"])), cat.metiers_norm,
                                           scorer=fuzz.token_set_ratio, limit=3, score_cutoff=75):
                metiers.add(cat.metiers[j][0])
    for _, _, j in process.extract(normaliser(texte[:4000]), cat.metiers_norm, scorer=fuzz.token_set_ratio,
                                   limit=NB_METIERS_PROCHES, score_cutoff=60):
        metiers.add(cat.metiers[j][0])
    return {c for m in metiers for c, _ in cat.poids_metier.get(m, ())}


# Seuils de cosinus (modèle d'embeddings), fixés sur des exemples relus à la main.
SEUIL_SEM_LOCAL = 0.80      # phrase du CV -> compétence, sans modèle de langage
SEUIL_SEM_LLM = 0.70        # compétence formulée par le modèle de langage -> compétence du ROME
SEUIL_SEM_GLOBAL = 0.82     # même chose, hors des métiers proches du CV


def competences_semantiques(conn, cat, texte, trouvees, permis):
    """Phrases du CV reliées par le sens (embeddings) aux compétences des métiers proches."""
    phrases = [p for p in segments(texte) if len(racines(p)) >= RACINES_MIN_PHRASE][:150]
    if not phrases or not permis:
        return
    for phrase, proches in zip(phrases, semantique.plus_proches(conn, phrases, permis, nombre=2,
                                                                seuil=SEUIL_SEM_LOCAL)):
        for code, cos in proches:
            _ajouter(trouvees, cat, code, phrase, cos, "local")


def relier(conn, cat, libelle, phrase, permis, sem):
    """Code ROME d'une compétence formulée par le modèle de langage : (code, confiance) ou None."""
    if sem:
        res = semantique.plus_proches(conn, [f"{libelle}. {phrase}"], permis, nombre=1, seuil=SEUIL_SEM_LLM)[0] \
            or semantique.plus_proches(conn, [libelle], None, nombre=1, seuil=SEUIL_SEM_GLOBAL)[0]
        if res:
            return res[0]
    positions = {cat.position[c] for c in permis if c in cat.position}
    proches = (rapprocher(cat, f"{libelle} {phrase}", seuil=0.5, nombre=1, permis=positions)
               or rapprocher(cat, libelle, seuil=0.5, nombre=1, permis=positions)
               or rapprocher(cat, libelle, nombre=1))
    if proches:
        i, couverture = proches[0]
        return cat.codes[i], max(couverture, 0.7)
    return None


def detecter(conn, texte_masque, utiliser_llm=True, llm=None):
    """Profil détecté dans le texte masqué. llm : fonction (texte, config) -> dict (tests)."""
    cat = catalogue(conn)
    det = Detection()
    trouvees = competences_locales(cat, texte_masque)
    indice_llm = None
    sem = semantique.disponible()
    reponse = None

    config = config_llm() if utiliser_llm else None
    if config is not None:
        try:
            reponse = (llm or appeler_llm)(texte_masque, config)
        except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError) as e:
            det.remarques.append(f"Modèle de langage indisponible ({raison_echec(e)}) : méthode locale utilisée.")
        else:
            det.methode, det.modele = "llm", config[1]
            # Le modèle a lu le CV : on ne garde de la méthode locale que les correspondances
            # presque exactes ; les autres doivent être confirmées par le modèle.
            trouvees = {k: v for k, v in trouvees.items() if v["confiance"] >= 0.9}
            texte_norm = normaliser(texte_masque)
            rejetees = non_reliees = 0
            actuel = reponse.get("metier_actuel")
            if isinstance(actuel, str) and actuel.strip():
                m = process.extractOne(normaliser(actuel), cat.metiers_norm, scorer=fuzz.token_set_ratio,
                                       score_cutoff=70)
                if m:
                    indice_llm = m[2]
            permis = competences_des_metiers_proches(cat, texte_masque, trouvees, indice_llm, reponse)
            for c in reponse.get("competences") or []:
                if not isinstance(c, dict):
                    continue
                phrase, libelle = str(c.get("phrase") or ""), str(c.get("libelle") or "")
                if not phrase_presente(phrase, texte_norm):
                    rejetees += 1
                    continue
                # D'abord parmi les compétences des métiers proches du CV, puis, à défaut,
                # dans tout le ROME avec un seuil plus strict.
                lien = relier(conn, cat, libelle, phrase, permis, sem)
                if lien is None:
                    non_reliees += 1
                    continue
                _ajouter(trouvees, cat, lien[0], phrase, lien[1], "llm")
            if rejetees:
                det.remarques.append(f"{rejetees} compétence(s) proposée(s) par le modèle rejetée(s) : "
                                     "phrase introuvable dans le CV.")
            if non_reliees:
                det.remarques.append(f"{non_reliees} compétence(s) sans équivalent dans le ROME : "
                                     "ajoutez-les à la main si besoin.")
            det.experiences = _textes(reponse.get("experiences"), ("intitule", "employeur", "debut", "fin"))
            det.formations = _textes(reponse.get("formations"), ("intitule", "etablissement", "annee"))

    if reponse is None and sem:
        # Sans modèle de langage : les phrases du CV sont aussi reliées par le sens.
        competences_semantiques(conn, cat, texte_masque, trouvees,
                                competences_des_metiers_proches(cat, texte_masque, trouvees, None, {}))
    if sem:
        det.remarques.append("Compétences reliées au ROME par le sens (modèle d'embeddings multilingue).")
    det.competences = sorted(trouvees.values(), key=lambda c: (-c["confiance"], c["libelle"]))[:MAX_COMPETENCES]
    det.metiers = metiers_probables(cat, texte_masque, {c["code_ogr"] for c in det.competences}, indice_llm)
    det.mots_cles = mots_cles_reconnus(cat, texte_masque)
    if not det.competences:
        det.remarques.append("Aucune compétence reconnue : ajoutez-les à la main ou complétez votre parcours.")
    return det


def chercher_competences(conn, q, limite=15):
    """Recherche dans le catalogue du ROME pour l'ajout à la main."""
    cat = catalogue(conn)
    n = normaliser(q)
    if len(n) < 3:
        return []
    # Recherche simple et prévisible : tous les mots demandés présents dans le libellé.
    mots = [m[:5] for m in n.split() if m not in MOTS_VIDES]
    res = []
    for i, libelle in enumerate(cat.libelles):
        l = normaliser(libelle)
        if all(m in l for m in mots):
            res.append({"code_ogr": cat.codes[i], "libelle": libelle})
            if len(res) >= limite:
                break
    return res
