"""Historique persisté des jours de combat par zone (fragilité 3.1 de reprise/qualite/FRAGILITES.md).

Un lot de 15 minutes ne contient qu'un jour : sans mémoire des lots précédents, regles.parts_zone ne peut pas savoir
qu'une zone est en guerre depuis des semaines. Ce module garde, dans un fichier JSON, pour chaque zone, les jours
(AAAAMMJJ) où elle a eu au moins un combat net (regles.compte_pour_zone), sur JOURS_CONSERVES jours glissants.

  hist = charger(chemin)
  hist = ajouter(hist, zone_jours)          # jours du lot qu'on vient de lire
  part = regles.parts_zone(zone_jours, jours_du_lot, historique=hist)
  enregistrer(hist, chemin)

L'écriture passe par un fichier temporaire renommé : un arrêt brutal ne laisse pas un JSON à moitié écrit.
"""
import json
import os
from datetime import date, timedelta
from pathlib import Path

JOURS_CONSERVES = 30          # cible du cahier des charges ; la fenêtre du score reste regles.JOURS_FENETRE_ZONE


def charger(chemin):
    """{zone: set(jours)} ; vide si le fichier n'existe pas ou est illisible (on repart de zéro, sans planter)."""
    try:
        donnees = json.loads(Path(chemin).read_text(encoding="utf-8"))
        return {z: set(j) for z, j in donnees.get("zones", {}).items()}
    except (OSError, ValueError, AttributeError):
        return {}


def _jour(j):
    return date(int(j[:4]), int(j[4:6]), int(j[6:8]))


def ajouter(historique, zone_jours, jours_conserves=JOURS_CONSERVES):
    """Fusionne les jours du lot et retire ceux qui sortent de la fenêtre (comptée depuis le jour le plus récent)."""
    fusion = {z: set(j) for z, j in historique.items()}
    for z, jours in zone_jours.items():
        fusion.setdefault(z, set()).update(jours)
    tous = [j for js in fusion.values() for j in js]
    if not tous:
        return {}
    limite = (_jour(max(tous)) - timedelta(days=jours_conserves - 1)).strftime("%Y%m%d")
    return {z: {j for j in js if j >= limite} for z, js in fusion.items() if any(j >= limite for j in js)}


def enregistrer(historique, chemin):
    chemin = Path(chemin)
    chemin.parent.mkdir(parents=True, exist_ok=True)
    tmp = chemin.with_suffix(chemin.suffix + ".tmp")
    tmp.write_text(json.dumps({"jours_conserves": JOURS_CONSERVES,
                               "zones": {z: sorted(j) for z, j in sorted(historique.items())}}), encoding="utf-8")
    os.replace(tmp, chemin)
