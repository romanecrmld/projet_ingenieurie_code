# Plan : croiser les évènements GDELT avec le GKG

Rédigé le 6 novembre 2026, branche `modification-safa`. **Ce document est un plan : rien de ce qui suit n'est codé.** Il fait suite au constat de [FRAGILITES.md](../qualite/FRAGILITES.md), 10.12 : ACLED et UCDP demandent une démarche personnelle (e-mail ou inscription), alors que le GKG, lui, est en accès libre comme le reste de GDELT.

Écrit pour : l'équipe du projet (étudiants), qui doit décider de l'ordre et du périmètre avant que je commence.

## 1. Ce que j'ai vérifié avant d'écrire ce plan (06/11/2026)

J'ai téléchargé deux fichiers GKG (5 Mo chacun) et les fichiers d'évènements du même quart d'heure (05/11, 12h00 et 12h15).

| Constat | Mesure |
|---|---|
| Le GKG se télécharge sans clé, un fichier par quart d'heure, comme les évènements | `https://data.gdeltproject.org/gdeltv2/AAAAMMJJHHMMSS.gkg.csv.zip` |
| Format : 27 colonnes séparées par des tabulations, aucune ligne mal formée | 1 138 documents par quart d'heure |
| **L'adresse de l'article (colonne 5) est la même que `SOURCEURL` des évènements** | **536 adresses d'évènements sur 536 retrouvées dans le GKG du même quart d'heure (100 %)** ; 60 candidats sur 60 ; 53 évènements nettoyés sur 53 |
| Le GKG couvre beaucoup plus d'articles que les évènements | 2 332 documents GKG pour 536 adresses d'évènements : 1 796 documents n'ont **aucun** évènement |
| Chaque document porte des thèmes, des lieux, des personnes, des organisations, un ton | colonnes 8 à 16 (`V2Themes`, `V2Locations`, `V2Persons`, `V2Organizations`, `V2Tone`) |
| Le thème `ARMEDCONFLICT` est présent sur 25 des 53 évènements nettoyés ; l'un des thèmes de conflit (`KILL`, `TERROR`, `MILITARY`, `WOUND`, `REBELS`, `CEASEFIRE`…) sur 43 sur 53 | seul : insuffisant |
| **Les thèmes se trompent aussi** | « bomb threat diverts flight to France » porte `ARMEDCONFLICT` ; un article d'économie indien sur un contrat de missiles aussi |

Conclusion de cette étape : la jointure est **triviale et complète** (même adresse, même quart d'heure). Le travail est ailleurs : savoir **quels signaux du GKG sont fiables**, sans refaire l'erreur de régler les règles sur les mêmes exemples que ceux qui les évaluent.

## 2. Ce que je compte obtenir du GKG (et ce qu'il ne fera pas)

| Fragilité | Ce que le GKG peut apporter | Hypothèse à tester |
|---|---|---|
| 7. Tout repose sur l'adresse (titre tiré de l'URL) | Thèmes, lieux et organisations tirés du **texte**, pas de l'adresse | Les thèmes séparent mieux conflits et faits divers que les mots de l'adresse |
| 2.x. Filtres par mots d'adresse | Thèmes de criminalité, de sport, d'élection, de divertissement | Un thème absent du texte vaut mieux qu'un mot absent de l'adresse |
| 3.3 / `corrobore` | Compter les **documents GKG** (4 fois plus nombreux que les évènements) qui parlent du même lieu et du même thème en 48 h | Le statut `corrobore` devient plus complet et moins dépendant de l'extraction d'évènements |
| 1.2. Relocalisation | `V2Locations` : tous les lieux cités dans l'article, avec leur position dans le texte | Remplace le lexique de mots par pays, écrit à la main |
| 6. Foyers = régions | Organisations et personnes citées (IDF, Hamas, RSF, Houthis…) | Séparer plusieurs conflits dans une même région |
| 8. Conflits mal couverts | Documents GKG avec thème de conflit dans des zones où GDELT n'extrait presque aucun évènement | Peut-être : même presse, donc **hypothèse faible** (voir 7) |
| 3.2. Importance constante à 0,5 | Un vrai signal à la place d'une constante | Gain mesurable sur le recalibrage |

**Ce que le GKG ne fait pas.** Il ne remplace pas ACLED/UCDP : il vient de la même presse, il ne donne ni morts comptés par des chercheurs ni conflit nommé. Le statut `confirme` du cahier des charges reste donc sans solution tant qu'aucune base de chercheurs n'est branchée. Le GKG ne règle pas non plus le biais de la presse anglophone.

