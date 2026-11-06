"""Regroupe les évènements retenus en foyers de conflit et les résume, pour une carte synthétique.

Utilisation :
    python3 python/synthese.py DOSSIER_ZIP data/synthese/foyers.csv [--llm]

Étapes :
1. nettoyage (regles.nettoyer) et score de chaque évènement ; seuls ceux au-dessus du seuil
   d'affichage (regles.SEUIL_CORROBORE) sont gardés ;
2. regroupement par région (pays + ADM1) : un foyer = une région ;
3. un foyer est un « conflit récurrent » s'il revient au moins JOURS_MIN jours, dans au moins
   ARTICLES_MIN articles différents, et si sa zone est active (combats nets au moins
   regles.SEUIL_ZONE_ACTIVE des jours) ; sinon c'est un « signal isolé ». Sans la condition de zone,
   Toronto, Londres ou Sydney, très présentes dans la presse, passaient pour des conflits ;
4. résumé : avec --llm, les titres des articles sont envoyés à un modèle local Ollama
   (gratuit, rien ne sort de l'ordinateur) ; sans --llm ou si Ollama est absent, le résumé
   est la liste des titres les plus fréquents.

Les titres viennent de l'adresse des articles (pas de téléchargement des pages) : c'est rapide,
gratuit et ne pose pas de problème de droits ni de murs payants.
"""
import csv
import json
import os
import re
import sys
import time
import urllib.request
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import urlparse

sys.path.insert(0, str(Path(__file__).parent))
import regles as R                       # noqa: E402
import validation as V                   # noqa: E402
from lecture import lire                 # noqa: E402
from titres import titre_url             # noqa: E402

JOURS_MIN = 3          # jours distincts pour parler de conflit récurrent
ARTICLES_MIN = 5       # articles distincts pour parler de conflit récurrent
TITRES_MAX = 15        # titres envoyés au modèle par foyer
OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://localhost:11434/api/generate")
OLLAMA_MODELE = os.environ.get("OLLAMA_MODELE", "llama3.2")
LLM_DUREE_MAX = int(os.environ.get("LLM_DUREE_MAX", "600"))   # secondes pour l'ensemble des résumés (fragilité 6)
LLM_ECHECS_MAX = 2                                            # échecs consécutifs avant d'abandonner le modèle
PAS_DE_CONFLIT = "pas de conflit armé identifié"


def resumer_llm(lieu, titres):
    """Résumé en une phrase par Ollama. Renvoie None si Ollama ne répond pas."""
    consigne = ("Voici des titres d'articles de presse sur des évènements violents situés en "
                f"{lieu}. Résume en une ou deux phrases, en français, le conflit qu'ils décrivent "
                "(qui s'oppose à qui, et ce qui se passe). Si les titres ne décrivent pas un "
                "conflit armé, réponds seulement : « Pas de conflit armé identifié ».\n\n"
                + "\n".join(f"- {t}" for t in titres))
    corps = json.dumps({"model": OLLAMA_MODELE, "prompt": consigne, "stream": False}).encode()
    try:
        req = urllib.request.Request(OLLAMA_URL, data=corps, headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=120) as r:
            return json.loads(r.read())["response"].strip()
    except (OSError, ValueError, KeyError):
        return None


