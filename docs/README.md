# Documentation d'ensemble : ce qui a été fait

Point d'entrée de toute la documentation. Il résume les changements réalisés entre le 5 et le 7 novembre 2026 et renvoie, pour chacun, vers le document qui en donne le détail. Chaque lien est cliquable.

- **Lancer l'application** : voir le [README](../README.md).
- **Comprendre ce qui a changé** : ce document.
- **Retrouver pourquoi une décision a été prise** : le [journal des décisions](projet/JOURNAL_DECISIONS.md).
- **Voir tout ce qui reste fragile** : l'[inventaire des fragilités](qualite/FRAGILITES.md).

Tout le travail est sur la branche `deploiement-html` (créée à partir de `modification-safa`, elle-même créée à partir de `main`). **Rien n'est poussé sur GitHub**, et `main` n'a pas changé.

---

## Arborescence des documents

Toute la documentation est dans `docs/` : la vue d'ensemble est ce fichier, et le détail est rangé par thème dans les sous-dossiers. Chaque sous-dossier a son propre `README.md` qui liste ses documents.

```
README.md                            (à la racine) lancer l'application
docs/
├── README.md                        ce document : tout ce qui a été fait, avec les liens vers le détail
├── pipeline/                        le traitement des données
│   ├── README.md
│   ├── CORRECTION_PAYS.md           table des pays
│   ├── RELOCALISATION.md            déplacement des évènements mal placés
│   ├── FILTRE_CRIME.md              filtre « criminalité locale »
│   ├── FENETRE_ZONE.md              persistance des zones
│   ├── SCORE.md                     recalibrage du score
│   ├── STATUTS.md                   statuts de validation, ACLED/UCDP
│   └── FOYERS.md                    regroupement en foyers
├── qualite/                         mesurer, tester, lister les défauts
│   ├── README.md
│   ├── FRAGILITES.md                tous les défauts et leur statut
│   ├── VALIDATION.md                échantillons et annotation
│   ├── CRITERES.md                  critères d'étiquetage
│   ├── TESTS.md                     les tests
│   └── DONNEES.md                   reproductibilité des données
├── deploiement/                     interface et mise en ligne
│   ├── README.md
│   ├── AVANCEMENT_DEPLOIEMENT.md    déploiement et consigne du cours
│   ├── DEPLOIEMENT.md               nginx, systemd, serveur public
│   └── CARTE.md                     première version de la carte (historique)
├── projet/                          pilotage
│   ├── README.md
│   ├── JOURNAL_DECISIONS.md         une ligne par décision
│   ├── REPRISE.md                   état d'origine (branche main)
│   └── PLAN_GKG.md                  plan non réalisé
└── reference/                       documentation de référence
    ├── README.md
    ├── SKILL.md                     cahier des charges
    ├── info_var.md                  variables GDELT, règles, score
    ├── analyse_gdelt.md             analyse initiale
    ├── synthese_conflits.md         foyers et résumés
    └── solutions-filtrage-donnees.md   premières pistes (historique)
```

Les fichiers de configuration de mise en ligne (`nginx.conf`, `carte-maj.service`, `carte-maj.timer`) restent dans le dossier `deploiement/` à la racine, à côté des scripts qui les utilisent.

---

## 1. Le projet en deux minutes

**À quoi ça sert.** L'application montre où et quand des conflits armés sont rapportés dans la presse mondiale, à partir de [GDELT](https://www.gdeltproject.org/), une base publique d'évènements tirés de la presse, mise à jour toutes les 15 minutes.

**Le problème résolu.** Le flux de GDELT est très bruité : faits divers, commentaires, articles sans rapport avec un conflit, évènements placés au mauvais endroit. L'application **filtre**, **note**, **relocalise** et **valide** chaque évènement avant de l'afficher.

**Le chemin d'un évènement :**

```
fichiers GDELT (HTTPS, toutes les 15 min)
        │   python/mise_a_jour.py
        ▼
  filtre strict ─► blogs ─► criminalité locale ─► relocalisation ─► score (0-100) ─► statut de validation
        │                  python/regles.py                          python/validation.py
        ▼
  data/app/conflits.json ─────────────► python/serveur.py ─► page « Carte »  +  page « Tableau de bord »
  data/app/presse.json  ◄── API GDELT DOC (python/api_gdelt.py) ──────────────► panneau « Dans la presse »
```

