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

FICHIERS = {
    "rome": "RefRomeCsv.zip",
    "bmo": "Base-open-data-BMO-2026.xlsx",
    # extrait de data/raw/archives/OpenData_FranceTravail.zip (dossier ROME/)
    "formacode": "261014-ref-formacode-v14-rome-26m10-v62-pour-open-data.xlsx",
    "geo_regions": "regions.json",
    "geo_departements": "departements.json",
    "geo_communes": "communes.json",
    "fap": "dares_nomenclature_fap2021.csv",
    "dares_salaire": "Qualité de l'emploi - salaire mensuel net médian.xlsx",
    # copie de formations_pilote.csv sans les textes libres (coordonnées d'organismes)
    "formations": "formations_pilote_sans_textes.csv",
    "mots_cles": "mots-cles-cv-par-metier.csv",
}
LIFT = RACINE / "data" / "lift"     # extrait du zip LIFT : rome_metiers.csv et SOURCE.txt
FICHIERS_MANUELS = {
    "metier_fap": "metier_fap_v2.csv",
    "salaires_offres": "salaires.csv",
}

LICENCE_ROME = "Licence Ouverte, conditions propres au ROME (France Travail)"
URL_ROME = "https://www.francetravail.org/opendata/repertoire-operationnel-des-meti.html?type=article"
URL_BMO = "https://www.francetravail.org/opendata/enquete-besoins-en-main-doeuvre.html?type=article"

BMO_COLONNES = ["annee", "Code métier BMO", "Nom métier BMO", "Famille_met", "Lbl_fam_met",
                "REG", "NOM_REG", "Dept", "NomDept", "BE26", "NOMBE26", "clpe",
                "met", "xmet", "smet"]
BMO_FEUILLE = "BMO_2026_open_data"
FAP_COLONNES = ["Code FAP 22", "Intitulé FAP 22", "Code FAP 86", "Intitulé FAP 86",
                "Code FAP 228", "Intitulé FAP 228", "Code FAP 341", "Intitulé FAP 341"]
METIER_FAP_COLONNES = ["code_rome", "code_fap", "qualification", "statut", "methode",
                       "par_defaut", "justification", "reference"]
URL_DATAGOUV_FAP = "https://www.data.gouv.fr/api/1/datasets/r/f1be98eb-0414-4648-a683-7dbed3ebaca7"
DARES_SALAIRE_COLONNES = ["Code FAP", "Libellé", "Année", "Salaire médian"]
PERIODE_SALAIRE = "2023-2025"
SALAIRES_COLONNES = ["code_rome", "metier", "territoire", "salaire_min", "salaire_max",
                     "salaire_median", "periode", "url", "date_consultation"]
URL_DATAEMPLOI = "https://dataemploi.francetravail.fr/emploi/metier/chiffres-cles/NAT/FR/M1607"
LIFT_COLONNES = ["rome", "intitule", "domaine", "n_savoir_faire", "s", "rang_pct", "voie",
                 "fiche_parente"]
FORMATION_COLONNES = (["date_extract", "nom_of", "numero_formation", "intitule_formation",
                       "code_departement", "code_region", "code_rncp", "nb_session_a_distance",
                       "nombre_heures_total_mean", "frais_ttc_tot_mean"]
                      + [f"code_rome_{i}" for i in range(1, 6)]
                      + [f"code_formacode_{i}" for i in range(1, 6)])
MOTS_CLES_COLONNES = ["code_rome", "metier", "mot_cle", "type", "sources", "coeur_de_metier"]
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
    chemins.update({cle: MANUEL / nom for cle, nom in FICHIERS_MANUELS.items()})
    chemins["lift"] = LIFT / "rome_metiers.csv"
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


def mesure(v, champ):
    """'*' = valeur masquée : (None, True), jamais 0."""
    if v == "*":
        return None, True
    if isinstance(v, int) and not isinstance(v, bool) and v >= 0:
        return v, False
    if isinstance(v, str) and v.isdigit():
        return int(v), False
    raise ErreurImport(f"BMO {champ} : valeur inattendue {v!r}")


