"""Qualité et traçabilité des données (R10) : sources et journal d'import.

L'import remplace tout le schéma à chaque exécution : le journal ne garde que le dernier
import. L'évolution des rejets d'un import à l'autre n'est donc pas mesurable.
"""
from trivoie.tableau.commun import lignes, part

SEUIL_REJET = 10  # % de lignes écartées au-delà duquel une étape est signalée


def qualite(conn):
    srcs = lignes(conn, """
        SELECT s.source_id, s.nom, s.producteur, s.version, s.date_publication,
               s.date_telechargement, s.licence, s.licence_statut, s.url, s.fichier,
               count(j.id) AS etapes, max(j.execute_le) AS dernier_import,
               COALESCE(sum(j.lignes_lues), 0) AS lues,
               COALESCE(sum(j.lignes_chargees), 0) AS chargees,
               COALESCE(sum(j.lignes_ecartees), 0) AS ecartees
        FROM trivoie.source s LEFT JOIN trivoie.journal_import j USING (source_id)
        GROUP BY s.source_id ORDER BY lues DESC, s.source_id""")
    journal = lignes(conn, """
        SELECT j.id, j.source_id, j.execute_le, j.etape, j.lignes_lues AS lues,
               j.lignes_chargees AS chargees, j.lignes_ecartees AS ecartees, j.raison
        FROM trivoie.journal_import j ORDER BY j.id""")
    for j in journal:
        j["taux_chargement"] = part(j["chargees"], j["lues"])
        j["taux_rejet"] = part(j["ecartees"], j["lues"])
        alertes = []
        if j["lues"] and j["chargees"] == 0:
            alertes.append("aucune ligne chargée")
        if j["taux_rejet"] is not None and j["taux_rejet"] > SEUIL_REJET:
            alertes.append(f"rejet supérieur à {SEUIL_REJET} %")
        j["alertes"] = alertes
    for s in srcs:
        s["taux_rejet"] = part(s["ecartees"], s["lues"])
    totaux = {k: sum(j[k] for j in journal) for k in ("lues", "chargees", "ecartees")}
    totaux.update({"etapes": len(journal), "sources": len(srcs),
                   "imports": len({j["execute_le"] for j in journal}),
                   "dernier_import": max((j["execute_le"] for j in journal), default=None),
                   "licences_a_confirmer": sum(s["licence_statut"] == "a_confirmer" for s in srcs),
                   "taux_chargement": part(totaux["chargees"], totaux["lues"]),
                   "taux_rejet": part(totaux["ecartees"], totaux["lues"])})
    return {"totaux": totaux, "sources": srcs, "journal": journal,
            "anomalies": [j for j in journal if j["alertes"]], "seuil_rejet": SEUIL_REJET,
            "limites": ["Le journal ne garde que le dernier import (le schéma est recréé à chaque import).",
                        "Une ligne écartée l'est toujours avec sa raison : un rejet n'est pas forcément une erreur.",
                        "Aucune fréquence de mise à jour n'est définie pour les sources."]}
