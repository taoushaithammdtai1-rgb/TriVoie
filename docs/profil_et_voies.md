# Profil (module B) et trois voies (module C)

La personne dépose son CV, vérifie les compétences détectées, puis compare trois voies :
**rester et progresser**, **évoluer vers un métier proche**, **se reconvertir**.

## Parcours

| Page | Rôle |
|------|------|
| `/profil` | Déposer un CV (PDF, Word .docx, .txt) ou coller son parcours, avec accord. Vérifier le métier actuel, le département, la qualification et les compétences (garder, retirer, ajouter). Valider. |
| `/voies` | Les trois voies, notées sur cinq critères. Priorités réglables de 0 à 5. Choix d'un autre métier pour « évoluer » et « se reconvertir ». |

## Lecture du CV

1. **Extraction** : pypdf (PDF), python-docx (Word). Un PDF sans texte (CV scanné) est refusé : il faut coller le parcours.
2. **Masquage** : e-mails, téléphones, liens, adresses, codes postaux, date de naissance, âge et nom du compte sont remplacés par `[masqué]`.
3. **Détection locale** (toujours active) : chaque phrase du CV est comparée aux 20 088 libellés de compétences du ROME. On compare les racines des mots (5 premières lettres, sans accents). Une compétence est retenue si au moins 60 % de ses mots sont dans la phrase, et au moins 2.
4. **Modèle de langage** (si configuré) : il lit le **texte masqué** et rend expériences, formations et compétences avec leur phrase d'origine. Chaque phrase doit exister dans le CV, sinon la compétence est rejetée. Les compétences sont ensuite reliées au ROME par la méthode locale. Le modèle ne donne aucun code ni aucune note. En cas de panne, la méthode locale prend le relais.
5. **Métier actuel** : 50 % intitulés du ROME retrouvés dans le CV, 25 % mots-clés de CV, 25 % compétences trouvées. Cinq métiers sont proposés ; la personne choisit.

Rien n'est calculé avant la validation.

### Configurer un modèle de langage (facultatif)

Dans `.env`, toute API compatible OpenAI :

```
LLM_URL=http://127.0.0.1:11434/v1   # Ollama sur ce PC : gratuit, rien ne sort
LLM_MODELE=mistral
LLM_CLE=                            # vide pour Ollama ; la clé pour Groq, Mistral...
```

## Données gardées (schéma `compte`)

| Table | Contenu |
|-------|---------|
| `compte.cv` | Un CV par personne : fichier d'origine, texte lu, texte masqué, méthode et modèle utilisés. |
| `compte.profil` | Métier actuel, métiers proposés, expériences, formations, outils et langues, département, qualification, profil validé ou non. |
| `compte.profil_competence` | Code OGR, libellé, phrase d'origine, confiance, origine (local, modèle, ajout), statut (détectée, confirmée, ajoutée, retirée). |

Supprimer le CV efface les trois tables pour la personne. Supprimer le compte aussi (`ON DELETE CASCADE`).

## Les trois voies

- **Rester** : le métier actuel.
- **Évoluer** : une passerelle ROME du métier actuel, ou un métier que le modèle de faisabilité juge réaliste (probabilité ≥ 0,5). Par défaut : d'abord les métiers aux données complètes (lien FAP confirmé : demande et salaire), puis la plus forte probabilité.
- **Se reconvertir** : un autre métier hors du domaine actuel. Par défaut : données complètes d'abord, puis le plus proche du profil.

## Deux modèles appris

**Deep learning : le sens des compétences.** Le modèle d'embeddings multilingue
`paraphrase-multilingual-MiniLM-L12-v2` (384 dimensions, exécuté en local avec `fastembed`, sans GPU)
transforme chaque compétence du ROME (20 088) et chaque phrase du CV en vecteur. Il sert à :
- relier une phrase du CV à une compétence du ROME même avec d'autres mots (« traiter le courrier » / « gestion du courrier ») ;
- compléter la proximité : une compétence du métier visé très proche par le sens d'une compétence du profil compte comme
  acquise (cosinus ≥ 0,88), proche (≥ 0,78 → 0,5) ou voisine (≥ 0,70 → 0,25). On garde la meilleure des deux valeurs
  (arborescence du ROME ou sens), le sens ne fait jamais baisser la note.

Les vecteurs sont mis en cache dans `data/processed/embeddings/` (non versionné). Variable `TRIVOIE_SANS_SEMANTIQUE=1` pour s'en passer.

**Machine learning : la faisabilité d'une transition.** Il n'existe pas de « bonne décision » connue pour une personne :
on ne peut pas apprendre « rester / évoluer / se reconvertir » directement. En revanche, le ROME publie 18 601 passerelles
entre métiers, choisies par des experts. Un modèle (`HistGradientBoostingClassifier`, scikit-learn) apprend à les reconnaître :
- exemples positifs : les passerelles ; négatifs : 3 couples de métiers tirés au hasard par passerelle (la moitié dans le même grand domaine, pour que ce ne soit pas trop facile) ;
- 13 variables : proximité (arbre ROME et sens), part de compétences acquises et à développer, mots-clés communs, même grand domaine / domaine / métier parent, écart d'exposition à l'IA, niveau cadre, taille des métiers ;
- validation croisée à 5 plis **groupés par métier de départ** (un métier testé n'a jamais été vu à l'entraînement).