## 3. Principes du travail

1. **Aucun réglage sur l'échantillon de test.** Même protocole que [SCORE.md](../pipeline/SCORE.md) : choisir les thèmes à l'avance d'après la liste officielle des thèmes GDELT, comparer des variantes sur l'échantillon de réglage (27/10-05/11), mesurer **une seule fois** la variante retenue sur l'échantillon du 13-19/10.
2. **Chaque variante est un interrupteur** dans `regles.py` (comme `CRIME_MOTS_ENTIERS`), pour retrouver l'ancien comportement et mesurer l'effet isolé.
3. **Chaque étape se termine par une mesure, un test et une ligne du [journal des décisions](JOURNAL_DECISIONS.md).**
4. **Une étape peut échouer.** Si un signal n'améliore rien (ou dégrade), je le publie tel quel et je ne le garde pas.
5. **Pas de nouvelle dépendance** : bibliothèque standard seulement, comme aujourd'hui.

## 4. Les étapes

### Étape 1 : télécharger le GKG (≈ 1 jour)
- Ajouter un mode au script de téléchargement (`gkg` à côté de `recent`, `periode`) et à `maj.sh` (même verrou, mêmes essais limités, même fichier temporaire).
- Télécharger le GKG **aux mêmes horodatages** que les corpus de mesure : 216 fichiers (27/10-05/11) et 168 fichiers (13-19/10). **Volume : environ 5 Mo par fichier, soit environ 1,9 Go** pour les deux corpus. Pour la carte : 96 fichiers sur 24 h, environ 490 Mo au premier passage, puis 5 Mo par quart d'heure.
- Manifestes SHA-256 des nouveaux corpus (`python/manifeste.py`).
- **Livrable** : fichiers dans `data/analyse/` (non versionnés), manifestes dans `ref/manifestes/`.
- **Risque** : disque et temps de téléchargement. Voir les décisions à confirmer (section 6).

### Étape 2 : lire le GKG (≈ 1 jour)
- Ajouter les 27 noms de colonnes au schéma commun (`gdelt_schema.py`) et un lecteur (`lecture.py`) qui compte et ignore les lignes mal formées, comme pour les évènements.
- Fonctions d'analyse des champs : thèmes (`V2Themes`, avec la position dans le texte), lieux (`V2Locations`, coordonnées et code pays/ADM1), ton (`V2Tone`, 7 valeurs), organisations, personnes.
- **Tests** : lignes fabriquées (champ vide, lieu sans coordonnées, ton absent).
- **Livrable** : `python/lecture.py` étendu, `tests/test_gkg.py`.

### Étape 3 : la jointure (≈ 1 jour)
- `python/croisement.py` : associer chaque évènement à son document GKG par adresse. Mesure du taux de jointure sur **tous** les corpus, pas seulement sur le quart d'heure essayé. Cas à examiner : le document GKG peut tomber dans un autre quart d'heure que l'évènement ; adresses avec paramètres de suivi ; adresses en double.
- Règle de repli si un évènement n'a pas de document : le score reste calculé sans les signaux GKG (jamais d'erreur).
- **Mesure** : taux de jointure par corpus, par jour, par pays.
- **Livrable** : fonction de jointure testée, rapport du taux.

