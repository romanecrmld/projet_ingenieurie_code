#!/bin/bash
# Lance la carte des conflits en local, en une commande : bash lancer.sh
# Ctrl+C arrête tout (mise à jour + serveur). Pour un déploiement public, voir deploiement/DEPLOIEMENT.md.
#
# Portabilité (fragilité 9) : ouvre le navigateur avec open (macOS), xdg-open (Linux) ou start (Windows, Git Bash) ;
# sinon affiche seulement l'adresse. Le serveur n'écoute que sur la machine (127.0.0.1) et ne sert que le dossier site/.
cd "$(dirname "$0")"
PORT=${PORT:-8000}
URL="http://127.0.0.1:$PORT/"
PYTHON=${PYTHON:-python3}
command -v "$PYTHON" >/dev/null 2>&1 || PYTHON=python

bash maj.sh &
"$PYTHON" -m http.server "$PORT" --bind 127.0.0.1 --directory site >/dev/null 2>&1 &
trap 'kill $(jobs -p) 2>/dev/null; echo " Carte arrêtée."; exit' INT TERM

sleep 2
if command -v open >/dev/null 2>&1; then
  open "$URL"
elif command -v xdg-open >/dev/null 2>&1; then
  xdg-open "$URL" >/dev/null 2>&1
elif command -v cmd.exe >/dev/null 2>&1; then
  cmd.exe /c start "" "$URL"
fi
echo "Carte sur $URL (Ctrl+C pour arrêter). La première mise à jour peut prendre quelques minutes."
wait
