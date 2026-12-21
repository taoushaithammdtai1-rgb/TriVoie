# Licences des données

Chaque source garde sa propre licence. Citez le producteur et la date de téléchargement.
Une licence est « vérifiée » seulement si elle est écrite dans un fichier de la source ;
sinon elle est « à confirmer » (même statut dans la table `trivoie.source`).

| Source | Fichier(s) dans le dépôt | Producteur | Licence | Statut | Lien | Téléchargé le |
|---|---|---|---|---|---|---|
| ROME 4.0 v63 (CSV) | `raw/rome/RefRomeCsv.zip` | France Travail | Licence Ouverte, conditions propres au ROME | vérifiée (`rome_licence_ouverte.pdf`, dans `OpenData_FranceTravail_PDF.zip`) | https://www.francetravail.org/opendata/repertoire-operationnel-des-meti.html?type=article | à confirmer |
| Correspondance ROME – Formacode V14 | `raw/rome/261014-ref-formacode-v14-rome-26m10-v62-pour-open-data.xlsx` (extrait de `OpenData_FranceTravail.zip`) | France Travail | à confirmer | à confirmer | à confirmer | à confirmer (mise à disposition le 19/10/2026) |
| Enquête BMO 2026 | `raw/bmo/Base-open-data-BMO-2026.xlsx` | France Travail | à confirmer | à confirmer | https://www.francetravail.org/opendata/enquete-besoins-en-main-doeuvre.html?type=article | à confirmer |
| Offres diffusées T1 2026 | `raw/marche_travail/series_offres_diffusees_T12026.xlsx` | France Travail | à confirmer | à confirmer | à confirmer | à confirmer |
| Nomenclature FAP-2021 | `raw/fap/dares_nomenclature_fap2021.csv` | Dares | à confirmer | à confirmer | https://www.data.gouv.fr/api/1/datasets/r/f1be98eb-0414-4648-a683-7dbed3ebaca7 | 16/12/2026 |
| Descriptif FAP-2021 (PDF, v20260330) | `raw/fap/Dares_Descriptif_nomenclature_FAP2021_v20260330.pdf` | Dares | à confirmer | à confirmer | à confirmer | à confirmer |
| Portraits statistiques des métiers (salaires, effectifs, répartition) et note de rétropolation | `raw/dares_metiers/utile/`, `raw/dares_metiers/*.pdf` | Dares | à confirmer | à confirmer | à confirmer | à confirmer |
| Indice LIFT (extrait) | `lift/rome_metiers.csv`, `lift/SOURCE.txt` | HEC Paris (LIFT) | CC BY 4.0 | vérifiée (`SOURCE.txt`) | https://heclift.github.io/website/ai-trackers/metiers-exposes/ | à confirmer (commit 71810aee du 15/12/2026) |
| Offre de formation Mon Compte Formation (8 métiers pilotes, sans textes libres) | `raw/formations/formations_pilote_sans_textes.csv` | Caisse des Dépôts | à confirmer | à confirmer | https://opendata.caissedesdepots.fr/explore/dataset/moncompteformation_catalogueformation/ | 16/12/2026 |
| Mots-clés de CV | `raw/mots_cles_cv/*.csv` | data.gouv.fr ; colonne `sources` : ROME, JobAlign (producteur à confirmer) | à confirmer | à confirmer | https://www.data.gouv.fr/api/1/datasets/r/1a5a5bce-494c-4eff-8e93-61e9607bcf47 | 16/12/2026 |
| API Géo (régions, départements, communes) | `raw/geo/*.json` | Etalab | à confirmer | à confirmer | https://geo.api.gouv.fr/ | 16/12/2026 |
| Contours des départements (carte du tableau de bord, version simplifiée, 96 départements métropolitains) | `../web/public/geo/departements.geojson` | Tracés IGN Admin Express COG 2018, convertis par G. David (projet france-geojson) | Licence Ouverte (données IGN) ; aucune licence déclarée sur le dépôt de conversion | à confirmer | https://github.com/gregoiredavid/france-geojson | 21/12/2026 |
| Lien ROME → FAP, salaires des offres | `manuel/metier_fap_v2.csv`, `manuel/salaires.csv` | TriVoie | — | — | — | — |

Les dates de téléchargement viennent de `raw/telechargements.txt`.

Non publiés : archives, doublons, hors périmètre, zip LIFT complet (fichiers avec l'âge et le sexe),
fichiers Dares `non_utilise/` et `plus_tard/`, original `formations_pilote.csv` (textes libres avec
coordonnées d'organismes). Voir `.gitignore`.
