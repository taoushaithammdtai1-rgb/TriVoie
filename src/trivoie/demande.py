"""Demande locale (BMO) au département, pour la FAP retenue d'un métier.

Chemin (conception § 4) : commune -> departement -> metier_fap (FAP retenue)
-> demande_locale (année 2026, département de la personne).

- FAP retenue : un lien 'confirme' ou 'confirme_indirect' ; celui de la qualification
  détectée dans le CV s'il existe, sinon le lien par défaut.
- Les valeurs masquées ("*" dans BMO) sont NULL. Une somme qui en contient est un
  minimum : projets_exact vaut alors False et l'écran doit l'afficher comme « au moins ».
- Note = rang percentile (0-100) de la FAP parmi les FAP du même département.
- Il n'existe aucun lien commune -> bassin : les bassins du département sont donnés
  seulement en détail.
"""

ANNEE = 2026
STATUTS_RETENUS = ("confirme", "confirme_indirect")
QUALIFICATIONS = ("employe", "technicien", "cadre")

CHAMPS = ["annee", "code_fap", "code_departement", "projets_min", "difficiles_min",
          "saisonniers_min", "nb_lignes", "nb_bassins", "nb_lignes_projets_masquees",
          "projets_exact", "note"]


def departement_de_commune(conn, code_commune):
    """(code_departement, code_region) d'une commune (code INSEE), ou None."""
    return conn.execute(
        "SELECT d.code_departement, d.code_region FROM trivoie.commune c "
        "JOIN trivoie.departement d USING (code_departement) WHERE c.code_commune = %s",
        (code_commune,)).fetchone()


def communes_du_code_postal(conn, code_postal):
    """Communes d'un code postal : [(code_commune, libelle, code_departement)]."""
    return conn.execute(
        "SELECT code_commune, libelle, code_departement FROM trivoie.commune "
        "WHERE codes_postaux @> ARRAY[%s] ORDER BY libelle", (code_postal,)).fetchall()


def fap_retenue(conn, code_rome, qualification=None):
    """Lien ROME -> FAP utilisé dans les calculs, ou None s'il n'y en a pas.

    Ordre : la qualification demandée, puis 'toutes', puis le lien par défaut."""
    if qualification is not None and qualification not in QUALIFICATIONS:
        raise ValueError(f"qualification inattendue {qualification!r}")
    ligne = conn.execute(
        """SELECT code_fap, qualification, statut, methode, par_defaut, reference
           FROM trivoie.metier_fap
           WHERE code_rome = %(rome)s AND statut = ANY(%(statuts)s)
             AND (qualification IN (%(q)s, 'toutes') OR par_defaut)
           ORDER BY (qualification = %(q)s) DESC, (qualification = 'toutes') DESC,
                    par_defaut DESC
           LIMIT 1""",
        {"rome": code_rome, "statuts": list(STATUTS_RETENUS), "q": qualification}).fetchone()
    if ligne is None:
        return None
    return dict(zip(["code_fap", "qualification", "statut", "methode", "par_defaut",
                     "reference"], ligne))


def demande_fap_departement(conn, code_fap, code_departement, annee=ANNEE):
    """Demande d'une FAP dans un département, avec sa note, ou None s'il n'y a aucune ligne."""
    ligne = conn.execute(
        f"SELECT {', '.join(CHAMPS)} FROM trivoie.v_note_demande "
        "WHERE annee = %s AND code_fap = %s AND code_departement = %s",
        (annee, code_fap, code_departement)).fetchone()
    if ligne is None:
        return None
    resultat = dict(zip(CHAMPS, ligne))
    resultat["bassins"] = [dict(zip(["code_bassin", "libelle", "projets_min", "projets_exact"], b))
                           for b in conn.execute(
        """SELECT b.code_bassin, b.libelle, COALESCE(sum(d.projets), 0),
                  NOT bool_or(d.projets_masque)
           FROM trivoie.demande_locale d JOIN trivoie.bassin_emploi b USING (code_bassin)
           WHERE d.annee = %s AND d.code_fap = %s AND d.code_departement = %s
           GROUP BY b.code_bassin, b.libelle ORDER BY 3 DESC, 1""",
        (annee, code_fap, code_departement))]
    return resultat


def demande_metier_departement(conn, code_rome, code_departement, qualification=None,
                               annee=ANNEE):
    """Demande d'un métier ROME dans un département, par sa FAP retenue.

    Renvoie None si le métier n'a pas de FAP retenue : le critère est alors retiré du
    score et signalé à l'écran, jamais compté comme 0."""
    fap = fap_retenue(conn, code_rome, qualification)
    if fap is None:
        return None
    d = demande_fap_departement(conn, fap["code_fap"], code_departement, annee)
    return {"code_rome": code_rome, "fap": fap, "demande": d}
