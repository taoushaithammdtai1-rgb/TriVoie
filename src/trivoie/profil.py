"""Profil d'un utilisateur (module B) : dépôt du CV, profil détecté, validation.

Le CV (fichier d'origine, texte et texte masqué) et le profil sont gardés dans le schéma
« compte », un seul CV par utilisateur. Supprimer le CV ou le compte efface tout.
Étape 7 du cahier : rien n'est calculé avant la validation par l'utilisateur.
"""
from psycopg.types.json import Jsonb

from trivoie import cv as lecture
from trivoie import detection
from trivoie.cv import ErreurCV

STATUTS_GARDES = ("confirmee", "ajoutee")
QUALIFICATIONS = ("employe", "technicien", "cadre")


def deposer(conn, utilisateur, contenu=None, nom_fichier=None, texte=None, consentement=False,
            utiliser_llm=True, llm=None):
    """Lit le CV, détecte le profil et l'enregistre (remplace le précédent)."""
    if consentement is not True:
        raise ErreurCV("Votre accord est nécessaire avant l'analyse du CV.")
    if contenu:
        texte_cv, genre = lecture.extraire_texte(contenu, nom_fichier)
        nom = (nom_fichier or "cv")[-200:]
    elif texte and texte.strip():
        texte_cv, genre, contenu, nom = lecture.texte_colle(texte), "texte", None, "parcours collé"
    else:
        raise ErreurCV("Déposez un fichier ou collez votre parcours.")
    masque = lecture.masquer(texte_cv, [utilisateur.get("nom") or ""])
    det = detection.detecter(conn, masque, utiliser_llm=utiliser_llm, llm=llm)
    uid = utilisateur["id"]
    actuel = det.metiers[0]["code_rome"] if det.metiers else None
    with conn.transaction():
        conn.execute("""
            INSERT INTO compte.cv (utilisateur_id, nom_fichier, type_fichier, contenu, texte, texte_masque, methode, modele)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (utilisateur_id) DO UPDATE SET nom_fichier = EXCLUDED.nom_fichier,
                type_fichier = EXCLUDED.type_fichier, contenu = EXCLUDED.contenu, texte = EXCLUDED.texte,
                texte_masque = EXCLUDED.texte_masque, methode = EXCLUDED.methode, modele = EXCLUDED.modele,
                date_depot = now()""",
                     (uid, nom, genre, contenu, texte_cv, masque, det.methode, det.modele))
        conn.execute("""
            INSERT INTO compte.profil (utilisateur_id, code_rome_actuel, metiers_detectes, experiences, formations,
                                       mots_cles, valide)
            VALUES (%s, %s, %s, %s, %s, %s, false)
            ON CONFLICT (utilisateur_id) DO UPDATE SET code_rome_actuel = EXCLUDED.code_rome_actuel,
                metiers_detectes = EXCLUDED.metiers_detectes, experiences = EXCLUDED.experiences,
                formations = EXCLUDED.formations, mots_cles = EXCLUDED.mots_cles, valide = false, date_maj = now()""",
                     (uid, actuel, Jsonb(det.metiers), Jsonb(det.experiences), Jsonb(det.formations),
                      Jsonb(det.mots_cles)))
        conn.execute("DELETE FROM compte.profil_competence WHERE utilisateur_id = %s", (uid,))
        for c in det.competences:
            conn.execute("""INSERT INTO compte.profil_competence
                (utilisateur_id, code_ogr, libelle, phrase, confiance, origine, statut)
                VALUES (%s, %s, %s, %s, %s, %s, 'detectee')""",
                         (uid, c["code_ogr"], c["libelle"], c["phrase"], c["confiance"], c["origine"]))
    resultat = lire(conn, uid)
    resultat["remarques"] = det.remarques
    return resultat


def lire(conn, uid):
    """Profil complet de l'utilisateur, ou {"cv": None} s'il n'a pas déposé de CV."""
    cv = conn.execute("""SELECT nom_fichier, type_fichier, methode, modele, date_depot, length(texte),
                                contenu IS NOT NULL FROM compte.cv WHERE utilisateur_id = %s""", (uid,)).fetchone()
    if cv is None:
        return {"cv": None}
    p = conn.execute("""SELECT code_rome_actuel, metiers_detectes, experiences, formations, mots_cles,
                               code_departement, qualification, valide, date_maj
                        FROM compte.profil WHERE utilisateur_id = %s""", (uid,)).fetchone()
    libelle_actuel = None
    if p and p[0]:
        r = conn.execute("SELECT libelle FROM trivoie.metier WHERE code_rome = %s", (p[0],)).fetchone()
        libelle_actuel = r[0] if r else None
    competences = [dict(zip(["code_ogr", "libelle", "phrase", "confiance", "origine", "statut"], r))
                   for r in conn.execute("""
        SELECT code_ogr, libelle, phrase, confiance, origine, statut FROM compte.profil_competence
        WHERE utilisateur_id = %s
        ORDER BY statut = 'retiree', confiance DESC NULLS LAST, libelle""", (uid,))]
    for c in competences:
        c["confiance"] = float(c["confiance"]) if c["confiance"] is not None else None
    return {
        "cv": {"nom_fichier": cv[0], "type_fichier": cv[1], "methode": cv[2], "modele": cv[3],
               "date_depot": cv[4].isoformat(), "longueur_texte": cv[5], "fichier_disponible": cv[6]},
        "code_rome_actuel": p[0], "libelle_actuel": libelle_actuel, "metiers_detectes": p[1],
        "experiences": p[2], "formations": p[3], "mots_cles": p[4],
        "code_departement": p[5], "qualification": p[6], "valide": p[7], "date_maj": p[8].isoformat(),
        "competences": competences,
    }


