#!/usr/bin/env bash
# Raccourci historique : lance la carte en local. Équivalent de « ./deploy.sh local ».
# Voir deploy.sh pour les options (--smoke, --sans-donnees) et les variables (PORT, HEURES).
cd "$(dirname "$0")"
exec bash ./deploy.sh local "$@"
