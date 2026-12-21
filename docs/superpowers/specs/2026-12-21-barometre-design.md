# Module A : baromètre et tableau de bord d'analyse (conception)

Date : 2026-12-21. Validé en séance (approche A).

## Intention

Le cahier des charges prévoit un baromètre : « l'état du marché pour un métier et une région ».
L'équipe a aussi rédigé dix rapports d'analyse (R01 à R10). On les regroupe dans un seul
tableau de bord, adapté à ce que la base contient vraiment, avec le baromètre en page d'accueil.

## Objectifs

- Page d'accueil « Baromètre » : un métier et une région, puis les indicateurs du marché.
- Cinq onglets d'analyse qui reprennent R01 à R10.
- Chaque chiffre affiche sa source, sa date et son territoire (exigence D1).
- Une donnée absente est signalée, jamais remplacée par zéro ni estimée.

## Non-objectifs

- Pas de courbe d'évolution : une seule année BMO (2026) et une seule période de salaires.
- Pas de salaire minimum, maximum ou par territoire : la base n'a que le net médian national par FAP.
- Pas d'analyse des compétences des formations (R07, partie 5) : la base ne les décrit pas.
- Pas de comptes utilisateurs ni de CV dans ce module.

## Pages

| Page | Rapports | Contenu |
| --- | --- | --- |
| Baromètre | cahier A1 | Métier × région : projets, part difficile, part saisonnière, salaire net médian, exposition IA, carte des départements, formations dans la région, métiers proches, compétences principales |
| Marché du travail | R03, R05, R08 | Familles FAP (228 codes, toute la France) : totaux, top 20 en tension, carte, comparaison de deux territoires, bassins |
| Métiers et compétences | R01, R02 | Catalogue des 1 923 métiers avec recherche, fiche métier, top 20 des compétences, compétences transversales |
| Mobilité | R09 | Passerelles d'un métier, proximité de compétences, compétences communes et à acquérir, formations du métier visé |
| Salaires et formations | R04, R06, R07 | Salaires par niveau FAP, catalogue des formations, matrice demande / formations (8 métiers pilotes) |
| Qualité des données | R10 | Sources, licences, bilan de l'import (lues, chargées, écartées, raison) |

## Limites affichées à l'écran

- La demande BMO est une intention d'embauche déclarée, pas un nombre de postes vacants.
- La demande et le salaire d'un métier viennent de sa famille FAP : plusieurs métiers d'une même
  famille ont les mêmes chiffres. L'écran le dit et liste ces métiers.
- Seuls les 8 métiers pilotes sont reliés à une FAP et ont des formations.
- Les valeurs BMO masquées rendent certaines sommes « au moins ».

## Technique (choix validés)

- API : FastAPI (Python), lecture seule de PostgreSQL via `trivoie.db`. Réutilise `demande`,
  `salaire`, `proximite`. Requêtes dans `src/trivoie/tableau/`, routes dans `src/trivoie/api.py`.
- Interface : React + Vite en JavaScript, Chakra UI (style des modèles Horizon UI / Purity UI),
  Apache ECharts pour les graphiques et la carte. Dossier `web/`.
- Style : tableau de bord professionnel sobre (fond neutre, un accent bleu, police Inter).
  Interface en français, textes regroupés pour une traduction future.
- Carte : contours des départements (GeoJSON public), licence notée dans `data/LICENCES.md`.
- Tests : pytest sur `trivoie_test`, une suite par page de l'API.

## Laissé au développeur

Mise en page fine, choix exact des graphiques, pagination du catalogue.