def valider(conn, uid, code_rome_actuel, competences, ajouts=(), code_departement=None, qualification=None):
    """Enregistre les choix de l'utilisateur et marque le profil comme validé.

    competences : {code_ogr: "confirmee" | "retiree"} pour les compétences détectées ;
    ajouts : codes OGR ajoutés à la main (recherche dans le ROME)."""
    if conn.execute("SELECT 1 FROM compte.profil WHERE utilisateur_id = %s", (uid,)).fetchone() is None:
        raise ErreurCV("Déposez d'abord votre CV.", 409)
    if not code_rome_actuel or conn.execute("SELECT 1 FROM trivoie.metier WHERE code_rome = %s",
                                            (code_rome_actuel,)).fetchone() is None:
        raise ErreurCV("Choisissez votre métier actuel dans la liste.")
    if code_departement and conn.execute("SELECT 1 FROM trivoie.departement WHERE code_departement = %s",
                                         (code_departement,)).fetchone() is None:
        raise ErreurCV("Département inconnu.")
    if qualification and qualification not in QUALIFICATIONS:
        raise ErreurCV("Qualification inconnue.")
    for statut in competences.values():
        if statut not in ("confirmee", "retiree"):
            raise ErreurCV("Statut de compétence invalide.")
    ajouts = [a for a in dict.fromkeys(ajouts or []) if a]
    trouves = {r[0]: r[1] for r in conn.execute(
        "SELECT code_ogr, libelle FROM trivoie.competence WHERE code_ogr = ANY(%s)", (ajouts,))}
    if len(trouves) != len(ajouts):
        raise ErreurCV("Compétence ajoutée inconnue.")
    with conn.transaction():
        connues = {r[0]: r[1] for r in conn.execute(
            "SELECT code_ogr, statut FROM compte.profil_competence WHERE utilisateur_id = %s", (uid,))}
        for code, statut in competences.items():
            if code in connues:
                conn.execute("UPDATE compte.profil_competence SET statut = %s WHERE utilisateur_id = %s AND code_ogr = %s",
                             (statut if connues[code] != "ajoutee" or statut == "retiree" else "ajoutee", uid, code))
        # Une compétence détectée non mentionnée reste « détectée » : elle ne compte pas.
        for code, libelle in trouves.items():
            conn.execute("""INSERT INTO compte.profil_competence (utilisateur_id, code_ogr, libelle, origine, statut)
                            VALUES (%s, %s, %s, 'utilisateur', 'ajoutee')
                            ON CONFLICT (utilisateur_id, code_ogr) DO UPDATE SET statut = 'ajoutee'""",
                         (uid, code, libelle))
        n = conn.execute("""SELECT count(*) FROM compte.profil_competence
                            WHERE utilisateur_id = %s AND statut = ANY(%s)""", (uid, list(STATUTS_GARDES))).fetchone()[0]
        if n == 0:
            raise ErreurCV("Gardez ou ajoutez au moins une compétence.")
        conn.execute("""UPDATE compte.profil SET code_rome_actuel = %s, code_departement = %s, qualification = %s,
                        valide = true, date_maj = now() WHERE utilisateur_id = %s""",
                     (code_rome_actuel, code_departement or None, qualification or None, uid))
    return lire(conn, uid)


def codes_valides(conn, uid):
    return [r[0] for r in conn.execute(
        "SELECT code_ogr FROM compte.profil_competence WHERE utilisateur_id = %s AND statut = ANY(%s)",
        (uid, list(STATUTS_GARDES)))]


def fichier(conn, uid):
    """(nom, type, contenu) du CV d'origine, ou None."""
    return conn.execute("SELECT nom_fichier, type_fichier, contenu FROM compte.cv WHERE utilisateur_id = %s",
                        (uid,)).fetchone()


def supprimer(conn, uid):
    with conn.transaction():
        conn.execute("DELETE FROM compte.profil_competence WHERE utilisateur_id = %s", (uid,))
        conn.execute("DELETE FROM compte.profil WHERE utilisateur_id = %s", (uid,))
        conn.execute("DELETE FROM compte.cv WHERE utilisateur_id = %s", (uid,))


def resume_pour_compte(conn, uid):
    """Ce qui est gardé sur le CV, pour la page « Mon compte » (droit d'accès)."""
    p = lire(conn, uid)
    if p["cv"] is None:
        return None
    return {"cv": p["cv"], "competences": len(p["competences"]), "valide": p["valide"]}

