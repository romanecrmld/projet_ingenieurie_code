#!/usr/bin/env bash
# Déploie l'application « Carte des conflits » (interface HTML) en une commande :
#
#   git clone <dépôt> && cd <dépôt> && ./deploy.sh
#
# Modes :
#   ./deploy.sh            automatique : Docker si le démon répond, sinon environnement virtuel local
#   ./deploy.sh docker     construit l'image et lance le conteneur (docker compose, sinon docker run)
#   ./deploy.sh local      crée .venv, installe requirements.txt, lance le serveur HTML
#   ./deploy.sh stop       arrête le conteneur (mode docker)
#   ./deploy.sh help       cette aide
# Options :
#   --smoke          démarre, vérifie que l'application répond, puis s'arrête (code 0 si tout va bien)
#   --sans-donnees   ne télécharge pas les données au démarrage (la page affiche alors un message d'attente)
# Variables : PORT (8080), HEURES (24), HEURES_INITIALE (3), PYTHON (interpréteur).
#
# Prérequis : bash ; soit Docker (avec le démon lancé), soit Python 3.10+ avec le module venv.
# Fonctionne sous Linux, macOS, et Windows (Git Bash ou WSL ; Docker Desktop pour le mode docker).
set -euo pipefail
cd "$(dirname "$0")"

PORT=${PORT:-8080}
HEURES=${HEURES:-24}
HEURES_INITIALE=${HEURES_INITIALE:-3}
IMAGE=${IMAGE:-carte-conflits}
CONTENEUR=${CONTENEUR:-carte-conflits}
MODE=""
SMOKE=0
SANS_DONNEES=0

info()  { printf '\033[1;34m[deploy]\033[0m %s\n' "$*"; }
ok()    { printf '\033[1;32m[deploy]\033[0m %s\n' "$*"; }
erreur(){ printf '\033[1;31m[deploy] ERREUR :\033[0m %s\n' "$*" >&2; }
echec() { erreur "$1"; [ -n "${2:-}" ] && printf '          → %s\n' "$2" >&2; exit "${3:-1}"; }

aide() { sed -n '2,20p' "$0" | sed 's/^# \{0,1\}//'; }

for a in "$@"; do
  case "$a" in
    auto|docker|local|stop) MODE="$a" ;;
    help|-h|--help) aide; exit 0 ;;
    --smoke) SMOKE=1 ;;
    --sans-donnees) SANS_DONNEES=1 ;;
    *) echec "argument inconnu : $a" "voir ./deploy.sh help" 2 ;;
  esac
done
MODE=${MODE:-auto}

# --- Utilitaires ------------------------------------------------------------------------------
adresse() { echo "http://localhost:${PORT}"; }

port_libre() {   # vrai si rien n'écoute sur $PORT (test sans dépendance externe)
  ( exec 3<>"/dev/tcp/127.0.0.1/$PORT" ) 2>/dev/null && return 1 || return 0
}

attendre() {     # attendre <secondes> : attend la réponse de l'application sur /sante
  local limite=$1 i=0
  while [ "$i" -lt "$limite" ]; do
    if sante; then return 0; fi
    sleep 1; i=$((i + 1))
  done
  return 1
}

sante() {
  if command -v curl >/dev/null 2>&1; then
    curl -fsS -m 3 "$(adresse)/sante" >/dev/null 2>&1
  elif [ -n "${PY:-}" ]; then
    "$PY" -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('$(adresse)/sante', timeout=3).status == 200 else 1)" >/dev/null 2>&1
  else
    return 1
  fi
}

arreter_processus() {   # arreter_processus <pid> : arrête le processus ET ses enfants (Linux, macOS, Windows/Git Bash)
  local pid=${1:-} winpid
  [ -n "$pid" ] || return 0
  # Sous Git Bash, « kill » n'atteint pas les processus Windows enfants (le lanceur de venv laisse python tourner) :
  # on passe par taskkill sur l'arbre de processus.
  if [ -r "/proc/$pid/winpid" ] && command -v taskkill >/dev/null 2>&1; then
    winpid=$(cat "/proc/$pid/winpid" 2>/dev/null || true)
    [ -n "$winpid" ] && taskkill //F //T //PID "$winpid" >/dev/null 2>&1 || true
  fi
  pkill -P "$pid" 2>/dev/null || true
  kill "$pid" 2>/dev/null || true
}

# --- Mode local -------------------------------------------------------------------------------
trouver_python() {
  local c
  for c in "${PYTHON:-}" python3 python py; do
    [ -n "$c" ] || continue
    command -v "$c" >/dev/null 2>&1 || continue
    if "$c" -c 'import sys; sys.exit(sys.version_info < (3, 10))' >/dev/null 2>&1; then echo "$c"; return 0; fi
  done
  return 1
}

