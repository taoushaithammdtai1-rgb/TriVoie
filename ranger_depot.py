"""Range les fichiers de donnees du depot TriVoie. Rien n'est supprime ni ecrase.

  python ranger_depot.py              montre ce qui va changer
  python ranger_depot.py --appliquer  deplace les fichiers
"""
import hashlib
import re
import sys
import unicodedata
from pathlib import Path

RACINE = Path(__file__).resolve().parent
RAW = RACINE / "data" / "raw"
# (motif dans le nom, dossier) : le premier motif trouve l'emporte
REGLES = [
    ("refrome", "rome"), ("rome_arbo", "rome"), ("fiches-rome", "rome"),
    ("bmo", "bmo"), ("offres_diffusees", "marche_travail"),
    ("opendata_francetravail", "archives"),
    ("entrees_en_formation", "hors_perimetre"), ("allocat", "hors_perimetre"),
    ("series_cvs", "hors_perimetre"), ("indemnisables", "hors_perimetre"),
]


def simple(nom):
    nom = unicodedata.normalize("NFKD", nom)
    return "".join(c for c in nom if not unicodedata.combining(c)).lower()


def empreinte(p):
    h = hashlib.md5()
    with p.open("rb") as f:
        for bloc in iter(lambda: f.read(1 << 20), b""):
            h.update(bloc)
    return h.hexdigest()


def plan():
    fichiers = [p for p in RACINE.iterdir()
                if p.is_file() and p.suffix.lower() in {".xlsx", ".zip"} and not p.name.startswith("~$")]
    # les originaux passent avant leurs copies " (1)"
    fichiers.sort(key=lambda p: (bool(re.search(r" \(\d+\)$", p.stem)), p.name))
    vus, inconnus = set(), []
    actions = []
    for p in fichiers:
        dossier = next((d for m, d in REGLES if m in simple(p.name)), None)
        if dossier is None:
            inconnus.append(p.name)
            continue
        e = empreinte(p)
        actions.append((p, RAW / ("doublons" if e in vus else dossier) / p.name))
        vus.add(e)
    return actions, inconnus


def main():
    if not (RACINE / ".git").exists():
        sys.exit("Placez ce script a la racine du depot TriVoie (a cote du dossier .git).")
    appliquer = "--appliquer" in sys.argv
    actions, inconnus = plan()
    echecs = 0
    for src, dst in actions:
        note = ""
        if dst.exists():
            note, echecs = "   [ignore : existe deja]", echecs + 1
        elif appliquer:
            try:
                dst.parent.mkdir(parents=True, exist_ok=True)
                src.rename(dst)
            except OSError as err:
                note, echecs = f"   [echec : {err.strerror}. Fichier ouvert dans Excel ?]", echecs + 1
        print(f"{src.name}  ->  {dst.parent.relative_to(RACINE).as_posix()}/{note}")
    for n in inconnus:
        print(f"{n}  ->  non reconnu, laisse en place")
    print(f"\n{len(actions) - echecs} fichier(s) " + ("deplace(s)." if appliquer else "a deplacer. Relancez avec --appliquer."))


if __name__ == "__main__":
    main()
