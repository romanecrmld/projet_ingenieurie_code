# Statuts de validation et croisement ACLED / UCDP (fragilités 3.3 et 8)

Branche `modification-safa`, travail du 6 novembre 2026. Il traite le point 3.3 de [FRAGILITES.md](../qualite/FRAGILITES.md) (les statuts ne voulaient pas dire ce qu'ils disaient) et prépare le point 8 (conflits mal couverts par GDELT).

## 1. Le problème

`regles.statut()` renvoyait `corrobore` dès que le **score** atteignait 50. Le cahier des charges ([docs/reference/SKILL.md](../reference/SKILL.md)) définit pourtant :

| Statut | Définition du cahier des charges |
|---|---|
| `corrobore` | au moins 3 sources indépendantes en 48 h |
| `confirme` | correspond à un évènement ACLED ou UCDP (même pays, moins de 50 km, 2 jours près) |

Un évènement à une seule source pouvait donc être « corroboré », et `confirme` n'était produit nulle part.

## 2. Ce qui a été fait

**Deux informations séparées.**

| Information | Valeurs | Calcul | Fichier |
|---|---|---|---|
| Pertinence (le score) | `pertinent` (≥ 60), `a_verifier` (50 à 60), `rejete` | `regles.pertinence(score)` | [python/regles.py](../../python/regles.py) |
| Validation | `confirme`, `corrobore`, `non_verifie` | `validation.statuts(evenements, references)` | [python/validation.py](../../python/validation.py) |

`statut()` est renommée `pertinence()`. Les anciens noms de seuils (`SEUIL_CORROBORE`, `SEUIL_NON_VERIFIE`) restent comme alias pour les scripts de mesure, avec un commentaire qui précise qu'ils ne désignent **pas** des statuts. Les seuils ont été recalibrés le même jour (50 → 60, voir [SCORE.md](SCORE.md)).

**`corrobore` : 3 sources indépendantes en 48 h.**
- **Source** : domaine enregistré de l'adresse, sans sous-domaine (`uk.news.yahoo.com` → `yahoo.com`, `bbc.co.uk` reste `bbc.co.uk`). Deux articles du même journal comptent une fois.
- **Même fait** (`cle_fait`) : même lieu précis (identifiant de lieu GDELT, sinon coordonnées arrondies à 0,1°), même famille CAMEO, même paire de pays d'acteurs. Si le lieu est un pays entier, le code CAMEO exact doit aussi être le même.
- **48 h** : il existe une fenêtre de 48 h (date de détection) qui contient l'évènement et au moins 3 domaines.

Un premier essai par **région entière** rendait 75 % des évènements « corroborés » : dans une région en guerre, trois journaux parlent toujours de quelque chose en 48 h. Avec la clé par lieu précis : **29 %** des évènements nettoyés (2 877 sur 9 896, fenêtre du 27/10 au 05/11).

**`confirme` : ACLED ou UCDP, par leurs API seulement** (choix de l'utilisatrice). [python/references.py](../../python/references.py) :
- **UCDP** : API GED (`ucdpapi.pcr.uu.se`), jeu « candidate » mensuel ; jeton dans l'en-tête `x-ucdp-access-token`.
- **ACLED** : jeton OAuth (`acleddata.com/oauth/token`) obtenu avec le compte, puis lecture paginée de `api/acled/read`.
- Identifiants **lus dans l'environnement** (`UCDP_TOKEN`, `UCDP_VERSION`, `ACLED_EMAIL`, `ACLED_PASSWORD`), jamais écrits dans le code. Le fichier `.env` est ignoré par git.
- Sans identifiant, la source est ignorée avec un message ; la carte fonctionne sans le statut `confirme`.
- Correspondance : à moins de 50 km et à 2 jours près (date des faits GDELT, date de début ACLED/UCDP).

**Conflits absents de GDELT (fragilité 8).** `validation.absents_de_gdelt` liste les évènements ACLED/UCDP sans aucun évènement GDELT à moins de 50 km et 2 jours. La carte les affiche comme une couche à part (case « conflits connus d'ACLED/UCDP absents de GDELT »).

## 3. Mesures

Fenêtre du 27/10 au 05/11/2026, 9 896 évènements nettoyés, règles finales de la branche :

| Pertinence \ Validation | `corrobore` | `non_verifie` |
|---|---|---|
| `pertinent` (≥ 60) | 533 | 1 198 |
| `a_verifier` (50 à 60) | 531 | 1 416 |
| `rejete` | 1 813 | 4 405 |

Un tiers des évènements affichés (533 sur 1 731) sont corroborés. Le cahier des charges prévoit de n'afficher par défaut que `corrobore` et `confirme` : la carte laisse le choix (cases à cocher), tous cochés par défaut, car sans ACLED/UCDP cela cacherait les deux tiers des évènements.

## 4. Limites

- **Accès par démarche personnelle** (vérifié le 06/11/2026, voir [FRAGILITES.md](../qualite/FRAGILITES.md), 10.12) : UCDP demande un jeton par e-mail, ACLED une inscription. UCDP publie aussi un CSV téléchargeable sans jeton, mais avec un mois de retard : il ne confirmerait pas les évènements récents. Source par fichier non codée.
- **Pas encore de jeton** : le 06/11/2026, UCDP répond « API token required » et ACLED « authentication required ». Les deux clients sont testés avec des réponses simulées (8 tests), **jamais contre les vraies API**. Les noms de champs suivent les documentations publiques, à vérifier au premier appel réel.
- **`UCDP_VERSION`** : le numéro de version du jeu « candidate » change chaque mois ; il faut le relever sur le site de l'UCDP.
- **Sources pas vraiment indépendantes** : une dépêche AP ou Reuters reprise par trois journaux compte pour trois sources. Rien ne le détecte.
- **« Même fait » approché** : deux faits différents au même endroit le même jour (deux frappes sur Kiev) sont fusionnés ; un même fait placé à deux endroits différents par GDELT ne l'est pas.
- **La table Mentions de GDELT** (qui compte vraiment les articles qui citent un évènement) n'est pas utilisée : elle demanderait de télécharger un deuxième fichier toutes les 15 minutes.
- **Licence ACLED** : citer la source, ne pas redistribuer les données brutes. `data/references.json` reste hors de git.