def lire_demande(lignes, region_de_dep, codes_fap_228, journal):
    src = "bmo"
    demande = []
    for r in lignes:
        (annee, code_fap, _nom, _fam, _lbl, reg, _nreg, dept, _ndep, bassin, _nb, clpe,
         met, xmet, smet) = r
        if code_fap not in codes_fap_228:
            raise ErreurImport(f"BMO : code métier {code_fap!r} absent de la FAP-2021 niveau 228")
        if region_de_dep.get(dept) != reg:
            raise ErreurImport(f"BMO : département {dept} rattaché à la région {reg}, "
                               f"{region_de_dep.get(dept)} dans l'API Géo")
        projets, pm = mesure(met, "met")
        difficiles, dm = mesure(xmet, "xmet")
        saisonniers, sm = mesure(smet, "smet")
        demande.append((int(annee), code_fap, dept, str(bassin), texte(clpe),
                        projets, pm, difficiles, dm, saisonniers, sm, src))
    masques = [sum(1 for d in demande if d[i]) for i in (6, 8, 10)]
    journal.append(Etape("demande_locale", src, len(lignes), len(demande), 0,
                         f"valeurs masquées ('*' -> NULL) : projets {masques[0]}, "
                         f"difficiles {masques[1]}, saisonniers {masques[2]}"))
    return demande


def source_bmo(chemin, annee):
    return Source("bmo", "Enquête Besoins en Main-d'Œuvre", "France Travail", relatif(chemin),
                  version=str(annee), url=URL_BMO)


# ------------------------------------------------------------------ FAP-2021
def lire_csv(chemin, colonnes, delimiteur=",", exact=True):
    """CSV en UTF-8 (BOM accepté). Colonnes contrôlées : toutes, dans l'ordre si exact."""
    with open(chemin, encoding="utf-8-sig", newline="") as f:
        lecteur = csv.DictReader(f, delimiter=delimiteur)
        trouvees = list(lecteur.fieldnames or [])
        if exact and trouvees != colonnes:
            raise ErreurImport(f"{Path(chemin).name} : colonnes {trouvees}, attendu {colonnes}")
        verifier_colonnes(trouvees, colonnes, Path(chemin).name)
        return list(lecteur)


def lire_fap(chemin, journal):
    """Nomenclature FAP-2021 : une ligne par code 341, avec ses parents 228, 86 et 22."""
    src = "fap"
    lignes = lire_csv(chemin, FAP_COLONNES, ";")
    faps = {}

    def ajouter(code, libelle, niveau, parent):
        if not code or not libelle:
            raise ErreurImport(f"{Path(chemin).name} : code ou libellé vide au niveau {niveau}")
        if faps.setdefault(code, (libelle, niveau, parent)) != (libelle, niveau, parent):
            raise ErreurImport(f"FAP {code} : libellé, niveau ou parent incohérent")

    for r in lignes:
        c22, c86, c228, c341 = (r["Code FAP 22"], r["Code FAP 86"], r["Code FAP 228"],
                                r["Code FAP 341"])
        ajouter(c22, r["Intitulé FAP 22"], 22, None)
        ajouter(c86, r["Intitulé FAP 86"], 86, c22)
        ajouter(c228, r["Intitulé FAP 228"], 228, c86)
        if c341 != c228:      # famille non subdivisée : le code 341 est le code 228
            ajouter(c341, r["Intitulé FAP 341"], 341, c228)
    par_niveau = defaultdict(int)
    for _, niveau, _ in faps.values():
        par_niveau[niveau] += 1
    identiques = sum(1 for r in lignes if r["Code FAP 341"] == r["Code FAP 228"])
    donnees = [(c, lib, niv, par, src) for c, (lib, niv, par) in sorted(faps.items())]
    journal.append(Etape("fap", src, len(lignes), len(lignes), 0,
                         f"{len(donnees)} codes : " + ", ".join(
                             f"{par_niveau[n]} au niveau {n}" for n in (22, 86, 228, 341)) +
                         f" ; {identiques} codes 341 identiques à leur code 228, stockés une fois"))
    dt, url = info_telechargement(chemin)
    source = Source(src, "Nomenclature des familles professionnelles FAP-2021", "Dares",
                    relatif(chemin), version="FAP-2021", date_telechargement=dt,
                    url=url or URL_DATAGOUV_FAP)
    return source, donnees


