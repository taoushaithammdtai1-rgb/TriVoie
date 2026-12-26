"""Sens des compétences par deep learning (embeddings de phrases).

Modèle : paraphrase-multilingual-MiniLM-L12-v2 (réseau Transformer, 384 dimensions,
multilingue), exécuté en local avec fastembed (ONNX, sans PyTorch). Il est téléchargé
une fois depuis Hugging Face dans data/processed/modeles/ (dossier non publié).

Deux textes de même sens ont des vecteurs proches (cosinus élevé), même avec des mots
différents : « Développement d'API » est proche de « Développer des applications ».

Les vecteurs des 20 088 compétences du ROME sont calculés une fois et gardés dans
data/processed/embeddings/ (clé : nombre de compétences et empreinte des libellés).
Si le modèle est indisponible, `disponible()` vaut False et l'appelant garde la
méthode par racines de mots.
"""
import hashlib
import os
from pathlib import Path

import numpy as np

from trivoie import db

MODELE = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
DOSSIER = db.RACINE / "data" / "processed"
DOSSIER_MODELES = DOSSIER / "modeles"
DOSSIER_VECTEURS = DOSSIER / "embeddings"
LOT = 256

_modele = None
_erreur = None
_vecteurs = {}


def _charger_modele():
    global _modele, _erreur
    if _modele is None and _erreur is None:
        if os.environ.get("TRIVOIE_SANS_SEMANTIQUE") == "1":
            _erreur = "désactivé"
            return None
        try:
            from fastembed import TextEmbedding
            DOSSIER_MODELES.mkdir(parents=True, exist_ok=True)
            _modele = TextEmbedding(MODELE, cache_dir=str(DOSSIER_MODELES))
        except Exception as e:  # pas de réseau au premier lancement, fichier abîmé...
            _erreur = f"{type(e).__name__}: {e}"[:200]
    return _modele


def disponible():
    return _charger_modele() is not None


def erreur():
    return _erreur


def encoder(textes):
    """Vecteurs normalisés (norme 1) : le produit scalaire est le cosinus."""
    m = _charger_modele()
    if m is None:
        raise RuntimeError("modèle d'embeddings indisponible")
    textes = list(textes)
    if not textes:
        return np.zeros((0, 384), dtype=np.float32)
    v = np.asarray(list(m.embed(textes, batch_size=LOT)), dtype=np.float32)
    v /= np.linalg.norm(v, axis=1, keepdims=True) + 1e-12
    return v


def vecteurs_competences(conn):
    """(codes, matrice n x 384) de toutes les compétences du ROME, avec cache disque."""
    cle_base = conn.info.dbname
    if cle_base in _vecteurs:
        return _vecteurs[cle_base]
    lignes = conn.execute("SELECT code_ogr, libelle FROM trivoie.competence ORDER BY code_ogr").fetchall()
    codes = [c for c, _ in lignes]
    empreinte = hashlib.sha256("\n".join(f"{c}\t{l}" for c, l in lignes).encode("utf-8")).hexdigest()[:16]
    fichier = DOSSIER_VECTEURS / f"competences_{len(codes)}_{empreinte}.npy"
    if fichier.exists():
        matrice = np.load(fichier)
    else:
        matrice = encoder(l for _, l in lignes)
        DOSSIER_VECTEURS.mkdir(parents=True, exist_ok=True)
        np.save(fichier, matrice)
    _vecteurs[cle_base] = (codes, {c: i for i, c in enumerate(codes)}, matrice)
    return _vecteurs[cle_base]


def plus_proches(conn, textes, permis=None, nombre=1, seuil=0.0):
    """Pour chaque texte : [(code_ogr, cosinus)] des compétences les plus proches.
    permis : ensemble de codes autorisés (None = tout le ROME)."""
    codes, position, matrice = vecteurs_competences(conn)
    if permis is not None:
        indices = np.array(sorted(position[c] for c in permis if c in position), dtype=np.int64)
    else:
        indices = np.arange(len(codes))
    if len(indices) == 0:
        return [[] for _ in textes]
    sims = encoder(textes) @ matrice[indices].T
    res = []
    for ligne in sims:
        ordre = np.argsort(-ligne)[:nombre]
        res.append([(codes[indices[j]], float(ligne[j])) for j in ordre if ligne[j] >= seuil])
    return res


def proximite_max(conn, codes_source):
    """Pour chaque compétence du ROME, le plus grand cosinus avec une compétence source :
    {code_ogr: cosinus}. Sert à la proximité sémantique profil -> métiers."""
    codes, position, matrice = vecteurs_competences(conn)
    src = [position[c] for c in codes_source if c in position]
    if not src:
        return {}
    meilleur = (matrice @ matrice[src].T).max(axis=1)
    return dict(zip(codes, meilleur.tolist()))
