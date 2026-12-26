"""Comptes utilisateurs : inscription, connexion par session, suppression (module B).

Choix de sécurité :
- mot de passe chiffré avec scrypt (bibliothèque standard), sel aléatoire, comparaison
  en temps constant ; jamais stocké ni journalisé en clair ;
- session = jeton aléatoire dans un cookie httpOnly ; la base ne garde que son empreinte ;
- message d'échec identique que l'e-mail existe ou non ; blocage temporaire après
  plusieurs échecs ;
- suppression réelle du compte et de ses sessions (droit à l'effacement).
"""
import base64
import datetime as dt
import hashlib
import hmac
import re
import secrets
from pathlib import Path

DUREE_SESSION = dt.timedelta(days=7)
ECHECS_MAX = 5
DUREE_BLOCAGE = dt.timedelta(minutes=15)
LONGUEUR_MIN = 12
LONGUEUR_MAX = 128
# Paramètres scrypt (recommandation OWASP : N = 2^17 ; 2^15 garde l'API réactive en local).
N, R, P = 2 ** 15, 8, 1
_EMAIL = re.compile(r"^[^@\s]{1,64}@[^@\s]+\.[^@\s]{2,}$")

MESSAGE_ECHEC = "E-mail ou mot de passe incorrect."


class ErreurCompte(ValueError):
    """Erreur montrée à l'utilisateur (message en français, sans détail technique)."""

    def __init__(self, message, statut=400):
        super().__init__(message)
        self.statut = statut


_pret = set()


def preparer(conn):
    """Crée le schéma « compte » s'il manque (une fois par base et par processus)."""
    cle = conn.info.dbname
    if cle in _pret:
        return
    conn.execute(Path(__file__).with_name("compte.sql").read_text(encoding="utf-8"))
    _pret.add(cle)


# --- Mots de passe -------------------------------------------------------------------

def _b64(b):
    return base64.b64encode(b).decode("ascii")


def chiffrer(mot_de_passe):
    sel = secrets.token_bytes(16)
    h = hashlib.scrypt(mot_de_passe.encode("utf-8"), salt=sel, n=N, r=R, p=P, maxmem=2 ** 27, dklen=32)
    return f"scrypt${N}${R}${P}${_b64(sel)}${_b64(h)}"


def verifier(mot_de_passe, empreinte):
    try:
        _, n, r, p, sel, h = empreinte.split("$")
        calcule = hashlib.scrypt(mot_de_passe.encode("utf-8"), salt=base64.b64decode(sel),
                                 n=int(n), r=int(r), p=int(p), maxmem=2 ** 27, dklen=32)
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(calcule, base64.b64decode(h))


# Empreinte factice : une connexion avec un e-mail inconnu prend le même temps.
_FACTICE = chiffrer(secrets.token_urlsafe(16))


# --- Validation ----------------------------------------------------------------------

def normaliser_email(email):
    e = (email or "").strip().lower()
    if len(e) > 254 or not _EMAIL.match(e):
        raise ErreurCompte("Adresse e-mail invalide.")
    return e


def controler_mot_de_passe(mdp, email=None):
    if not isinstance(mdp, str) or len(mdp) < LONGUEUR_MIN:
        raise ErreurCompte(f"Le mot de passe doit contenir au moins {LONGUEUR_MIN} caractères.")
    if len(mdp) > LONGUEUR_MAX:
        raise ErreurCompte(f"Le mot de passe doit contenir au plus {LONGUEUR_MAX} caractères.")
    if email and email.split("@")[0] in mdp.lower():
        raise ErreurCompte("Le mot de passe ne doit pas contenir votre adresse e-mail.")


# --- Comptes -------------------------------------------------------------------------

def _public(row):
    if row is None:
        return None
    noms = ["id", "email", "nom", "date_creation", "date_consentement", "derniere_connexion"]
    d = dict(zip(noms, row))
    for k in ("date_creation", "date_consentement", "derniere_connexion"):
        if d[k] is not None:
            d[k] = d[k].isoformat()
    return d


_CHAMPS = "id, email, nom, date_creation, date_consentement, derniere_connexion"


def inscrire(conn, email, mot_de_passe, nom=None, consentement=False):
    if consentement is not True:
        raise ErreurCompte("Votre accord est nécessaire pour créer un compte.")
    email = normaliser_email(email)
    controler_mot_de_passe(mot_de_passe, email)
    nom = (nom or "").strip() or None
    if nom and len(nom) > 80:
        raise ErreurCompte("Le nom doit contenir au plus 80 caractères.")
    with conn.transaction():
        if conn.execute("SELECT 1 FROM compte.utilisateur WHERE email = %s", (email,)).fetchone():
            raise ErreurCompte("Un compte existe déjà avec cette adresse.", 409)
        row = conn.execute(
            f"""INSERT INTO compte.utilisateur (email, nom, mot_de_passe, date_consentement)
                VALUES (%s, %s, %s, now()) RETURNING {_CHAMPS}""",
            (email, nom, chiffrer(mot_de_passe))).fetchone()
    return _public(row)