def lire_metier_fap(chemin, codes_rome, faps, journal):
    """Liens ROME -> FAP validés à la main (data/manuel/metier_fap_v2.csv)."""
    src = "metier_fap"
    lignes = lire_csv(chemin, METIER_FAP_COLONNES)
    niveau = {f[0]: f[2] for f in faps}
    liens = []
    for i, r in enumerate(lignes, start=2):
        ou = f"{Path(chemin).name} ligne {i}"
        if r["code_rome"] not in codes_rome:
            raise ErreurImport(f"{ou} : code ROME inconnu {r['code_rome']!r}")
        if r["code_fap"] not in niveau:
            raise ErreurImport(f"{ou} : code FAP inconnu {r['code_fap']!r}")
        if niveau[r["code_fap"]] != 228:
            raise ErreurImport(f"{ou} : {r['code_fap']} n'est pas au niveau 228 (celui du BMO)")
        if r["par_defaut"] not in ("oui", "non"):
            raise ErreurImport(f"{ou} : par_defaut vaut {r['par_defaut']!r} (attendu oui ou non)")
        for champ in ("justification", "reference"):
            if not r[champ].strip():
                raise ErreurImport(f"{ou} : {champ} vide")
        liens.append((r["code_rome"], r["code_fap"], r["qualification"], r["statut"],
                      r["methode"], r["par_defaut"] == "oui", r["justification"],
                      r["reference"], src))
    statuts = defaultdict(int)
    for l in liens:
        statuts[l[3]] += 1
    journal.append(Etape("metier_fap", src, len(lignes), len(liens), 0,
                         ", ".join(f"{n} {s}" for s, n in sorted(statuts.items())) +
                         " ; seuls confirme et confirme_indirect servent dans les calculs"))
    source = Source(src, "Table de passage ROME -> FAP-2021 (TriVoie, d'après le descriptif "
                    "FAP-2021 de la Dares, v20260330)", "TriVoie", relatif(chemin))
    return source, liens


# ------------------------------------------------------------------ salaires
def lire_salaire_dares(chemin, faps, journal):
    """Salaire mensuel net médian de la Dares, période 2023-2025 seulement.

    Repli calculé à l'import : un code 341 sans valeur prend celle de son code 228
    (methode 'fap_parente', niveau_fap 228)."""
    src = "dares_salaire"
    wb, ws = feuille_excel(chemin)
    lignes = ws.iter_rows(values_only=True)
    entete = list(next(lignes))
    if entete != DARES_SALAIRE_COLONNES:
        raise ErreurImport(f"Dares salaire : colonnes {entete}, attendu {DARES_SALAIRE_COLONNES}")
    lignes = [r for r in lignes if any(v is not None for v in r)]
    wb.close()
    fap = {f[0]: (f[2], f[3]) for f in faps}      # code -> (niveau, parent)
    valeurs, autres_periodes = {}, 0
    for code, _libelle, periode, montant in lignes:
        if code not in fap:
            raise ErreurImport(f"Dares salaire : code FAP inconnu {code!r}")
        if periode != PERIODE_SALAIRE:
            autres_periodes += 1
            continue
        if not isinstance(montant, (int, float)) or isinstance(montant, bool) or montant <= 0:
            raise ErreurImport(f"Dares salaire : montant illisible {montant!r} pour {code}")
        if code in valeurs:
            raise ErreurImport(f"Dares salaire : {code} en double pour {periode}")
        valeurs[code] = montant
    donnees = [(c, fap[c][0], None, "net", "median", m, PERIODE_SALAIRE, "directe", src)
               for c, m in sorted(valeurs.items())]
    journal.append(Etape("salaire (net Dares)", src, len(lignes), len(donnees), autres_periodes,
                         f"période {PERIODE_SALAIRE} seulement ; {autres_periodes} lignes "
                         "d'une autre période écartées"))
    sans = [c for c, (niveau, _) in sorted(fap.items()) if niveau == 341 and c not in valeurs]
    replis = [(c, 228, None, "net", "median", valeurs[fap[c][1]], PERIODE_SALAIRE,
               "fap_parente", src) for c in sans if fap[c][1] in valeurs]
    journal.append(Etape("salaire (repli 341 -> 228)", src, len(sans), len(replis),
                         len(sans) - len(replis),
                         "codes 341 sans valeur 2023-2025 ; écartés quand le code 228 parent "
                         "n'en a pas non plus"))
    source = Source(src, "Portraits statistiques des métiers : salaire mensuel net médian",
                    "Dares", relatif(chemin), version=PERIODE_SALAIRE)
    return source, donnees + replis


