"""Import des données publiques dans PostgreSQL (schéma "trivoie"), version simple.

    python src/trivoie/importer.py

Lit DATABASE_URL dans .env (ou dans l'environnement), puis reconstruit entièrement
le schéma "trivoie" dans une seule transaction : en cas d'erreur, la base reste
telle qu'avant. Relançable sans doublons. Ne touche à rien en dehors de "trivoie".
Référence : docs/conception_base_de_donnees.md.
"""
import csv
import io
import json
import re
import sys
import zipfile
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime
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

FICHIERS = {
    "rome": "RefRomeCsv.zip",
    "bmo": "Base-open-data-BMO-2026.xlsx",
    "opendata": "OpenData_FranceTravail.zip",
    "geo_regions": "regions.json",
    "geo_departements": "departements.json",
    "geo_communes": "communes.json",
}

LICENCE_ROME = "Licence Ouverte, conditions propres au ROME (France Travail)"
URL_ROME = "https://www.francetravail.org/opendata/repertoire-operationnel-des-meti.html?type=article"
URL_BMO = "https://www.francetravail.org/opendata/enquete-besoins-en-main-doeuvre.html?type=article"

BMO_COLONNES = ["annee", "Code métier BMO", "Nom métier BMO", "Famille_met", "Lbl_fam_met",
                "REG", "NOM_REG", "Dept", "NomDept", "BE26", "NOMBE26", "clpe",
                "met", "xmet", "smet"]
BMO_FEUILLE = "BMO_2026_open_data"
FORMACODE_COLONNES = ["Code ROME 26M10 V62", "Libellé fiche ROME 26M10 V62",
                      "Code OGR ROME 26M10 V62", "Code FORMACODE V14", "Libellé FORMACODE V14"]


class ErreurImport(RuntimeError):
    """Erreur de données : l'import s'arrête et rien n'est enregistré."""


@dataclass
class Etape:
    etape: str
    source_id: str
    lues: int
    chargees: int
    ecartees: int = 0
    raison: str = ""


@dataclass
class Source:
    source_id: str
    nom: str
    producteur: str
    fichier: str
    version: str = None
    date_publication: date = None
    date_telechargement: date = None
    licence: str = None          # renseignée seulement si vérifiée dans un fichier
    url: str = None

    def ligne(self):
        statut = "verifiee" if self.licence else "a_confirmer"
        return (self.source_id, self.nom, self.producteur, self.version, self.date_publication,
                self.date_telechargement, self.licence, statut, self.url, self.fichier)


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
    chemins = {cle: trouver(nom) for cle, nom in FICHIERS.items()}
    chemins.update(fichiers or {})
    for cle, p in chemins.items():
        if not Path(p).is_file():
            raise ErreurImport(f"Fichier introuvable pour {cle} : {p}")
    return chemins


def relatif(p):
    p = Path(p).resolve()
    try:
        return p.relative_to(RACINE).as_posix()
    except ValueError:
        return p.name


def telechargements():
    """data/raw/telechargements.txt : date, chemin relatif à data/raw, URL (séparés par tab)."""
    chemin = RAW / "telechargements.txt"
    infos = {}
    if chemin.is_file():
        for ligne in chemin.read_text(encoding="utf-8").splitlines():
            morceaux = ligne.split("\t")
            if len(morceaux) == 3:
                infos[morceaux[1]] = (date.fromisoformat(morceaux[0]), morceaux[2])
    return infos


def info_telechargement(chemin):
    """(date, url) du journal de téléchargement pour ce fichier, sinon (None, None)."""
    p = Path(chemin).resolve()
    try:
        cle = p.relative_to(RAW.resolve()).as_posix()
    except ValueError:
        return None, None
    return telechargements().get(cle, (None, None))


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


def feuille_excel(source, nom_feuille=None):
    """Lecture fiable des Excel France Travail et Dares : lecture seule, valeurs calculées,
    puis reset_dimensions() (les dimensions déclarées dans ces fichiers sont fausses)."""
    wb = openpyxl.load_workbook(source, read_only=True, data_only=True)
    if nom_feuille is None:
        if len(wb.sheetnames) != 1:
            raise ErreurImport(f"feuilles inattendues {wb.sheetnames}")
        nom_feuille = wb.sheetnames[0]
    if nom_feuille not in wb.sheetnames:
        raise ErreurImport(f"feuille {nom_feuille} absente ({wb.sheetnames})")
    ws = wb[nom_feuille]
    ws.reset_dimensions()
    return wb, ws


