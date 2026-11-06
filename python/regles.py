"""Règles de nettoyage et score de pertinence des événements GDELT (voir docs/info_var.md).

Les poids et seuils sont regroupés ici pour être réglés sans toucher au reste du code.
Chaque fonction prend un événement sous forme de dictionnaire (noms de gdelt_schema.py).
"""
import math

# --- Codes CAMEO -------------------------------------------------------------
FAMILLES_CANDIDATES = {"18", "19", "20"}
CODES_CONFLIT = {"183", "1831", "1832", "1833", "184", "191", "192", "194", "195", "196",
                 "20", "200", "201", "202", "203", "204", "2041", "2042"}
CODES_AMBIGUS = {"19", "190", "193"}          # gardés, score réduit
# Tout le reste de la famille 18 (180-182, 185, 186…) est retiré : fait divers ou trop ambigu.

# --- Types d'acteurs ---------------------------------------------------------
ACTEURS_ARMES = {"MIL", "REB", "INS", "SEP", "UAF", "IMG"}
ACTEURS_ETAT = {"GOV", "SPY", "OPP", "PKO"}
ACTEURS_FAIT_DIVERS = {"COP", "CRM", "CVL"}

# --- Poids du score (total 100) et seuils -------------------------------------
POIDS = {"acteurs": 30, "action": 20, "couverture": 20, "importance": 10, "lieu": 10, "zone": 10}
MALUS_ANCIENNETE = 15
JOURS_ANCIENNETE = 7
SEUIL_ZONE_ACTIVE = 0.3          # part des jours avec événements armés au-delà de laquelle la zone est active
# Seuils du SCORE DE PERTINENCE (fragilité 3.3, 06/11/2026) : ils ne disent rien de la vérification de l'évènement.
# Le statut de validation (non_verifie / corrobore / confirme) est calculé à part, dans python/validation.py,
# selon la définition du cahier des charges (3 sources indépendantes en 48 h ; correspondance ACLED ou UCDP).
# 50 -> 60 le 06/11/2026 (python/recalibrer.py, reprise/SCORE.md) : au seuil 50, précision pondérée 20-22 % sur les
# deux échantillons de validation ; au seuil 60 avec « pays » à 0,4 : 45 % [24-67] sur l'échantillon de test.
SEUIL_AFFICHAGE = 60
SEUIL_CANDIDAT = 50
SEUIL_CORROBORE = SEUIL_AFFICHAGE     # anciens noms, gardés pour les scripts de mesure : ce ne sont PAS des statuts
SEUIL_NON_VERIFIE = SEUIL_CANDIDAT
# Lieu : 4 ville hors US, 5 région hors US, 1 centre d'un pays, 2 et 3 = états et villes des États-Unis.
# Analyse du 03/11/2026 : les évènements situés aux États-Unis sont à 43 % des faits divers (8 % de conflits).
PRECISION_LIEU = {"4": 1.0, "5": 0.6, "1": 0.5, "2": 0.0, "3": 0.0}
# IsRootEvent ne distingue pas les conflits (analyse du 03/11/2026) : composante neutre
# en attendant la confiance d'extraction de la table Mentions.
IMPORTANCE_NEUTRE = 0.5


def types_acteurs(e):
    """Ensemble des codes de type des deux acteurs (3 types chacun)."""
    return {e[f"Actor{a}Type{t}Code"] for a in (1, 2) for t in (1, 2, 3)} - {""}


def groupe_connu(e):
    return bool(e["Actor1KnownGroupCode"] or e["Actor2KnownGroupCode"])


def categorie_acteurs(e):
    """Catégorie des acteurs, de la plus à la moins liée à un conflit armé :

    'arme'        : armée, rebelles, insurgés, milices… ;
    'pays'        : deux acteurs de pays différents, sans type (ex. RUSSIA contre UKRAINE) ;
    'etat'        : gouvernement, renseignement, opposition, casques bleus, groupe connu ;
    'autre'       : autres rôles non armés (presse, justice, entreprises, éducation…) ;
    'fait_divers' : seulement police, criminels ou civils ;
    'vide'        : aucun acteur identifié.
    """
    types = types_acteurs(e)
    if types & ACTEURS_ARMES:
        return "arme"
    p1, p2 = e["Actor1CountryCode"], e["Actor2CountryCode"]
    if p1 and p2 and p1 != p2 and not types:
        return "pays"
    if types & ACTEURS_ETAT or groupe_connu(e):
        return "etat"
    if types and types <= ACTEURS_FAIT_DIVERS:
        return "fait_divers"
    if types:
        return "autre"
    return "vide"