---

## 2. Ce qui a été fait, chantier par chantier

Chaque chantier répond à une ou plusieurs fragilités de l'[inventaire](qualite/FRAGILITES.md). Les chiffres viennent de la fenêtre du 27 octobre au 5 novembre 2026 (environ 10 000 évènements), sauf mention contraire.

### A. Point de départ : relire l'existant
- Relecture complète du dépôt, écriture d'une note de passation ([REPRISE.md](projet/REPRISE.md), qui décrit l'état de `main`) et inventaire de **tous les défauts** des actions déjà réalisées ([FRAGILITES.md](qualite/FRAGILITES.md)), classés par gravité, avec un statut par ligne.
- Une erreur de l'inventaire a été corrigée en cours de route (le code `IMG` est bien un groupe armé, pas une ONG).

### B. Table des pays corrigée
- **Problème :** la table qui rattache les codes d'acteurs aux pays était déduite des données et contenait des erreurs graves (la Palestine était associée à Israël, « Occident » à la Russie).
- **Fait :** liste blanche issue des fichiers officiels de GDELT, 18 corrections manuelles, alertes quand les noms ne concordent pas, Palestine affichée « Palestine ». **195 pays**, centres de référence tirés de l'API de Wikidata.
- **Résultat :** seuls 10 évènements sur 9 956 changent de destination.
- **Détail :** [CORRECTION_PAYS.md](pipeline/CORRECTION_PAYS.md) · code : [construire_ref_pays.py](../python/construire_ref_pays.py), [centres_pays.py](../python/centres_pays.py)

### C. Relocalisation
- **Problème :** tout évènement placé aux États-Unis avec un acteur étranger était déplacé, même quand le fait avait vraiment lieu aux États-Unis, ce qui créait de fausses alertes.
- **Fait :** le déplacement n'a lieu que si l'adresse de l'article parle du pays de l'acteur (A1) et si l'évènement contient un acteur armé ou un code de conflit (A2). Les deux lieux sont conservés (A4). Une « seconde chance » récupère des conflits perdus. Le lexique de mots par pays a été corrigé (le nom du site et un lieu américain ne comptent plus), et le lieu alternatif doit être dans le pays d'un des acteurs.
- **Résultat :** **439 déplacements avant toute correction, 82 après**.
- **Limite :** aucune décision de relocalisation n'est annotée, donc pas de score de confiance géographique.
- **Détail :** [RELOCALISATION.md](pipeline/RELOCALISATION.md) · code : [regles.py](../python/regles.py)

### D. Filtre « criminalité locale »
- **Problème :** le filtre cherchait des fragments de mots dans l'adresse : il retirait de vrais conflits (`gang` en Haïti, `kidnap` au Nigeria) et laissait passer des faits divers (`couple` contenait `coup`).
- **Fait :** mots entiers, mots ambigus ignorés dans 18 pays de violence armée, motif de retrait conservé, liste d'adresses de test.
- **Résultat :** 5 vrais conflits récupérés, 14 articles de bruit revenus ; la correction du second défaut écarte 32 faits divers de plus, sans perdre de conflit.
- **Détail :** [FILTRE_CRIME.md](pipeline/FILTRE_CRIME.md)

### E. Score et persistance des zones
- **Problème :** la part de jours d'une zone était divisée par la taille du lot analysé, donc le score changeait selon la durée des données ; avec un lot d'un jour, toutes les régions étaient « actives ».
- **Fait :** dénominateur fixe de 9 jours et historique des jours de combat conservé sur 30 jours dans un fichier.
- **Détail :** [FENETRE_ZONE.md](pipeline/FENETRE_ZONE.md) · code : [historique_zones.py](../python/historique_zones.py)

