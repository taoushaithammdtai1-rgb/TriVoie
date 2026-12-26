# Interface simplifiée — plan d'implémentation

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Parcours guidé « Ma voie » en 3 étapes et espace « Observatoire » séparé, avec une page d'accueil pour la personne.

**Architecture:** Interface React seule (web/src). Nouvelles routes `/`, `/ma-voie/cv`, `/ma-voie/competences`, `/ma-voie/voies` ; anciennes `/profil`, `/voies` redirigées. Progression lue dans `utilisateur.cv` (`/api/compte/moi` : `null` ou `{cv, competences, valide}`).

**Tech Stack:** React 18, Chakra UI v2, react-router, Vite.

**Spec:** `docs/superpowers/specs/2026-12-23-ux-parcours-simple-design.md`

## Global Constraints
- Aucun changement d'API ni de calcul.
- Textes en français simple ; couleurs `voie.rester/evoluer/reconvertir` et composants de `composants/base.jsx` réutilisés.
- Les chemins de l'observatoire (`/barometre`, `/marche`, …) et le passage des filtres restent inchangés.

## Review Focus
- Utilisateur non connecté qui clique « Commencer » → inscription, puis retour à l'étape 1 (`suivant=/ma-voie/cv`).
- Ouvrir l'étape 2 ou 3 sans CV → message et bouton vers l'étape à faire, jamais une page vide.
- Après dépôt ou validation, le menu coche l'étape sans recharger la page (`recharger()`).
- Mobile : la barre d'étapes et le bouton du menu restent utilisables (barre de filtres masquée hors observatoire).
- Anciens liens `/profil` et `/voies` → redirection.

---

### Task 1: Navigation et accueil
**Files:** Modify `web/src/App.jsx`, `web/src/compte.jsx` (défaut `suivantSur` → `/ma-voie/cv`) ; Create `web/src/pages/Accueil.jsx`, `web/src/composants/Etapes.jsx`.
**Produces:** `Etapes({ actuelle: 1|2|3 })` (barre d'étapes cliquable), `etapeAFaire(utilisateur) -> chemin`.
- [ ] Menu en deux groupes : « Ma voie » (3 étapes numérotées, cochées) puis « Observatoire » (6 pages) ; accueil `/`.
- [ ] Barre de filtres seulement sur les pages de l'observatoire ; ailleurs une barre simple avec le bouton du menu.
- [ ] Vérifier : `npm run build` sans erreur.

### Task 2: Étapes CV et compétences
**Files:** Split `web/src/pages/Profil.jsx` → `pages/voie/EtapeCv.jsx`, `pages/voie/EtapeCompetences.jsx` (composants Depot, Validation, Ajout gardés).
- [ ] Étape 1 : dépôt seul ; si un CV existe, carte du fichier + « Continuer » et « Remplacer ». Après dépôt : `recharger()` puis `/ma-voie/competences`.
- [ ] Étape 2 : compétences d'abord, situation (métier, département, qualification) au-dessus en une ligne ; expériences/formations repliées ; bouton « Voir mes trois voies ». Sans CV : renvoi étape 1.
- [ ] Vérifier : build.

### Task 3: Étape voies
**Files:** Modify `web/src/pages/Voies.jsx`.
- [ ] Bandeau « Recommandé pour vous » (rang 1, note, phrase : critères où elle est la meilleure).
- [ ] 3 cartes simples (note, métier, 2 points forts / 1 point faible) ; « Voir le détail » déplie critères, compétences, formations, sources ; « Changer de métier » déplie le choix.
- [ ] Priorités dans un bloc replié « Ajuster mes priorités ».
- [ ] Vérifier : build, puis parcours complet dans le navigateur.
