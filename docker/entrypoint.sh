#!/usr/bin/env bash
# Point d'entrée du conteneur : prépare les données, lance la mise à jour périodique en arrière-plan, puis le serveur HTML.
#
# Variables : HEURES (fenêtre en heures, 24), HEURES_INITIALE (première mise à jour rapide, 3),
#             SANS_DONNEES=1 (ne rien télécharger), PORT_INTERNE (8080).
set -uo pipefail
cd /app

HEURES=${HEURES:-24}
HEURES_INITIALE=${HEURES_INITIALE:-3}
PORT=${PORT_INTERNE:-8080}

if [ "${SANS_DONNEES:-0}" != "1" ]; then
  echo "[entrypoint] premier téléchargement (${HEURES_INITIALE} h)"
  # Un échec réseau ne doit pas empêcher l'application de démarrer : elle affichera un message d'attente.
  CONSERVER=$HEURES HEURES=$HEURES_INITIALE UNE_FOIS=1 bash maj.sh || echo "[entrypoint] premier téléchargement impossible, on continue" >&2
  echo "[entrypoint] mise à jour périodique en arrière-plan (fenêtre ${HEURES} h)"
  HEURES=$HEURES bash maj.sh &
fi

echo "[entrypoint] démarrage du serveur HTML sur le port ${PORT}"
exec python python/serveur.py --adresse 0.0.0.0 --port "$PORT"