### F. Mesurer sérieusement la qualité
- **Problème :** le seuil de 50 avait été réglé et évalué sur les mêmes 100 évènements (19 pertinents), sans intervalle d'incertitude.
- **Fait :** intervalles de confiance, **deux nouveaux échantillons de 150 évènements** (autre moment, autre semaine), annotés à l'aveugle avec des critères écrits, règles gelées avant la mesure.
- **Constat :** au seuil de 50, la précision pondérée n'était que de 20 à 22 %.
- **Limite importante :** les étiquettes sont celles d'un modèle (titres seuls), avec 13 à 14 pertinents par échantillon.
- **Détail :** [VALIDATION.md](qualite/VALIDATION.md) · critères : [CRITERES.md](qualite/CRITERES.md)

### G. Recalibrage du score
- **Fait :** sept variantes comparées sur l'échantillon de réglage, la retenue mesurée **une seule fois** sur l'échantillon de test : catégorie « deux pays » de 0,7 à 0,4 et seuil d'affichage de 50 à 60.
- **Résultat :** précision de test de 22 % à 45 %, rappel de 66 % à 59 % ; le nombre d'évènements affichés est divisé par 2,5.
- **Limite :** le premier échantillon, réétiqueté avec les mêmes critères, ne confirme pas le seuil 60.
- **Détail :** [SCORE.md](pipeline/SCORE.md) · code : [recalibrer.py](../python/recalibrer.py)

### H. Statuts de validation
- **Problème :** le statut « corroboré » dépendait du score, alors que le cahier des charges demande 3 sources indépendantes en 48 heures.
- **Fait :** le score donne désormais une **pertinence** ; le **statut** est calculé à part (3 sites différents en 48 h sur le même fait ; « confirmé » si ACLED ou UCDP le retrouve).
- **Résultat :** 29 % des évènements sont corroborés.
- **Limite :** « confirmé » n'a jamais fonctionné en vrai : ACLED et UCDP exigent un jeton ou une inscription ([FRAGILITES.md](qualite/FRAGILITES.md), section 10.12).
- **Détail :** [STATUTS.md](pipeline/STATUTS.md) · code : [validation.py](../python/validation.py), [references.py](../python/references.py)

### I. Foyers de conflit
- **Fait :** nom pris parmi les combats nets, doublons « pays entier » repérés, dates des faits, indicateurs de solidité, résumés par modèle plus robustes. Une règle prometteuse a été testée puis **rejetée** parce qu'elle retirait Kharkiv sur une autre semaine.
- **Résultat :** 335 foyers dont 26 conflits récurrents.
- **Limite :** Toronto, Londres, Paris restent des « conflits récurrents » ; les conflits nommés ne sont pas faits.
- **Détail :** [FOYERS.md](pipeline/FOYERS.md)

### J. Reproductibilité et tests
- **Fait :** **159 tests** (aucun avant), lecture commune des fichiers GDELT, listes figées des fichiers de données (SHA-256), intégration continue écrite, versions fixées.
- **Détail :** [TESTS.md](qualite/TESTS.md), [DONNEES.md](qualite/DONNEES.md)

### K. Interface et déploiement
- **Fait :**
  - une **interface HTML à deux pages** : la carte et un tableau de bord (chiffre phare, tuiles, pays, évolution dans le temps, fiabilité, sources, presse, liste), avec thème clair/sombre et une version en tableau de chaque graphique ;
  - un serveur Python sans dépendance externe ([serveur.py](../python/serveur.py)) ;
  - une mise à jour des données en Python pur, identique sous Linux, macOS et Windows ([mise_a_jour.py](../python/mise_a_jour.py)) ;
  - **`./deploy.sh`**, un script Bash qui installe et lance tout ;
  - un `Dockerfile` et un `docker-compose.yml` ;
  - **un appel d'API REST** (GDELT DOC) pour le panneau « Dans la presse » ([api_gdelt.py](../python/api_gdelt.py)).
- **Résultat :** déploiement de zéro en 29 secondes (Windows) ; l'API a répondu avec 250 articles.
- **Détail :** [AVANCEMENT_DEPLOIEMENT.md](deploiement/AVANCEMENT_DEPLOIEMENT.md), [DEPLOIEMENT.md](deploiement/DEPLOIEMENT.md) · [CARTE.md](deploiement/CARTE.md) décrit la première version de la carte (état antérieur)

