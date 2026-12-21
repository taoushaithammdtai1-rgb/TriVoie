# Sources de données

> **Inventaire complet et à jour des sources : [`docs/sources_de_donnees.md`](../docs/sources_de_donnees.md).** Ce fichier en donne un résumé.

Les fichiers lus par l'import sont publiés dans le dépôt : après `git clone`, rien à télécharger. Licences : [`LICENCES.md`](LICENCES.md). Ne sont pas publiés : archives, doublons, hors périmètre, zip LIFT complet, fichiers Dares `non_utilise/` et `plus_tard/`, et l'original `formations/formations_pilote.csv` (textes libres avec coordonnées d'organismes) : l'import lit la copie `formations_pilote_sans_textes.csv`.

| Source | Dossier | Usage | Lien |
| --- | --- | --- | --- |
| ROME 4.0, CSV, v63 | `raw/rome/` | Métiers, compétences, passerelles | [France Travail](https://www.francetravail.org/opendata/repertoire-operationnel-des-meti.html?type=article) |
| Enquête BMO 2026 | `raw/bmo/` | Projets de recrutement | [France Travail](https://www.francetravail.org/opendata/enquete-besoins-en-main-doeuvre.html?type=article) |
| Offres diffusées, T1 2026 | `raw/marche_travail/` | Baromètre | Open data France Travail |
| Offre de formation | `raw/formations/` | Formations par code ROME | [Caisse des Dépôts](https://opendata.caissedesdepots.fr/explore/dataset/moncompteformation_catalogueformation/) |
| Indice LIFT | `raw/lift/` | Exposition théorique à l'IA | [HEC Paris](https://heclift.github.io/website/ai-trackers/metiers-exposes/) |
| Indice LIFT, extrait | `lift/` (`rome_metiers.csv`, `SOURCE.txt`) | Seuls fichiers lus par l'import ; les fichiers avec l'âge et le sexe ne sont pas extraits | CC BY 4.0 |
| Lien ROME → FAP | `manuel/metier_fap_v2.csv` | Validé d'après le descriptif FAP-2021 de la Dares | TriVoie |
| Salaires proposés | `manuel/salaires.csv` | Relevé à la main | [Data Emploi](https://dataemploi.francetravail.fr/emploi/metier/chiffres-cles/NAT/FR/M1607) |
| Régions, départements, communes | appel d'API | Territoires | [API Géo](https://geo.api.gouv.fr/decoupage-administratif) |

Reste à relever : salaires bruts des offres (`manuel/salaires.csv`).

## À savoir avant l'import

- **ROME :** les CSV sont en v63, les fichiers Excel en v62. Les CSV servent de référence.
- **Encodage :** `arborescence_secteur_naf` et `secteur_naf` ne sont pas en UTF-8, malgré leur nom.
- **BMO :** `*` signifie « non disponible », jamais zéro.
- **BMO et ROME** n'utilisent pas les mêmes codes métiers. Il faut une table de passage ROME vers FAP.
- **Salaires :** ce sont des salaires bruts mensuels proposés dans les offres, pas des salaires versés.
- **LIFT :** l'indice est théorique et ne prédit pas la disparition d'un métier.

Chaque source garde sa propre licence. Citez le producteur et la date de consultation.
