"""Demande locale (BMO) agrégée par région.

Les valeurs masquées ("*" dans BMO) sont NULL. Une somme qui en contient est un
minimum : on renvoie donc aussi le nombre de bassins masqués.
"""

CHAMPS = ["annee", "code_fap", "code_region", "projets_min", "difficiles_min",
          "saisonniers_min", "nb_lignes", "nb_bassins", "nb_lignes_projets_masquees",
          "nb_bassins_projets_masques", "nb_bassins_difficiles_masques",
          "nb_bassins_saisonniers_masques", "projets_exact"]


def demande_fap_region(conn, code_fap, code_region):
    """Demande d'un métier FAP dans une région, ou None s'il n'y a aucune ligne."""
    ligne = conn.execute(
        f"SELECT {', '.join(CHAMPS)} FROM trivoie.v_demande_fap_region "
        "WHERE code_fap = %s AND code_region = %s", (code_fap, code_region)).fetchone()
    return dict(zip(CHAMPS, ligne)) if ligne else None


def demande_metier_region(conn, code_rome, code_region):
    """Demande d'un métier ROME par ses liens FAP au statut 'valide' uniquement."""
    lignes = conn.execute(
        f"SELECT {', '.join(CHAMPS)} FROM trivoie.v_demande_metier_region "
        "WHERE code_rome = %s AND code_region = %s ORDER BY code_fap",
        (code_rome, code_region)).fetchall()
    return [dict(zip(CHAMPS, l)) for l in lignes]