def montant(v, champ):
    try:
        x = float(v.replace(" ", "").replace("\xa0", "").replace("\u202f", "").replace(",", "."))
    except ValueError:
        raise ErreurImport(f"salaires.csv {champ} : nombre illisible {v!r}") from None
    if x <= 0:
        raise ErreurImport(f"salaires.csv {champ} : montant {v!r} doit être positif")
    return x


def lire_salaires_offres(chemin, codes_rome, journal):
    """Salaires BRUTS proposés dans les offres (relevé manuel). Jamais mélangés au net."""
    src = "salaires_offres"
    lignes = lire_csv(chemin, SALAIRES_COLONNES)
    donnees, vides = [], 0
    for r in lignes:
        if r["code_rome"] not in codes_rome:
            raise ErreurImport(f"salaires.csv : code ROME inconnu {r['code_rome']!r}")
        saisis = [(t, r[f"salaire_{t}"].strip()) for t in ("median", "min", "max")
                  if r[f"salaire_{t}"].strip()]
        if not saisis:
            vides += 1
            continue
        if not r["periode"].strip():
            raise ErreurImport(f"salaires.csv : période vide pour {r['code_rome']}")
        for type_, v in saisis:
            donnees.append((None, None, r["code_rome"], "brut", type_, montant(v, type_),
                            r["periode"].strip(), "directe", src))
    journal.append(Etape("salaire (brut offres)", src, len(lignes), len(lignes) - vides, vides,
                         "aucune valeur saisie" if vides else ""))
    source = Source(src, "Salaires bruts proposés dans les offres (relevé manuel, Data Emploi)",
                    "France Travail (relevé TriVoie)", relatif(chemin), url=URL_DATAEMPLOI)
    return source, donnees


# ------------------------------------------------------------------ exposition à l'IA (LIFT)
def lire_source_lift(dossier):
    """SOURCE.txt : licence, dépôt, commit et date (vérifiés dans le fichier)."""
    texte_source = (Path(dossier) / "SOURCE.txt").read_text(encoding="utf-8")
    licence = "CC BY 4.0" if "CC BY 4.0" in texte_source else None
    commit = re.search(r"Commit (\w+) du (\d{4}-\d{2}-\d{2})", texte_source)
    page = re.search(r"Page : (\S+)", texte_source)
    return licence, commit, page


def lire_lift(chemin, metiers, journal):
    """Rang d'exposition théorique à l'IA. Repli sur la fiche parente calculé à l'import.

    Renvoie la source et {code_rome: (rang_ia_pct, ia_methode, ia_code_rome_origine)}."""
    src = "lift"
    lignes = lire_csv(chemin, LIFT_COLONNES)
    parent = {m[0]: m[4] for m in metiers}
    directs = {}
    for r in lignes:
        code = r["rome"]
        if code not in parent:
            raise ErreurImport(f"LIFT : code ROME {code!r} absent du ROME v63")
        if code in directs:
            raise ErreurImport(f"LIFT : code ROME {code} en double")
        try:
            rang = float(r["rang_pct"])
        except ValueError:
            raise ErreurImport(f"LIFT : rang_pct illisible {r['rang_pct']!r} ({code})") from None
        if not 0 <= rang <= 100:
            raise ErreurImport(f"LIFT : rang_pct hors de 0-100 pour {code}")
        directs[code] = rang
    ia = {c: (rang, "directe", c) for c, rang in directs.items()}
    sans_parent = []
    for code in sorted(set(parent) - set(directs)):
        p = parent[code]
        if p in directs:
            ia[code] = (directs[p], "fiche_parente", p)
        else:
            sans_parent.append(code)
    journal.append(Etape("metier (exposition IA, directe)", src, len(lignes), len(directs)))
    nb_replis = len(parent) - len(directs) - len(sans_parent)
    journal.append(Etape("metier (exposition IA, fiche parente)", src,
                         len(parent) - len(directs), nb_replis, len(sans_parent),
                         "fiches absentes de LIFT : rang de la fiche parente"
                         + (f" ; sans valeur : {sans_parent[:10]}" if sans_parent else "")))
    licence, commit, page = lire_source_lift(Path(chemin).parent)
    source = Source(src, "Indice LIFT : métiers exposés à l'IA (rang d'exposition théorique)",
                    "HEC Paris (LIFT)", relatif(chemin),
                    version=f"commit {commit.group(1)[:8]}" if commit else None,
                    date_publication=date.fromisoformat(commit.group(2)) if commit else None,
                    licence=licence, url=page.group(1) if page else None)
    return source, ia


