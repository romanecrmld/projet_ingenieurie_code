# Image de l'application « Carte des conflits » (interface HTML + serveur Python).
#   docker build -t carte-conflits .
#   docker run -p 8080:8080 carte-conflits
# Image de base officielle, légère, multi-architecture (amd64 et arm64 : Linux, Intel Mac, Apple Silicon, Windows).
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PORT_INTERNE=8080

WORKDIR /app

# Utilisateur sans privilèges : le conteneur ne tourne pas en root
RUN useradd --create-home --uid 10001 --shell /usr/sbin/nologin carte

# 1. Dépendances d'abord : cette couche n'est reconstruite que si requirements.txt change (aujourd'hui : aucune dépendance)
COPY requirements.txt .
RUN pip install -r requirements.txt

# 2. Code et références (seulement ce qui sert à l'exécution, voir .dockerignore)
COPY --chown=carte:carte site ./site
COPY --chown=carte:carte python ./python
COPY --chown=carte:carte ref ./ref
COPY --chown=carte:carte docker ./docker
COPY --chown=carte:carte maj.sh ./maj.sh

# Fins de ligne Windows éventuelles (un clone sous Windows sans .gitattributes) : sans effet si le fichier est déjà en LF
RUN sed -i 's/\r$//' maj.sh docker/entrypoint.sh \
    && mkdir -p /app/data /app/donnees \
    && chown -R carte:carte /app/data /app/donnees

USER carte
EXPOSE 8080

# Santé : le serveur répond sur /sante (python est déjà dans l'image, pas besoin de curl)
HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --retries=3 \
    CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8080/sante', timeout=3).status == 200 else 1)"

ENTRYPOINT ["bash", "docker/entrypoint.sh"]
