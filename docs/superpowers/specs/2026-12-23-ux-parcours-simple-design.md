# Interface simplifiée : parcours « Ma voie » et Observatoire séparés

## Pourquoi
Une personne arrive sur TriVoie, tombe sur le baromètre (un tableau de chiffres), ne voit pas quoi faire
et repart sans déposer son CV ni voir ses trois voies.

## Objectifs
- La page d'accueil sert d'abord la personne qui veut choisir sa voie (choix validé).
- Le parcours personnel est guidé : ① Mon CV → ② Mes compétences → ③ Mes trois voies, avec une barre d'étapes et un seul bouton principal par écran.
- Les modules d'analyse (Baromètre, Marché, Métiers, Mobilité, Salaires et formations, Qualité) forment un espace « Observatoire » séparé.
- Page des voies : la voie recommandée et une phrase d'explication d'abord ; le détail des critères, les priorités et le choix d'un autre métier sont repliés.

## Hors sujet
- Aucun changement de calcul, de modèle ou d'API.
- Pas de refonte graphique (couleurs, polices, logo restent).

## Approches
1. **Deux espaces + accueil guidé** (retenue) : nouvelle page `/` ; menu « Ma voie » (3 étapes) et menu « Observatoire ».
2. Accueil à deux portes égales (personne / analyste) : écarté, l'utilisateur veut la personne en priorité.
3. Garder le menu et ajouter seulement un bandeau « Déposez votre CV » : trop léger, ne règle pas le parcours.

## Conception
- Routes : `/` accueil ; `/ma-voie/cv`, `/ma-voie/competences`, `/ma-voie/voies` (anciennes `/profil` et `/voies` redirigées) ; `/observatoire/...` n'est pas nécessaire, les chemins actuels restent (pour ne pas casser les liens et les filtres).
- Menu latéral : deux groupes ; dans « Ma voie » les étapes sont numérotées et cochées quand elles sont faites (CV déposé, profil validé). Les filtres de l'observatoire ne s'affichent que dans l'observatoire.
- Accueil : titre, phrase, bouton « Commencer » (vers inscription si non connecté, sinon vers l'étape à faire), les 3 étapes illustrées, lien vers l'observatoire.
- Étape CV : dépôt seul (fichier ou texte collé, consentement), puis passage automatique à l'étape 2.
- Étape compétences : métier actuel, compétences à garder ou retirer, ajouts, département ; bouton « Voir mes trois voies ».
- Étape voies : carte « Recommandé pour vous » + 3 cartes simplifiées (note, 1 phrase) ; « Voir le détail » ouvre les critères ; « Ajuster mes priorités » replié.

## Laissé au constructeur
Textes exacts, icônes, découpage des composants.