# ------------------------------------------------------------------ formations
def decimal_fr(v, champ):
    try:
        return Decimal(v.strip().replace(",", "."))
    except InvalidOperation:
        raise ErreurImport(f"formations : {champ} illisible {v!r}") from None


def lire_formations(chemin, codes_rome, codes_dep, journal):
    """Formations (une ligne par formation et département) et leurs codes ROME / Formacode."""
    src = "formations"
    lignes = lire_csv(chemin, FORMATION_COLONNES, ";", exact=False)
    formations, details, durees_nulles, dates = [], [], 0, set()
    for i, r in enumerate(lignes, start=1):
        dep = texte(r["code_departement"])
        if dep is not None and dep not in codes_dep:
            raise ErreurImport(f"formations : département inconnu {dep!r}")
        heures = decimal_fr(r["nombre_heures_total_mean"], "durée")
        if heures < 0:
            raise ErreurImport(f"formations : durée négative pour {r['numero_formation']}")
        if heures == 0:           # 0 heure = durée inconnue (à confirmer) : NULL
            heures, durees_nulles = None, durees_nulles + 1
        prix = decimal_fr(r["frais_ttc_tot_mean"], "prix")
        if prix <= 0:
            raise ErreurImport(f"formations : prix nul ou négatif pour {r['numero_formation']}")
        distance = r["nb_session_a_distance"].strip()
        if not distance.isdigit():
            raise ErreurImport(f"formations : nb_session_a_distance illisible {distance!r}")
        extraction = date.fromisoformat(r["date_extract"])
        dates.add(extraction)
        formations.append((i, r["numero_formation"], r["intitule_formation"], texte(r["nom_of"]),
                           texte(r["code_rncp"]), dep, int(distance) > 0, heures, prix,
                           extraction, src))
        details.append((i, [r[f"code_rome_{k}"] for k in range(1, 6)],
                        [r[f"code_formacode_{k}"] for k in range(1, 6)]))
    journal.append(Etape("formation", src, len(lignes), len(formations), 0,
                         f"durée de 0 heure -> NULL (inconnue) : {durees_nulles} ; "
                         f"sans département : {sum(1 for f in formations if f[5] is None)}"))
    dt, url = info_telechargement(chemin)
    source = Source(src, "Offre de formation Mon Compte Formation (extrait : 8 métiers pilotes)",
                    "Caisse des Dépôts", relatif(chemin),
                    version="extraction du " + ", ".join(sorted(str(d) for d in dates)),
                    date_telechargement=dt, url=url)
    return source, formations, details


def lier_formations(details, codes_rome, parent_de, formacodes_de, journal):
    """formation_metier : liens directs, puis replis Formacode et fiche parente.

    Les replis ne concernent que les métiers pilotes sans aucun lien direct : l'extrait
    Mon Compte Formation est filtré sur ces métiers (à confirmer pour les autres)."""
    liens, hors_v63 = {}, 0
    for fid, romes, _ in details:
        for rang, code in enumerate(romes, start=1):
            if not code:
                continue
            if code not in codes_rome:
                hors_v63 += 1
                continue
            liens.setdefault((fid, code), (rang, "directe"))
    directs = {code for _, code in liens}
    nb_directs = len(liens)
    replis = defaultdict(int)
    for metier in METIERS_PILOTE:
        if metier in directs:
            continue
        fc = formacodes_de.get(metier, set())
        trouves = {}
        for fid, _, codes_fc in details:
            rangs = [k for k, c in enumerate(codes_fc, start=1) if c and c in fc]
            if rangs:
                trouves[fid] = (min(rangs), "formacode")
        if not trouves:
            p = parent_de[metier]
            for fid, romes, _ in details:
                if p in romes:
                    trouves[fid] = (romes.index(p) + 1, "fiche_parente")
        for fid, valeur in trouves.items():
            liens[(fid, metier)] = valeur
            replis[(metier, valeur[1])] += 1
    lignes = [(fid, code, rang, methode) for (fid, code), (rang, methode) in sorted(liens.items())]
    sans = [m for m in METIERS_PILOTE if m not in {c for _, c in liens}]
    journal.append(Etape("formation_metier (directe)", "formations", nb_directs + hors_v63,
                         nb_directs, hors_v63, "code ROME absent du ROME v63" if hors_v63 else ""))
    journal.append(Etape("formation_metier (replis)", "formations", len(lignes) - nb_directs,
                         len(lignes) - nb_directs, 0,
                         "métiers pilotes sans lien direct : "
                         + (", ".join(f"{m} {meth} {n}" for (m, meth), n in sorted(replis.items()))
                            or "aucun repli trouvé")
                         + (f" ; toujours sans formation : {', '.join(sans)}" if sans else "")))
    return lignes


