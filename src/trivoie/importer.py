"""Import des données publiques dans PostgreSQL (schéma "trivoie").

    python src/trivoie/importer.py

Lit DATABASE_URL dans .env, puis reconstruit entièrement le schéma "trivoie"
dans une seule transaction : en cas d'erreur, la base reste telle qu'avant.
Relançable sans doublons. Ne touche à rien en dehors du schéma "trivoie".
"""
import csv
import io
import re
import sys
import zipfile
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

if __package__ in (None, ""):  # lancement direct : python src/trivoie/importer.py
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import openpyxl
import psycopg

from trivoie import db

SCHEMA = "trivoie"
RACINE = db.RACINE
RAW = RACINE / "data" / "raw"
MANUEL = RACINE / "data" / "manuel"
DOSSIERS_EXCLUS = {"doublons", "hors_perimetre"}

METIERS_PILOTE = ["M1607", "M1608", "M1609", "M1501", "M1502", "M1419", "M1405", "M1811"]
REGIONS_PILOTE = ["11", "84"]

FICHIERS = {
    "rome": "RefRomeCsv.zip",
    "bmo": "Base-open-data-BMO-2026.xlsx",
    "opendata": "OpenData_FranceTravail.zip",
    "salaires": "salaires.csv",
    "metier_fap": "metier_fap.csv",
}

LICENCE_ROME = "Licence Ouverte, conditions propres au ROME (France Travail)"
URL_ROME = "https://www.francetravail.org/opendata/repertoire-operationnel-des-meti.html?type=article"
URL_BMO = "https://www.francetravail.org/opendata/enquete-besoins-en-main-doeuvre.html?type=article"
URL_DATAEMPLOI = "https://dataemploi.francetravail.fr/emploi/metier/chiffres-cles/NAT/FR/M1607"

BMO_COLONNES = ["annee", "Code métier BMO", "Nom métier BMO", "Famille_met", "Lbl_fam_met",
                "REG", "NOM_REG", "Dept", "NomDept", "BE26", "NOMBE26", "clpe",
                "met", "xmet", "smet"]
BMO_FEUILLE = "BMO_2026_open_data"
FORMACODE_COLONNES = ["Code ROME 26M10 V62", "Libellé fiche ROME 26M10 V62",
                      "Code OGR ROME 26M10 V62", "Code FORMACODE V14", "Libellé FORMACODE V14"]
SALAIRES_COLONNES = ["code_rome", "metier", "territoire", "salaire_min", "salaire_max",
                     "salaire_median", "periode", "url", "date_consultation"]
METIER_FAP_COLONNES = ["code_rome", "libelle_rome", "code_fap", "libelle_fap",
                       "statut", "justification"]


class ErreurImport(RuntimeError):
    """Erreur de données : l'import s'arrête et rien n'est enregistré."""


@dataclass
class Etape:
    etape: str
    fichier: str
    lues: int
    chargees: int
    ecartees: int = 0
    raison: str = ""


# ------------------------------------------------------------------ utilitaires
def trouver(nom):
    """Cherche un fichier dans data/raw (hors doublons et hors périmètre), puis à la racine."""
    def valide(p):
        return p.is_file() and p.name == nom and not re.search(r" \(\d+\)\.\w+$", p.name)
    trouves = [p for p in RAW.rglob(nom)
               if valide(p) and not DOSSIERS_EXCLUS & set(p.relative_to(RAW).parts[:-1])]
    if not trouves:
        trouves = [p for p in RACINE.glob(nom) if valide(p)]
    if len(trouves) != 1:
        raise ErreurImport(f"{nom} : {len(trouves)} fichier(s) trouvé(s) au lieu d'un "
                           f"({[str(p) for p in trouves]}). Voir data/README.md.")
    return trouves[0]


def localiser(fichiers=None):
    chemins = {"salaires": MANUEL / FICHIERS["salaires"],
               "metier_fap": MANUEL / FICHIERS["metier_fap"]}
    for cle in ("rome", "bmo", "opendata"):
        chemins[cle] = trouver(FICHIERS[cle])
    chemins.update(fichiers or {})
    for cle, p in chemins.items():
        if not Path(p).is_file():
            raise ErreurImport(f"Fichier introuvable pour {cle} : {p}")
    return chemins