# « pays » 0,7 -> 0,4 le 06/11/2026 (fragilité 3.4 : différends commerciaux ou diplomatiques entre deux pays) : retenu
# par python/recalibrer.py sur l'échantillon de réglage, mesuré une fois sur l'échantillon de test (reprise/SCORE.md).
SCORE_ACTEURS = {"arme": 1.0, "pays": 0.4, "etat": 0.5, "autre": 0.2, "fait_divers": 0.0, "vide": 0.0}


def est_candidat(e):
    """Événement de conflit localisé (avant tout nettoyage)."""
    return e["EventRootCode"] in FAMILLES_CANDIDATES and e["ActionGeo_Lat"] != ""


def passe_filtre_strict(e):
    """Retire les faits divers évidents : famille 18, sauf attentats (183x), boucliers humains (184)
    et agressions commises par ou contre un acteur armé (calibrage du 03/11/2026 : une frappe de
    l'armée birmane était codée 182 « agression physique »)."""
    if e["EventCode"] in CODES_CONFLIT or e["EventCode"] in CODES_AMBIGUS:
        return True
    return e["EventRootCode"] == "18" and categorie_acteurs(e) == "arme"


def cle_zone(e):
    """Région de l'évènement (ADM1), ou pays si la région est inconnue."""
    return e["ActionGeo_ADM1Code"] or e["ActionGeo_CountryCode"]


def compte_pour_zone(e):
    """Vrai si l'évènement sert à mesurer la persistance d'une zone de conflit.

    On ne retient que des combats nets : acteur armé avec un code de conflit ou 190, ou deux pays
    avec un code de conflit (pas 190) ; lieu précis (ville ou région) et hors États-Unis. Sinon Washington ou New York, où se tiennent
    les déclarations sur les guerres, apparaissent comme des « zones actives ».
    """
    cat = categorie_acteurs(e)
    code_ok = (cat == "arme" and (e["EventCode"] in CODES_CONFLIT or e["EventCode"] == "190")) or \
              (cat == "pays" and e["EventCode"] in CODES_CONFLIT)
    # Deux pays avec le code vague 190 ne suffisent pas (04/11/2026) : le différend commercial
    # Canada / États-Unis faisait de Toronto une « zone active ».
    return code_ok and e["ActionGeo_CountryCode"] != "US" and e["ActionGeo_Type"] in ("4", "5")


JOURS_FENETRE_ZONE = 9           # fenêtre FIXE de la persistance des zones (jours), indépendante du lot analysé
ZONE_FENETRE_FIXE = True         # coupé = ancien calcul (jours du lot analysé au dénominateur), pour les mesures


def parts_zone(zone_jours, jours_corpus, historique=None):
    """Part des jours de la fenêtre où chaque zone a eu un combat net (point 3.1 de reprise/FRAGILITES.md).

    zone_jours   : {zone: ensemble de jours 'AAAAMMJJ'} tiré du lot analysé (voir compte_pour_zone)
    jours_corpus : jours 'AAAAMMJJ' présents dans le lot analysé (sert à trouver le dernier jour)
    historique   : {zone: ensemble de jours} déjà connus (lots précédents) ; fusionné au lot

    Fenêtre fixe : les JOURS_FENETRE_ZONE derniers jours, dénominateur constant. Le score d'un même évènement
    ne dépend donc plus de la taille du lot : un lot de 15 minutes (un seul jour) donne au mieux 1/9, et non 1.
    Sans historique, un lot court ne peut pas déclarer une zone « active » : l'historique manque, ce que le score
    ne peut pas deviner. Avec ZONE_FENETRE_FIXE coupé : ancien calcul (dénominateur = jours du lot).
    """
    if not ZONE_FENETRE_FIXE:
        return {k: len(v) / max(len(jours_corpus), 1) for k, v in zone_jours.items()}
    from datetime import date, timedelta
    tous = set(jours_corpus)
    for v in zone_jours.values():
        tous |= set(v)
    if not tous:
        return {}
    d = max(tous)
    debut = (date(int(d[:4]), int(d[4:6]), int(d[6:8])) - timedelta(days=JOURS_FENETRE_ZONE - 1)).strftime("%Y%m%d")
    zones = {}
    for k in set(zone_jours) | set(historique or {}):
        jours = set(zone_jours.get(k, ())) | set((historique or {}).get(k, ()))
        zones[k] = sum(1 for j in jours if debut <= j <= d) / JOURS_FENETRE_ZONE
    return zones


def ecart_jours(e):
    """Jours entre la date supposée des faits et la détection (None si date invalide)."""
    try:
        from datetime import date
        d = e["Day"]; a = e["DATEADDED"]
        return (date(int(a[:4]), int(a[4:6]), int(a[6:8])) - date(int(d[:4]), int(d[4:6]), int(d[6:8]))).days
    except (ValueError, KeyError):
        return None


