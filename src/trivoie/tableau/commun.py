"""Outils communs aux pages du tableau de bord : lecture en dictionnaires, sources.

Règle D1 du cahier : chaque chiffre renvoyé porte sa source, sa date et son territoire.
"""
import datetime as dt
from decimal import Decimal

ANNEE_BMO = 2026
STATUTS_RETENUS = ("confirme", "confirme_indirect")

# Grands domaines du ROME (première lettre du code).
GRANDS_DOMAINES = {
    "A": "Agriculture, pêche, espaces naturels et verts, soins aux animaux",
    "B": "Arts et façonnage d'ouvrages d'art",
    "C": "Banque, assurance, immobilier",
    "D": "Commerce, vente et grande distribution",
    "E": "Communication, média et multimédia",
    "F": "Construction, bâtiment et travaux publics",
    "G": "Hôtellerie-restauration, tourisme, loisirs et animation",
    "H": "Industrie",
    "I": "Installation et maintenance",
    "J": "Santé",
    "K": "Services à la personne et à la collectivité",
    "L": "Spectacle",
    "M": "Support à l'entreprise",
    "N": "Transport et logistique",
}


def _valeur(v):
    if isinstance(v, Decimal):
        return int(v) if v == v.to_integral_value() else float(v)
    if isinstance(v, (dt.date, dt.datetime)):
        return v.isoformat()
    return v


def lignes(conn, sql, params=None):
    """Résultat d'une requête en liste de dictionnaires (Decimal -> nombre, date -> texte)."""
    cur = conn.execute(sql, params)
    noms = [c.name for c in cur.description]
    return [{n: _valeur(v) for n, v in zip(noms, ligne)} for ligne in cur.fetchall()]


def ligne(conn, sql, params=None):
    res = lignes(conn, sql, params)
    return res[0] if res else None


def part(numerateur, denominateur):
    """Part en % (une décimale), ou None si le dénominateur est nul ou absent."""
    if numerateur is None or not denominateur:
        return None
    return round(100 * numerateur / denominateur, 1)


def sources(conn):
    """Toutes les sources, par identifiant."""
    return {s["source_id"]: s for s in lignes(
        conn, "SELECT source_id, nom, producteur, version, date_publication, "
              "date_telechargement, licence, licence_statut, url FROM trivoie.source")}


def citer(toutes, source_id, territoire="France"):
    """Bloc « d'où vient ce chiffre » : source, version ou date, territoire."""
    s = toutes.get(source_id, {})
    return {"source_id": source_id, "nom": s.get("nom"), "producteur": s.get("producteur"),
            "version": s.get("version"),
            "date": s.get("date_publication") or s.get("date_telechargement"),
            "territoire": territoire}


# Une famille FAP filtre ses familles fines (niveau 228) : elle-même, ses enfants
# (niveau 86 -> 228) ou ses petits-enfants (niveau 22 -> 86 -> 228).
CLAUSE_FAP = """IN (SELECT f.code_fap FROM trivoie.fap f LEFT JOIN trivoie.fap p ON p.code_fap = f.code_parent
     WHERE f.code_fap = %(fap)s OR f.code_parent = %(fap)s OR p.code_parent = %(fap)s)"""


def fap(conn, code_fap):
    """Famille FAP (code, libellé, niveau), ou None si le code n'existe pas."""
    return ligne(conn, "SELECT code_fap, libelle, niveau FROM trivoie.fap WHERE code_fap = %s",
                 (code_fap,))
