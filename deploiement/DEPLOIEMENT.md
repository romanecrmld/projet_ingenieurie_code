# Déployer la carte des conflits

La carte est un **site statique** (`site/`) dont les données (`site/conflits.json`) sont recalculées toutes les 15 minutes par `maj.sh`. Il suffit donc d'un serveur web qui sert `site/` et d'un minuteur qui lance `maj.sh`. Aucune base de données, aucune dépendance Python externe.

## En local

```bash
bash lancer.sh          # mise à jour en boucle + serveur sur http://127.0.0.1:8000/
```

## Sur un serveur Linux (nginx + systemd)

1. **Code** : cloner le dépôt dans `/srv/carte-des-conflits`, créer un utilisateur `carte` propriétaire de `donnees/`, `data/` et `site/`.
2. **Python 3.10 ou plus** (bibliothèque standard seulement), `curl`, `bash`.
3. **Identifiants ACLED / UCDP (facultatifs)** : fichier `/srv/carte-des-conflits/.env`, lisible par `carte` seulement (`chmod 600`), ignoré par git :
   ```
   UCDP_TOKEN=...
   UCDP_VERSION=26.0.10
   ACLED_EMAIL=...
   ACLED_PASSWORD=...
   ```
4. **Mise à jour toutes les 15 minutes** :
   ```bash
   sudo cp deploiement/carte-maj.service deploiement/carte-maj.timer /etc/systemd/system/
   sudo systemctl daemon-reload && sudo systemctl enable --now carte-maj.timer
   systemctl list-timers carte-maj.timer        # vérifier
   journalctl -u carte-maj.service              # journaux
   ```
   Le service lit d'abord ACLED/UCDP (3 derniers jours), puis lance `UNE_FOIS=1 bash maj.sh`. Le verrou de `maj.sh` empêche deux passages simultanés.
5. **Serveur web** : adapter `deploiement/nginx.conf` (nom de domaine, certificat TLS, par exemple avec certbot), le copier dans `/etc/nginx/sites-available/`, l'activer, `sudo nginx -t && sudo systemctl reload nginx`. **Ne servir que `site/`**, jamais la racine du dépôt.

Sans systemd, une ligne de cron suffit : `*/15 * * * * cd /srv/carte-des-conflits && UNE_FOIS=1 bash maj.sh >> donnees/maj.log 2>&1`.

## Avant la mise en ligne

- Ouvrir la page dans un navigateur et vérifier les popups (le JavaScript n'a été testé que statiquement).
- Vérifier les conditions d'usage des tuiles Esri pour un site public (sinon changer de fond de carte et la CSP).
- Mentionner les sources (GDELT, et ACLED/UCDP si utilisés) : c'est déjà dans l'attribution de la carte.
- `python -m unittest discover -s tests` doit passer (l'intégration continue le fait à chaque envoi).