def texte(v):
    return None if v is None or v == "" else v


def bool_on(v, champ):
    if v in ("", None):
        return None
    if v == "O":
        return True
    if v == "N":
        return False
    raise ErreurImport(f"{champ} : valeur inattendue {v!r} (attendu O, N ou vide)")


def date_fr(v, champ):
    try:
        return datetime.strptime(v.strip(), "%d/%m/%Y").date()
    except (AttributeError, ValueError):
        raise ErreurImport(f"{champ} : date illisible {v!r}") from None


def verifier_colonnes(trouvees, attendues, ou):
    manquantes = [c for c in attendues if c not in (trouvees or [])]
    if manquantes:
        raise ErreurImport(f"{ou} : colonnes manquantes {manquantes}")


def lire_csv_manuel(chemin, colonnes):
    with open(chemin, encoding="utf-8-sig", newline="") as f:
        lecteur = csv.DictReader(f)
        if list(lecteur.fieldnames or []) != colonnes:
            raise ErreurImport(f"{chemin.name} : colonnes {lecteur.fieldnames}, attendu {colonnes}")
        return list(lecteur)


# ------------------------------------------------------------------ ROME
class ArchiveRome:
    def __init__(self, chemin):
        self.chemin = Path(chemin)
        self.zip = zipfile.ZipFile(self.chemin)

    def table(self, nom, colonnes, encodage="utf-8"):
        """Lit unix_<nom>_vXXX_utf8.csv. Encodage strict : une erreur arrête l'import.
        (arborescence_secteur_naf et secteur_naf demanderaient encodage="cp1252".)"""
        motif = re.compile(rf"^unix_{re.escape(nom)}_v\d+_utf8\.csv$")
        noms = [n for n in self.zip.namelist() if motif.match(n)]
        if len(noms) != 1:
            raise ErreurImport(f"{self.chemin.name} : table {nom} introuvable ou en double")
        try:
            contenu = self.zip.read(noms[0]).decode(encodage)
        except UnicodeDecodeError as e:
            raise ErreurImport(f"{noms[0]} : n'est pas en {encodage} ({e})") from None
        lecteur = csv.DictReader(io.StringIO(contenu, newline=""))
        verifier_colonnes(lecteur.fieldnames, colonnes, noms[0])
        return list(lecteur)

    def version(self):
        infos = {}
        for ligne in self.zip.read("version.txt").decode("utf-8").splitlines():
            if ":" in ligne:
                cle, val = ligne.split(":", 1)
                infos[cle.strip()] = val.strip()
        try:
            return infos["Numero de version"], date_fr(infos["Date de publication"], "version.txt")
        except KeyError:
            raise ErreurImport("version.txt : numéro ou date de publication absent") from None


def construire_arborescence(ref_competences, arborescence):
    """Renvoie (macro-compétences, macro de chaque compétence).

    Échoue si une compétence a plusieurs macro-compétences : le modèle
    (competence.code_ogr_macro) n'en prévoit qu'une."""
    macros = {}
    macros_de = defaultdict(set)
    for r in arborescence:
        m = r["code_ogr_macro_competence"]
        info = (r["code_macro_competence"], r["libelle_macro_competence"],
                r["code_objectif"], r["objectif"], r["code_enjeu"], r["enjeu"],
                r["code_domaine_competence"], r["domaine_competence"])
        if macros.setdefault(m, info) != info:
            raise ErreurImport(f"Macro-compétence {m} : place incohérente dans l'arborescence")
        if r["code_ogr_competence"]:
            macros_de[r["code_ogr_competence"]].add(m)
    plusieurs = {c: sorted(ms) for c, ms in macros_de.items() if len(ms) > 1}
    for r in ref_competences:
        m = r["code_ogr_macro_comp"]
        if m and not re.fullmatch(r"\d+", m):
            plusieurs.setdefault(r["code_ogr"], [m])
    if plusieurs:
        exemples = list(plusieurs.items())[:5]
        raise ErreurImport(
            f"{len(plusieurs)} compétence(s) ont plusieurs macro-compétences, par exemple "
            f"{exemples}. Le schéma n'en prévoit qu'une (competence.code_ogr_macro) : "
            "il faut le faire évoluer avant d'importer cette version du ROME.")

    macro_de = {}
    nature = {r["code_ogr"]: r["nature"] for r in ref_competences}
    for r in ref_competences:
        if r["nature"] != "Compétence":
            continue
        m_ref = r["code_ogr_macro_comp"] or None
        m_arbo = next(iter(macros_de.get(r["code_ogr"], [])), None)
        if m_ref and m_arbo and m_ref != m_arbo:
            raise ErreurImport(f"Compétence {r['code_ogr']} : macro {m_ref} dans le référentiel, "
                               f"{m_arbo} dans l'arborescence")
        m = m_ref or m_arbo
        if m and m not in macros:
            raise ErreurImport(f"Compétence {r['code_ogr']} : macro {m} absente de l'arborescence")
        macro_de[r["code_ogr"]] = m
    for c in macros_de:
        if nature.get(c) != "Compétence":
            raise ErreurImport(f"Arborescence : {c} n'est pas une compétence du référentiel")
    for m in macros:
        if nature.get(m) != "Macro-compétence":
            raise ErreurImport(f"Arborescence : {m} n'est pas une macro-compétence du référentiel")
    return macros, macro_de


