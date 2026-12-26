# Comptes utilisateurs

Première brique du module B : créer un compte, se connecter, gérer ses données.

## Ce qui est en place

| Page | Rôle |
|------|------|
| `/inscription` | Créer un compte : e-mail, nom facultatif, mot de passe (12 caractères minimum), accord obligatoire. |
| `/connexion` | Se connecter. Après connexion, on revient sur la page demandée. |
| `/compte` | Voir ses données, changer de mot de passe, supprimer son compte, se déconnecter. |
| `/profil` | Espace personnel, réservé aux personnes connectées. Il accueillera le dépôt de CV. |

Le menu de gauche montre « Se connecter / Créer un compte », ou le nom de la personne connectée.

## Routes de l'API

| Méthode | Route | Réponse |
|---------|-------|---------|
| POST | `/api/compte/inscription` | 201 et ouvre une session |
| POST | `/api/compte/connexion` | 200 et ouvre une session |
| POST | `/api/compte/deconnexion` | 204 |
| GET | `/api/compte/moi` | 200, ou 401 sans session |
| POST | `/api/compte/mot-de-passe` | 204, ferme les autres sessions |
| POST | `/api/compte/suppression` | 204, efface le compte et ses sessions |

## Données gardées

Schéma `compte`, séparé du schéma `trivoie` (l'import recrée `trivoie` à chaque fois).

- `compte.utilisateur` : e-mail (en minuscules, unique), nom facultatif, mot de passe chiffré,
  date de création, date de l'accord, dernière connexion, compteur d'échecs, blocage.
- `compte.session` : empreinte du jeton de session, utilisateur, dates de création et d'expiration.

Le schéma est créé tout seul au premier appel (fichier `src/trivoie/compte.sql`).

## Sécurité

- Mot de passe chiffré avec scrypt (sel aléatoire). Il n'est jamais stocké ni affiché en clair.
- Le jeton de session est dans un cookie `httponly`. La base ne garde que son empreinte SHA-256.
- Une session dure 7 jours.
- Après 5 essais ratés, le compte est bloqué 15 minutes.
- Le message d'erreur est le même si l'e-mail n'existe pas ou si le mot de passe est faux.
- La suppression est réelle : aucune donnée n'est gardée après.
- En production (HTTPS), mettre `COOKIE_SECURE=1` dans `.env`.

## Tests

`tests/test_comptes.py` : 7 tests, avec le profil fictif « Sarah » et des adresses `@exemple.test`
effacées à la fin.

## À faire

- Pas encore de « mot de passe oublié » : il faut un envoi d'e-mail.
- Le CV et le profil : voir [profil_et_voies.md](profil_et_voies.md).
