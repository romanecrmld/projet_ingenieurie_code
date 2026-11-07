# Carte HTML déployable (fragilité 9)

> **Mise à jour du 06/11/2026 (branche `deploiement-html`).** Le lancement et l'emplacement des données ont changé : `./deploy.sh` (port 8080), serveur `python/serveur.py`, données dans `data/app/` et non plus `site/`. Ce compte rendu décrit l'état précédent de l'interface ; le mode d'emploi à jour est dans le [README](../../README.md) et [AVANCEMENT_DEPLOIEMENT.md](AVANCEMENT_DEPLOIEMENT.md).

Branche `modification-safa`, travail du 6 novembre 2026. Choix de l'utilisatrice : **pas de Streamlit**, rester en HTML, mais de façon à pouvoir déployer correctement. Il traite le point 7 de [FRAGILITES.md](../qualite/FRAGILITES.md) (prototype).

## 1. Avant / après

| Fragilité du prototype | Avant | Maintenant |
|---|---|---|
| Règles | `maj.sh` filtrait avec `awk` ; **aucune** règle de `regles.py` | [python/carte_donnees.py](../../python/carte_donnees.py) applique tout : filtres, relocalisation, score, historique des zones, statuts |
| Format | CSV séparé par des virgules (une adresse avec une virgule décalait les colonnes) | JSON (`site/conflits.json`), écrit de façon atomique |
| Sécurité | lieu, date et adresse insérés comme HTML dans les popups ; `javascript:` possible | popups construites avec `textContent` ; lien seulement pour `http(s)` ; aucun script en ligne ; politique CSP ; Leaflet figé avec empreinte SRI ; `noopener noreferrer` |
| Ce qui est servi | la racine du dépôt (données, scripts) | le dossier `site/` seulement |
| Portabilité | `open` (macOS) | `open`, `xdg-open` ou `start` ; serveur sur 127.0.0.1 |
| Verrou | aucun : deux `maj.sh` écrivaient dans le même `tmp.zip` | verrou `donnees/.verrou` (repris s'il a plus de 2 h) ; fichier temporaire par téléchargement |
| Réessais | jusqu'à 96 fichiers redemandés indéfiniment | 3 essais par fichier (`donnees/absents.txt`) |
| Doublons | lignes identiques seulement | un point par article et par lieu |
| Filtre `JOURS=2` | date des faits contre le jour courant | supprimé : le malus d'ancienneté du score s'en charge |
| `creer_carte.sh` | régénérait et écrasait `carte.html` et `maj.sh` | **supprimé** (avec `carte.html`), toujours dans l'historique git (`1be0f70`) |
| Déploiement | aucun | `UNE_FOIS=1 bash maj.sh`, exemples nginx et systemd : [deploiement/DEPLOIEMENT.md](../../deploiement/DEPLOIEMENT.md) |

## 2. Fichiers

```
site/index.html      page (aucun script en ligne, CSP, SRI)
site/carte.js        lecture de conflits.json et absents.json, filtres, popups
site/style.css
site/conflits.json   généré (non versionné)
site/absents.json    généré : évènements ACLED/UCDP sans équivalent GDELT (non versionné)
maj.sh               téléchargement + python/carte_donnees.py ; boucle de 15 min ou UNE_FOIS=1
lancer.sh            local : maj.sh + serveur sur 127.0.0.1:8000 + ouverture du navigateur
deploiement/         nginx.conf, carte-maj.service, carte-maj.timer, DEPLOIEMENT.md
```

La page propose des cases à cocher : validation (`confirme`, `corrobore`, `non_verifie`), pertinence (`pertinent` ≥ 60, `a_verifier` 50 à 60), et la couche des conflits absents de GDELT. Les popups donnent le titre (tiré de l'adresse), le lieu, la date, les acteurs, le score, le statut, le nombre de sources en 48 h, le lieu d'origine si l'évènement a été déplacé, et le lien.

## 3. Vérifications faites

- `UNE_FOIS=1 HEURES=24 bash maj.sh` : 96 fichiers, 7 234 candidats, **905 évènements écrits**, 1 min 14 s (le 06/11/2026, sous Git Bash).
- Verrou : un second lancement pendant le premier s'arrête avec un message (code 1).
- 6 tests ([tests/test_carte.py](../../tests/test_carte.py)) : règles appliquées, doublons retirés, fichier abîmé ignoré, écriture atomique ; dans le JavaScript, ni `innerHTML` ni `eval`, protocole vérifié, empreintes SRI présentes, aucun script en ligne.

## 4. Limites

- **Le JavaScript n'a pas été exécuté dans un navigateur** pendant ce travail (pas de navigateur ni de Node dans l'environnement) : les tests sont statiques. À ouvrir une fois avec `bash lancer.sh` avant de déployer.
- **Tuiles Esri** : conditions d'usage à vérifier pour un site public ; sinon passer à un fond OpenStreetMap avec un fournisseur qui l'autorise (et modifier la CSP).
- **Leaflet depuis unpkg** : l'empreinte SRI protège contre une modification, pas contre une panne du CDN. Pour un déploiement sans dépendance externe, copier `leaflet.js` et `leaflet.css` dans `site/` et retirer unpkg de la CSP.
- **Statut `confirme`** : absent tant que les identifiants ACLED/UCDP ne sont pas fournis ([STATUTS.md](../pipeline/STATUTS.md)).
- **Pas de foyers sur la carte** : elle montre des évènements ; les foyers (`python/synthese.py`) restent un fichier CSV.
- **nginx** : les en-têtes ajoutés dans un bloc `location` remplacent ceux du bloc `server` (règle de nginx) ; les fichiers JSON n'ont donc pas la CSP, qui ne les concerne pas.
