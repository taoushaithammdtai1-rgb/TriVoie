# TriVoie

Comparer trois voies professionnelles à partir d'un CV et de données publiques françaises :
**rester et progresser**, **évoluer vers un métier proche** ou **se reconvertir**.

Projet de hackathon, Master Data & IA, INPT (2026-2027).
Équipe : TAOUS Haitham, AGROU Abdelali.

## Principe

1. L'utilisateur dépose son CV et valide les compétences détectées.
2. TriVoie mesure les écarts avec les métiers visés.
3. Trois voies sont comparées sur cinq critères : compétences, formation, demande locale, salaire, exposition à l'IA.
4. Le classement suit les priorités de l'utilisateur, et chaque chiffre indique sa source.

TriVoie informe et aide à comparer. L'outil ne garantit ni emploi ni salaire.

## État du projet

Base de données en place : PostgreSQL 18.1 dans Docker, avec import reproductible et tests.
Voir [docs/base_de_donnees.md](docs/base_de_donnees.md).

- [x] Cahier des charges et conception
- [x] Base de données « version simple » (17 tables) : ROME v63, API Géo, BMO 2026, FAP-2021,
  salaires nets Dares, indice LIFT, formations, mots-clés de CV
  - [x] Lien ROME - FAP vérifié dans le descriptif FAP-2021 (`data/manuel/metier_fap_v2.csv`)
  - [ ] M1502 -> L5X92 à valider ; salaires bruts des offres à relever
- [x] Calcul de proximité (`src/trivoie/proximite.py`)
- [x] Interface : tableau de bord, comptes
- [x] Lecture du CV et profil validé ([docs/profil_et_voies.md](docs/profil_et_voies.md))
- [x] Classement des trois voies (rester, évoluer, se reconvertir)
- [ ] Cinq CV fictifs de test et mesure de la détection ; export PDF de la synthèse

## Organisation du dépôt

```
data/
  README.md     sources, versions et liens de téléchargement
  manuel/       relevés saisis à la main (salaires, lien ROME - FAP)
  raw/          fichiers d'origine, non publiés sur GitHub
docker/         initialisation de PostgreSQL
docs/
  base_de_donnees.md   installation, import, sauvegarde
  cahier_des_charges_et_conception.pdf
  latex/        source du document
src/trivoie/    schéma, import, proximité
tests/
```

## Données

Les fichiers d'origine ne sont pas dans le dépôt, car ils sont volumineux.
Voir [data/README.md](data/README.md) pour les télécharger et les placer.