| Mesure (74 404 couples) | Modèle | Référence : proximité seule |
|---|---|---|
| AUC | 0,853 | 0,758 |
| Précision moyenne | 0,687 | 0,534 |
| Précision sur les 10 premiers | 0,636 | |

Le rapport complet est dans `docs/faisabilite_modele.json`. Le modèle est enregistré dans
`data/processed/modeles/faisabilite.joblib` (non versionné). Pour le réentraîner (environ 3 minutes) :

```
.venv\Scripts\python src\trivoie\faisabilite.py
```

La probabilité devient le 6ᵉ critère et sert à choisir les métiers proposés pour « évoluer ».
Elle mesure si un changement est **réaliste**, pas s'il est bon pour la personne : la décision reste la sienne, selon ses priorités.

## Les six notes (0 à 100, 100 = le plus favorable)

| Critère | Calcul |
|---------|--------|
| Compétences | Proximité P entre le profil validé et le métier (même formule que `proximite.py` : 1 / 0,5 / 0,25 / 0, poids 2 pour une compétence principale). |
| Formation courte | 100 × (1 − min(h / 1 200, 1)), h = durée médiane des formations du métier dans la région du profil, sinon en France. |
| Demande locale | Rang percentile de la famille FAP parmi les FAP du département du profil (BMO 2026), sinon de la France entière. |
| Salaire | Rang percentile du salaire net médian de la FAP parmi toutes les FAP (Dares 2023-2025). |
| Faible exposition à l'IA | 100 × (1 − rang LIFT / 100). |
| Transition réaliste | Rester : 100. Sinon 100 × probabilité donnée par le modèle de faisabilité (métier actuel → métier visé). |

Note d'une voie : N = Σ p_k × n_k / Σ p_k, priorités p_k de 0 à 5 (3 par défaut).

Règles d'équité : un critère absent pour une voie est retiré **pour les trois** et l'écran le dit. Deux voies à moins de 5 points sont signalées « très proches ».

## Routes de l'API (connexion nécessaire)

| Méthode | Route | Rôle |
|---------|-------|------|
| GET | `/api/profil` | Profil enregistré (ou `{"cv": null}`) |
| POST | `/api/profil/cv` | Formulaire : `fichier` ou `texte`, et `consentement=true` |
| PUT | `/api/profil` | Validation : `code_rome_actuel`, `competences` {code: confirmee/retiree}, `ajouts`, `code_departement`, `qualification` |
| GET | `/api/profil/cv/fichier` | Télécharger le CV d'origine |
| DELETE | `/api/profil/cv` | Supprimer le CV et le profil |
| GET | `/api/competences/recherche?q=` | Chercher une compétence du ROME à ajouter |
| GET | `/api/voies` | Les trois voies ; paramètres `evoluer`, `reconvertir`, `competences`, `formation`, `demande`, `salaire`, `ia`, `faisabilite` |

## Choix faits (à relire)

- Salaire : rang parmi toutes les FAP, et non « entre le minimum et le maximum du pilote ». Avec 8 métiers, le min-max donnait 0 au moins payé.
- Demande : rang dans le département du profil (vue `v_note_demande`) plutôt qu'à la région.
- Formation : la même formule s'applique à « rester » (formations du métier actuel).
- Un métier sans lien FAP confirmé retire la demande et le salaire pour les trois voies : c'est pourquoi les métiers aux données complètes sont proposés en premier.
- Le serveur charge le modèle et les vecteurs au démarrage (environ 45 s en arrière-plan) ; ensuite une comparaison prend moins d'une seconde.

## Tests

`tests/test_modeles.py` : paliers du sens, embeddings, petit entraînement du modèle (AUC > 0,6), choix des candidats, note de faisabilité.

`tests/test_profil.py` : 14 tests avec le CV fictif de Sarah (`tests/donnees/cv_sarah.txt`, coordonnées inventées) :
masquage, PDF et Word, détection locale, contrôle des phrases du modèle (faux modèle), repli en cas de panne, proximité profil = métier, exemple de classement du cahier (57 / 62 / 58, puis 66 / 64 / 49), parcours complet par l'API, suppression.

## Limites

- Le modèle de faisabilité apprend l'avis des experts du ROME, pas des parcours réels de personnes (données non publiques).
- Quelques faux positifs (ex. « suivi des règlements » → « Suivre les évolutions réglementaires ») : la personne les retire à la validation.
- Pas encore de mesure sur cinq CV fictifs différents, ni d'export PDF de la synthèse.