# ------------------------------------------------------------------ mots-clés de CV
def lire_mots_cles(chemin, codes_rome, journal):
    src = "mots_cles"
    lignes = lire_csv(chemin, MOTS_CLES_COLONNES)
    donnees, vus, sans_code = [], set(), 0
    coeur = {"oui": True, "non": False, "": None}
    for r in lignes:
        code = r["code_rome"]
        if not code:          # mots-clés JobAlign rattachés à un intitulé, sans code ROME
            sans_code += 1
            continue
        if code not in codes_rome:
            raise ErreurImport(f"mots-clés : code ROME {code!r} absent du ROME v63")
        if r["coeur_de_metier"] not in coeur:
            raise ErreurImport(f"mots-clés : coeur_de_metier inattendu {r['coeur_de_metier']!r}")
        if not r["mot_cle"].strip() or not r["type"].strip():
            raise ErreurImport(f"mots-clés : mot-clé ou type vide pour {code}")
        if (code, r["mot_cle"]) in vus:
            raise ErreurImport(f"mots-clés : ({code}, {r['mot_cle']!r}) en double")
        vus.add((code, r["mot_cle"]))
        donnees.append((code, r["mot_cle"], r["type"], coeur[r["coeur_de_metier"]], src))
    journal.append(Etape("mot_cle_metier", src, len(lignes), len(donnees), sans_code,
                         f"lignes sans code ROME (intitulés JobAlign) : {sans_code}"))
    dt, url = info_telechargement(chemin)
    source = Source(src, "Mots-clés de CV par métier ROME",
                    "data.gouv.fr ; colonne sources : ROME, JobAlign (producteur à confirmer)",
                    relatif(chemin), date_telechargement=dt, url=url)
    return source, donnees


