"""Serveur HTTP de l'interface HTML, en bibliothèque standard (aucune dépendance à installer).

  python3 python/serveur.py [--adresse 127.0.0.1] [--port 8080] [--site site] [--donnees data/app]

Il sert :
  - les fichiers de `site/` (index.html, carte.js, style.css) ;
  - `/conflits.json`, `/absents.json` et `/presse.json`, lus dans le dossier de données (écrit par python/mise_a_jour.py), ce qui garde
    `site/` en lecture seule et sans fichier généré ;
  - `/sante` : réponse JSON 200 tant que le serveur tourne, utilisée par les contrôles de santé (Docker, deploy.sh).

Sécurité et robustesse :
  - seules les méthodes GET et HEAD sont acceptées (les autres reçoivent 501) ;
  - pas de liste de dossier, seules les extensions web connues sont servies (jamais un `.tmp`, `.part` ou `.py`) ;
  - le chemin est normalisé : `/../` ne sort pas du dossier servi ;
  - en-têtes : nosniff, pas de référent, pas d'encadrement, politique de contenu identique à celle de index.html ;
  - les données JSON ne sont jamais mises en cache (la page les relit chaque minute) ;
  - arrêt propre sur Ctrl+C et sur SIGTERM (docker stop).
Écoute sur 127.0.0.1 par défaut ; le conteneur Docker passe `--adresse 0.0.0.0`.
"""
import argparse
import json
import os
import signal
import socket
import sys
import time
from functools import partial
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
EXTENSIONS = {".html", ".js", ".css", ".json", ".ico", ".svg", ".png", ".txt", ".map"}
DONNEES_GENEREES = {"/conflits.json", "/absents.json", "/presse.json"}
CSP = ("default-src 'self'; script-src 'self' https://unpkg.com; style-src 'self' https://unpkg.com; "
       "img-src 'self' data: https://server.arcgisonline.com https://unpkg.com; connect-src 'self'; "
       "base-uri 'none'; form-action 'none'; frame-ancestors 'none'")


class Gestionnaire(SimpleHTTPRequestHandler):
    """Fichiers statiques de `directory` ; les données générées viennent de `donnees`."""

    server_version = "carte-conflits"
    sys_version = ""

    def __init__(self, *args, donnees, **kwargs):
        self.donnees = Path(donnees)
        super().__init__(*args, **kwargs)

    # -- routage ----------------------------------------------------------------------------------
    def _chemin_url(self):
        return self.path.split("?", 1)[0].split("#", 1)[0]

    def translate_path(self, path):
        brut = path.split("?", 1)[0].split("#", 1)[0]
        if brut in DONNEES_GENEREES:
            return str(self.donnees / brut.lstrip("/"))
        return super().translate_path(path)

    def _autorise(self):
        chemin = self._chemin_url()
        if chemin == "/sante" or chemin.endswith("/"):
            return True
        return Path(chemin).suffix.lower() in EXTENSIONS

    def send_head(self):
        chemin = self._chemin_url()
        if chemin == "/sante":
            return self._sante()
        if not self._autorise():
            self.send_error(HTTPStatus.NOT_FOUND, "Introuvable")
            return None
        return super().send_head()

    def list_directory(self, path):
        self.send_error(HTTPStatus.NOT_FOUND, "Introuvable")        # jamais de liste de dossier
        return None

    def _sante(self):
        fichier = self.donnees / "conflits.json"
        corps = json.dumps({
            "statut": "ok",
            "donnees_presentes": fichier.exists(),
            "age_donnees_secondes": int(time.time() - fichier.stat().st_mtime) if fichier.exists() else None,
        }).encode("utf-8")
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(corps)))
        self.end_headers()
        from io import BytesIO
        return BytesIO(corps)

    # -- en-têtes ---------------------------------------------------------------------------------
    def end_headers(self):
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Content-Security-Policy", CSP)
        if self._chemin_url() in DONNEES_GENEREES or self._chemin_url() == "/sante":
            self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def log_message(self, format, *args):                           # une ligne par requête, sur la sortie d'erreur
        sys.stderr.write("%s %s\n" % (self.log_date_time_string(), format % args))


class Serveur(ThreadingHTTPServer):
    """Serveur HTTP multi-fils. Sous Windows, SO_REUSEADDR (activé par défaut dans http.server) laisserait DEUX serveurs
    se lier au même port sans erreur : on l'y remplace par SO_EXCLUSIVEADDRUSE, et un port occupé provoque bien une erreur."""

    daemon_threads = True
    allow_reuse_address = os.name != "nt"

    def server_bind(self):
        if os.name == "nt":
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


def creer_serveur(site, donnees, adresse="127.0.0.1", port=8080):
    """Serveur prêt à l'emploi (port 0 : un port libre est choisi, utile pour les tests)."""
    gestionnaire = partial(Gestionnaire, directory=str(site), donnees=donnees)
    return Serveur((adresse, port), gestionnaire)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--adresse", default=os.environ.get("ADRESSE", "127.0.0.1"), help="adresse d'écoute (défaut : 127.0.0.1)")
    p.add_argument("--port", type=int, default=int(os.environ.get("PORT", "8080")), help="port (défaut : 8080)")
    p.add_argument("--site", default=str(RACINE / "site"), help="dossier de l'interface (défaut : site)")
    p.add_argument("--donnees", default=str(RACINE / "data" / "app"), help="dossier de conflits.json (défaut : data/app)")
    a = p.parse_args(argv)
    if not (Path(a.site) / "index.html").exists():
        print(f"Erreur : {a.site}/index.html introuvable.", file=sys.stderr)
        return 2
    try:
        serveur = creer_serveur(a.site, a.donnees, a.adresse, a.port)
    except OSError as e:
        print(f"Erreur : impossible d'écouter sur {a.adresse}:{a.port} ({e}).", file=sys.stderr)
        return 3
    signal.signal(signal.SIGTERM, lambda *_: (_ for _ in ()).throw(KeyboardInterrupt()))
    print(f"Interface sur http://{a.adresse}:{serveur.server_address[1]}/ (Ctrl+C pour arrêter)", flush=True)
    try:
        serveur.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        serveur.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
