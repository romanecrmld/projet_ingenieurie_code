# Phase 1 de la consigne : préparation de l'application (interface HTML)

État au 6 novembre 2026, branche `deploiement-html` (anciennement `deploiement-streamlit`, créée à partir de `modification-safa`).

Ce document couvre les critères, les prérequis et la **phase 1** de la consigne. Les phases 2 à 5 (Docker, scripts de déploiement, réseau, test final) ne sont pas détaillées ici. **L'interface est une page HTML, sans Streamlit** : décision prise le 6 novembre. Le contenu de l'application n'est de toute façon pas évalué.

Écrit pour : l'équipe du projet, pour savoir où en est la phase 1 et ce qu'il reste.

## 1. Ce qui est évalué

| Évalué | Pas évalué |
|---|---|
| Déployer correctement l'application | Le contenu ou les fonctionnalités de l'application |
| Robustesse et portabilité de l'infrastructure | |
| Qualité de la structure et des scripts de déploiement | |
| Documentation permettant à quelqu'un d'autre de déployer facilement | |

## 2. Prérequis techniques : où on en est

| Prérequis | Ce qui existe | État |
|---|---|---|
| Git & GitHub | Dépôt GitHub `romanecrmld/projet_ingenieurie_code` (`origin`). Seule `main` y est envoyée ; `modification-safa` et `deploiement-html` ne sont **pas poussées** | 🟡 |
| Docker | `Dockerfile`, `docker-compose.yml`, `docker/entrypoint.sh`, `.dockerignore` | 🟡 **jamais construit** : Docker n'est pas installé sur la machine de travail |
| Bash | `deploy.sh`, `maj.sh`, `lancer.sh`, `docker/entrypoint.sh`, `scripts/telecharger_echantillon.sh` | 🟢 syntaxe vérifiée ; `deploy.sh local --smoke` exécuté pour de vrai, de zéro, en 29 s (Windows, Git Bash) |
| Environnements virtuels Python | `deploy.sh` crée `.venv` et installe `requirements.txt` (aucune dépendance externe) ; `pyproject.toml` | 🟢 testé de zéro |
| Réseau & permissions | Serveur sur `127.0.0.1` en local, `0.0.0.0` dans le conteneur seulement ; utilisateur sans privilèges, `cap_drop: ALL`, `no-new-privileges` ; serveur qui ne sert que des fichiers web, jamais de liste de dossier, avec en-têtes de sécurité | 🟡 le serveur est testé ; la partie conteneur ne l'est pas ; pas encore documenté pour un lecteur extérieur |
| Linux | Les scripts sont écrits pour Linux | 🔴 **jamais exécutés sous Linux** (seule machine : Windows) |
| APIs | Voir l'étape 4 | 🟡 |

## 3. Phase 1 : les quatre étapes

### Étape 1. L'application existe
- **État : fait.** L'interface est `site/` : **deux pages HTML**, la carte (`index.html`, Leaflet) et un tableau de bord (`dashboard.html`, graphiques en HTML et SVG écrits à la main), avec un thème clair/sombre, servies par `python/serveur.py` (bibliothèque standard, aucune dépendance).
- Le serveur est testé (13 tests) et a été vérifié en conditions réelles : page, script et données servis avec les bons en-têtes ; `python/serveur.py` et `../` renvoient 404 ; `/sante` répond ; arrêt propre.
- **Vérifié dans un vrai navigateur (7 novembre) :** les deux pages ont été ouvertes dans Edge sans fenêtre et photographiées, en clair et en sombre : la page s'affiche, le JavaScript s'exécute, les données et la réponse de l'API apparaissent. Ce que je n'ai pas pu faire : tester le survol, le clavier et le clic (les captures sont immobiles). Les 25 tests de la page sont statiques (pas de HTML injecté, pas de style en ligne, identifiants cohérents, thème, palette).

### Étape 2. Structurer le code proprement sur GitHub
- **État : presque.** La structure :

  | Dossier / fichier | Rôle |
  |---|---|
  | `site/` | l'interface HTML |
  | `python/` | traitement des données et serveur (bibliothèque standard seulement) |
  | `ref/` | tables de référence |
  | `tests/` | **134 tests, tous passent** |
  | `deploy.sh`, `maj.sh`, `lancer.sh` | scripts Bash |
  | `Dockerfile`, `docker-compose.yml`, `.dockerignore`, `docker/` | conteneur |
  | `.github/workflows/tests.yml` | intégration continue : tests, `bash -n`, déploiement local de bout en bout, construction du conteneur |
  | `deploiement/` | nginx et systemd pour un serveur public |
  | `docs/`, `reprise/`, `calibrage/`, `scripts/` | documentation, analyses, outils |

  `.gitignore` exclut `data/`, `.venv/`, `.env`, `donnees/` ; aucun secret n'est suivi par git. `.gitattributes` force les fins de ligne LF des scripts.