def lire_rome(chemin, journal):
    a = ArchiveRome(chemin)
    version, publication = a.version()
    src = "rome"
    rome = a.table("referentiel_code_rome", ["code_rome", "code_fiche_metier", "code_ogr",
                   "libelle_rome", "transition_eco", "transition_num", "transition_demo",
                   "emploi_reglemente", "emploi_cadre", "code_rome_parent"])
    domaines = {r["code_rome"]: r for r in a.table("cr_gd_dp", [
        "code_rome", "code_grand_domaine", "libelle_grand_domaine",
        "code_domaine_professionel", "libelle_domaine_professionel"])}
    appellations = a.table("referentiel_appellation", ["code_ogr", "libelle_appellation_long",
                           "libelle_appellation_court", "code_rome", "transition_eco",
                           "transition_num", "transition_demo", "emploi_reglemente",
                           "emploi_cadre", "classification", "origine", "code_rome_parent",
                           "peu_usite"])
    competences = a.table("referentiel_competence", ["code_ogr", "nature", "libelle_competence",
                          "definition", "code_ogr_macro_comp", "code_macro_comp", "cat_comp",
                          "sous_cat_comp", "transition_eco", "transition_num",
                          "libelle_heterogeneite", "libelle_origine"])
    savoirs = a.table("referentiel_savoir", ["code_ogr_savoir", "libelle_savoir",
                      "categorie_savoir", "sous_categorie_savoir", "transition_eco",
                      "transition_num"])
    arbo = a.table("arborescence_competences", ["code_domaine_competence", "domaine_competence",
                   "code_enjeu", "enjeu", "code_objectif", "objectif", "code_macro_competence",
                   "code_ogr_macro_competence", "libelle_macro_competence",
                   "code_ogr_competence", "libelle_competence"])
    contextes = a.table("referentiel_contexte_travail", ["code_ogr"])
    coherence = a.table("coherence_item", ["code_rome", "code_ogr", "coeur_metier"])
    mobilite = a.table("rubrique_mobilite", ["code_rome", "code_rome_cible", "numero_ordre"])

    # métiers
    codes = {r["code_rome"] for r in rome}
    if len(codes) != len(rome):
        raise ErreurImport("referentiel_code_rome : codes ROME en double")
    absents = [c for c in METIERS_PILOTE if c not in codes]
    if absents:
        raise ErreurImport(f"Métiers du pilote absents du ROME : {absents}")
    metiers = []
    for r in rome:
        d = domaines.get(r["code_rome"])
        if d is None:
            raise ErreurImport(f"{r['code_rome']} : domaine professionnel introuvable (cr_gd_dp)")
        metiers.append((r["code_rome"], r["code_ogr"], r["libelle_rome"],
                        texte(r["code_fiche_metier"]), d["code_grand_domaine"],
                        d["libelle_grand_domaine"], d["code_domaine_professionel"],
                        d["libelle_domaine_professionel"], texte(r["code_rome_parent"]),
                        texte(r["transition_eco"]),
                        bool_on(r["transition_num"], "transition_num"),
                        bool_on(r["transition_demo"], "transition_demo"),
                        bool_on(r["emploi_reglemente"], "emploi_reglemente"),
                        bool_on(r["emploi_cadre"], "emploi_cadre"),
                        r["code_rome"] in METIERS_PILOTE, src))
    journal.append(Etape("metier", "referentiel_code_rome", len(rome), len(metiers)))

    app = [(r["code_ogr"], r["code_rome"], r["libelle_appellation_long"],
            texte(r["libelle_appellation_court"]), texte(r["code_rome_parent"]),
            r["classification"], texte(r["origine"]), texte(r["transition_eco"]),
            bool_on(r["transition_num"], "transition_num"),
            bool_on(r["transition_demo"], "transition_demo"),
            bool_on(r["emploi_reglemente"], "emploi_reglemente"),
            bool_on(r["emploi_cadre"], "emploi_cadre"),
            bool_on(r["peu_usite"], "peu_usite"), src) for r in appellations]
    journal.append(Etape("appellation", "referentiel_appellation", len(appellations), len(app)))

    # arborescence, compétences et savoirs
    macros, macro_de = construire_arborescence(competences, arbo)
    arbo_lignes = [(m, *info, src) for m, info in macros.items()]
    journal.append(Etape("arborescence_competence", "arborescence_competences", len(arbo),
                         len(arbo_lignes), 0,
                         f"{len(arbo)} lignes regroupées en {len(arbo_lignes)} macro-compétences ; "
                         f"le lien compétence -> macro est porté par competence.code_ogr_macro "
                         f"({len(macro_de)} compétences)"))

    elements = []
    for r in competences:
        if r["nature"] not in ("Compétence", "Macro-compétence"):
            raise ErreurImport(f"Compétence {r['code_ogr']} : nature inattendue {r['nature']!r}")
        elements.append((r["code_ogr"], "competence", r["nature"], r["libelle_competence"],
                         texte(r["definition"]), texte(r["cat_comp"]), texte(r["sous_cat_comp"]),
                         macro_de.get(r["code_ogr"]), texte(r["code_macro_comp"]),
                         bool_on(r["transition_eco"], "transition_eco"),
                         bool_on(r["transition_num"], "transition_num"),
                         texte(r["libelle_heterogeneite"]), texte(r["libelle_origine"]), src))
    journal.append(Etape("competence (type competence)", "referentiel_competence",
                         len(competences), len(competences), 0,
                         "dont macro-compétences : "
                         f"{sum(r['nature'] == 'Macro-compétence' for r in competences)}"))
    for r in savoirs:
        elements.append((r["code_ogr_savoir"], "savoir", None, r["libelle_savoir"], None,
                         texte(r["categorie_savoir"]), texte(r["sous_categorie_savoir"]),
                         None, None, bool_on(r["transition_eco"], "transition_eco"),
                         bool_on(r["transition_num"], "transition_num"), None, None, src))
    journal.append(Etape("competence (type savoir)", "referentiel_savoir",
                         len(savoirs), len(savoirs)))
    codes_elements = [e[0] for e in elements]
    if len(set(codes_elements)) != len(codes_elements):
        raise ErreurImport("Un même code OGR est à la fois compétence et savoir (ou en double)")

    # coherence_item : compétences et savoirs gardés, contextes de travail écartés
    connus = set(codes_elements)
    codes_contextes = {r["code_ogr"] for r in contextes}
    liens, ecartes, inconnus = [], 0, []
    for r in coherence:
        if r["coeur_metier"] not in ("Principale", ""):
            raise ErreurImport(f"coherence_item : coeur_metier inattendu {r['coeur_metier']!r}")
        if r["code_rome"] not in codes:
            raise ErreurImport(f"coherence_item : métier inconnu {r['code_rome']}")
        if r["code_ogr"] in connus:
            liens.append((r["code_rome"], r["code_ogr"], r["coeur_metier"] == "Principale", src))
        elif r["code_ogr"] in codes_contextes:
            ecartes += 1
        else:
            inconnus.append(r["code_ogr"])
    if inconnus:
        raise ErreurImport(f"coherence_item : {len(inconnus)} code(s) OGR de nature inconnue, "
                           f"par exemple {inconnus[:5]}")
    journal.append(Etape("metier_competence", "coherence_item", len(coherence), len(liens),
                         ecartes, "contextes de travail (referentiel_contexte_travail) : hors du "
                         "modèle actuel, pourront servir plus tard (horaires, déplacements)"))

    passerelles = []
    for r in mobilite:
        if r["code_rome"] not in codes or r["code_rome_cible"] not in codes:
            raise ErreurImport(f"rubrique_mobilite : métier inconnu dans {r}")
        passerelles.append((r["code_rome"], r["code_rome_cible"], int(r["numero_ordre"]), src))
    journal.append(Etape("passerelle", "rubrique_mobilite", len(mobilite), len(passerelles)))

    source = (src, "ROME 4.0, fichiers CSV (France Travail)", version, publication,
              LICENCE_ROME, URL_ROME, Path(chemin).name, None)
    return {"source": source, "metier": metiers, "appellation": app,
            "arborescence_competence": arbo_lignes, "competence": elements,
            "metier_competence": liens, "passerelle": passerelles}, codes


