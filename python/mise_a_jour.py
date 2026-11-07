"""Mise à jour des données de l'application : télécharge les fichiers GDELT récents, puis calcule les données affichées.

  python3 python/mise_a_jour.py [--dossier donnees] [--sortie data/app] [--heures 24]

Écrit en Python pur (bibliothèque standard) pour fonctionner à l'identique sous Linux, macOS et Windows : ni `curl`,
ni `bash`, ni `unzip` n'est nécessaire. `maj.sh` et `docker/entrypoint.sh` l'appellent.

Appels réseau : des requêtes HTTPS vers le serveur public de GDELT (un fichier par quart d'heure, aucune clé).
Robustesse :
  - verrou (dossier `.verrou` contenant le numéro du processus) : deux mises à jour ne tournent jamais en même temps ;
    un verrou dont le processus n'existe plus, ou de plus de 30 minutes, est repris ;
  - téléchargement dans un fichier `.part` renommé seulement s'il est un zip valide ;
  - un fichier absent n'est redemandé que MAX_ESSAIS fois (fichier `absents.txt`), pas indéfiniment ;
  - les fichiers sortis de la fenêtre sont supprimés ;
  - en cas d'échec réseau complet, les données déjà calculées restent en place (aucune écriture de conflits.json).
"""
import argparse
import os
import shutil
import sys
import time
import urllib.error
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

URL = os.environ.get("GDELT_URL", "https://data.gdeltproject.org/gdeltv2")
MAX_ESSAIS = int(os.environ.get("MAX_ESSAIS", "3"))
DELAI = 120                 # secondes par requête
VERROU_PERIME = 30 * 60     # un verrou plus vieux est considéré comme abandonné (une mise à jour dure moins de 5 min)
FILS = 4                    # téléchargements en parallèle