def score(e, part_zone=0.0):
    """Score de pertinence sur 100, et détail par composante.

    part_zone : part des jours de la fenêtre où la région (ADM1) a eu un événement armé (0 à 1).
    """
    cat = categorie_acteurs(e)
    c = {
        "acteurs": SCORE_ACTEURS[cat],
        "action": 1.0 if e["EventCode"] in CODES_CONFLIT else 0.5 if e["EventCode"] in CODES_AMBIGUS else 0.0,
        "couverture": min(math.log1p(int(e["NumArticles"] or 0)) / math.log(11), 1.0),
        "importance": IMPORTANCE_NEUTRE,
        "lieu": PRECISION_LIEU.get(e["ActionGeo_Type"], 0.0),
        "zone": min(part_zone, 1.0),
    }
    total = sum(POIDS[k] * v for k, v in c.items())
    ecart = ecart_jours(e)
    if ecart is not None and ecart > JOURS_ANCIENNETE and part_zone < SEUIL_ZONE_ACTIVE:
        total -= MALUS_ANCIENNETE
    return round(total, 1), c


def pertinence(total):
    """Classe de pertinence d'après le score : 'pertinent' (affiché), 'a_verifier' ou 'rejete'.

    Avant le 06/11/2026, cette fonction s'appelait statut() et renvoyait 'corrobore' / 'non_verifie' : un évènement à
    une seule source pouvait être « corroboré » (fragilité 3.3). Le statut de validation est dans validation.py."""
    if total >= SEUIL_AFFICHAGE:
        return "pertinent"
    if total >= SEUIL_CANDIDAT:
        return "a_verifier"
    return "rejete"


# =============================================================================
# Filtres sur la source et le titre (04/11/2026)
# =============================================================================
import csv as _csv
import re as _re
from pathlib import Path as _Path
from urllib.parse import urlparse as _urlparse

# Blogs, tribunes et pages de liste : ce ne sont pas des comptes rendus de faits.
# Les « live-blogs » des médias (fils en direct sur Gaza, l'Ukraine…) sont gardés : ce sont des faits.
PLATEFORMES_BLOG = _re.compile(r"(^|\.)(blogspot|wordpress|substack|medium|tumblr|livejournal|over-blog)\.")
# « /category/ » n'est pas retenu : certains médias y rangent leurs articles (ex. /category/world/).
CHEMINS_BLOG = _re.compile(r"/(blogs?|columns?|columnists?|commentary|editorials?|op-?eds?|tag|tags)/")
LIVE_BLOG = _re.compile(r"live-?blog|liveblog")

# Faits divers et criminalité locale, repérés dans le titre (adresse de l'article).
MOTS_CRIME_ANCIEN = _re.compile(
    r"(plead|guilty|sexual|sex-|rape|porn|abus|murder|homicide|stabb|robber|burglar|theft|stolen|"
    r"arrest|charged|sentenc|jail|prison|inmate|court|trial|jury|lawsuit|suspect|manhunt|"
    r"police-say|sheriff|deputy|gang|cartel|narco|drug|traffick|smuggl|kidnap|domestic|"
    r"suffocat|strangl|carjack|shooting-suspect|crash|accident|overturn|obituar)")
# Mots qui signalent un conflit armé : s'ils sont présents, le filtre précédent ne s'applique pas.
# Ancienne version par FRAGMENTS (« coup » trouvait « couple », « isis » « crisis », « war » « award ») ; gardée pour
# les mesures. La version utilisée est MOTS_CONFLIT_ENTIERS ci-dessous (point 2.2 de reprise/FRAGILITES.md).
MOTS_CONFLIT_ARME = _re.compile(
    r"(war|military|army|troops|soldier|airstrike|air-strike|missile|drone|rebel|militant|insurg|"
    r"jihad|terror|ceasefire|cease-fire|shelling|bomb|idf|hamas|hezbollah|houthi|isis|iswap|boko|"
    r"al-shabaab|rsf|junta|militia|invasion|frontline|offensive|occupied|occupation|gaza|ukrain|"
    r"genocide|massacre|coup|armed)")


def _tokens_url(url):
    """Domaine et chemin de l'adresse, en minuscules."""
    u = _urlparse(url.lower())
    return u.netloc.replace("www.", ""), u.path


def est_blog(e):
    """Vrai pour un blog, une tribune, un éditorial ou une page de liste (tag, catégorie)."""
    domaine, chemin = _tokens_url(e["SOURCEURL"])
    if LIVE_BLOG.search(chemin):
        return False
    return bool(PLATEFORMES_BLOG.search(domaine) or domaine.startswith("blog.") or CHEMINS_BLOG.search(chemin))