# ------------------------------------------------------------------ ROME - Formacode
def lire_formacode(chemin_zip, codes_rome, journal):
    z = zipfile.ZipFile(chemin_zip)
    noms = [n for n in z.namelist() if n.startswith("ROME/") and "ref-formacode-v14-rome" in n]
    if len(noms) != 1:
        raise ErreurImport(f"{Path(chemin_zip).name} : fichier ref-formacode-v14-rome introuvable")
    wb = openpyxl.load_workbook(io.BytesIO(z.read(noms[0])), read_only=True)
    infos = {r[0]: r[1] for r in wb["Lisez-moi"].iter_rows(values_only=True) if r and r[0]}
    feuilles = [f for f in wb.sheetnames if f != "Lisez-moi"]
    if len(feuilles) != 1:
        raise ErreurImport(f"{noms[0]} : feuilles inattendues {wb.sheetnames}")
    lignes = list(wb[feuilles[0]].iter_rows(values_only=True))
    if list(lignes[0]) != FORMACODE_COLONNES:
        raise ErreurImport(f"{noms[0]} : colonnes {lignes[0]}")
    src = "formacode"
    donnees, hors = [], 0
    for r in lignes[1:]:
        if all(v is None for v in r):
            continue
        code_rome, libelle_rome, ogr, code_fc, libelle_fc = r
        if not isinstance(code_fc, str) or not isinstance(code_rome, str):
            raise ErreurImport(f"{noms[0]} : code non textuel dans {r}")
        if code_rome not in codes_rome:
            hors += 1
            continue
        donnees.append((code_rome, code_fc, libelle_fc,
                        None if ogr is None else str(ogr), libelle_rome, src))
    journal.append(Etape("metier_formacode", Path(noms[0]).name, len(donnees) + hors,
                         len(donnees), hors, "code ROME v62 absent de la v63" if hors else ""))
    version = f"Formacode {infos.get('Version formacode')} / {infos.get('Version ROME V4')}"
    source = (src, "Correspondance ROME - Formacode (France Travail)", version,
              date_fr(infos["Date de mise à disposition"], "Lisez-moi"), None, None,
              f"{Path(chemin_zip).name} / {noms[0]}",
              "licence à confirmer ; URL à confirmer ; table établie sur le ROME v62, "
              "base en v63")
    return source, donnees


