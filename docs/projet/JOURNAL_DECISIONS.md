# Journal des décisions

Une ligne par décision qui change ce que la carte affiche, avec la mesure qui l'a justifiée et le document qui la détaille. Ajouté le 6 novembre 2026 (fragilité 8 de [FRAGILITES.md](../qualite/FRAGILITES.md) : les raisons des règles étaient éparpillées). Les décisions de la branche principale (03 et 04/11) sont détaillées dans [docs/reference/analyse_gdelt.md](../reference/analyse_gdelt.md).

| Date | Décision | Mesure qui l'a justifiée | Détail |
|---|---|---|---|
| 03/11 | Familles CAMEO 18, 19, 20 ; famille 18 retirée sauf attentats et acteur armé | Calibrage de 100 évènements | [docs/reference/analyse_gdelt.md](../reference/analyse_gdelt.md) |
| 03/11 | Score sur 100 (acteurs 30, action 20, couverture 20, importance 10, lieu 10, zone 10), seuil 50 | Calibrage de 100 (réglé et évalué sur le même échantillon) | idem |
| 04/11 | Filtres blogs et criminalité locale ; relocalisation des évènements placés aux États-Unis | Calibrage de 100 | idem |
| 05/11 | Table des pays : liste blanche officielle + 18 corrections ; Palestine affichée « Palestine » | 10 évènements sur 9 956 changent de pays | [CORRECTION_PAYS.md](../pipeline/CORRECTION_PAYS.md) |
| 05/11 | Relocalisation : conditions A1 (adresse) et A2 (conflit), deux lieux conservés (A4) | 439 → 135 déplacements ; 1 pertinent perdu sur 19 | [RELOCALISATION.md](../pipeline/RELOCALISATION.md) |
| 05/11 | Seconde chance pour les refus d'A2 | 13 articles lus, surtout Iran–États-Unis | idem, 3.6 |
| 05/11 | Filtre crime en mots entiers, mots ambigus ignorés en zone de violence armée (2b) | 5 conflits récupérés, 14 articles de bruit revenus ; précision 56 → 54 % | [FILTRE_CRIME.md](../pipeline/FILTRE_CRIME.md) |
| 06/11 | Composante « zone » : fenêtre fixe de 9 jours | 13 régions sur 13 « actives » sur un lot d'un jour avant, 0 après | [FENETRE_ZONE.md](../pipeline/FENETRE_ZONE.md) |
| 06/11 | Intervalles de confiance ; échantillons de validation stratifiés, à l'aveugle, règles gelées | Au seuil 50 : précision 52 % [33-70] sur le premier échantillon | [VALIDATION.md](../qualite/VALIDATION.md) |
| 06/11 | Critères d'étiquetage stricts : analyses, déclarations et essais = non pertinent | Les n°14, 36, 37 (« y ») et 86 (« n ») étaient du même genre | [docs/qualite/CRITERES.md](../qualite/CRITERES.md) |
| 06/11 | Mots de conflit en mots entiers (2.2) | +32 articles de faits divers écartés, aucun conflit | [FILTRE_CRIME.md](../pipeline/FILTRE_CRIME.md), 6 |
| 06/11 | Centres de pays Wikidata ; plus de limite de 500 lieux | Mêmes 195 pays et codes ; RDC déplacée de 353 km | [RELOCALISATION.md](../pipeline/RELOCALISATION.md), 7.1 |
| 06/11 | A1 : chemin seul, lieu de l'acteur hors États-Unis, mots trompeurs | 11 déplacements de moins, tous à tort | idem, 7.2 |
| 06/11 | Lieu de l'acteur seulement dans le pays d'un des acteurs | 6 lieux changent, 5 corrigés, 1 discutable | idem, 7.3 |
| 06/11 | A2 élargi coupé | 1 vrai fait sur 26 et environ 8 sur 37 articles déplacés en plus | idem, 7.4 |
| 06/11 | Statuts séparés du score : `pertinence` ; `corrobore` = 3 domaines en 48 h sur le même fait ; `confirme` = ACLED/UCDP par API | 75 % « corroborés » avec une clé par région, 29 % avec la clé par lieu précis | [STATUTS.md](../pipeline/STATUTS.md) |
| 06/11 | Catégorie « deux pays » 0,7 → 0,4 ; seuil d'affichage 50 → 60 | Réglage : F1 0,36 → 0,42 ; test (une mesure) : précision 22 → 45 %, rappel 66 → 59 % ; le premier échantillon ne confirme pas | [SCORE.md](../pipeline/SCORE.md) |
| 06/11 | Règle « part de combat ≥ 0,3 » pour les foyers **non retenue** | Bonne sur une semaine, retire Kharkiv sur l'autre | [FOYERS.md](../pipeline/FOYERS.md) |
| 06/11 | Carte : HTML statique `site/` alimenté par `carte_donnees.py`, sans Streamlit | Choix de l'utilisatrice | [CARTE.md](../deploiement/CARTE.md) |
| 06/11 | ACLED/UCDP : constat que toute l'API demande une inscription ou un e-mail ; UCDP existe en fichier sans jeton (un mois de retard) ; décision en attente | Appel de l'API UCDP : « API token required » ; CSV candidate téléchargé, 16 633 lignes jusqu'au 30/09 | [FRAGILITES.md](../qualite/FRAGILITES.md), 10.12 |
| 06/11 | Croisement avec le GKG décidé (en remplacement des API de référence comme voie principale) ; plan écrit, rien codé | Jointure par adresse : 536 évènements sur 536 retrouvés dans le GKG du même quart d'heure ; `ARMEDCONFLICT` sur 25 des 53 évènements nettoyés mais aussi sur une menace à la bombe | [PLAN_GKG.md](PLAN_GKG.md) |
| 06/11 | Interface HTML sans Streamlit, déployée par `deploy.sh` (Docker ou `.venv`) et `python/serveur.py` ; mise à jour des données en Python pur ; aucune dépendance externe | Déploiement local de zéro en 29 s ; 134 tests ; défaut SO_REUSEADDR sous Windows trouvé et corrigé ; Docker non testé (absent de la machine) | [AVANCEMENT_DEPLOIEMENT.md](../deploiement/AVANCEMENT_DEPLOIEMENT.md) |
| 07/11 | Appel d'API REST ajouté : `python/api_gdelt.py` (GDELT DOC, une requête par mise à jour, repli propre) et panneau « Dans la presse » | 14 tests simulés ; déploiement de bout en bout réussi avec l'API en refus ; **l'API a répondu 429 à toutes les tentatives, succès réel jamais observé** | [AVANCEMENT_DEPLOIEMENT.md](../deploiement/AVANCEMENT_DEPLOIEMENT.md), étape 4 |
| 07/11 | Interface en **deux pages** (carte + tableau de bord), thème clair/sombre, palette de référence validée, graphiques en HTML/SVG sans bibliothèque, version tableau et infobulle sur chaque graphique | Palette validée par `validate_palette.py` (clair et sombre, toutes paires) ; pages photographiées dans Edge ; 159 tests | [AVANCEMENT_DEPLOIEMENT.md](../deploiement/AVANCEMENT_DEPLOIEMENT.md) |
| 07/11 | Appel d'API GDELT DOC : **réponse réelle obtenue** (250 articles, format conforme à la documentation), après plusieurs refus 429 | `data/app/presse.json` du 07/11 à 08h31 UTC | idem, étape 4 |