### L. Prévu mais pas réalisé : croiser avec le GKG
- Plan de 12 étapes pour enrichir les évènements avec les thèmes, lieux et organisations du GKG de GDELT. Jointure vérifiée sur un exemple (536 adresses sur 536 retrouvées). Rien n'est codé.
- **Détail :** [PLAN_GKG.md](projet/PLAN_GKG.md)

---

## 3. Chiffres clés

| | Avant | Après |
|---|---|---|
| Déplacements de relocalisation | 439 | 82 |
| Évènements écartés par le filtre « criminalité » | 2 189 | 2 249 (mots entiers des deux listes) |
| Régions « actives » sur un lot d'un jour | 13 sur 13 | 0 sur 13 |
| Foyers / conflits récurrents | 586 / 33 | 335 / 26 |
| Évènements affichés | 4 248 | 1 731 (seuil 60) |
| Précision pondérée sur l'échantillon de test | 22 % | 45 % [24-67] |
| Rappel pondéré sur l'échantillon de test | 66 % | 59 % |
| Évènements « corroborés » | (statut = score) | 29 % (3 sites en 48 h) |
| Tests automatisés | 0 | 159 |
| Dépendances Python externes | n/a | 0 |

Les mesures de qualité reposent sur peu de pertinents et des étiquettes de modèle : ce sont des indicateurs, pas des preuves ([VALIDATION.md](qualite/VALIDATION.md), [SCORE.md](pipeline/SCORE.md)).

---

## 4. Ce qui n'est pas vérifié