# --- Filtre « criminalité locale » corrigé (05/11/2026, point 2.1 de reprise/FRAGILITES.md) ---------------
# Piste 1 : mots ENTIERS (avec leurs terminaisons), et non fragments. « trial » ne trouve plus « industrial »,
# « court » ne trouve plus « courtesy ». L'adresse est lue en minuscules, les non-lettres deviennent des tirets.
_FIN = r"(?<![a-z])(?:%s)(?![a-z])"
CRIME_SURS = (r"plead(?:s|ed|ing)?|guilty|sexual(?:ly)?|sex|rap(?:e|es|ed|ist|ists)|porn(?:ography)?|"
              r"abus(?:e|es|ed|er|ers|ing)|murder(?:s|ed|er|ers|ing|ous)?|homicides?|stabb(?:ed|ing|ings)|"
              r"robber(?:y|ies)|robbers?|burglar(?:y|ies|s)?|theft|thefts|stolen|arrest(?:s|ed|ing)?|charged|"
              r"sentenc(?:e|es|ed|ing)|jails?|jailed|prison(?:s|er|ers)?|inmates?|court(?:s|room|house)?|"
              r"trials?|retrials?|jury|juries|lawsuits?|suspect(?:s|ed|ing)?|manhunt|imprison(?:ed|ment)|police-(?:say|says|said)|sheriffs?|deputy|deputies|"
              r"domestic-(?:violence|abuse|dispute|assault|shooting|killing|homicide)|suffocat(?:e|ed|ion|ing)|strangl(?:e|ed|ing|ation)|"
              r"carjack(?:s|ed|ing|er|ers|ings)?|crash(?:es|ed|ing)?|accidents?|accidental(?:ly)?|overturn(?:s|ed)?|obituar(?:y|ies)")
# Piste 2 : mots ambigus, appliqués seulement hors des pays où les gangs et les enlèvements sont des violences armées.
CRIME_AMBIGUS = (r"gangs?|gangland|gangster|gangsters|cartels?|narco(?:s|tics|trafficking)?|drugs?|drugged|traffick(?:ing|er|ers|ed)?|"
                 r"smuggl(?:e|es|ed|er|ers|ing)|kidnap(?:s|ped|ping|per|pers)?")
MOTS_CRIME_SURS = _re.compile(_FIN % CRIME_SURS)
MOTS_CRIME_AMBIGUS = _re.compile(_FIN % CRIME_AMBIGUS)
MOTS_CRIME = MOTS_CRIME_SURS            # nom conservé : mots qui retirent toujours

# Point 2.2 (06/11/2026) : les mots de conflit qui annulent le retrait sont aussi cherchés comme mots ENTIERS.
# « coup » ne trouve plus « couple », « isis » plus « crisis », « war » plus « award » ni « warrant ».
# « shell » seul (société écran) et « bomb » suivi d'autres lettres (« bombay ») ne comptent pas.
CONFLIT_ENTIERS = (r"wars?|warfare|wartime|warzone|military|militaries|militar(?:y|ism)|army|armies|troops?|soldiers?|"
                   r"airstrikes?|air-strikes?|missiles?|drones?|rebels?|rebellion|militants?|militancy|"
                   r"insurgen(?:t|ts|cy)|jihad(?:i|is|ist|ists)?|terror(?:ist|ists|ism)?|ceasefires?|cease-fire|"
                   r"shell(?:ing|ed)|bomb(?:s|ing|ings|ed|er|ers)?|idf|hamas|hezbollah|houthis?|isis|iswap|boko|"
                   r"al-shabaab|shabaab|rsf|junta|militias?|invasion|invad(?:e|es|ed|ing)|frontlines?|front-line|"
                   r"offensive|occupied|occupation|gaza|ukrain(?:e|ian|ians)|genocide|massacres?|coups?|armed")
MOTS_CONFLIT_ENTIERS = _re.compile(_FIN % CONFLIT_ENTIERS)
CONFLIT_MOTS_ENTIERS = True         # coupé = ancien comportement (fragments), pour les mesures

# Pays (codes FIPS) où gangs, cartels et enlèvements relèvent de la violence armée : les mots ambigus n'y retirent rien.
# Choix à la main, à relire : Amérique latine (gangs et cartels armés), Nigeria, Sahel, Somalie, RDC, Centrafrique.
ZONES_VIOLENCE_ARMEE_CRIMINELLE = {"HA", "MX", "CO", "EC", "ES", "HO", "GT", "BR", "VE",
                                   "NI", "NG", "ML", "UV", "CM", "SO", "CG", "CT", "LY"}

CRIME_MOTS_ENTIERS = True          # piste 1 : coupée = ancien comportement (fragments)
CRIME_ZONES_ARMEES = True          # piste 2 : coupée = les mots ambigus retirent partout
CRIME_AMBIGUS_EXIGE_CONFLIT = True # piste 2b : dans ces pays, les mots ambigus ne sont ignorés que si l'évènement
                                   # a aussi un acteur armé ou un code de conflit (sinon « gouverneur contre kidnappeurs » passe)


