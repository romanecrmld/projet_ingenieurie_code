"""Titre lisible tiré de l'adresse d'un article (bibliothèque partagée : synthese.py, carte_donnees.py)."""
import re
from urllib.parse import urlparse


def titre_url(url):
    """Titre lisible tiré de l'adresse (segment du chemin qui contient le plus de mots), ou None."""
    segments = [s for s in urlparse(url).path.split("/") if s]
    if not segments:
        return None
    seg = max(segments, key=lambda s: s.count("-") + s.count("_"))
    seg = re.sub(r"\.(html?|php|aspx?|cms|shtml)$", "", seg)
    seg = re.sub(r"(^|[-_])[0-9a-f]{6,}($|[-_])|(^|[-_])\d{4,}($|[-_])", " ", seg)   # identifiants
    titre = re.sub(r"[-_]+", " ", seg).strip()
    return titre if len(titre.split()) >= 3 else None