deploy_local() {
  info "Mode local (environnement virtuel Python)"
  local py
  py=$(trouver_python) || echec "Python 3.10 ou plus récent introuvable (essayé : python3, python, py)." \
      "installer Python : https://www.python.org/downloads/ ; ou utiliser ./deploy.sh docker" 3
  info "Python : $("$py" --version 2>&1) ($py)"

  if [ ! -d .venv ]; then
    info "Création de l'environnement virtuel .venv"
    "$py" -m venv .venv >/dev/null 2>&1 || { rm -rf .venv
      echec "création de .venv impossible." "sous Debian/Ubuntu : sudo apt install python3-venv" 3; }
  fi
  if [ -x .venv/bin/python ]; then PY=.venv/bin/python; elif [ -x .venv/Scripts/python.exe ]; then PY=.venv/Scripts/python.exe
  else rm -rf .venv; echec ".venv est incomplet (supprimé)." "relancer ./deploy.sh" 3; fi

  # Les dépendances ne sont réinstallées que si requirements.txt a changé
  local empreinte
  empreinte=$("$PY" -c "import hashlib,sys; print(hashlib.sha256(open('requirements.txt','rb').read()).hexdigest())")
  if [ "$(cat .venv/.requirements.sha256 2>/dev/null || true)" != "$empreinte" ]; then
    info "Installation des dépendances (requirements.txt)"
    "$PY" -m pip install --quiet --disable-pip-version-check -r requirements.txt \
      || echec "installation des dépendances échouée." "vérifier la connexion internet, puis relancer ./deploy.sh" 4
    echo "$empreinte" > .venv/.requirements.sha256
  else
    info "Dépendances déjà installées"
  fi

  if ! port_libre; then
    echec "le port $PORT est déjà utilisé." "choisir un autre port : PORT=8502 ./deploy.sh" 5
  fi

  if [ "$SANS_DONNEES" -eq 0 ]; then
    info "Téléchargement des premières données (${HEURES_INITIALE} h ; la mise à jour complète suit en arrière-plan)"
    # Attention : CONSERVER doit être affecté AVANT HEURES (bash applique les affectations de gauche à droite)
    CONSERVER=$HEURES HEURES=$HEURES_INITIALE PYTHON=$PY UNE_FOIS=1 bash maj.sh \
      || info "premier téléchargement impossible (réseau ?) : l'application démarre quand même"
  fi

  # PIDS est global (pas « local ») : le piège EXIT s'exécute après le retour de la fonction
  PIDS=()
  nettoyage() { local p; for p in "${PIDS[@]:-}"; do arreter_processus "$p"; done; PIDS=(); }
  trap nettoyage EXIT INT TERM

  if [ "$SANS_DONNEES" -eq 0 ]; then
    PYTHON=$PY HEURES=$HEURES bash maj.sh >/dev/null 2>&1 &
    PIDS+=($!)
  fi
  info "Lancement du serveur HTML sur $(adresse)"
  "$PY" python/serveur.py --adresse 127.0.0.1 --port "$PORT" &
  PIDS+=($!)

  attendre 60 || echec "l'application ne répond pas après 60 s." "voir les messages ci-dessus" 6
  ok "Application prête : $(adresse)"
  if [ "$SMOKE" -eq 1 ]; then nettoyage; ok "Vérification réussie (--smoke) : arrêt."; return 0; fi
  info "Ctrl+C pour arrêter."
  wait "${PIDS[${#PIDS[@]}-1]}"
}

# --- Mode Docker ------------------------------------------------------------------------------
docker_disponible() { command -v docker >/dev/null 2>&1 && docker info >/dev/null 2>&1; }

compose() {
  if docker compose version >/dev/null 2>&1; then docker compose "$@"
  elif command -v docker-compose >/dev/null 2>&1; then docker-compose "$@"
  else return 127; fi
}

deploy_docker() {
  info "Mode Docker"
  command -v docker >/dev/null 2>&1 || echec "docker est introuvable." "installer Docker : https://docs.docker.com/get-docker/ ; ou ./deploy.sh local" 3
  docker info >/dev/null 2>&1 || echec "le démon Docker ne répond pas." "lancer Docker Desktop ou « sudo systemctl start docker »" 3
  if ! port_libre && ! docker ps --format '{{.Names}}' | grep -qx "$CONTENEUR"; then
    echec "le port $PORT est déjà utilisé." "choisir un autre port : PORT=8502 ./deploy.sh docker" 5
  fi
  export PORT HEURES HEURES_INITIALE
  [ "$SANS_DONNEES" -eq 1 ] && export SANS_DONNEES=1
  if compose version >/dev/null 2>&1 || command -v docker-compose >/dev/null 2>&1; then
    info "Construction de l'image et démarrage (docker compose)"
    compose up --build -d || { compose logs --tail 40 || true; echec "docker compose a échoué." "lire les messages ci-dessus" 4; }
  else
    info "docker compose absent : docker build + docker run"
    docker build -t "$IMAGE" . || echec "la construction de l'image a échoué." "lire les messages ci-dessus" 4
    docker rm -f "$CONTENEUR" >/dev/null 2>&1 || true
    docker run -d --name "$CONTENEUR" -p "$PORT:8080" -e HEURES -e HEURES_INITIALE -e SANS_DONNEES \
      --restart unless-stopped --init --security-opt no-new-privileges:true --cap-drop ALL \
      -v carte-conflits-data:/app/data -v carte-conflits-donnees:/app/donnees "$IMAGE" >/dev/null \
      || echec "le conteneur n'a pas démarré." "docker logs $CONTENEUR" 4
  fi
  attendre 120 || { docker logs --tail 40 "$CONTENEUR" 2>&1 || true
    echec "l'application ne répond pas après 120 s." "docker logs $CONTENEUR" 6; }
  ok "Application prête : $(adresse)"
  if [ "$SMOKE" -eq 1 ]; then arreter; ok "Vérification réussie (--smoke) : conteneur arrêté."; fi
}

arreter() {
  command -v docker >/dev/null 2>&1 || echec "docker est introuvable." "" 3
  if compose ps >/dev/null 2>&1; then compose down || true; fi
  docker rm -f "$CONTENEUR" >/dev/null 2>&1 || true
  ok "Conteneur arrêté."
}

# --- Choix du mode ----------------------------------------------------------------------------
[ -f requirements.txt ] && [ -f site/index.html ] || echec "à lancer depuis la racine du dépôt." "cd <dépôt> && ./deploy.sh" 2

case "$MODE" in
  stop)   arreter ;;
  docker) deploy_docker ;;
  local)  deploy_local ;;
  auto)
    if docker_disponible; then deploy_docker
    else info "Docker indisponible : bascule sur le mode local"; deploy_local; fi ;;
esac