def _texte_chemin(e):
    """Chemin de l'adresse en minuscules, sans lettres accentuées : « /Man-Charged_in/ » -> « -man-charged-in- »."""
    _, chemin = _tokens_url(e["SOURCEURL"])
    return _re.sub(r"[^a-z]+", "-", chemin)


def pays_concernes(e):
    """Codes FIPS des pays liés à l'évènement : lieu de l'action, lieux et pays des acteurs."""
    pays = {e["ActionGeo_CountryCode"], e["Actor1Geo_CountryCode"], e["Actor2Geo_CountryCode"]}
    for a in ("1", "2"):
        p = table_pays().get(e[f"Actor{a}CountryCode"])
        if p:
            pays.add(p["fips"])
    return pays - {""}


def motif_crime_local(e):
    """(motif, mot) : pourquoi le filtre « criminalité locale » retire l'évènement, ou (None, None) s'il le garde.

    motif : 'crime' (mot sûr), 'crime_ambigu' (gang, kidnap… hors zone de violence armée), ou
    'crime_ancien' (ancien filtre par fragments, si CRIME_MOTS_ENTIERS est coupé).
    Un mot de conflit armé dans l'adresse annule le retrait (mots entiers depuis le 06/11/2026, point 2.2)."""
    _, chemin = _tokens_url(e["SOURCEURL"])
    if CONFLIT_MOTS_ENTIERS and CRIME_MOTS_ENTIERS:
        if MOTS_CONFLIT_ENTIERS.search(_texte_chemin(e)):
            return None, None
    elif MOTS_CONFLIT_ARME.search(chemin):
        return None, None
    if not CRIME_MOTS_ENTIERS:
        m = MOTS_CRIME_ANCIEN.search(chemin)
        return ("crime_ancien", m.group(0)) if m else (None, None)
    texte = _texte_chemin(e)
    m = MOTS_CRIME_SURS.search(texte)
    if m:
        return "crime", m.group(0)
    m = MOTS_CRIME_AMBIGUS.search(texte)
    if m:
        en_zone = CRIME_ZONES_ARMEES and bool(pays_concernes(e) & ZONES_VIOLENCE_ARMEE_CRIMINELLE)
        if en_zone and CRIME_AMBIGUS_EXIGE_CONFLIT:
            en_zone = categorie_acteurs(e) == "arme" or e["EventCode"] in CODES_CONFLIT
        if not en_zone:
            return "crime_ambigu", m.group(0)
    return None, None


def est_crime_local(e):
    """Vrai si le titre parle de criminalité locale (procès, agression, gang hors zone armée…) sans mot de conflit armé."""
    return motif_crime_local(e)[0] is not None


def passe_filtres_source(e):
    """Filtres sur la source : ni blog ni tribune, ni criminalité locale."""
    return not est_blog(e) and not est_crime_local(e)


# =============================================================================
# Relocalisation : placer le conflit là où il a lieu, pas là où il est commenté (04/11/2026)
# =============================================================================
FICHIER_PAYS = _Path(__file__).resolve().parent.parent / "ref" / "pays.csv"
_PAYS = None


def table_pays():
    """Code CAMEO (3 lettres) -> dict(fips, nom, lat, lon), lu dans ref/pays.csv."""
    global _PAYS
    if _PAYS is None:
        _PAYS = {}
        if FICHIER_PAYS.exists():
            with open(FICHIER_PAYS, encoding="utf-8") as f:
                for l in _csv.DictReader(f):
                    _PAYS[l["cameo"]] = l
    return _PAYS


def localiser(e):
    """Lieu à afficher pour l'évènement : dict(lat, lon, pays, nom, type, corrige).

    GDELT place souvent un évènement à l'endroit où il est commenté : « l'armée iranienne abat
    un drone américain » est situé à Washington. Si le lieu est aux États-Unis alors qu'un acteur
    est étranger, on déplace l'évènement :
      1. vers le lieu de cet acteur cité dans l'article, s'il est hors des États-Unis ;
      2. sinon vers le centre de son pays (ref/pays.csv), avec la précision « pays » (type 1).
    """
    lieu = {"lat": e["ActionGeo_Lat"], "lon": e["ActionGeo_Long"], "pays": e["ActionGeo_CountryCode"],
            "nom": e["ActionGeo_FullName"], "type": e["ActionGeo_Type"], "corrige": False}
    if lieu["pays"] != "US":
        return lieu
    etrangers = [a for a in ("1", "2") if e[f"Actor{a}CountryCode"] not in ("", "USA")]
    if not etrangers:
        return lieu
    # Fragilité 10.4 (06/11/2026) : le lieu de l'acteur cité dans l'article n'est retenu que s'il est dans le pays de
    # l'un des deux acteurs. Sinon (évacués ukrainiens accueillis en Norvège, gangs haïtiens vus du Salvador), on
    # passe au centre du pays de l'acteur.
    pays_acteurs = set()
    for a in ("1", "2"):
        p = table_pays().get(e[f"Actor{a}CountryCode"])
        if p:
            pays_acteurs.add(p["fips"])
    for a in etrangers:                                   # 1. lieu de l'acteur étranger dans l'article
        g = f"Actor{a}Geo"
        if RELOC_LIEU_ACTEUR_COHERENT and e[f"{g}_CountryCode"] not in pays_acteurs:
            continue
        if e[f"{g}_CountryCode"] not in ("", "US") and e[f"{g}_Lat"]:
            return {"lat": e[f"{g}_Lat"], "lon": e[f"{g}_Long"], "pays": e[f"{g}_CountryCode"],
                    "nom": e[f"{g}_FullName"], "type": e[f"{g}_Type"], "adm1": e[f"{g}_ADM1Code"], "corrige": True,
                    "methode": "acteur_geo"}
    for a in etrangers:                                   # 2. centre du pays de l'acteur
        p = table_pays().get(e[f"Actor{a}CountryCode"])
        if p and p["fips"] != "US":
            return {"lat": p["lat"], "lon": p["lon"], "pays": p["fips"], "nom": p["nom"], "type": "1", "corrige": True,
                    "methode": "centre_pays"}
    return lieu