# ------------------------------------------------------------------ BMO
def mesure(v, champ):
    if v == "*":
        return None, True
    if isinstance(v, int) and v >= 0:
        return v, False
    if isinstance(v, str) and v.isdigit():
        return int(v), False
    raise ErreurImport(f"BMO {champ} : valeur inattendue {v!r}")


def lire_bmo(chemin, journal):
    wb = openpyxl.load_workbook(chemin, read_only=True)
    if BMO_FEUILLE not in wb.sheetnames:
        raise ErreurImport(f"{Path(chemin).name} : feuille {BMO_FEUILLE} absente")
    lignes = wb[BMO_FEUILLE].iter_rows(values_only=True)
    entete = list(next(lignes))
    if entete != BMO_COLONNES:
        raise ErreurImport(f"BMO : colonnes {entete}, attendu {BMO_COLONNES}")
    src = "bmo"
    fap, regions, departements, bassins, demande = {}, {}, {}, {}, []
    annees = set()
    for r in lignes:
        (annee, code_fap, nom_fap, famille, lbl_famille, reg, nom_reg, dept, nom_dept,
         bassin, nom_bassin, clpe, met, xmet, smet) = r
        for champ, v in (("REG", reg), ("Dept", dept), ("Code métier BMO", code_fap)):
            if not isinstance(v, str):
                raise ErreurImport(f"BMO {champ} : code non textuel {v!r}")
        bassin = str(bassin)
        for dico, cle, val in ((fap, code_fap, (nom_fap, famille, lbl_famille)),
                               (regions, reg, nom_reg), (departements, dept, (nom_dept, reg)),
                               (bassins, bassin, (nom_bassin, reg))):
            if dico.setdefault(cle, val) != val:
                raise ErreurImport(f"BMO : {cle} a des libellés ou parents différents")
        projets, pm = mesure(met, "met")
        difficiles, dm = mesure(xmet, "xmet")
        saisonniers, sm = mesure(smet, "smet")
        annees.add(annee)
        demande.append((int(annee), code_fap, reg, dept, bassin, texte(clpe),
                        projets, pm, difficiles, dm, saisonniers, sm, src))
    if len(annees) != 1:
        raise ErreurImport(f"BMO : plusieurs années {annees}")
    journal.append(Etape("demande_locale", Path(chemin).name, len(demande), len(demande)))

    territoires = [("region", c, l, None, None, c in REGIONS_PILOTE, src)
                   for c, l in sorted(regions.items())]
    territoires += [("departement", c, l, "region", p, False, src)
                    for c, (l, p) in sorted(departements.items())]
    territoires += [("bassin", c, l, "region", p, False, src)
                    for c, (l, p) in sorted(bassins.items(), key=lambda x: int(x[0]))]
    journal.append(Etape("territoire", Path(chemin).name, len(territoires), len(territoires), 0,
                         f"{len(regions)} régions, {len(departements)} départements, "
                         f"{len(bassins)} bassins ; parent d'un bassin = sa région "
                         "(un bassin peut couvrir plusieurs départements)"))
    faps = [(c, n, f, lf, src) for c, (n, f, lf) in sorted(fap.items())]
    journal.append(Etape("fap", Path(chemin).name, len(faps), len(faps)))
    source = (src, "Enquête Besoins en Main-d'Œuvre (France Travail)", str(annees.pop()),
              None, None, URL_BMO, Path(chemin).name,
              "licence à confirmer ; date de publication non indiquée dans le fichier")
    return source, faps, territoires, demande