# ------------------------------------------------------------------ API Géo
def lire_json(chemin, champs):
    try:
        donnees = json.loads(Path(chemin).read_text(encoding="utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as e:
        raise ErreurImport(f"{Path(chemin).name} : JSON illisible ({e})") from None
    if not isinstance(donnees, list):
        raise ErreurImport(f"{Path(chemin).name} : une liste est attendue")
    for d in donnees:
        manquants = [c for c in champs if c not in d]
        if manquants:
            raise ErreurImport(f"{Path(chemin).name} : champs {manquants} absents dans {d}")
    return donnees


def lire_geo(chemins, journal):
    src = "geo"
    regions = lire_json(chemins["geo_regions"], ["code", "nom"])
    deps = lire_json(chemins["geo_departements"], ["code", "nom", "codeRegion"])
    communes = lire_json(chemins["geo_communes"], ["code", "nom", "codeDepartement",
                                                    "codeRegion"])
    lignes_reg = [(r["code"], r["nom"], src) for r in regions]
    region_de_dep = {d["code"]: d["codeRegion"] for d in deps}
    codes_reg = {r["code"] for r in regions}
    inconnues = sorted({d["codeRegion"] for d in deps} - codes_reg)
    if inconnues:
        raise ErreurImport(f"departements.json : régions inconnues {inconnues}")
    lignes_dep = [(d["code"], d["nom"], d["codeRegion"], src) for d in deps]

    lignes_com, sans_pop, hors_dep = [], 0, defaultdict(int)
    for c in communes:
        dep = c["codeDepartement"]
        if dep not in region_de_dep:
            # Collectivités d'outre-mer (975, 977, 978, 984, 986 à 989) : ni département
            # ni région dans l'API Géo. Écartées et comptées, jamais rattachées au hasard.
            if dep == c["codeRegion"] and dep[:2] in ("97", "98"):
                hors_dep[dep] += 1
                continue
            raise ErreurImport(f"communes.json : {c['code']} dans un département inconnu {dep}")
        if region_de_dep[dep] != c["codeRegion"]:
            raise ErreurImport(f"communes.json : {c['code']} région {c['codeRegion']} "
                               f"différente de celle du département {dep}")
        pop = c.get("population")
        if pop is None:
            sans_pop += 1
        elif not isinstance(pop, int) or pop < 0:
            raise ErreurImport(f"communes.json : population illisible pour {c['code']}")
        lignes_com.append((c["code"], c["nom"], dep, list(c.get("codesPostaux") or []), pop,
                           src))
    journal.append(Etape("region", src, len(regions), len(lignes_reg)))
    journal.append(Etape("departement", src, len(deps), len(lignes_dep)))
    raisons = []
    if hors_dep:
        raisons.append(f"{sum(hors_dep.values())} commune(s) de collectivités d'outre-mer "
                       f"sans département ni région dans l'API Géo "
                       f"({', '.join(f'{k} : {v}' for k, v in sorted(hors_dep.items()))})")
    if sans_pop:
        raisons.append(f"population absente pour {sans_pop} commune(s) : NULL")
    journal.append(Etape("commune", src, len(communes), len(lignes_com),
                         sum(hors_dep.values()), " ; ".join(raisons)))
    dt, _ = info_telechargement(chemins["geo_communes"])
    source = Source(src, "Découpage administratif (régions, départements, communes)",
                    "Etalab, API Géo (geo.api.gouv.fr)", relatif(Path(chemins["geo_communes"]).parent),
                    date_telechargement=dt, url="https://geo.api.gouv.fr/")
    return source, {"region": lignes_reg, "departement": lignes_dep, "commune": lignes_com}


# ------------------------------------------------------------------ BMO
def lire_bmo_brut(chemin):
    """Toutes les lignes du BMO, contrôlées sur l'entête."""
    wb, ws = feuille_excel(chemin, BMO_FEUILLE)
    lignes = ws.iter_rows(values_only=True)
    entete = list(next(lignes))
    if entete != BMO_COLONNES:
        raise ErreurImport(f"BMO : colonnes {entete}, attendu {BMO_COLONNES}")
    donnees = [r for r in lignes if any(v is not None for v in r)]
    wb.close()
    return donnees


def lire_bassins(lignes, codes_region, codes_dep, journal):
    src = "bmo"
    bassins = {}
    for r in lignes:
        reg, dept, bassin, nom_bassin = r[5], r[7], r[9], r[10]
        for champ, v in (("REG", reg), ("Dept", dept)):
            if not isinstance(v, str):
                raise ErreurImport(f"BMO {champ} : code non textuel {v!r}")
        if reg not in codes_region:
            raise ErreurImport(f"BMO : région {reg} absente de l'API Géo")
        if dept not in codes_dep:
            raise ErreurImport(f"BMO : département {dept} absent de l'API Géo")
        cle = str(bassin)
        if bassins.setdefault(cle, (nom_bassin, reg)) != (nom_bassin, reg):
            raise ErreurImport(f"BMO : bassin {cle} a des libellés ou régions différents")
    lignes_b = [(c, nom, reg, "BE26", src)
                for c, (nom, reg) in sorted(bassins.items(), key=lambda x: int(x[0]))]
    journal.append(Etape("bassin_emploi", src, len(lignes), len(lignes_b), 0,
                         f"{len(lignes)} lignes BMO regroupées en {len(lignes_b)} bassins "
                         "(BE26) ; un bassin est rattaché à sa région seulement"))
    return lignes_b


def source_bmo(chemin, annee):
    return Source("bmo", "Enquête Besoins en Main-d'Œuvre", "France Travail", relatif(chemin),
                  version=str(annee), url=URL_BMO)


# ------------------------------------------------------------------ ROME (provisoire)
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
    journal.append(Etape("metier", src, len(rome), len(metiers)))

    app = [(r["code_ogr"], r["code_rome"], r["libelle_appellation_long"],
            texte(r["libelle_appellation_court"]), texte(r["code_rome_parent"]),
            r["classification"], texte(r["origine"]), texte(r["transition_eco"]),
            bool_on(r["transition_num"], "transition_num"),
            bool_on(r["transition_demo"], "transition_demo"),
            bool_on(r["emploi_reglemente"], "emploi_reglemente"),
            bool_on(r["emploi_cadre"], "emploi_cadre"),
            bool_on(r["peu_usite"], "peu_usite"), src) for r in appellations]
    journal.append(Etape("appellation", src, len(appellations), len(app)))

    macros, macro_de = construire_arborescence(competences, arbo)
    arbo_lignes = [(m, *info, src) for m, info in macros.items()]
    journal.append(Etape("arborescence_competence", src, len(arbo), len(arbo_lignes), 0,
                         f"{len(arbo)} lignes regroupées en {len(arbo_lignes)} macro-compétences"))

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
    journal.append(Etape("competence (type competence)", src, len(competences),
                         len(competences)))
    for r in savoirs:
        elements.append((r["code_ogr_savoir"], "savoir", None, r["libelle_savoir"], None,
                         texte(r["categorie_savoir"]), texte(r["sous_categorie_savoir"]),
                         None, None, bool_on(r["transition_eco"], "transition_eco"),
                         bool_on(r["transition_num"], "transition_num"), None, None, src))
    journal.append(Etape("competence (type savoir)", src, len(savoirs), len(savoirs)))
    codes_elements = [e[0] for e in elements]
    if len(set(codes_elements)) != len(codes_elements):
        raise ErreurImport("Un même code OGR est à la fois compétence et savoir (ou en double)")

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
    journal.append(Etape("metier_competence", src, len(coherence), len(liens),
                         ecartes, "contextes de travail : hors du modèle"))

    passerelles = []
    for r in mobilite:
        if r["code_rome"] not in codes or r["code_rome_cible"] not in codes:
            raise ErreurImport(f"rubrique_mobilite : métier inconnu dans {r}")
        passerelles.append((r["code_rome"], r["code_rome_cible"], int(r["numero_ordre"]), src))
    journal.append(Etape("passerelle", src, len(mobilite), len(passerelles)))

    dt, _ = info_telechargement(chemin)
    source = Source(src, "ROME 4.0, fichiers CSV", "France Travail", relatif(chemin),
                    version=version, date_publication=publication, date_telechargement=dt,
                    licence=LICENCE_ROME, url=URL_ROME)
    return source, {"metier": metiers, "appellation": app,
                    "arborescence_competence": arbo_lignes, "competence": elements,
                    "metier_competence": liens, "passerelle": passerelles}, codes


def lire_formacode(chemin_zip, codes_rome, journal):
    z = zipfile.ZipFile(chemin_zip)
    noms = [n for n in z.namelist() if n.startswith("ROME/") and "ref-formacode-v14-rome" in n]
    if len(noms) != 1:
        raise ErreurImport(f"{Path(chemin_zip).name} : fichier ref-formacode-v14-rome introuvable")
    wb = openpyxl.load_workbook(io.BytesIO(z.read(noms[0])), read_only=True, data_only=True)
    lisez = wb["Lisez-moi"]
    lisez.reset_dimensions()
    infos = {r[0]: r[1] for r in lisez.iter_rows(values_only=True) if r and r[0]}
    feuilles = [f for f in wb.sheetnames if f != "Lisez-moi"]
    if len(feuilles) != 1:
        raise ErreurImport(f"{noms[0]} : feuilles inattendues {wb.sheetnames}")
    ws = wb[feuilles[0]]
    ws.reset_dimensions()
    lignes = list(ws.iter_rows(values_only=True))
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
    journal.append(Etape("metier_formacode", src, len(donnees) + hors,
                         len(donnees), hors, "code ROME v62 absent de la v63" if hors else ""))
    version = f"Formacode {infos.get('Version formacode')} / {infos.get('Version ROME V4')}"
    source = Source(src, "Correspondance ROME - Formacode", "France Travail",
                    f"{relatif(chemin_zip)} / {noms[0]}", version=version,
                    date_publication=date_fr(infos["Date de mise à disposition"], "Lisez-moi"))
    return source, donnees


# ------------------------------------------------------------------ écriture
COLONNES = {
    "source": ["source_id", "nom", "producteur", "version", "date_publication",
               "date_telechargement", "licence", "licence_statut", "url", "fichier"],
    "region": ["code_region", "libelle", "source_id"],
    "departement": ["code_departement", "libelle", "code_region", "source_id"],
    "commune": ["code_commune", "libelle", "code_departement", "codes_postaux", "population",
                "source_id"],
    "bassin_emploi": ["code_bassin", "libelle", "code_region", "millesime", "source_id"],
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
    "journal_import": ["etape", "source_id", "lignes_lues", "lignes_chargees",
                       "lignes_ecartees", "raison"],
}
ORDRE = ["source", "region", "departement", "commune", "bassin_emploi",
         "metier", "appellation", "arborescence_competence", "competence",
         "metier_competence", "passerelle", "metier_formacode", "journal_import"]


def copier(cur, table, lignes):
    cols = COLONNES[table]
    with cur.copy(f"COPY {SCHEMA}.{table} ({', '.join(cols)}) FROM STDIN") as cp:
        for ligne in lignes:
            cp.write_row(ligne)


def lire_tout(chemins):
    journal, sources, tables = [], [], {}

    src_geo, geo = lire_geo(chemins, journal)
    sources.append(src_geo)
    tables.update(geo)
    codes_region = {r[0] for r in geo["region"]}
    codes_dep = {d[0] for d in geo["departement"]}

    bmo = lire_bmo_brut(chemins["bmo"])
    annees = {r[0] for r in bmo}
    if len(annees) != 1:
        raise ErreurImport(f"BMO : plusieurs années {annees}")
    sources.append(source_bmo(chemins["bmo"], annees.pop()))
    tables["bassin_emploi"] = lire_bassins(bmo, codes_region, codes_dep, journal)

    src_rome, rome, codes = lire_rome(chemins["rome"], journal)
    sources.append(src_rome)
    tables.update(rome)
    src_fc, formacode = lire_formacode(chemins["opendata"], codes, journal)
    sources.append(src_fc)
    tables["metier_formacode"] = formacode

    tables["source"] = [s.ligne() for s in sources]
    return tables, journal


def importer(url=None, fichiers=None, afficher=True):
    """Lit et vérifie tous les fichiers, puis remplace le schéma trivoie en une transaction."""
    url = url or db.url_principale()
    tables, journal = lire_tout(localiser(fichiers))
    tables["journal_import"] = [(e.etape, e.source_id, e.lues, e.chargees, e.ecartees,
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
                   for t in ORDRE}
    if afficher:
        rapport(url, journal, comptes)
    return journal, comptes


def rapport(url, journal, comptes):
    print(f"Import terminé dans le schéma {SCHEMA} ({db.decrire(url)}).\n")
    print(f"{'étape':32} {'source':>10} {'lues':>8} {'chargées':>9} {'écartées':>9}  raison")
    for e in journal:
        print(f"{e.etape:32} {e.source_id:>10} {e.lues:>8} {e.chargees:>9} {e.ecartees:>9}"
              f"  {e.raison}")
    print("\nLignes par table :")
    for t, n in comptes.items():
        print(f"  {t:26} {n:>8}")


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