# --- Conditions pour déplacer un évènement (05/11/2026, branche modification-safa) --------------
# Avant, tout évènement situé aux États-Unis avec un acteur étranger était déplacé. Or le fait peut
# avoir lieu aux États-Unis, et un déplacement à tort peut faire passer l'évènement au-dessus du
# seuil (article d'économie sur la Chine : 40 -> 57). Chaque condition se coupe séparément, pour
# mesurer son effet (voir python/mesure_relocalisation.py).
RELOC_LIEU_ACTEUR_COHERENT = True  # 10.4 : lieu de l'acteur dans le pays d'un des acteurs, sinon centre du pays
RELOC_EXIGE_CONFLIT = True      # A2 : acteur armé ou code de conflit, sinon on ne sait pas quoi déplacer
RELOC_EXIGE_PAYS_DANS_URL = True  # A1 : l'adresse de l'article doit parler du pays de l'acteur
# A2 élargi : deux pays différents en conflit (ex. RUSSIA contre UKRAINE, code 190) comptent aussi.
# Mesuré le 05/11/2026 : l'A2 strict faisait perdre des frappes russes sur l'Ukraine codées 190.
# Coupé le 06/11/2026 (fragilité 10.5) : sur deux semaines, A2 élargi déplaçait surtout du bruit (1 vrai fait sur 26
# articles en plus le 27/10-05/11, environ 8 sur 37 le 13-19/10) ; la seconde chance récupère les frappes russes qui
# l'avaient motivé. Voir reprise/RELOCALISATION.md, section 7.
RELOC_CONFLIT_ELARGI_PAYS = False
# Seconde chance (activée le 05/11/2026 après mesure) : un évènement refusé par A2 est quand même déplacé si son
# adresse parle du pays (A1) ET contient un mot de conflit (MOTS_CONFLIT_URL). Voir reprise/RELOCALISATION.md.
RELOC_SECONDE_CHANCE = True
# Mots entiers (pas de fragments : « war » ne doit pas trouver « award », ni « strike » « strikeout »)
MOTS_CONFLIT_URL = {"war", "wars", "warfare", "airstrike", "airstrikes", "strike", "strikes", "missile", "missiles",
                    "drone", "drones", "attack", "attacks", "attacked", "shelling", "shelled", "bombing", "bombed",
                    "bombs", "ceasefire", "offensive", "invasion", "invade", "invaded", "troops", "militia", "militias",
                    "militant", "militants", "insurgent", "insurgents", "rebel", "rebels", "clashes", "frontline",
                    "hostilities", "retaliation", "retaliate", "retaliates", "intercepts", "intercepted", "shot-down"}

# Mots d'acteur trop génériques pour prouver qu'un article parle d'un pays
MOTS_ACTEUR_GENERIQUES = {"president", "police", "government", "minister", "ministry", "official", "officials",
                          "army", "military", "soldier", "soldiers", "forces", "force", "people", "leader",
                          "leaders", "party", "court", "judge", "senator", "congress", "authorities",
                          "citizen", "citizens", "civilian", "civilians", "foreign", "prime", "state", "states",
                          "united", "republic", "democratic", "kingdom", "islands", "island", "national"}


FICHIER_MOTS_PAYS = _Path(__file__).resolve().parent.parent / "ref" / "mots_pays.csv"
_MOTS_PAYS = None