### Étape 4 : regarder avant de décider (≈ 1 jour)
- Sur les trois échantillons annotés, croiser les étiquettes avec les thèmes : lesquels apparaissent chez les pertinents, lesquels chez les autres. **Descriptif seulement, sans choisir de règle** (les échantillons n'ont que 9 à 14 pertinents : ne pas régler dessus).
- Constituer, d'après la liste officielle des thèmes GDELT, des **familles de thèmes décidées à l'avance** : conflit (`ARMEDCONFLICT`, `KILL`, `WOUND`, `TERROR`, `REBELS`, `CEASEFIRE`, `MILITARY`…), criminalité, sport, divertissement, élections, économie.
- **Livrable** : tableau dans `reprise/GKG.md`, familles de thèmes écrites dans `regles.py` avec le raisonnement.

### Étape 5 : un signal de thème dans le score (≈ 2 jours)
- Remplacer la composante constante « importance » (10 points à 0,5 pour tous) par une composante calculée à partir des familles de thèmes. Variantes comparables : proportion de thèmes de conflit, présence d'au moins deux familles de conflit, pénalité si le texte porte surtout des thèmes de sport ou d'économie.
- Protocole de `python/recalibrer.py` (réglage puis mesure unique). Critère F1 pondérée, comme pour le seuil 60.
- **Point d'attention** : le thème `ARMEDCONFLICT` se déclenche sur des menaces à la bombe et des contrats d'armement ; un thème isolé ne suffit pas, d'où le test de plusieurs familles.
- **Livrable** : variantes mesurées, une retenue ou aucune, `reprise/pipeline/SCORE.md` mis à jour.

### Étape 6 : remplacer ou compléter les filtres d'adresse (≈ 2 jours)
- Tester les familles de thèmes comme filtres (criminalité locale, sport, divertissement) **à côté** des filtres actuels : combien d'évènements retirés en plus, combien de conflits perdus parmi les évènements lus à la main.
- Relire à la main les adresses retirées en plus (comme pour `FILTRE_CRIME.md`), avec `python/export_filtre.py` étendu.
- **Livrable** : mesure, interrupteurs, tests ; mise à jour de [FILTRE_CRIME.md](../pipeline/FILTRE_CRIME.md).

### Étape 7 : statut `corrobore` à partir des documents GKG (≈ 2 jours)
- Compter les **domaines distincts** des documents GKG qui parlent du même lieu (code pays/ADM1, coordonnées arrondies) avec un thème de conflit commun, sur 48 h. Le GKG voit environ 4 fois plus d'articles que les évènements (2 332 contre 536 adresses sur un quart d'heure).
- Comparer à la définition actuelle (clé par lieu précis et famille CAMEO) : part d'évènements corroborés (29 % aujourd'hui), cas qui changent, lecture à la main de 30 cas.
- **Risque** : le seuil de trois sources n'a pas été calibré ; des dépêches d'agence reprises par plusieurs journaux comptent encore pour plusieurs sources. Je ne peux pas le corriger avec ces seules colonnes ; je regarderai si le champ `SourceCollectionIdentifier` et le ton aident.
- **Livrable** : variante mesurée, [STATUTS.md](../pipeline/STATUTS.md) mis à jour.

### Étape 8 : relocalisation par les lieux du texte (≈ 2 jours)
- Pour un évènement placé aux États-Unis avec un acteur étranger, regarder les lieux cités par `V2Locations` : un lieu du pays de l'acteur, mentionné près d'un thème de conflit, peut remplacer le lieu proposé aujourd'hui (lexique écrit à la main + lieu de l'acteur).
- **Limite assumée** : aucune décision de relocalisation n'est annotée à ce jour. La mesure sera donc un **export à annoter** (`python/export_decisions_lieu.py` étendu), puis une relecture de ma part sur 50 cas, sans humain tiers.
- **Livrable** : interrupteur, export, lecture, [RELOCALISATION.md](../pipeline/RELOCALISATION.md) mis à jour.

### Étape 9 : foyers par organisations (≈ 2 jours)
- Dans un foyer, regrouper par organisations citées (IDF, Hamas, Hezbollah, RSF, Houthis, armée russe…) pour séparer les conflits d'une même région (Téhéran : guerre Iran–Israël et élections).
- **Mesure** : sur les deux semaines, nombre de foyers qui se scindent et lecture des scissions. Si le résultat est confus, je ne le garde pas.
- **Livrable** : colonnes ajoutées à `foyers.csv`, [FOYERS.md](../pipeline/FOYERS.md) mis à jour.

### Étape 10 : conflits peu couverts (≈ 1 jour, sans grande attente)
- Compter, pour chaque pays, les documents GKG avec un thème de conflit et les évènements extraits. Regarder si la RDC, la Birmanie, le Burkina Faso, la Centrafrique et le Mozambique ressortent mieux dans le GKG (1, 5, 1, 0 et 0 évènements sur 9 jours aujourd'hui).
- **Je m'attends à un gain faible** : le GKG vient de la même presse. Je le dirai clairement si c'est le cas, et la fragilité 8 restera ouverte.
- **Livrable** : tableau dans `reprise/GKG.md`.

### Étape 11 : intégration à la carte (≈ 2 jours)
- `carte_donnees.py` lit les fichiers GKG des 24 dernières heures, joint, ajoute au JSON de la carte les champs retenus (thèmes de conflit, ton, nombre de documents), et le site les affiche dans les popups. Mesurer le temps d'un passage de `maj.sh` (aujourd'hui 1 min 14 s pour 24 h) et la taille des fichiers.
- **Livrable** : carte mise à jour, test du passage complet avec des fichiers GKG fabriqués.