- **Ce qui nuit encore à une structure propre vue par un correcteur :**
  - 3 650 lignes de Markdown d'analyse (1 400 dans `docs/`, 1 900 dans `reprise/`) à la racine, à côté du code de déploiement ;
  - une entrée personnelle dans `.gitignore` (`Risk Sentiment Letter.pdf`).
- **Reste :** commiter (fait avec ce document, voir section 5), **pousser sur GitHub**, décider du rangement.

### Étape 3. Documenter à quoi sert l'application et quel problème elle résout
- **État : partiel.** Le `README.md` explique maintenant comment lancer l'application (`./deploy.sh`, modes, prérequis, port, arrêt). Il manque encore, **en tête du README**, quelques lignes sur l'utilité et le problème résolu.
- **Proposition de texte, à valider (d'après les mesures réelles du projet) :**

  > **À quoi ça sert.** L'application montre où et quand des conflits armés sont rapportés dans la presse mondiale.
  >
  > **Problème résolu.** GDELT indexe automatiquement des milliers d'articles toutes les 15 minutes, mais le flux est très bruité : faits divers, commentaires, articles sans rapport avec un conflit. Sur nos échantillons annotés, seule une minorité des évènements notés sont de vrais faits de violence armée. L'application **filtre** ces articles, **note** chaque évènement, **corrige** les lieux mal placés (par exemple un conflit étranger commenté à Washington) et affiche le résultat dans une page mise à jour toutes les 15 minutes.
  >
  > **Limites.** Codage automatique, presse surtout anglophone : une absence ne signifie pas l'absence de conflit.

  Les chiffres exacts (précision d'environ 20 à 45 % selon le seuil et l'échantillon) sont dans `reprise/pipeline/SCORE.md`.
- **Reste :** coller ce texte en tête du README, ranger l'ancien contenu du README dans `docs/`.

### Étape 4. Gérer les données via appels API
- **État : un vrai appel d'API est codé et branché ; sa réponse réelle n'a jamais été observée.**
  - **Nouveau (7 novembre) : `python/api_gdelt.py`** pose une question à l'**API REST publique de GDELT (DOC 2.0)** : les articles des dernières 24 h sur le thème « conflit armé » (`theme:ARMEDCONFLICT sourcelang:english`). La réponse en JSON donne le nombre d'articles, les principaux sites et pays, les derniers titres ; elle est affichée dans le panneau « Dans la presse » de la page. Une seule requête par mise à jour (GDELT en tolère une toutes les 5 secondes), le programme s'identifie, un refus ou une panne ne bloque rien (la page garde la dernière bonne réponse ou affiche « indisponible »).
  - **Ce qui est vérifié :** 14 tests avec des réponses simulées (réponse normale, plafond de 250 articles, aucune correspondance, limite de débit en texte, erreurs réseau, réponses inattendues, liens `javascript:` neutralisés, un seul appel, 5 s entre deux appels, conservation de la dernière bonne réponse) ; le déploiement de bout en bout avec l'API en refus ; la page reçoit bien l'état « indisponible ».
  - **Réponse réelle observée (7 novembre, 08h31 UTC) :** après des refus `429` répétés, l'API a répondu avec succès à la mise à jour lancée par `./deploy.sh local` : **250 articles** (le plafond de l'API), avec les champs lus par le code (`url`, `title`, `seendate`, `domain`, `sourcecountry`). Le format de la documentation est donc **confirmé sur une vraie réponse**, et le panneau « Dans la presse » s'affiche avec de vraies données. Les refus `429` précédents venaient probablement d'une limitation temporaire de GDELT ; le repli (« service indisponible », dernière bonne réponse conservée) reste nécessaire. Je n'ai volontairement pas cherché à contourner les refus.
  - Les données de conflits viennent de **requêtes HTTPS vers le serveur public de GDELT** (`python/mise_a_jour.py` : un fichier compressé toutes les 15 minutes, sans clé). Les centres de pays viennent de l'**API de Wikidata** (`python/centres_pays.py`, appelée ponctuellement, résultat versionné).
  - Ce n'est **pas** une API REST au sens strict, ni Google Drive.
  - Les clients **UCDP et ACLED** (`python/references.py`) sont codés mais **jamais appelés pour de vrai** : les deux demandent un jeton obtenu par e-mail ou inscription.