def mots_pays():
    """Code CAMEO -> mots qui, dans une adresse, indiquent le pays (démonymes, capitale, théâtre d'opérations),
    lus dans ref/mots_pays.csv. Un mot de moins de 4 lettres doit être entier ; les autres peuvent être
    suivis d'autres lettres (« palestin » trouve « palestinian »)."""
    global _MOTS_PAYS
    if _MOTS_PAYS is None:
        _MOTS_PAYS = {}
        if FICHIER_MOTS_PAYS.exists():
            with open(FICHIER_MOTS_PAYS, encoding="utf-8") as f:
                for l in _csv.DictReader(f):
                    _MOTS_PAYS[l["cameo"]] = l["mots"].split()
    return _MOTS_PAYS


def _termes_pays(e, actor):
    """Débuts de mots qui, dans l'adresse d'un article, indiquent qu'il parle du pays de l'acteur `actor` (1 ou 2).

    Sources : nom du pays dans ref/pays.csv, mots du nom de l'acteur (« IRANIAN », « KREMLIN »),
    lieu où GDELT situe l'acteur (« Tehran »). Un nom en -a ou -e perd sa dernière lettre pour que
    « russia » trouve « russian » et « ukraine » « ukrainian ». Les mots de moins de 4 lettres sont ignorés.
    """
    mots = set(mots_pays().get(e[f"Actor{actor}CountryCode"], []))
    p = table_pays().get(e[f"Actor{actor}CountryCode"])
    sources = [p["nom"]] if p else []
    sources.append(e.get(f"Actor{actor}Name", ""))
    # Le lieu de l'acteur ne compte que s'il est hors des États-Unis (06/11/2026, fragilité 10.2) : sinon « Florida »
    # ou « Seattle » dans l'adresse faisaient croire que l'article parlait du pays étranger.
    if not A1_LIEU_ACTEUR_HORS_US or e.get(f"Actor{actor}Geo_CountryCode", "") not in ("", "US"):
        sources.append(e.get(f"Actor{actor}Geo_FullName", "").split(",")[0])
    for texte in sources:
        for m in _re.findall(r"[a-z]+", texte.lower()):
            if len(m) >= 4 and m not in MOTS_ACTEUR_GENERIQUES:
                mots.add(m[:-1] if len(m) >= 6 and m[-1] in "ae" else m)
    return mots


# Fragilité 10.2 (06/11/2026) : expressions et mots qui commencent comme un nom de pays sans en parler.
# Les expressions sont retirées du chemin avant la recherche ; les mots ne comptent pas comme début de mot.
EXPRESSIONS_TROMPEUSES = ("new-mexico", "papua-new-guinea", "equatorial-guinea", "guinea-bissau", "guinea-pig",
                          "turkey-day", "thanksgiving-turkey", "roast-turkey", "turkey-trot", "french-fries",
                          "french-toast", "chinese-restaurant", "indian-ocean", "west-indies", "new-jersey")
MOTS_TROMPEURS = {"indiana", "indianapolis", "indians", "chinatown", "polished", "polishing", "polishes",
                  "jersey", "frankly", "francs"}
A1_CHEMIN_SEUL = True          # 10.2 : le nom du site (« haitiantimes ») ne prouve pas que l'article parle du pays
A1_LIEU_ACTEUR_HORS_US = True  # 10.2 : le lieu de l'acteur ne compte que hors des États-Unis
A1_EXCLUSIONS = True           # 10.2 : expressions et mots trompeurs


def article_parle_du_pays(e):
    """Vrai si l'adresse de l'article contient un mot lié au pays d'un acteur étranger (condition A1)."""
    domaine, chemin = _tokens_url(e["SOURCEURL"])
    texte = chemin if A1_CHEMIN_SEUL else domaine + " " + chemin
    if A1_EXCLUSIONS:
        texte = _re.sub(r"[^a-z]+", "-", texte)
        for x in EXPRESSIONS_TROMPEUSES:
            texte = texte.replace(x, "-")
    mots_url = [m for m in _re.findall(r"[a-z]+", texte) if not (A1_EXCLUSIONS and m in MOTS_TROMPEURS)]
    for a in ("1", "2"):
        if e[f"Actor{a}CountryCode"] in ("", "USA"):
            continue
        for t in _termes_pays(e, a):
            if "-" in t:                                      # expression : « west-bank », « red-sea »
                if t in texte:
                    return True
            elif any((m == t) if len(t) < 4 else m.startswith(t) for m in mots_url):
                return True
    return False


def a_un_conflit(e):
    """Vrai si l'évènement a un acteur armé ou un vrai code de conflit (condition A2).

    Avec RELOC_CONFLIT_ELARGI_PAYS, deux pays différents sans type d'acteur suffisent aussi."""
    categories = ("arme", "pays") if RELOC_CONFLIT_ELARGI_PAYS else ("arme",)
    return categorie_acteurs(e) in categories or e["EventCode"] in CODES_CONFLIT