def horodatages(maintenant, heures):
    """Horodatages AAAAMMJJHHMMSS des quarts d'heure à télécharger, du plus récent au plus ancien.

    Le quart d'heure en cours n'est pas encore publié : on commence au précédent."""
    base = maintenant.replace(minute=maintenant.minute // 15 * 15, second=0, microsecond=0)
    return [(base - timedelta(minutes=15 * i)).strftime("%Y%m%d%H%M%S") for i in range(1, heures * 4 + 1)]


def _ouvrir_http(adresse):
    req = urllib.request.Request(adresse, headers={"User-Agent": "carte-des-conflits/0.1"})
    with urllib.request.urlopen(req, timeout=DELAI) as r:
        return r.read()


def lire_absents(chemin):
    try:
        return [l.strip() for l in Path(chemin).read_text(encoding="utf-8").splitlines() if l.strip()]
    except OSError:
        return []


def telecharger(dossier, horodatage, ouvrir=_ouvrir_http, absents=()):
    """'present' (déjà là), 'telecharge', 'abandonne' (trop d'essais) ou 'absent' (échec, à noter dans absents.txt)."""
    cible = Path(dossier) / f"{horodatage}.export.CSV.zip"
    if cible.exists() and cible.stat().st_size > 0:
        return "present"
    if sum(1 for a in absents if a == horodatage) >= MAX_ESSAIS:
        return "abandonne"
    part = cible.with_name(cible.name + ".part")
    try:
        donnees = ouvrir(f"{URL}/{horodatage}.export.CSV.zip")
        part.write_bytes(donnees)
        if not zipfile.is_zipfile(part):
            raise ValueError("fichier reçu invalide")
        os.replace(part, cible)
        return "telecharge"
    except (OSError, ValueError, urllib.error.URLError):
        part.unlink(missing_ok=True)
        return "absent"


def processus_vivant(pid):
    """Vrai si le processus `pid` existe (Linux, macOS, Windows). En cas de doute, vrai : on ne vole pas un verrou."""
    if pid <= 0:
        return False
    try:
        if os.name == "nt":
            import ctypes
            noyau = ctypes.windll.kernel32
            poignee = noyau.OpenProcess(0x1000, False, pid)         # PROCESS_QUERY_LIMITED_INFORMATION
            if not poignee:
                return False
            code = ctypes.c_ulong()
            ok = noyau.GetExitCodeProcess(poignee, ctypes.byref(code))
            noyau.CloseHandle(poignee)
            return (not ok) or code.value == 259                     # 259 = STILL_ACTIVE
        os.kill(pid, 0)                                              # signal 0 : teste seulement l'existence
        return True
    except ProcessLookupError:
        return False
    except Exception:                                                # PermissionError, etc. : il existe ou on ne sait pas
        return True


class Verrou:
    """Verrou par création de dossier (atomique sur tous les systèmes). Utilisable avec `with`.

    Le dossier contient le numéro du processus propriétaire : un verrou dont le processus n'existe plus (arrêt brutal,
    kill) est repris tout de suite ; sinon, un verrou de plus de VERROU_PERIME secondes est repris."""

    def __init__(self, chemin):
        self.chemin = Path(chemin)

    def _proprietaire(self):
        try:
            return int((self.chemin / "pid").read_text(encoding="utf-8").strip())
        except (OSError, ValueError):
            return 0

    def __enter__(self):
        for _ in range(3):
            try:
                self.chemin.mkdir()
                (self.chemin / "pid").write_text(str(os.getpid()), encoding="utf-8")
                return self
            except FileExistsError:
                try:
                    age = time.time() - self.chemin.stat().st_mtime
                except OSError:
                    continue                                          # disparu entre-temps : on réessaie
                pid = self._proprietaire()
                if age > VERROU_PERIME or (pid and not processus_vivant(pid)):
                    shutil.rmtree(self.chemin, ignore_errors=True)       # verrou abandonné : repris
                    continue
                raise RuntimeError(f"une mise à jour tourne déjà (verrou {self.chemin}, processus {pid or '?'})")
        raise RuntimeError(f"verrou impossible à prendre ({self.chemin})")

    def __exit__(self, *exc):
        shutil.rmtree(self.chemin, ignore_errors=True)


def mise_a_jour(dossier, sortie, heures, ouvrir=_ouvrir_http, maintenant=None, calculer=True, conserver=None, api=True):
    """Télécharge, nettoie le dossier, puis calcule les données. Renvoie un dict de compteurs.

    `conserver` : heures de fichiers gardées dans le dossier (défaut : `heures`). Une première mise à jour courte
    (heures=3) avec conserver=24 ne supprime pas les fichiers de la fenêtre complète."""
    maintenant = maintenant or datetime.now(timezone.utc)
    dossier, sortie = Path(dossier), Path(sortie)
    dossier.mkdir(parents=True, exist_ok=True)
    resultat = {"present": 0, "telecharge": 0, "abandonne": 0, "absent": 0, "supprime": 0}
    with Verrou(dossier / ".verrou"):
        fichier_absents = dossier / "absents.txt"
        absents = lire_absents(fichier_absents)
        liste = horodatages(maintenant, heures)
        with ThreadPoolExecutor(max_workers=FILS) as pool:
            etats = list(pool.map(lambda h: telecharger(dossier, h, ouvrir, absents), liste))
        for h, etat in zip(liste, etats):
            resultat[etat] += 1
            if etat == "absent":
                absents.append(h)
        limite = horodatages(maintenant, max(conserver or heures, heures))[-1]
        for f in dossier.glob("*.export.CSV.zip"):
            if f.name[:14] < limite:
                f.unlink(missing_ok=True)
                resultat["supprime"] += 1
        # absents.txt : seuls les horodatages encore dans la fenêtre sont gardés
        fichier_absents.write_text("".join(a + "\n" for a in absents if a >= limite), encoding="utf-8")
        disponibles = len(list(dossier.glob("*.export.CSV.zip")))
        resultat["disponibles"] = disponibles
        if calculer and disponibles:
            import carte_donnees
            carte_donnees.main(dossier, sortie, heures)
        elif calculer:
            print("Aucun fichier disponible (réseau ?) : données précédentes conservées.", file=sys.stderr)
        if calculer and api:
            # Appel d'API (question à GDELT DOC) : un refus ou une panne n'empêche JAMAIS la mise à jour.
            # `api` peut être une fonction (tests) qui reçoit le dossier de sortie et renvoie le dictionnaire de l'appel.
            try:
                if callable(api):
                    presse = api(sortie)
                else:
                    import api_gdelt
                    presse = api_gdelt.mettre_a_jour(sortie)
                resultat["api"] = "ok" if presse["disponible"] else presse["raison"]
            except Exception as e:                                       # filet de sécurité : l'API est un plus
                resultat["api"] = f"erreur ({e})"
    return resultat


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--dossier", default="donnees", help="fichiers GDELT bruts (défaut : donnees)")
    p.add_argument("--sortie", default="data/app", help="dossier de conflits.json (défaut : data/app)")
    p.add_argument("--heures", type=int, default=int(os.environ.get("HEURES", "24")), help="fenêtre en heures (défaut : 24)")
    p.add_argument("--conserver", type=int, default=int(os.environ.get("CONSERVER", "0")) or None,
                   help="heures de fichiers conservées dans le dossier (défaut : la fenêtre)")
    a = p.parse_args(argv)
    try:
        r = mise_a_jour(a.dossier, a.sortie, a.heures, conserver=a.conserver)
    except RuntimeError as e:
        print(f"Arrêt : {e}", file=sys.stderr)
        return 1
    print(f"Fichiers : {r['telecharge']} téléchargés, {r['present']} déjà présents, {r['absent']} absents, "
          f"{r['abandonne']} abandonnés, {r['supprime']} supprimés ({r['disponibles']} disponibles)")
    if "api" in r:
        print(f"API GDELT DOC : {r['api']}")
    return 0 if r["disponibles"] else 2


if __name__ == "__main__":
    sys.exit(main())
