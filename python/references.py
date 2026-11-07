"""Évènements de référence ACLED et UCDP, lus UNIQUEMENT par leurs API (fragilités 3.3 et 8 de reprise/qualite/FRAGILITES.md).

Utilisation : python3 python/references.py AAAA-MM-JJ AAAA-MM-JJ [SORTIE.json]

Les deux API demandent un identifiant (vérifié le 06/11/2026 : UCDP répond « API token required », ACLED
« authentication required »). Les identifiants sont lus dans l'environnement, jamais écrits dans le code ni commités :

  UCDP_TOKEN             jeton d'accès UCDP (à demander à l'UCDP), envoyé dans l'en-tête x-ucdp-access-token
  UCDP_VERSION           version du jeu « GED candidate » (mensuel), par exemple 26.0.10 ; à vérifier sur le site UCDP
  ACLED_EMAIL            adresse du compte ACLED
  ACLED_PASSWORD         mot de passe du compte ACLED (jeton OAuth demandé à chaque lancement)

Sans identifiant, la source est ignorée avec un message, et la carte fonctionne sans statut `confirme`.
Sortie : une liste JSON de dict(source, id, date 'AAAA-MM-JJ', lat, lon, pays, acteurs, morts).
Licence ACLED : citer la source, ne pas redistribuer les données brutes (le fichier de sortie va dans data/, non versionné).
"""
import json
import os
import sys
import urllib.parse
import urllib.request
from pathlib import Path

URL_UCDP = "https://ucdpapi.pcr.uu.se/api/gedevents/{version}"
URL_ACLED_JETON = "https://acleddata.com/oauth/token"
URL_ACLED = "https://acleddata.com/api/acled/read"
DELAI = 60
PAGE = 1000


def _get_json(url, entetes=None, donnees=None):
    req = urllib.request.Request(url, data=donnees, headers={"User-Agent": "carte-des-conflits/0.1", **(entetes or {})})
    with urllib.request.urlopen(req, timeout=DELAI) as r:
        return json.loads(r.read().decode("utf-8"))


def ucdp(debut, fin, jeton=None, version=None, lire=_get_json):
    """Évènements UCDP GED (candidate) entre deux dates incluses. Renvoie [] sans jeton."""
    jeton = jeton or os.environ.get("UCDP_TOKEN")
    version = version or os.environ.get("UCDP_VERSION")
    if not jeton or not version:
        print("UCDP ignoré : UCDP_TOKEN ou UCDP_VERSION absent de l'environnement", file=sys.stderr)
        return []
    sortie, page = [], 0
    while True:
        params = urllib.parse.urlencode({"pagesize": PAGE, "page": page, "StartDate": debut, "EndDate": fin})
        rep = lire(URL_UCDP.format(version=version) + "?" + params, {"x-ucdp-access-token": jeton})
        for r in rep.get("Result", []):
            sortie.append({"source": "ucdp", "id": str(r.get("id", "")), "date": str(r.get("date_start", ""))[:10],
                           "lat": r.get("latitude"), "lon": r.get("longitude"), "pays": r.get("country", ""),
                           "acteurs": f"{r.get('side_a', '')} / {r.get('side_b', '')}", "morts": r.get("best", "")})
        page += 1
        if page >= int(rep.get("TotalPages", 0) or 0):
            return sortie


def acled(debut, fin, email=None, mot_de_passe=None, lire=_get_json):
    """Évènements ACLED entre deux dates incluses. Renvoie [] sans identifiants."""
    email = email or os.environ.get("ACLED_EMAIL")
    mot_de_passe = mot_de_passe or os.environ.get("ACLED_PASSWORD")
    if not email or not mot_de_passe:
        print("ACLED ignoré : ACLED_EMAIL ou ACLED_PASSWORD absent de l'environnement", file=sys.stderr)
        return []
    corps = urllib.parse.urlencode({"username": email, "password": mot_de_passe, "grant_type": "password",
                                    "client_id": "acled"}).encode()
    jeton = lire(URL_ACLED_JETON, {"Content-Type": "application/x-www-form-urlencoded"}, corps)["access_token"]
    sortie, page = [], 1
    while True:
        params = urllib.parse.urlencode({"_format": "json", "event_date": f"{debut}|{fin}",
                                         "event_date_where": "BETWEEN", "limit": PAGE, "page": page})
        rep = lire(URL_ACLED + "?" + params, {"Authorization": f"Bearer {jeton}"})
        lignes = rep.get("data", [])
        for r in lignes:
            sortie.append({"source": "acled", "id": str(r.get("event_id_cnty", "")), "date": str(r.get("event_date", ""))[:10],
                           "lat": r.get("latitude"), "lon": r.get("longitude"), "pays": r.get("country", ""),
                           "acteurs": f"{r.get('actor1', '')} / {r.get('actor2', '')}", "morts": r.get("fatalities", "")})
        if len(lignes) < PAGE:
            return sortie
        page += 1


def toutes(debut, fin):
    """ACLED et UCDP réunis ; une source en échec (réseau, identifiant refusé) est ignorée avec un message."""
    sortie = []
    for nom, f in (("UCDP", ucdp), ("ACLED", acled)):
        try:
            sortie += f(debut, fin)
        except (OSError, ValueError, KeyError) as erreur:
            print(f"{nom} en échec : {erreur}", file=sys.stderr)
    return sortie


if __name__ == "__main__":
    debut, fin = sys.argv[1], sys.argv[2]
    chemin = Path(sys.argv[3]) if len(sys.argv) > 3 else Path("data/references.json")
    refs = toutes(debut, fin)
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(json.dumps(refs, ensure_ascii=False), encoding="utf-8")
    print(f"{len(refs)} évènements de référence -> {chemin}")
