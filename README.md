# TriVoie

Comparer trois voies professionnelles à partir d'un CV et de données publiques françaises :
**rester et progresser**, **évoluer vers un métier proche** ou **se reconvertir**.

Projet de hackathon, Master Data & IA, INPT (2026-2027).
Équipe : TAOUS Haitham, AGROU Abdelali.

## In English (GenHacks 2026)

**TriVoie: stay, evolve or retrain?** Upload a CV and compare three career paths side by side:
*stay and grow*, *evolve to a close job*, or *retrain*. Each path is scored out of 100 on five criteria:
skills gap, short training, local hiring demand, net salary and exposure to AI. Every number cites its
French public source (ROME v63, BMO 2026, Dares, FAP-2021, LIFT). The interface is in French.

| Upload and check skills | Three paths compared |
|---|---|
| ![Skills detected from the CV](docs/captures/competences.png) | ![Three paths](docs/captures/trois_voies.png) |

- **Deep learning:** the multilingual sentence-embedding model `paraphrase-multilingual-MiniLM-L12-v2`, run
  locally with fastembed (ONNX, no GPU), links CV sentences to the 20,088 ROME skills.
- **Machine learning:** a `HistGradientBoostingClassifier` learns which job transitions are realistic from
  18,601 expert-validated ROME pathways (74,404 pairs, 13 features). With 5-fold cross-validation grouped by
  starting job, it reaches **AUC 0.853**, compared with 0.758 for skill proximity alone
  ([report](docs/faisabilite_modele.json)).
- **Privacy:** e-mails, phone numbers and addresses are masked before analysis. Deleting the CV erases
  the whole profile.
- **Stack:** Python, PostgreSQL 18 (Docker), FastAPI, React + Vite, Chakra UI, ECharts, scikit-learn, pytest.

**Run it:** `docker compose up -d` (set the passwords in `.env` from `.env.example`), import the data
(see [docs/base_de_donnees.md](docs/base_de_donnees.md)), then
`python -m uvicorn trivoie.api:app --app-dir src --port 8000` and `cd web; npm install; npm run dev`
→ http://localhost:5173. The fictional test CV is in [tests/donnees/cv_sarah.txt](tests/donnees/cv_sarah.txt).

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