# ------------------------------------------------------------------ fichiers manuels
def nombre(v, champ):
    try:
        return Decimal(v.replace(" ", "").replace("\xa0", "").replace(" ", "").replace(",", "."))
    except InvalidOperation:
        raise ErreurImport(f"salaires.csv {champ} : nombre illisible {v!r}") from None


def lire_salaires(chemin, codes_rome, journal):
    lignes = lire_csv_manuel(Path(chemin), SALAIRES_COLONNES)
    src = "salaires"
    indicateurs = []
    for r in lignes:
        if r["code_rome"] not in codes_rome:
            raise ErreurImport(f"salaires.csv : code ROME inconnu {r['code_rome']!r}")
        consult = None
        if r["date_consultation"]:
            try:
                consult = date.fromisoformat(r["date_consultation"])
            except ValueError:
                consult = date_fr(r["date_consultation"], "salaires.csv date_consultation")
        for type_ in ("salaire_min", "salaire_max", "salaire_median"):
            if r[type_].strip():
                indicateurs.append((r["code_rome"], r["territoire"] or "France", type_,
                                    nombre(r[type_], type_), "euros bruts mensuels proposés",
                                    texte(r["periode"]), consult, texte(r["url"]), src))
    vides = sum(1 for r in lignes if not any(r[t].strip() for t in
                                             ("salaire_min", "salaire_max", "salaire_median")))
    journal.append(Etape("indicateur (salaires)", Path(chemin).name, len(lignes),
                         len(lignes) - vides, vides,
                         "aucune valeur saisie" if vides else ""))
    source = (src, "Salaires proposés dans les offres (relevé manuel, Data Emploi)", None,
              None, None, URL_DATAEMPLOI, f"data/manuel/{Path(chemin).name}",
              "relevé à la main ; salaires bruts mensuels proposés, pas des salaires versés")
    return source, indicateurs


