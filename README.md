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
- [x] Base de données : ROME v63, BMO 2026 (toute la France), lien ROME - Formacode
  - [ ] Lien ROME - FAP à valider (`data/manuel/metier_fap.csv`, table FAP 2021 de la Dares)
  - [ ] Formations, salaires et indice LIFT à récupérer
- [x] Calcul de proximité (`src/trivoie/proximite.py`)
- [ ] Classement des voies
- [ ] Lecture du CV
- [ ] Interface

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
