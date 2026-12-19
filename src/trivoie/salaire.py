"""Salaire net médian (Dares, 2023-2025) pour la FAP retenue d'un métier.

Le repli 341 -> 228 est déjà calculé à l'import (methode 'fap_parente') :
ici, une simple lecture. Le brut des offres est lu à part et n'entre jamais dans la note.
"""
from trivoie.demande import fap_retenue

PERIODE = "2023-2025"
CHAMPS = ["code_fap", "niveau_fap", "montant", "periode", "methode", "source_id"]


def salaire_net_median(conn, code_fap, periode=PERIODE):
    """Salaire net médian d'un code FAP (niveau 341 ou 228), ou None."""
    ligne = conn.execute(
        f"SELECT {', '.join(CHAMPS)} FROM trivoie.salaire "
        "WHERE code_fap = %s AND nature = 'net' AND type = 'median' AND periode = %s",
        (code_fap, periode)).fetchone()
    return dict(zip(CHAMPS, ligne)) if ligne else None


def salaire_metier(conn, code_rome, qualification=None):
    """Salaire net médian de la FAP retenue du métier, ou None (critère retiré du score)."""
    fap = fap_retenue(conn, code_rome, qualification)
    return salaire_net_median(conn, fap["code_fap"]) if fap else None


def salaires_bruts_offres(conn, code_rome):
    """Salaires bruts proposés dans les offres : affichés à part, jamais dans la note."""
    return conn.execute(
        "SELECT type, montant, periode FROM trivoie.salaire "
        "WHERE code_rome = %s AND nature = 'brut' ORDER BY type", (code_rome,)).fetchall()