def lire_metier_fap(chemin, metiers, faps, journal):
    lignes = lire_csv_manuel(Path(chemin), METIER_FAP_COLONNES)
    libelle_rome = {m[0]: m[2] for m in metiers}
    libelle_fap = {f[0]: f[1] for f in faps}
    src = "metier_fap"
    liens = []
    for r in lignes:
        if libelle_rome.get(r["code_rome"]) != r["libelle_rome"]:
            raise ErreurImport(f"metier_fap.csv : {r['code_rome']} / libellé ROME incohérent")
        if libelle_fap.get(r["code_fap"]) != r["libelle_fap"]:
            raise ErreurImport(f"metier_fap.csv : {r['code_fap']} / libellé FAP incohérent")
        if r["statut"] not in ("a_valider", "valide", "rejete"):
            raise ErreurImport(f"metier_fap.csv : statut inattendu {r['statut']!r}")
        if not r["justification"].strip():
            raise ErreurImport(f"metier_fap.csv : justification vide pour {r['code_rome']}")
        liens.append((r["code_rome"], r["code_fap"], r["statut"], r["justification"], src))
    valides = sum(1 for l in liens if l[2] == "valide")
    journal.append(Etape("metier_fap", Path(chemin).name, len(lignes), len(liens), 0,
                         f"{valides} lien(s) au statut 'valide', seuls utilisés dans les calculs"))
    source = (src, "Table de passage ROME - FAP (propositions TriVoie)", None, None, None, None,
              f"data/manuel/{Path(chemin).name}",
              "propositions tirées des libellés BMO, à valider avec la table FAP 2021 de la Dares")
    return source, liens


# ------------------------------------------------------------------ écriture
COLONNES = {
    "source": ["source_id", "nom", "version", "date_publication", "licence", "url", "fichier",
               "remarque"],
    "metier": ["code_rome", "code_ogr", "libelle", "code_fiche_metier", "code_grand_domaine",
               "libelle_grand_domaine", "code_domaine_professionnel",
               "libelle_domaine_professionnel", "code_rome_parent", "transition_eco",
               "transition_num", "transition_demo", "emploi_reglemente", "emploi_cadre",
               "pilote", "source_id"],
    "appellation": ["code_ogr", "code_rome", "libelle_long", "libelle_court", "code_rome_parent",
                    "classification", "origine", "transition_eco", "transition_num",
                    "transition_demo", "emploi_reglemente", "emploi_cadre", "peu_usite",
                    "source_id"],
    "arborescence_competence": ["code_ogr_macro", "code_macro", "libelle_macro", "code_objectif",
                                "objectif", "code_enjeu", "enjeu", "code_domaine", "domaine",
                                "source_id"],
    "competence": ["code_ogr", "type", "nature", "libelle", "definition", "categorie",
                   "sous_categorie", "code_ogr_macro", "code_macro", "transition_eco",
                   "transition_num", "libelle_heterogeneite", "libelle_origine", "source_id"],
    "metier_competence": ["code_rome", "code_ogr", "principale", "source_id"],
    "passerelle": ["code_rome", "code_rome_cible", "numero_ordre", "source_id"],
    "metier_formacode": ["code_rome", "code_formacode", "libelle_formacode",
                         "code_ogr_rome_v62", "libelle_rome_v62", "source_id"],
    "territoire": ["niveau", "code", "libelle", "niveau_parent", "code_parent", "pilote",
                   "source_id"],
    "fap": ["code_fap", "libelle", "code_famille", "libelle_famille", "source_id"],
    "metier_fap": ["code_rome", "code_fap", "statut", "justification", "source_id"],
    "demande_locale": ["annee", "code_fap", "code_region", "code_departement", "code_bassin",
                       "clpe", "projets", "projets_masque", "difficiles", "difficiles_masque",
                       "saisonniers", "saisonniers_masque", "source_id"],
    "indicateur": ["code_rome", "territoire", "type", "valeur", "unite", "periode",
                   "date_consultation", "url", "source_id"],
    "journal_import": ["etape", "fichier", "lignes_lues", "lignes_chargees", "lignes_ecartees",
                       "raison"],
}
ORDRE = ["source", "metier", "appellation", "arborescence_competence", "competence",
         "metier_competence", "passerelle", "metier_formacode", "territoire", "fap",
         "metier_fap", "demande_locale", "indicateur", "journal_import"]