# ------------------------------------------------------------------ ROME v63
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
    """Métiers, compétences (macro comprises), liens métier-compétence, passerelles.
    Les savoirs et les contextes de travail ne sont pas chargés : ils n'entrent pas
    dans le score. Ils sont comptés dans le journal comme lignes écartées."""
    a = ArchiveRome(chemin)
    version, publication = a.version()
    src = "rome"
    rome = a.table("referentiel_code_rome", ["code_rome", "libelle_rome", "emploi_cadre",
                                             "code_rome_parent"])
    domaines = {r["code_rome"]: r for r in a.table("cr_gd_dp", [
        "code_rome", "code_domaine_professionel", "libelle_domaine_professionel"])}
    competences = a.table("referentiel_competence", ["code_ogr", "nature", "libelle_competence",
                                                     "code_ogr_macro_comp"])
    savoirs = {r["code_ogr_savoir"] for r in a.table("referentiel_savoir", ["code_ogr_savoir"])}
    arbo = a.table("arborescence_competences", ["code_domaine_competence", "domaine_competence",
                   "code_enjeu", "enjeu", "code_objectif", "objectif", "code_macro_competence",
                   "code_ogr_macro_competence", "libelle_macro_competence",
                   "code_ogr_competence", "libelle_competence"])
    contextes = {r["code_ogr"] for r in a.table("referentiel_contexte_travail", ["code_ogr"])}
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
        if r["code_rome_parent"] not in codes:
            raise ErreurImport(f"{r['code_rome']} : fiche parente absente "
                               f"{r['code_rome_parent']!r}")
        metiers.append((r["code_rome"], r["libelle_rome"], d["code_domaine_professionel"],
                        d["libelle_domaine_professionel"], r["code_rome_parent"],
                        bool_on(r["emploi_cadre"], "emploi_cadre"),
                        r["code_rome"] in METIERS_PILOTE, src))
    journal.append(Etape("metier", src, len(rome), len(metiers)))

    # compétences et macro-compétences, avec leur objectif
    macros, macro_de = construire_arborescence(competences, arbo)
    elements = []
    for r in competences:
        if r["nature"] == "Macro-compétence":
            info = macros.get(r["code_ogr"])
            if info is None:
                raise ErreurImport(f"Macro-compétence {r['code_ogr']} absente de l'arborescence")
            elements.append((r["code_ogr"], r["libelle_competence"], "macro", None,
                             info[2], info[3], src))
        elif r["nature"] == "Compétence":
            m = macro_de.get(r["code_ogr"])
            if m is None:
                raise ErreurImport(f"Compétence {r['code_ogr']} sans macro-compétence")
            elements.append((r["code_ogr"], r["libelle_competence"], "competence", m,
                             macros[m][2], macros[m][3], src))
        else:
            raise ErreurImport(f"Compétence {r['code_ogr']} : nature inattendue {r['nature']!r}")
    nb_macro = sum(1 for e in elements if e[2] == "macro")
    journal.append(Etape("competence", src, len(competences), len(elements), 0,
                         f"dont {nb_macro} macro-compétences ; savoirs non chargés "
                         f"({len(savoirs)}) : hors du score"))

    # liens métier -> compétence
    connus = {e[0] for e in elements}
    liens, nb_savoirs, nb_contextes, inconnus = [], 0, 0, []
    for r in coherence:
        if r["coeur_metier"] not in ("Principale", ""):
            raise ErreurImport(f"coherence_item : coeur_metier inattendu {r['coeur_metier']!r}")
        if r["code_rome"] not in codes:
            raise ErreurImport(f"coherence_item : métier inconnu {r['code_rome']}")
        if r["code_ogr"] in connus:
            liens.append((r["code_rome"], r["code_ogr"], r["coeur_metier"] == "Principale", src))
        elif r["code_ogr"] in savoirs:
            nb_savoirs += 1
        elif r["code_ogr"] in contextes:
            nb_contextes += 1
        else:
            inconnus.append(r["code_ogr"])
    if inconnus:
        raise ErreurImport(f"coherence_item : {len(inconnus)} code(s) OGR de nature inconnue, "
                           f"par exemple {inconnus[:5]}")
    journal.append(Etape("metier_competence", src, len(coherence), len(liens),
                         nb_savoirs + nb_contextes,
                         f"savoirs ({nb_savoirs}) et contextes de travail ({nb_contextes}) : "
                         "hors du score"))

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
    return source, {"metier": metiers, "competence": elements,
                    "metier_competence": liens, "passerelle": passerelles}, codes