- **Docker** : jamais construit (absent de la machine de travail), donc le `Dockerfile`, le compose et le point d'entrée sont vérifiés statiquement seulement.
- **Linux et macOS** : jamais essayés, seule machine : Windows.
- **Interaction de la page** (survol, clavier, clic) et affichage sur petit écran : non testés. L'affichage statique, lui, a été photographié en clair et en sombre.
- **Intégration continue** : écrite, jamais exécutée (rien n'est poussé).
- **Statut « confirmé »** et couche « absents de GDELT » : vides, faute de jeton.
- **Étiquettes** : celles d'un modèle, pas d'un humain ; pas de second lecteur.

## 5. Ce qu'il reste à faire

- Écrire en tête du README le texte « à quoi ça sert / problème résolu » exigé par la consigne.
- Vérifier le `Dockerfile` sur une machine avec Docker, ou par l'intégration continue ; essayer sous Linux.
- Obtenir un jeton UCDP ou un accès ACLED pour le statut « confirmé ».
- Faire annoter un échantillon par un humain pour confirmer ou corriger le seuil 60.
- Ranger le dépôt (reporté) et pousser les branches sur GitHub (pas encore décidé).
- Éventuellement : conflits nommés (étape 4 du cahier des charges), croisement GKG.

---

## 6. Index de tous les documents

### Comptes rendus des changements (`docs/pipeline/`, `docs/qualite/`, `docs/deploiement/`, `docs/projet/`)

| Document | Contenu | À lire quand |
|---|---|---|
| [README.md](README.md) | Ce document | On découvre le projet |
| [JOURNAL_DECISIONS.md](projet/JOURNAL_DECISIONS.md) | Une ligne par décision, avec la mesure qui l'a justifiée | On se demande « pourquoi ? » |
| [FRAGILITES.md](qualite/FRAGILITES.md) | Tous les défauts constatés, leur statut, ceux introduits par les corrections | On veut l'état exact des problèmes |
| [REPRISE.md](projet/REPRISE.md) | Note de passation décrivant l'état de `main` au 5 novembre | On veut l'état d'origine |
| [CORRECTION_PAYS.md](pipeline/CORRECTION_PAYS.md) | Table des pays, centres de référence | On touche à `ref/pays.csv` |
| [RELOCALISATION.md](pipeline/RELOCALISATION.md) | Conditions de déplacement, lexique, seconde chance, mesures | On touche à la relocalisation |
| [FILTRE_CRIME.md](pipeline/FILTRE_CRIME.md) | Filtre « criminalité locale », mots de conflit | On touche aux filtres |
| [FENETRE_ZONE.md](pipeline/FENETRE_ZONE.md) | Persistance des zones, historique sur 30 jours | On touche à la composante « zone » |
| [VALIDATION.md](qualite/VALIDATION.md) | Échantillons, intervalles, annotation, limites | On juge la qualité des mesures |
| [SCORE.md](pipeline/SCORE.md) | Recalibrage du score | On touche aux poids ou au seuil |
| [STATUTS.md](pipeline/STATUTS.md) | Statuts de validation, ACLED/UCDP | On touche à « corroboré » ou « confirmé » |
| [FOYERS.md](pipeline/FOYERS.md) | Regroupement en foyers | On touche à `synthese.py` |
| [DONNEES.md](qualite/DONNEES.md) | Lecture commune, manifestes, intégration continue | On rejoue une mesure |
| [TESTS.md](qualite/TESTS.md) | Les tests et ce qu'ils ne couvrent pas | On ajoute un test |
| [CARTE.md](deploiement/CARTE.md) | Première version de la carte (historique) | On veut l'histoire de l'interface |
| [AVANCEMENT_DEPLOIEMENT.md](deploiement/AVANCEMENT_DEPLOIEMENT.md) | Déploiement et phase 1 de la consigne du cours | On prépare le rendu |
| [PLAN_GKG.md](projet/PLAN_GKG.md) | Plan (non réalisé) de croisement avec le GKG | On envisage la suite |

### Documentation de référence et de mise en ligne (`docs/reference/`, `docs/qualite/`, `docs/deploiement/`)

| Document | Contenu | À lire quand |
|---|---|---|
| [README](../README.md) | Lancer l'application, organisation des fichiers | On démarre |
| [DEPLOIEMENT.md](deploiement/DEPLOIEMENT.md) | nginx, systemd, mise en ligne | On met en ligne |
| [CRITERES.md](qualite/CRITERES.md) | Critères d'étiquetage d'un évènement | On annote |
| [SKILL.md](reference/SKILL.md) | Cahier des charges : architecture cible, étapes, planning | On se demande ce qu'il reste à construire |
| [info_var.md](reference/info_var.md) | Les 61 colonnes GDELT, les codes, le score | On touche au nettoyage ou au score |
| [analyse_gdelt.md](reference/analyse_gdelt.md) | Analyse initiale des données et du calibrage de `main` | On veut l'origine des règles |
| [synthese_conflits.md](reference/synthese_conflits.md) | Foyers et résumés | On touche à la carte synthétique |
| [solutions-filtrage-donnees.md](reference/solutions-filtrage-donnees.md) | Premières pistes de filtrage (document historique) | On veut l'historique des idées |

---

## 7. Où est le code

| Besoin | Fichiers |
|---|---|
| Règles (filtres, relocalisation, score) | [regles.py](../python/regles.py) |
| Statuts de validation | [validation.py](../python/validation.py) |
| Lecture des fichiers GDELT | [lecture.py](../python/lecture.py), [gdelt_schema.py](../python/gdelt_schema.py) |
| Mise à jour des données et API | [mise_a_jour.py](../python/mise_a_jour.py), [carte_donnees.py](../python/carte_donnees.py), [api_gdelt.py](../python/api_gdelt.py) |
| Serveur et interface | [serveur.py](../python/serveur.py), [index.html](../site/index.html), [dashboard.html](../site/dashboard.html) |
| Déploiement | [deploy.sh](../deploy.sh), [Dockerfile](../Dockerfile), [docker-compose.yml](../docker-compose.yml), [entrypoint.sh](../docker/entrypoint.sh) |
| Mesures et échantillons | [recalibrer.py](../python/recalibrer.py), [echantillon_validation.py](../python/echantillon_validation.py), [evaluer_validation.py](../python/evaluer_validation.py) |
| Tests | [tests/](../tests/) |

**Rejouer les tests :** `python3 -m unittest discover -s tests` (159 tests, environ 2 secondes, sans réseau).