def authentifier(conn, email, mot_de_passe):
    """Renvoie l'utilisateur, ou lève ErreurCompte avec un message qui ne dit pas
    si l'adresse existe."""
    try:
        email = normaliser_email(email)
    except ErreurCompte:
        verifier(mot_de_passe or "", _FACTICE)
        raise ErreurCompte(MESSAGE_ECHEC, 401) from None
    row = conn.execute(
        "SELECT id, mot_de_passe, echecs, bloque_jusqu_a, bloque_jusqu_a > now() FROM compte.utilisateur WHERE email = %s",
        (email,)).fetchone()
    if row is None:
        verifier(mot_de_passe or "", _FACTICE)
        raise ErreurCompte(MESSAGE_ECHEC, 401)
    uid, empreinte, echecs, _, bloque = row
    if bloque:
        raise ErreurCompte("Trop d'essais. Réessayez dans quelques minutes.", 429)
    if not verifier(mot_de_passe or "", empreinte):
        echecs += 1
        conn.execute(
            """UPDATE compte.utilisateur SET echecs = %s,
                      bloque_jusqu_a = CASE WHEN %s THEN now() + %s ELSE NULL END
               WHERE id = %s""",
            (0 if echecs >= ECHECS_MAX else echecs, echecs >= ECHECS_MAX, DUREE_BLOCAGE, uid))
        if echecs >= ECHECS_MAX:
            raise ErreurCompte("Trop d'essais. Réessayez dans quelques minutes.", 429)
        raise ErreurCompte(MESSAGE_ECHEC, 401)
    row = conn.execute(
        f"""UPDATE compte.utilisateur SET echecs = 0, bloque_jusqu_a = NULL, derniere_connexion = now()
            WHERE id = %s RETURNING {_CHAMPS}""", (uid,)).fetchone()
    return _public(row)


# --- Sessions ------------------------------------------------------------------------

def _empreinte(jeton):
    return hashlib.sha256(jeton.encode("ascii")).hexdigest()


def ouvrir_session(conn, utilisateur_id):
    jeton = secrets.token_urlsafe(32)
    conn.execute("DELETE FROM compte.session WHERE expire_le < now()")
    conn.execute("INSERT INTO compte.session (empreinte, utilisateur_id, expire_le) VALUES (%s, %s, now() + %s)",
                 (_empreinte(jeton), utilisateur_id, DUREE_SESSION))
    return jeton


def utilisateur_de_session(conn, jeton):
    if not jeton or len(jeton) > 100:
        return None
    row = conn.execute(
        f"""SELECT {', '.join('u.' + c.strip() for c in _CHAMPS.split(','))}
            FROM compte.session s JOIN compte.utilisateur u ON u.id = s.utilisateur_id
            WHERE s.empreinte = %s AND s.expire_le > now()""", (_empreinte(jeton),)).fetchone()
    return _public(row)


def fermer_session(conn, jeton):
    if jeton:
        conn.execute("DELETE FROM compte.session WHERE empreinte = %s", (_empreinte(jeton),))


def changer_mot_de_passe(conn, utilisateur, actuel, nouveau, jeton_garde):
    """Change le mot de passe et ferme les autres sessions (celle en cours est gardée)."""
    empreinte = conn.execute("SELECT mot_de_passe FROM compte.utilisateur WHERE id = %s",
                             (utilisateur["id"],)).fetchone()[0]
    if not verifier(actuel or "", empreinte):
        raise ErreurCompte("Mot de passe actuel incorrect.", 403)
    controler_mot_de_passe(nouveau, utilisateur["email"])
    with conn.transaction():
        conn.execute("UPDATE compte.utilisateur SET mot_de_passe = %s WHERE id = %s",
                     (chiffrer(nouveau), utilisateur["id"]))
        conn.execute("DELETE FROM compte.session WHERE utilisateur_id = %s AND empreinte <> %s",
                     (utilisateur["id"], _empreinte(jeton_garde or "")))


def supprimer(conn, utilisateur, mot_de_passe):
    """Suppression réelle : le compte et toutes ses sessions."""
    empreinte = conn.execute("SELECT mot_de_passe FROM compte.utilisateur WHERE id = %s",
                             (utilisateur["id"],)).fetchone()[0]
    if not verifier(mot_de_passe or "", empreinte):
        raise ErreurCompte("Mot de passe incorrect.", 403)
    conn.execute("DELETE FROM compte.utilisateur WHERE id = %s", (utilisateur["id"],))
