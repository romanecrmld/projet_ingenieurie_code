"""Tests du client de l'API GDELT DOC (python/api_gdelt.py). Aucun appel réseau : les réponses sont simulées.

Ces tests vérifient le comportement face à des réponses SIMULÉES. Le format simulé a été confirmé le 7 novembre 2026 sur une
vraie réponse de l'API (250 articles ; champs url, title, seendate, domain, sourcecountry) ; les refus « 429 » restent possibles.
"""
import json
import shutil
import sys
import tempfile
import unittest
import urllib.error
import urllib.parse
from datetime import datetime, timezone
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "python"))
import api_gdelt as A   # noqa: E402

REPONSE = {"articles": [
    {"url": "https://a.org/guerre", "title": "Missile strike hits city", "seendate": "20261106T150000Z",
     "domain": "a.org", "sourcecountry": "United States", "language": "English"},
    {"url": "javascript:alert(1)", "title": "<script>alert(1)</script>", "seendate": "20261106T160000Z",
     "domain": "b.net", "sourcecountry": "United Kingdom"},
    {"url": "https://a.org/autre", "title": "Troops advance", "seendate": "20261106T140000Z",
     "domain": "a.org", "sourcecountry": "United States"},
]}


def faux(corps):
    return lambda url: corps if isinstance(corps, bytes) else json.dumps(corps).encode("utf-8")


class TestApiGdelt(unittest.TestCase):
    def setUp(self):
        self.dossier = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.dossier, ignore_errors=True)

    def test_adresse_de_la_question(self):
        q = urllib.parse.parse_qs(urllib.parse.urlparse(A.adresse()).query)
        self.assertEqual(q["query"], ["theme:ARMEDCONFLICT sourcelang:english"])
        self.assertEqual((q["mode"], q["format"], q["timespan"], q["maxrecords"]), (["artlist"], ["json"], ["24h"], ["250"]))

    def test_reponse_normale(self):
        r = A.presse(ouvrir=faux(REPONSE), attendre=lambda: None, maintenant=datetime(2026, 11, 6, 17, 0, tzinfo=timezone.utc))
        self.assertTrue(r["disponible"])
        self.assertEqual((r["articles"], r["plafonne"]), (3, False))
        self.assertEqual(r["domaines"][0], ["a.org", 2] if isinstance(r["domaines"][0], list) else ("a.org", 2))
        self.assertEqual(r["recents"][0]["domaine"], "b.net")                 # le plus récent d'abord
        self.assertEqual(r["interroge_a"], "2026-11-06T17:00:00Z")

    def test_liens_dangereux_neutralises(self):
        r = A.presse(ouvrir=faux(REPONSE), attendre=lambda: None)
        urls = [a["url"] for a in r["recents"]]
        self.assertEqual(urls, ["", "https://a.org/guerre", "https://a.org/autre"])   # javascript: jamais un lien

    def test_plafond_signale(self):
        gros = {"articles": [{"title": f"t{i}", "seendate": "20261106T150000Z", "domain": "x"} for i in range(250)]}
        self.assertTrue(A.presse(ouvrir=faux(gros), attendre=lambda: None)["plafonne"])

    def test_aucune_correspondance(self):
        r = A.presse(ouvrir=faux({}), attendre=lambda: None)
        self.assertEqual((r["disponible"], r["articles"]), (True, 0))

    def test_limite_de_debit_en_texte(self):
        """Quand la limite est dépassée, GDELT répond par une phrase, pas par du JSON."""
        texte = b"Please limit requests to one every 5 seconds or contact kalev.leetaru5@gmail.com for larger queries."
        r = A.presse(ouvrir=faux(texte), attendre=lambda: None)
        self.assertFalse(r["disponible"])
        self.assertIn("limite de débit", r["raison"])

    def test_erreurs_http_et_reseau(self):
        def code429(url):
            raise A.ApiIndisponible("limite de débit atteinte (code 429)")
        def reseau(url):
            raise A.ApiIndisponible("réseau indisponible")
        self.assertIn("429", A.presse(ouvrir=code429, attendre=lambda: None)["raison"])
        self.assertIn("réseau", A.presse(ouvrir=reseau, attendre=lambda: None)["raison"])

    def test_reponses_inattendues(self):
        for corps in ({"autre": 1}, {"articles": "pas une liste"}, [1, 2, 3]):
            with self.subTest(corps=corps):
                self.assertFalse(A.presse(ouvrir=faux(corps), attendre=lambda: None)["disponible"])

    def test_une_seule_requete_par_appel(self):
        appels = []
        A.presse(ouvrir=lambda u: appels.append(u) or json.dumps(REPONSE).encode(), attendre=lambda: None)
        self.assertEqual(len(appels), 1)                                      # jamais de nouvel essai immédiat

    def test_intervalle_minimal_entre_deux_appels(self):
        pauses = []
        ancien = (A.time.sleep, A._dernier_appel)
        try:
            A.time.sleep = lambda s: pauses.append(s)
            A._dernier_appel = 0.0
            A._attendre()                                                    # premier appel : aucune attente
            A._attendre()                                                    # second appel immédiat : attend ~5 s
        finally:
            A.time.sleep, A._dernier_appel = ancien
        self.assertEqual(len(pauses), 1)
        self.assertGreater(pauses[0], 4.0)

    def test_le_programme_s_identifie(self):
        self.assertIn("carte-des-conflits", A.AGENT)

    def test_ecriture_et_conservation_de_la_derniere_bonne_reponse(self):
        ok = A.mettre_a_jour(self.dossier, ouvrir=faux(REPONSE), attendre=lambda: None)
        self.assertTrue(ok["disponible"])
        fichier = self.dossier / "presse.json"
        self.assertTrue(json.loads(fichier.read_text(encoding="utf-8"))["disponible"])
        # le service refuse ensuite : la bonne réponse est conservée
        def refus(url):
            raise A.ApiIndisponible("limite de débit atteinte (code 429)")
        ko = A.mettre_a_jour(self.dossier, ouvrir=refus, attendre=lambda: None)
        self.assertFalse(ko["disponible"])
        gardee = json.loads(fichier.read_text(encoding="utf-8"))
        self.assertTrue(gardee["disponible"])
        self.assertEqual(gardee["articles"], 3)
        self.assertFalse(list(self.dossier.glob("*.tmp")))

    def test_premier_appel_en_echec_ecrit_un_etat_indisponible(self):
        def refus(url):
            raise A.ApiIndisponible("réseau indisponible")
        A.mettre_a_jour(self.dossier, ouvrir=refus, attendre=lambda: None)
        etat = json.loads((self.dossier / "presse.json").read_text(encoding="utf-8"))
        self.assertEqual((etat["disponible"], etat["raison"]), (False, "réseau indisponible"))

    def test_desactivation_par_variable_d_environnement(self):
        import os
        os.environ["API_GDELT"] = "0"
        try:
            r = A.mettre_a_jour(self.dossier, ouvrir=lambda u: self.fail("appel interdit"))
        finally:
            del os.environ["API_GDELT"]
        self.assertFalse(r["disponible"])
        self.assertFalse((self.dossier / "presse.json").exists())


if __name__ == "__main__":
    unittest.main()