def lire_formacode(chemin, codes_rome, journal):
    """Correspondance ROME (v62) - Formacode V14, lue seulement pour le repli des formations."""
    nom = Path(chemin).name
    wb = openpyxl.load_workbook(chemin, read_only=True, data_only=True)
    lisez = wb["Lisez-moi"]
    lisez.reset_dimensions()
    infos = {r[0]: r[1] for r in lisez.iter_rows(values_only=True) if r and r[0]}
    feuilles = [f for f in wb.sheetnames if f != "Lisez-moi"]
    if len(feuilles) != 1:
        raise ErreurImport(f"{nom} : feuilles inattendues {wb.sheetnames}")
    ws = wb[feuilles[0]]
    ws.reset_dimensions()
    lignes = list(ws.iter_rows(values_only=True))
    if list(lignes[0]) != FORMACODE_COLONNES:
        raise ErreurImport(f"{nom} : colonnes {lignes[0]}")
    src = "formacode"
    donnees, hors = [], 0
    for r in lignes[1:]:
        if all(v is None for v in r):
            continue
        code_rome, libelle_rome, ogr, code_fc, libelle_fc = r
        if not isinstance(code_fc, str) or not isinstance(code_rome, str):
            raise ErreurImport(f"{nom} : code non textuel dans {r}")
        if code_rome not in codes_rome:
            hors += 1
            continue
        donnees.append((code_rome, code_fc, libelle_fc,
                        None if ogr is None else str(ogr), libelle_rome, src))
    journal.append(Etape("formacode (repli des formations)", src, len(donnees) + hors,
                         len(donnees), hors,
                         "lu pour le repli, non stocké"
                         + (" ; code ROME v62 absent de la v63" if hors else "")))
    version = f"Formacode {infos.get('Version formacode')} / {infos.get('Version ROME V4')}"
    source = Source(src, "Correspondance ROME - Formacode", "France Travail",
                    relatif(chemin), version=version,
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
    "metier": ["code_rome", "libelle", "code_domaine", "libelle_domaine", "code_rome_parent",
               "emploi_cadre", "pilote", "source_id", "rang_ia_pct", "ia_methode",
               "ia_code_rome_origine", "ia_source_id"],
    "competence": ["code_ogr", "libelle", "type", "code_ogr_macro", "code_objectif", "objectif",
                   "source_id"],
    "metier_competence": ["code_rome", "code_ogr", "principale", "source_id"],
    "passerelle": ["code_rome", "code_rome_cible", "ordre", "source_id"],
    "fap": ["code_fap", "libelle", "niveau", "code_parent", "source_id"],
    "metier_fap": ["code_rome", "code_fap", "qualification", "statut", "methode", "par_defaut",
                   "justification", "reference", "source_id"],
    "demande_locale": ["annee", "code_fap", "code_departement", "code_bassin", "clpe",
                       "projets", "projets_masque", "difficiles", "difficiles_masque",
                       "saisonniers", "saisonniers_masque", "source_id"],
    "salaire": ["code_fap", "niveau_fap", "code_rome", "nature", "type", "montant", "periode",
                "methode", "source_id"],
    "formation": ["id", "numero_formation", "intitule", "organisme", "code_rncp",
                  "code_departement", "a_distance", "heures", "prix_ttc", "date_extraction",
                  "source_id"],
    "formation_metier": ["formation_id", "code_rome", "rang", "methode"],
    "mot_cle_metier": ["code_rome", "mot_cle", "type", "coeur_de_metier", "source_id"],
    "journal_import": ["etape", "source_id", "lignes_lues", "lignes_chargees",
                       "lignes_ecartees", "raison"],
}
ORDRE = ["source", "region", "departement", "commune", "bassin_emploi",
         "metier", "competence", "metier_competence", "passerelle",
         "fap", "metier_fap", "demande_locale", "salaire",
         "formation", "formation_metier", "mot_cle_metier", "journal_import"]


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

    src_lift, ia = lire_lift(chemins["lift"], rome["metier"], journal)
    sources.append(src_lift)
    tables["metier"] = [m + (ia[m[0]] + (src_lift.source_id,) if m[0] in ia
                             else (None, None, None, None))
                        for m in rome["metier"]]

    src_fap, faps = lire_fap(chemins["fap"], journal)
    sources.append(src_fap)
    tables["fap"] = faps
    codes_fap_228 = {f[0] for f in faps if f[2] == 228}
    hors = sorted({r[1] for r in bmo} - codes_fap_228)
    if hors:
        raise ErreurImport(f"BMO : codes métier absents de la FAP-2021 niveau 228 : {hors[:10]}")
    src_mf, liens_fap = lire_metier_fap(chemins["metier_fap"], codes, faps, journal)
    sources.append(src_mf)
    tables["metier_fap"] = liens_fap
    region_de_dep = {d[0]: d[2] for d in geo["departement"]}
    tables["demande_locale"] = lire_demande(bmo, region_de_dep, codes_fap_228, journal)

    src_sal, net = lire_salaire_dares(chemins["dares_salaire"], faps, journal)
    src_off, brut = lire_salaires_offres(chemins["salaires_offres"], codes, journal)
    sources += [src_sal, src_off]
    tables["salaire"] = net + brut

    src_fc, formacode = lire_formacode(chemins["formacode"], codes, journal)
    formacodes_de = defaultdict(set)
    for code_rome, code_fc, *_ in formacode:
        formacodes_de[code_rome].add(code_fc)
    src_for, formations, details = lire_formations(chemins["formations"], codes, codes_dep,
                                                   journal)
    sources += [src_fc, src_for]
    tables["formation"] = formations
    tables["formation_metier"] = lier_formations(
        details, codes, {m[0]: m[4] for m in rome["metier"]}, formacodes_de, journal)

    src_mc, mots = lire_mots_cles(chemins["mots_cles"], codes, journal)
    sources.append(src_mc)
    tables["mot_cle_metier"] = mots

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
            # les id des formations sont fournis : la séquence reprend après le plus grand
            cur.execute(f"SELECT setval(pg_get_serial_sequence('{SCHEMA}.formation', 'id'), "
                        f"(SELECT COALESCE(max(id), 0) + 1 FROM {SCHEMA}.formation), false)")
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