- **Options :**

  | Option | Avantage | Inconvénient |
  |---|---|---|
  | A. Garder le téléchargement HTTPS de GDELT et le justifier dans le README | Déjà fait, testé, sans clé | Peut ne pas compter comme « appel API » |
  | B. Ajouter l'API DOC de GDELT (sans clé) | Vraie API REST | **Fait le 7 novembre** ; limite d'une requête toutes les 5 secondes, erreur 429 reçue à chaque essai : succès jamais observé |
  | C. UCDP ou ACLED | Vraie API, données de référence | Jeton à demander par e-mail, délai inconnu |
  | D. Google Drive (l'exemple de la consigne) | Correspond à l'exemple | Rien dans le projet n'en a besoin ; il faudrait déposer un fichier sur Drive et l'appeler, ce qui reste artificiel |

- **Ma recommandation :** garder A + B ensemble : le téléchargement de fichiers fait tourner l'application, l'API fournit l'appel REST demandé par la consigne, et le README le dit clairement.

## 4. Ce que le passage à l'HTML a changé et corrigé

- **Retiré :** l'application Streamlit (`app/`, `.streamlit/`), la dépendance `streamlit==1.67.0`. `requirements.txt` ne contient plus aucune bibliothèque externe.
- **Ajouté :** `python/serveur.py`, serveur HTTP en bibliothèque standard : fichiers de `site/`, données générées depuis `data/app/` (le dossier `site/` reste en lecture seule), point de santé `/sante`, en-têtes de sécurité, seules les méthodes GET et HEAD, extensions web uniquement, pas de liste de dossier, arrêt propre sur SIGTERM.
- **Défaut trouvé en testant :** sous Windows, `http.server` active `SO_REUSEADDR`, ce qui laissait **deux serveurs se lier au même port sans erreur**. Corrigé par `SO_EXCLUSIVEADDRUSE` (testé).
- **Défaut corrigé :** `maj.sh` et `python/mise_a_jour.py` avaient des fins de ligne Windows (CRLF), qui auraient cassé le script dans un conteneur Linux. Ils sont en LF, et un test vérifie maintenant tous les scripts.
- **Intégration continue** : désormais lance `./deploy.sh local --smoke` et construit l'image Docker (`./deploy.sh docker --smoke`). Elle n'a **pas encore tourné** (rien n'est poussé).
- `lancer.sh` n'est plus qu'un raccourci vers `./deploy.sh local`.
- Les documents `reprise/deploiement/CARTE.md` et `deploiement/DEPLOIEMENT.md` décrivaient l'ancien lancement (port 8000, données dans `site/`) : `DEPLOIEMENT.md` et `nginx.conf` sont à jour, `CARTE.md` porte un bandeau qui renvoie au README.

## 5. Ce qu'il reste à faire pour la phase 1, dans l'ordre

1. ~~Corriger les fins de ligne~~ **fait**. ~~Commiter~~ **fait** avec ce document.
2. Coller le texte « à quoi ça sert / problème résolu » en tête du `README.md` (étape 3), ranger l'ancien contenu.
3. Ranger le dépôt (reporté, voir section 6).
4. Pousser sur GitHub (pas encore : décision du 7 novembre).
5. ~~Vérifier l'appel d'API avec une réponse réelle~~ **fait le 7 novembre** (250 articles reçus, format conforme).
6. Vérifier le `Dockerfile` pour de vrai : sur une machine avec Docker (`./deploy.sh docker --smoke`), ou par l'intégration continue une fois le dépôt poussé. Idem pour Linux.

## 6. Décisions

**Prises le 7 novembre 2026 :**
1. **HTML ou Streamlit** : HTML, au choix de l'assistant, parce que c'est le plus simple et que c'est déjà fait et testé. Pas de confirmation demandée au professeur pour l'instant.
2. **Poussée sur GitHub** : **pas encore**. Les branches `modification-safa` et `deploiement-html` restent locales.
3. **Rangement des dossiers d'analyse** : reporté.

**Encore ouvertes :**
4. **Appels API** (étape 4) : un vrai appel d'API REST (GDELT DOC) a été ajouté le 7 novembre, à la demande de l'utilisatrice. **Vérifié avec une réponse réelle le 7 novembre** (voir l'étape 4).
5. **Date limite** : la consigne dit « janvier 2025 » (sans doute 2027) ; le README du projet disait mi-décembre 2026.
