"""Appel à l'API publique de GDELT (DOC 2.0) : « que dit la presse sur les conflits armés en ce moment ? »

  python3 python/api_gdelt.py [SORTIE_DOSSIER]        # écrit presse.json (défaut : data/app)

C'est le vrai appel d'API REST du projet : on envoie une QUESTION à un service distant et il répond en JSON, à la
différence des fichiers GDELT téléchargés par python/mise_a_jour.py. La question : les articles récents (24 h) portant
le thème « conflit armé » (`theme:ARMEDCONFLICT`) dans la presse anglophone. La réponse alimente le panneau « Dans la
presse » de la page : nombre d'articles, principaux sites et pays, derniers titres.

Bon usage de l'API (https://api.gdeltproject.org/api/v2/doc/doc) :
  - aucune clé ; GDELT demande **une requête toutes les 5 secondes au plus** : ce module en fait UNE par mise à jour
    (toutes les 15 minutes) et attend au moins 5 s entre deux appels du même processus ;
  - le programme s'identifie honnêtement (en-tête User-Agent « carte-des-conflits ») ;
  - un refus (code 429, réponse en texte au lieu de JSON, réseau coupé) n'est PAS un échec de la mise à jour : la page
    garde la dernière réponse connue, ou affiche que le service est indisponible. Aucune nouvelle tentative immédiate.
Les titres reçus viennent d'un tiers : la page les affiche avec `textContent` et ne crée un lien que pour http(s).
Variable d'environnement : API_GDELT=0 désactive l'appel (tests, déploiement hors ligne).
"""
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

URL = os.environ.get("GDELT_API_URL", "https://api.gdeltproject.org/api/v2/doc/doc")
REQUETE = "theme:ARMEDCONFLICT sourcelang:english"
DUREE = "24h"
MAXIMUM = 250                       # plafond de l'API pour le mode « liste d'articles »
INTERVALLE_MIN = 5.0                # secondes entre deux appels (consigne de GDELT)
DELAI = 30
AGENT = "carte-des-conflits/0.1 (projet etudiant de deploiement)"
_dernier_appel = 0.0


class ApiIndisponible(Exception):
    """Le service n'a pas répondu utilement (limite de débit, réseau, réponse inattendue)."""


def adresse(requete=REQUETE, duree=DUREE, maximum=MAXIMUM):
    params = {"query": requete, "mode": "artlist", "maxrecords": maximum, "timespan": duree, "format": "json",
              "sort": "datedesc"}
    return URL + "?" + urllib.parse.urlencode(params)


def _ouvrir_http(url):
    req = urllib.request.Request(url, headers={"User-Agent": AGENT, "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=DELAI) as r:
            return r.read()
    except urllib.error.HTTPError as e:
        if e.code == 429:
            raise ApiIndisponible("limite de débit atteinte (code 429)") from e
        raise ApiIndisponible(f"erreur HTTP {e.code}") from e
    except (urllib.error.URLError, OSError, TimeoutError) as e:
        raise ApiIndisponible(f"réseau indisponible ({e})") from e


def _attendre():
    """Garantit au moins INTERVALLE_MIN secondes depuis le dernier appel de ce processus."""
    global _dernier_appel
    reste = INTERVALLE_MIN - (time.monotonic() - _dernier_appel)
    if _dernier_appel and reste > 0:
        time.sleep(reste)
    _dernier_appel = time.monotonic()


def interroger(requete=REQUETE, duree=DUREE, maximum=MAXIMUM, ouvrir=_ouvrir_http, attendre=_attendre):
    """Liste des articles renvoyés (dicts), ou ApiIndisponible."""
    attendre()
    brut = ouvrir(adresse(requete, duree, maximum))
    try:
        donnees = json.loads(brut.decode("utf-8", "replace"))
    except ValueError as e:
        # Quand la limite est dépassée, GDELT répond par une phrase en texte, pas en JSON
        raise ApiIndisponible("réponse qui n'est pas du JSON (probablement une limite de débit)") from e
    if donnees == {} or donnees is None:
        return []                                                    # aucune correspondance
    articles = donnees.get("articles") if isinstance(donnees, dict) else None
    if not isinstance(articles, list):
        raise ApiIndisponible("réponse inattendue (pas de liste « articles »)")
    return [a for a in articles if isinstance(a, dict)]


def _lien_sur(url):
    u = str(url or "")
    return u if u.lower().startswith(("http://", "https://")) else ""


def resumer(articles, maximum=MAXIMUM, recents=5):
    """Chiffres et titres à afficher, à partir de la liste d'articles de l'API."""
    domaines = Counter(str(a.get("domain", "")) for a in articles if a.get("domain"))
    pays = Counter(str(a.get("sourcecountry", "")) for a in articles if a.get("sourcecountry"))
    derniers = []
    for a in sorted(articles, key=lambda x: str(x.get("seendate", "")), reverse=True)[:recents]:
        derniers.append({"titre": str(a.get("title", ""))[:200], "domaine": str(a.get("domain", "")),
                         "date": str(a.get("seendate", "")), "url": _lien_sur(a.get("url"))})
    return {"articles": len(articles), "plafonne": len(articles) >= maximum,
            "domaines": domaines.most_common(5), "pays": pays.most_common(5), "recents": derniers}


def presse(requete=REQUETE, duree=DUREE, ouvrir=_ouvrir_http, attendre=_attendre, maintenant=None):
    """Dictionnaire écrit dans presse.json. Ne lève jamais d'exception : `disponible` dit si l'appel a réussi."""
    maintenant = maintenant or datetime.now(timezone.utc)
    base = {"requete": requete, "duree": duree, "interroge_a": maintenant.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "source": "API GDELT DOC 2.0"}
    try:
        return {**base, "disponible": True, "raison": "", **resumer(interroger(requete, duree, MAXIMUM, ouvrir, attendre))}
    except ApiIndisponible as e:
        return {**base, "disponible": False, "raison": str(e)}


def mettre_a_jour(sortie, ouvrir=_ouvrir_http, attendre=_attendre, maintenant=None):
    """Écrit presse.json dans `sortie`. Si l'appel échoue, la dernière réponse réussie est conservée.

    Renvoie le dictionnaire de l'appel (disponible vrai ou faux). Désactivé si API_GDELT=0."""
    if os.environ.get("API_GDELT", "1") == "0":
        return {"disponible": False, "raison": "désactivé (API_GDELT=0)"}
    sortie = Path(sortie)
    sortie.mkdir(parents=True, exist_ok=True)
    fichier = sortie / "presse.json"
    resultat = presse(ouvrir=ouvrir, attendre=attendre, maintenant=maintenant)
    if not resultat["disponible"] and fichier.exists():
        try:
            ancien = json.loads(fichier.read_text(encoding="utf-8"))
            if ancien.get("disponible"):
                return resultat                                      # on garde la dernière bonne réponse
        except (OSError, ValueError):
            pass
    tmp = fichier.with_suffix(".tmp")
    tmp.write_text(json.dumps(resultat, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    os.replace(tmp, fichier)
    return resultat


if __name__ == "__main__":
    r = mettre_a_jour(sys.argv[1] if len(sys.argv) > 1 else "data/app")
    if r["disponible"]:
        print(f"API GDELT : {r['articles']} articles sur « {REQUETE} » ({DUREE})")
    else:
        print(f"API GDELT indisponible : {r['raison']}", file=sys.stderr)
        sys.exit(2)