def url_a_mot_de_conflit(e):
    """Vrai si l'adresse contient un mot entier de MOTS_CONFLIT_URL."""
    domaine, chemin = _tokens_url(e["SOURCEURL"])
    return any(m in MOTS_CONFLIT_URL for m in _re.findall(r"[a-z]+", domaine + " " + chemin))


def decision_relocalisation(e, lieu):
    """Motif de la décision : 'deplace', ou la raison du refus. `lieu` vient de localiser()."""
    if not lieu["corrige"]:
        return "aucun"                                   # pas de lieu alternatif à proposer
    if RELOC_EXIGE_CONFLIT and not a_un_conflit(e):
        if RELOC_SECONDE_CHANCE and article_parle_du_pays(e) and url_a_mot_de_conflit(e):
            return "deplace_seconde_chance"
        return "refus_pas_de_conflit"
    if RELOC_EXIGE_PAYS_DANS_URL and not article_parle_du_pays(e):
        return "refus_url_sans_pays"
    return "deplace"


def relocaliser(e):
    """Renvoie une copie de l'évènement, avec les deux lieux conservés (option A4).

    Quand un lieu alternatif existe (évènement aux États-Unis avec un acteur étranger) :
      lieu_gdelt_*  : le lieu d'origine de GDELT ;
      lieu_acteur_* : le lieu proposé d'après l'acteur étranger ;
      lieu_motif    : 'deplace' ou la raison du refus.
    Seuls les motifs 'deplace' et 'deplace_seconde_chance' remplacent les champs ActionGeo_* (et mettent lieu_corrige à '1').
    Les indices qui ont servi à décider sont aussi enregistrés (lieu_methode, lieu_cat_acteurs, lieu_code_conflit,
    lieu_pays_url, lieu_mot_conflit_url) : ils serviront à construire un score de confiance géographique
    à partir d'évènements évalués, au lieu de poids fixés à la main.
    Sinon l'évènement reste où GDELT l'a mis, et l'interface peut quand même afficher le lieu alternatif.
    """
    lieu = localiser(e)
    motif = decision_relocalisation(e, lieu)
    if motif == "aucun":
        return e
    e = dict(e)
    e.update({"lieu_gdelt_lat": e["ActionGeo_Lat"], "lieu_gdelt_lon": e["ActionGeo_Long"],
              "lieu_gdelt_pays": e["ActionGeo_CountryCode"], "lieu_gdelt_nom": e["ActionGeo_FullName"],
              "lieu_acteur_lat": lieu["lat"], "lieu_acteur_lon": lieu["lon"],
              "lieu_acteur_pays": lieu["pays"], "lieu_acteur_nom": lieu["nom"],
              "lieu_motif": motif, "lieu_methode": lieu.get("methode", ""),
              "lieu_cat_acteurs": categorie_acteurs(e), "lieu_code_conflit": "1" if e["EventCode"] in CODES_CONFLIT else "0",
              "lieu_pays_url": "1" if article_parle_du_pays(e) else "0",
              "lieu_mot_conflit_url": "1" if url_a_mot_de_conflit(e) else "0"})
    if motif.startswith("deplace"):
        e.update({"ActionGeo_Lat": lieu["lat"], "ActionGeo_Long": lieu["lon"], "ActionGeo_CountryCode": lieu["pays"],
                  "ActionGeo_FullName": lieu["nom"], "ActionGeo_Type": lieu["type"],
                  "ActionGeo_ADM1Code": lieu.get("adm1") or lieu["pays"],
                  "lieu_corrige": "1"})
    return e


def lieu_a_afficher(e, prefere="gdelt"):
    """(lat, lon, nom) à afficher. prefere='acteur' montre le lieu alternatif quand il existe, même refusé."""
    if prefere == "acteur" and e.get("lieu_acteur_lat"):
        return e["lieu_acteur_lat"], e["lieu_acteur_lon"], e["lieu_acteur_nom"]
    return e["ActionGeo_Lat"], e["ActionGeo_Long"], e["ActionGeo_FullName"]


def motif_ecartement(e):
    """(motif, mot) : pourquoi l'évènement est écarté par le nettoyage, ou ('garde', '') (piste 3 : garder une trace).

    Motifs : 'code_non_conflit' (filtre strict), 'blog', 'crime', 'crime_ambigu' (ou 'crime_ancien')."""
    if not passe_filtre_strict(e):
        return "code_non_conflit", e["EventCode"]
    if est_blog(e):
        return "blog", ""
    motif, mot = motif_crime_local(e)
    if motif:
        return motif, mot
    return "garde", ""


def nettoyer(e):
    """Applique les filtres puis la relocalisation. Renvoie l'évènement corrigé, ou None s'il est écarté."""
    if not passe_filtre_strict(e) or not passe_filtres_source(e):
        return None
    return relocaliser(e)
