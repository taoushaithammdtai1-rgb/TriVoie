"""Lecture d'un CV (étapes 1 à 3 du cahier) : dépôt, extraction du texte, masquage.

- PDF (pypdf), Word .docx (python-docx) ou texte collé.
- Un PDF sans texte (CV scanné) est refusé avec une invitation à coller le parcours.
- Le masquage retire e-mails, téléphones, liens, adresses, dates de naissance et le nom
  de la personne : seul le texte masqué peut partir vers un modèle de langage.
"""
import io
import re
import unicodedata

TAILLE_MAX = 5 * 1024 * 1024          # 5 Mo
TEXTE_MIN = 80                         # en dessous, le fichier est considéré sans texte
TEXTE_MAX = 60_000

MASQUE = "[masqué]"


class ErreurCV(ValueError):
    """Erreur montrée à l'utilisateur."""

    def __init__(self, message, statut=400):
        super().__init__(message)
        self.statut = statut


def type_de(nom_fichier):
    nom = (nom_fichier or "").lower()
    if nom.endswith(".pdf"):
        return "pdf"
    if nom.endswith(".docx"):
        return "docx"
    if nom.endswith(".txt"):
        return "texte"
    raise ErreurCV("Format non pris en charge : déposez un PDF, un Word (.docx) ou collez votre parcours.")


def _pdf(contenu):
    from pypdf import PdfReader
    from pypdf.errors import PdfReadError
    try:
        lecteur = PdfReader(io.BytesIO(contenu))
        return "\n".join((page.extract_text() or "") for page in lecteur.pages)
    except (PdfReadError, ValueError, KeyError, TypeError) as e:
        raise ErreurCV("Ce PDF ne peut pas être lu. Essayez un autre fichier ou collez votre parcours.") from e


def _docx(contenu):
    import docx
    try:
        document = docx.Document(io.BytesIO(contenu))
    except Exception as e:  # fichier abîmé ou faux .docx : python-docx lève des types variés
        raise ErreurCV("Ce fichier Word ne peut pas être lu. Essayez un autre fichier ou collez votre parcours.") from e
    lignes = [p.text for p in document.paragraphs]
    for tableau in document.tables:
        for rangee in tableau.rows:
            cellules = []
            for c in rangee.cells:
                if c.text not in cellules:  # cellules fusionnées répétées
                    cellules.append(c.text)
            lignes.append(" | ".join(cellules))
    return "\n".join(lignes)


def nettoyer(texte):
    texte = unicodedata.normalize("NFC", texte or "").replace("\x00", "")
    texte = re.sub(r"[ \t\u00a0]+", " ", texte)
    texte = re.sub(r"\n\s*\n+", "\n", texte)
    return texte.strip()[:TEXTE_MAX]


def extraire_texte(contenu, nom_fichier):
    """(texte, type_fichier) d'un fichier déposé."""
    if not contenu:
        raise ErreurCV("Le fichier est vide.")
    if len(contenu) > TAILLE_MAX:
        raise ErreurCV("Le fichier dépasse 5 Mo.", 413)
    genre = type_de(nom_fichier)
    if genre == "pdf":
        if not contenu.startswith(b"%PDF"):
            raise ErreurCV("Ce fichier n'est pas un PDF.")
        texte = _pdf(contenu)
    elif genre == "docx":
        if not contenu.startswith(b"PK"):
            raise ErreurCV("Ce fichier n'est pas un Word (.docx).")
        texte = _docx(contenu)
    else:
        texte = contenu.decode("utf-8", errors="replace")
    texte = nettoyer(texte)
    if len(texte) < TEXTE_MIN:
        raise ErreurCV("Aucun texte lisible dans ce fichier (CV scanné ?). Collez votre parcours à la place.", 422)
    return texte, genre


def texte_colle(texte):
    texte = nettoyer(texte)
    if len(texte) < TEXTE_MIN:
        raise ErreurCV(f"Le texte est trop court : décrivez votre parcours en au moins {TEXTE_MIN} caractères.")
    return texte


# --- Masquage --------------------------------------------------------------------------
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+")
_URL = re.compile(r"(https?://\S+|www\.\S+|\b(linkedin|github|viadeo)\.\S+)", re.I)
# Téléphones : français (06 12 34 56 78, +33 6 12 34 56 78, 0612345678) et internationaux.
_TEL = re.compile(r"(?<![\w+])0\d([\s.-]?\d{2}){4}(?!\w)"
                  r"|\+\d{1,3}[\s.-]?(\(0\)\s?)?\d([\s.-]?\d{2,4}){2,5}(?!\w)")
_VOIE = (r"rue|avenue|av\.|boulevard|bd|chemin|impasse|all[ée]e|place|route|quai|cours|square|"
         r"r[ée]sidence|lotissement|lieu-dit|faubourg")
_ADRESSE = re.compile(rf"\b\d{{1,4}}\s?(bis|ter)?,?\s+({_VOIE})\b[^\n,]*", re.I)
_CODE_POSTAL = re.compile(r"\b(\d{5}|\d{2}\s\d{3})\s+[A-ZÉÈÀÂÎÔÛa-zéèàâîôûç' -]{2,40}")
_NAISSANCE = re.compile(r"\b(n[ée]e?\s+le|date\s+de\s+naissance\s*:?)\s*[\w/ .-]{6,20}", re.I)
_AGE = re.compile(r"\b\d{2}\s*ans\b", re.I)


def masquer(texte, noms=()):
    """Texte sans contacts ni nom. noms : nom et prénom connus de la personne (compte)."""
    t = _EMAIL.sub(MASQUE, texte)
    t = _URL.sub(MASQUE, t)
    t = _NAISSANCE.sub(MASQUE, t)
    t = _ADRESSE.sub(MASQUE, t)
    t = _CODE_POSTAL.sub(MASQUE, t)
    t = _TEL.sub(MASQUE, t)
    t = _AGE.sub(MASQUE, t)
    for nom in noms:
        for mot in re.split(r"[\s-]+", nom or ""):
            if len(mot) >= 2:
                t = re.sub(rf"(?<!\w){re.escape(mot)}(?!\w)", MASQUE, t, flags=re.I)
    return t