def foyers(dossier):
    """Renvoie la liste des foyers (dictionnaires), du plus couvert au moins couvert."""
    _, _, cand = lire(dossier)
    propres = [x for x in (R.nettoyer(e) for _, e in cand) if x]

    # Persistance des zones, comme dans le score
    jours = {e["DATEADDED"][:8] for e in propres}
    zones = defaultdict(set)
    for e in propres:
        if R.compte_pour_zone(e):
            zones[R.cle_zone(e)].add(e["DATEADDED"][:8])
    part = R.parts_zone(zones, jours)

    statuts = V.statuts(propres)
    groupes = defaultdict(list)
    for e in propres:
        s = R.score(e, part.get(R.cle_zone(e), 0))[0]
        if s >= R.SEUIL_AFFICHAGE:
            groupes[R.cle_zone(e)].append((s, e))

    resultat = []
    for cle, evts in groupes.items():
        es = [e for _, e in evts]
        urls = {e["SOURCEURL"] for e in es}
        jours_f = sorted({e["DATEADDED"][:8] for e in es})
        # Nom du foyer : lieu le plus fréquent parmi les COMBATS NETS du foyer s'il y en a (fragilité 6 : avant, une
        # capitale où l'on commente la guerre donnait son nom au foyer)
        combats = [e for e in es if R.compte_pour_zone(e)] or es
        lieux = Counter((e["ActionGeo_Lat"], e["ActionGeo_Long"], e["ActionGeo_FullName"]) for e in combats)
        (lat, lon, nom), _ = lieux.most_common(1)[0]
        urls_combat = {e["SOURCEURL"] for e in es if R.compte_pour_zone(e)}
        urls_corrobore = {e["SOURCEURL"] for e in es if statuts[e["GlobalEventID"]]["statut"] == "corrobore"}
        faits = sorted(e["Day"] for e in es if e["Day"])
        titres = [t for t, _ in Counter(filter(None, (titre_url(u) for u in urls))).most_common(TITRES_MAX)]
        recurrent = len(jours_f) >= JOURS_MIN and len(urls) >= ARTICLES_MIN and part.get(cle, 0) >= R.SEUIL_ZONE_ACTIVE
        resultat.append({
            "zone": cle, "pays": es[0]["ActionGeo_CountryCode"], "lieu": nom, "lat": lat, "lon": lon,
            "evenements": len(es), "articles": len(urls), "jours": len(jours_f),
            "premier_jour": jours_f[0], "dernier_jour": jours_f[-1],
            "score_moyen": round(sum(s for s, _ in evts) / len(evts), 1),
            "codes": " ".join(c for c, _ in Counter(e["EventCode"] for e in es).most_common(3)),
            "relocalises": sum(1 for e in es if e.get("lieu_corrige")),
            "deplacement_refuse": sum(1 for e in es if e.get("lieu_motif", "").startswith("refus")),
            "zone_active": round(part.get(cle, 0), 2),
            "niveau": "pays" if len(cle) == 2 else "region",
            "articles_combat": len(urls_combat), "part_combat": round(len(urls_combat) / len(urls), 2),
            "articles_corrobores": len(urls_corrobore),
            "premier_fait": faits[0] if faits else "", "dernier_fait": faits[-1] if faits else "",
            "type": "conflit_recurrent" if recurrent else "signal_isole",
            "titres": titres,
        })
    # Foyer « pays entier » (région inconnue) alors qu'une région du même pays est déjà un conflit récurrent : doublon
    regions_rec = {f["pays"] for f in resultat if f["niveau"] == "region" and f["type"] == "conflit_recurrent"}
    for f in resultat:
        f["doublon_pays"] = f["niveau"] == "pays" and f["pays"] in regions_rec
    return sorted(resultat, key=lambda f: (-f["articles"], f["zone"]))


def resumer(liste, avec_llm, appel=None, horloge=time.monotonic):
    """Remplit `resume` (et `llm_pas_de_conflit`) de chaque foyer.

    Fragilité 6 : un échec ponctuel du modèle n'arrête plus tous les résumés (abandon après LLM_ECHECS_MAX échecs
    consécutifs), la durée totale est bornée (LLM_DUREE_MAX), et la réponse « Pas de conflit armé identifié » est
    enregistrée dans une colonne à part, pour que la carte puisse masquer le foyer."""
    appel = appel or resumer_llm
    debut, echecs = horloge(), 0
    for f in liste:
        f["resume"], f["llm_pas_de_conflit"] = "", False
        if (avec_llm and f["type"] == "conflit_recurrent" and echecs < LLM_ECHECS_MAX
                and horloge() - debut < LLM_DUREE_MAX):
            r = appel(f["lieu"], f["titres"])
            echecs = 0 if r is not None else echecs + 1
            if r:
                f["resume"] = r
                f["llm_pas_de_conflit"] = PAS_DE_CONFLIT in r.lower()
        if not f["resume"]:
            f["resume"] = " ; ".join(f["titres"][:3]) or "(pas de titre lisible dans les adresses)"
    if avec_llm and echecs >= LLM_ECHECS_MAX:
        print(f"Ollama ne répond pas ({OLLAMA_URL}) : résumés restants remplacés par les titres principaux.")
    return liste


def main():
    dossier, sortie = sys.argv[1], Path(sys.argv[2])
    avec_llm = "--llm" in sys.argv
    liste = foyers(dossier)
    resumer(liste, avec_llm)

    sortie.parent.mkdir(parents=True, exist_ok=True)
    champs = ["zone", "pays", "lieu", "lat", "lon", "type", "niveau", "doublon_pays", "zone_active", "evenements",
              "articles", "articles_combat", "part_combat", "articles_corrobores", "jours", "premier_jour", "dernier_jour",
              "premier_fait", "dernier_fait", "score_moyen", "codes", "relocalises", "deplacement_refuse",
              "llm_pas_de_conflit", "resume"]
    with open(sortie, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=champs, extrasaction="ignore")
        w.writeheader()
        w.writerows(liste)
    n_rec = sum(1 for f in liste if f["type"] == "conflit_recurrent")
    print(f"{len(liste)} foyers, dont {n_rec} conflits récurrents -> {sortie}")


if __name__ == "__main__":
    main()