### Étape 12 : validation et documents (≈ 2 jours)
- Tirer un nouvel échantillon de validation d'une **autre semaine** (même méthode que [VALIDATION.md](../qualite/VALIDATION.md)), règles gelées avant l'annotation, et mesurer la chaîne complète avec et sans GKG.
- Mettre à jour [FRAGILITES.md](../qualite/FRAGILITES.md) (statut de chaque ligne concernée), [JOURNAL_DECISIONS.md](JOURNAL_DECISIONS.md), [TESTS.md](../qualite/TESTS.md), le README et `docs/info_var.md` (nouveaux champs).
- **Livrable** : `reprise/GKG.md` (compte rendu final avec chiffres), tests, documents à jour.

**Total : 19 jours-personne** (1+1+1+1+2+2+2+2+2+1+2+2). Ce que cela veut dire :
- **Une « journée »** = une journée de travail d'une personne, soit 6 à 7 heures de travail concentré. Ce n'est ni du temps calendaire, ni mon temps d'exécution.
- **Estimation à la louche**, par analogie avec le travail déjà fait sur ce projet. Elle n'a pas été mesurée. La première version de ce plan annonçait 18 jours par erreur d'addition.
- **Mon temps d'exécution est plus court** : des étapes de cette taille ont demandé quelques dizaines de minutes dans les sessions précédentes.
- **Le temps calendaire dépend surtout de la validation** : relire chaque étape, trancher les décisions de la section 7, télécharger environ 1,9 Go. Compter **trois à quatre semaines avec relectures**, ce qui tient avant la mi-décembre.
- **L'incertitude est dans les étapes 5 à 10** : une étape peut s'arrêter en une heure (le signal n'aide pas) ou demander plusieurs essais. Les étapes 1 à 5 sont le cœur ; les étapes 8 à 10 sont les plus incertaines et peuvent être coupées.

## 5. Ce que je ne ferai pas

- Régler des seuils ou des listes de thèmes sur l'échantillon de test.
- Réécrire les étiquettes d'un échantillon pour que le résultat paraisse meilleur.
- Passer à Streamlit (choix déjà pris : HTML statique).
- Présenter le GKG comme une vérification : c'est un second regard de la même presse, pas une confirmation indépendante.

## 6. Risques

| Risque | Conséquence | Parade |
|---|---|---|
| Volume (≈ 1,9 Go pour les corpus de mesure, 490 Mo au premier passage de la carte) | Disque, durée du premier passage | Étape 1 : décider avant de télécharger (voir ci-dessous) |
| Les thèmes se déclenchent à tort (`ARMEDCONFLICT` sur une menace à la bombe) | Un signal de thème pousse le score de faits divers | Familles de thèmes et plusieurs familles exigées ; mesure avant adoption |
| Peu de pertinents annotés (9 à 14) | Aucune conclusion fine | Intervalles affichés ; décisions prises sur plusieurs échantillons ; refus d'un gain dans le bruit |
| Annotations faites par Claude seulement | Biais possible | Dit dans chaque compte rendu ; annotation humaine toujours souhaitable |
| Temps de calcul (96 fichiers de 5 Mo toutes les 15 min) | Mise à jour plus lente | Étape 11 : n'ajouter que le quart d'heure nouveau et garder l'historique |
| Le GKG ne résout pas ACLED/UCDP | `confirme` toujours absent | Rester explicite ; la décision UCDP par fichier est toujours en attente |

## 7. Décisions à confirmer avant de commencer

1. **Sens de « croiser »** : j'ai compris « joindre le GKG aux évènements par l'adresse de l'article et en tirer des signaux (thèmes, lieux, organisations, ton) pour le filtrage, le score, les statuts, la relocalisation et les foyers ». Si vous pensiez à autre chose (par exemple une couche indépendante sur la carte), le plan change.
2. **Volume de téléchargement** : ≈ 1,9 Go pour les deux corpus de mesure. Si c'est trop, je réduis (par exemple trois jours de chaque corpus, mêmes horodatages que les évènements) au prix de mesures plus petites.
3. **ACLED/UCDP** : le plan GKG ne les remplace pas. Je les laisse en attente, sauf instruction contraire (coder la source UCDP par fichier, ou attendre un jeton).
4. **Étapes 8 à 10** : à garder ou à couper si le temps manque. Je propose de les faire en dernier et de ne les garder que si elles améliorent la mesure.
