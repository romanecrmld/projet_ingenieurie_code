#!/bin/bash
# Met à jour les données de la carte : télécharge les fichiers GDELT des HEURES dernières heures,
# puis python/carte_donnees.py applique toutes les règles (filtres, relocalisation, score, statuts)
# et écrit site/conflits.json. Toutes les 15 minutes, ou une seule fois avec UNE_FOIS=1 (cron, systemd).
#
#   bash maj.sh                 # boucle (utilisé par lancer.sh)
#   UNE_FOIS=1 bash maj.sh      # un seul passage (déploiement : voir deploiement/)
#
# Robustesse (fragilité 9 de reprise/FRAGILITES.md) :
#   - verrou : deux maj.sh ne tournent jamais en même temps (dossier donnees/.verrou, portable macOS et Linux) ;
#   - fichier temporaire propre à chaque téléchargement, renommé seulement s'il est complet ;
#   - un fichier GDELT absent n'est redemandé que MAX_ESSAIS fois (donnees/absents.txt), pas indéfiniment ;
#   - les fichiers sortis de la fenêtre sont supprimés.
set -uo pipefail
cd "$(dirname "$0")"
HEURES=${HEURES:-24}
MAX_ESSAIS=${MAX_ESSAIS:-3}
PYTHON=${PYTHON:-python3}
command -v "$PYTHON" >/dev/null 2>&1 || PYTHON=python
DOSSIER=donnees
VERROU="$DOSSIER/.verrou"
ABSENTS="$DOSSIER/absents.txt"
URL="https://data.gdeltproject.org/gdeltv2"
mkdir -p "$DOSSIER" site
touch "$ABSENTS"
shopt -s nullglob

# Verrou : mkdir est atomique. Un verrou plus vieux que 2 h (processus tué) est repris.
if ! mkdir "$VERROU" 2>/dev/null; then
  if [ -n "$(find "$VERROU" -maxdepth 0 -mmin +120 2>/dev/null)" ]; then
    rm -rf "$VERROU" && mkdir "$VERROU"
  else
    echo "maj.sh tourne déjà (verrou $VERROU) : arrêt." >&2
    exit 1
  fi
fi
trap 'rm -rf "$VERROU"' EXIT

# Horodatage Unix -> AAAAMMJJHHMMSS (UTC), sur macOS comme sur Linux
format() { date -u -r "$1" +%Y%m%d%H%M%S 2>/dev/null || date -u -d "@$1" +%Y%m%d%H%M%S; }

telecharger() {   # $1 = horodatage
  local f="$DOSSIER/$1.export.CSV.zip" essais
  [ -s "$f" ] && return 0
  essais=$(grep -c "^$1\$" "$ABSENTS")
  [ "$essais" -ge "$MAX_ESSAIS" ] && return 0
  if curl -sfL --max-time 120 "$URL/$1.export.CSV.zip" -o "$f.part"; then
    mv "$f.part" "$f"
  else
    rm -f "$f.part"
    echo "$1" >> "$ABSENTS"
  fi
}

passage() {
  local maintenant limite
  maintenant=$(( $(date +%s) / 900 * 900 ))
  for ((i = 1; i <= HEURES * 4; i++)); do         # i = 1 : le quart d'heure en cours n'est pas encore publié
    telecharger "$(format $(( maintenant - i * 900 )))"
  done
  limite=$(format $(( maintenant - HEURES * 3600 )))
  for f in "$DOSSIER"/*.export.CSV.zip; do
    [[ "$(basename "$f" .export.CSV.zip)" < "$limite" ]] && rm -f "$f"
  done
  # absents.txt : on ne garde que les horodatages encore dans la fenêtre
  awk -v l="$limite" '$1 >= l' "$ABSENTS" > "$ABSENTS.tmp" && mv "$ABSENTS.tmp" "$ABSENTS"
  "$PYTHON" python/carte_donnees.py "$DOSSIER" site "$HEURES"
}

if [ "${UNE_FOIS:-0}" = "1" ]; then
  passage
  exit $?
fi
while true; do
  echo "$(date '+%H:%M') : $(passage)"
  sleep 900
done
