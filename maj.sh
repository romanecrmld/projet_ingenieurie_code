#!/bin/bash
# Met à jour les données de la carte et de l'application, toutes les 15 minutes (ou une seule fois).
#
#   bash maj.sh                 # boucle (utilisé par lancer.sh et docker/entrypoint.sh)
#   UNE_FOIS=1 bash maj.sh      # un seul passage (cron, systemd, vérification)
#
# Variables : HEURES (fenêtre, 24), CONSERVER (heures de fichiers gardées, défaut = HEURES), SORTIE (dossier de
#             conflits.json, data/app), DOSSIER (fichiers bruts, donnees), INTERVALLE (secondes entre deux mises à
#             jour, 900), PYTHON (interpréteur à utiliser).
#
# Le travail (téléchargement, verrou, essais limités, nettoyage, calcul) est fait par python/mise_a_jour.py, écrit en
# Python pur pour être identique sous Linux, macOS et Windows : ce script ne fait que le lancer et le répéter.
set -uo pipefail
cd "$(dirname "$0")"

HEURES=${HEURES:-24}
SORTIE=${SORTIE:-data/app}
DOSSIER=${DOSSIER:-donnees}
INTERVALLE=${INTERVALLE:-900}
PYTHON=${PYTHON:-}
if [ -z "$PYTHON" ]; then
  for c in python3 python; do
    if command -v "$c" >/dev/null 2>&1 && "$c" -c 'import sys; sys.exit(sys.version_info < (3, 10))' 2>/dev/null; then
      PYTHON=$c; break
    fi
  done
fi
if [ -z "$PYTHON" ]; then
  echo "maj.sh : Python 3.10 ou plus récent introuvable (essayé : python3, python)." >&2
  exit 127
fi

passage() {
  "$PYTHON" python/mise_a_jour.py --dossier "$DOSSIER" --sortie "$SORTIE" --heures "$HEURES" \
    ${CONSERVER:+--conserver "$CONSERVER"}
}

if [ "${UNE_FOIS:-0}" = "1" ]; then
  passage
  exit $?
fi
while true; do
  echo "$(date '+%H:%M') : mise à jour"
  passage || echo "mise à jour en échec (code $?) : nouvel essai dans ${INTERVALLE} s" >&2
  sleep "$INTERVALLE"
done