def copier(cur, table, lignes):
    cols = COLONNES[table]
    with cur.copy(f"COPY {SCHEMA}.{table} ({', '.join(cols)}) FROM STDIN") as cp:
        for ligne in lignes:
            cp.write_row(ligne)


def lire_tout(chemins):
    journal = []
    rome, codes = lire_rome(chemins["rome"], journal)
    src_fc, formacode = lire_formacode(chemins["opendata"], codes, journal)
    src_bmo, faps, territoires, demande = lire_bmo(chemins["bmo"], journal)
    src_sal, indicateurs = lire_salaires(chemins["salaires"], codes, journal)
    src_fap, liens_fap = lire_metier_fap(chemins["metier_fap"], rome["metier"], faps, journal)
    tables = {k: v for k, v in rome.items() if k != "source"}
    tables.update({
        "source": [rome["source"], src_fc, src_bmo, src_sal, src_fap],
        "metier_formacode": formacode, "territoire": territoires, "fap": faps,
        "metier_fap": liens_fap, "demande_locale": demande, "indicateur": indicateurs,
    })
    return tables, journal


def importer(url=None, fichiers=None, afficher=True):
    """Lit et vérifie tous les fichiers, puis remplace le schéma trivoie en une transaction."""
    url = url or db.url_principale()
    tables, journal = lire_tout(localiser(fichiers))
    tables["journal_import"] = [(e.etape, e.fichier, e.lues, e.chargees, e.ecartees,
                                 e.raison or None) for e in journal]
    schema_sql = (Path(__file__).with_name("schema.sql")).read_text(encoding="utf-8")
    with psycopg.connect(url, autocommit=True) as conn:
        with conn.transaction():
            cur = conn.cursor()
            # Seul le schéma "trivoie" est supprimé, jamais un autre.
            cur.execute(f"DROP SCHEMA IF EXISTS {SCHEMA} CASCADE")
            cur.execute(schema_sql)
            for table in ORDRE:
                copier(cur, table, tables[table])
        comptes = {t: conn.execute(f"SELECT count(*) FROM {SCHEMA}.{t}").fetchone()[0]
                   for t in ORDRE + ["formation"]}
    if afficher:
        rapport(url, journal, comptes)
    return journal, comptes


def rapport(url, journal, comptes):
    print(f"Import terminé dans le schéma {SCHEMA} ({db.decrire(url)}).\n")
    print(f"{'étape':32} {'lues':>8} {'chargées':>9} {'écartées':>9}  raison")
    for e in journal:
        print(f"{e.etape:32} {e.lues:>8} {e.chargees:>9} {e.ecartees:>9}  {e.raison}")
    print("\nLignes par table :")
    for t, n in comptes.items():
        print(f"  {t:26} {n:>8}")
    print("\nTables vides ou incomplètes :")
    if comptes["formation"] == 0:
        print("  - formation : vide, l'offre de formation (Caisse des Dépôts) n'est pas encore "
              "téléchargée.")
    if comptes["indicateur"] == 0:
        print("  - indicateur : vide, aucun salaire saisi dans data/manuel/salaires.csv et "
              "indice LIFT pas encore téléchargé.")
    print("  - metier_fap : seules les lignes au statut 'valide' servent dans les calculs "
          "(v_demande_metier_region).")


def main():
    try:
        importer()
    except (ErreurImport, db.ErreurConfiguration) as e:
        print(f"ÉCHEC de l'import, rien n'a été enregistré : {e}", file=sys.stderr)
        return 1
    except psycopg.OperationalError as e:
        print(f"ÉCHEC : connexion impossible à PostgreSQL ({e.__class__.__name__}). "
              "La base est-elle démarrée (docker compose up -d) ?", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
