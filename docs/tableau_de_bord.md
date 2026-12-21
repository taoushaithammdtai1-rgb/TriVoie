# Tableau de bord TriVoie (module A : baromètre et analyses)

Conception : [superpowers/specs/2026-12-21-barometre-design.md](superpowers/specs/2026-12-21-barometre-design.md).

## Pages

| Page | Adresse | Rapports |
| --- | --- | --- |
| Baromètre (accueil) | `/barometre?rome=M1607&region=11` | Cahier des charges A1 |
| Marché du travail | `/marche` | R03, R05, R08 |
| Métiers et compétences | `/metiers`, fiche `/metiers/M1607` | R01, R02 |
| Mobilité | `/mobilite?rome=M1607&cible=M1419` | R09 |
| Salaires et formations | `/salaires-formations` | R04, R06, R07 |
| Qualité des données | `/qualite` | R10 |

Chaque chiffre affiche sa source, sa date et son territoire. Les limites des données sont écrites
en bas de chaque page.

## Lancer (une fois la base démarrée et importée, voir base_de_donnees.md)

```powershell
# 1. Dépendances (une fois)
.\.venv\Scripts\python -m pip install -r requirements.txt
cd web; npm install; npm run build; cd ..

# 2. API + interface sur http://127.0.0.1:8000
.\.venv\Scripts\python -m uvicorn trivoie.api:app --app-dir src --port 8000
```

Pour modifier l'interface avec rechargement automatique : laisser l'API tourner, puis
`cd web; npm run dev` et ouvrir http://localhost:5173 (les appels `/api` sont renvoyés vers le port 8000).

## Organisation du code

- `src/trivoie/tableau/` : une requête par page (`barometre.py`, `marche.py`, `metiers.py`,
  `mobilite.py`, `salaires_formations.py`, `qualite.py`), en lecture seule.
- `src/trivoie/api.py` : routes FastAPI (`/api/...`) et service de l'interface compilée.
- `web/src/pages/` : une page React par écran ; `web/src/composants/` : cartes, graphiques
  (Apache ECharts), carte de France, tableau triable.
- Tests : `tests/test_api_tableau.py` (base `trivoie_test`).

## Appels de l'API

| Appel | Rôle |
| --- | --- |
| `GET /api/references` | Régions, départements, métiers (avec leur FAP par défaut), familles FAP 22 et 228, grands domaines |
| `GET /api/barometre?code_rome=&code_region=` | Indicateurs d'un métier dans une région (sans région : France entière) |
| `GET /api/marche?code_region=&code_departement=&code_fap=` | Demande BMO par famille et par territoire ; `code_fap` de tout niveau |
| `GET /api/metiers/resume`, `GET /api/metiers?q=&grand_domaine=`, `GET /api/metiers/{code}` | Référentiel, catalogue, fiche |
| `GET /api/mobilite/{code}`, `GET /api/mobilite/{source}/{cible}` | Passerelles, comparaison de compétences |
| `GET /api/salaires`, `GET /api/formations?code_rome=&code_departement=&code_region=`, `GET /api/adequation?code_region=` | Salaires (nationaux), formations, matrice demande / offre |
| `GET /api/qualite` | Sources et journal d'import |

## Filtres communs et interactivité

- Quatre filtres en haut de chaque page : région, département, famille professionnelle (FAP),
  métier. Ils sont gardés dans l'adresse (`?region=75&dep=33&fap=L0X60&metier=M1607`) :
  un lien se partage, et les filtres suivent d'une page à l'autre.
- Cohérence : un département impose sa région ; un métier impose sa famille FAP (s'il en a
  une) ; choisir une autre famille retire le métier.
- Clic sur les graphiques : la carte et les barres de départements règlent le département,
  les barres de familles la famille, les régions la région, les points et lignes de métiers
  le métier. Un second clic sur l'élément choisi retire le filtre. L'élément choisi est en
  turquoise, les autres sont atténués.
- Chaque page déclare l'effet de chaque filtre. Un filtre sans effet (ex. : la région pour
  les salaires, nationaux) est grisé, avec la raison au survol.
- Code : `web/src/filtres.jsx` (état et règles), `web/src/composants/BarreFiltres.jsx`.

## Charte graphique

- Bleu TriVoie `#1F7FBF` (celui du rapport), marine `#0B2545` pour le menu et les titres,
  turquoise `#0FA3A3` réservé à la sélection, ambre et rouge pour la saisonnalité et la tension.
- Police IBM Plex Sans (chiffres tabulaires) ; cartes blanches à filet fin, arrondi 12 px.
- Mode sombre disponible. Le thème est dans `web/src/theme.js`, les couleurs des graphiques
  dans `web/src/composants/Graphique.jsx`.

## Limites connues

- Une seule année BMO (2026) et une seule période de salaires : aucune évolution dans le temps.
- La demande et le salaire d'un métier sont ceux de sa famille FAP ; seuls les 8 métiers pilotes
  sont reliés à une FAP.
- Salaires : net médian national par FAP ; ni minimum, ni maximum, ni territoire.
- Formations : extrait des métiers pilotes ; un nombre de formations n'est pas un nombre de places.
- La carte montre les 96 départements métropolitains ; l'outre-mer est donné sous la carte.
