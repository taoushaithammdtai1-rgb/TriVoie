"""Telecharge les sources publiques de TriVoie dans data/raw/. Aucun paquet a installer.

  python telecharger_sources.py

Un fichier deja present n'est pas retelecharge : supprimez-le pour le mettre a jour.
"""
import json
import urllib.error
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path

RAW = Path(__file__).resolve().parent / "data" / "raw"
PILOTE = ["M1607", "M1608", "M1609", "M1501", "M1502", "M1419", "M1405", "M1811"]
DATAGOUV = "https://www.data.gouv.fr/api/1/datasets/r/"
GEO = "https://geo.api.gouv.fr/"


def url_formations():
    """Export officiel de la Caisse des Depots, limite aux metiers du pilote (le fichier complet depasse 700 Mo)."""
    codes = ",".join(f'"{c}"' for c in PILOTE)
    filtre = " or ".join(f"code_rome_{i} in ({codes})" for i in range(1, 6))
    return ("https://opendata.caissedesdepots.fr/api/explore/v2.1/catalog/datasets/"
            "moncompteformation_catalogueformation/exports/csv?"
            + urllib.parse.urlencode({"where": filtre, "delimiter": ";"}))


SOURCES = [
    ("formations/formations_pilote.csv", url_formations()),
    ("fap/dares_nomenclature_fap2021.csv", DATAGOUV + "f1be98eb-0414-4648-a683-7dbed3ebaca7"),
    ("mots_cles_cv/mots-cles-cv-par-metier.csv", DATAGOUV + "1a5a5bce-494c-4eff-8e93-61e9607bcf47"),
    ("mots_cles_cv/mots-cles-cv.csv", DATAGOUV + "e01fb8dc-4a77-4655-9b14-08d723a39483"),
    ("geo/regions.json", GEO + "regions"),
    ("geo/departements.json", GEO + "departements"),
    ("geo/communes.json", GEO + "communes?fields=nom,code,codesPostaux,codeDepartement,codeRegion,population"),
]


def telecharger(url, cible):
    cible.parent.mkdir(parents=True, exist_ok=True)
    partiel = cible.with_name(cible.name + ".part")
    req = urllib.request.Request(url, headers={"User-Agent": "TriVoie (projet etudiant INPT)"})
    try:
        with urllib.request.urlopen(req, timeout=180) as rep, partiel.open("wb") as f:
            while bloc := rep.read(1 << 20):
                f.write(bloc)
        debut = partiel.open("rb").read(300).lstrip(b"\xef\xbb\xbf \r\n").lower()
        if not debut:
            raise ValueError("fichier vide")
        if debut.startswith((b"<!doctype", b"<html")):
            raise ValueError("le site a renvoye une page web, pas des donnees")
        if cible.suffix == ".json":
            json.loads(partiel.read_text(encoding="utf-8"))
        partiel.replace(cible)
    finally:
        partiel.unlink(missing_ok=True)


def apercu(cible):
    if cible.suffix == ".json":
        return f"{len(json.loads(cible.read_text(encoding='utf-8')))} elements"
    with cible.open(encoding="utf-8-sig", errors="replace") as f:
        return "colonnes : " + f.readline().strip()[:1500]


def main():
    echecs = 0
    for nom, url in SOURCES:
        cible = RAW / nom
        if cible.exists():
            print(f"[deja la] {nom}")
            continue
        try:
            telecharger(url, cible)
        except urllib.error.HTTPError as e:
            echecs += 1
            print(f"[ECHEC]   {nom} : HTTP {e.code} {e.read(300).decode('utf-8', 'replace')}")
        except (OSError, ValueError) as e:
            echecs += 1
            print(f"[ECHEC]   {nom} : {e}")
        else:
            with (RAW / "telechargements.txt").open("a", encoding="utf-8") as j:
                j.write(f"{date.today()}\t{nom}\t{url}\n")
            print(f"[ok]      {nom} ({cible.stat().st_size / 1e6:.2f} Mo)\n          {apercu(cible)}")
    print(f"\nTermine, {echecs} echec(s).")


if __name__ == "__main__":
    main()
