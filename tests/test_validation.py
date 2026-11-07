"""Tests du statut de validation (python/validation.py) et des clients ACLED / UCDP (python/references.py).

Fragilités 3.3 et 8 de reprise/qualite/FRAGILITES.md. Aucun appel réseau : les API sont simulées.
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "python"))
import references as REF  # noqa: E402
import validation as V    # noqa: E402
from gdelt_schema import COLONNES_EVENTS  # noqa: E402


def ev(ident, url, heure="20261105120000", zone="UP07", racine="19", lat="49.99", lon="36.23", jour="20261105"):
    e = {c: "" for c in COLONNES_EVENTS}
    e.update({"GlobalEventID": str(ident), "SOURCEURL": url, "DATEADDED": heure, "ActionGeo_ADM1Code": zone,
              "ActionGeo_CountryCode": zone[:2], "EventRootCode": racine, "EventCode": racine + "0",
              "ActionGeo_Lat": lat, "ActionGeo_Long": lon, "Day": jour})
    return e


class TestDomaine(unittest.TestCase):
    def test_domaines(self):
        self.assertEqual(V.domaine_source("https://uk.news.yahoo.com/x"), "yahoo.com")
        self.assertEqual(V.domaine_source("https://www.bbc.co.uk/news/1"), "bbc.co.uk")
        self.assertEqual(V.domaine_source("http://www.ksl.com:443/article/1"), "ksl.com")
        self.assertEqual(V.domaine_source("https://edition.cnn.com/a"), V.domaine_source("https://www.cnn.com/b"))


class TestCorrobore(unittest.TestCase):
    def test_trois_domaines_en_48h(self):
        evts = [ev(1, "https://a.com/x", "20261105010000"), ev(2, "https://b.org/y", "20261105200000"),
                ev(3, "https://c.net/z", "20261106230000")]
        s = V.statuts(evts)
        self.assertEqual({v["statut"] for v in s.values()}, {"corrobore"})
        self.assertEqual(s["1"]["sources_48h"], 3)

    def test_meme_domaine_compte_une_fois(self):
        evts = [ev(i, f"https://www.a.com/article-{i}") for i in range(5)] + [ev(9, "https://b.org/y")]
        self.assertEqual({v["statut"] for v in V.statuts(evts).values()}, {"non_verifie"})

    def test_hors_fenetre(self):
        """Trois sources mais étalées sur 4 jours : jamais trois dans la même fenêtre de 48 h."""
        evts = [ev(1, "https://a.com/x", "20261101120000"), ev(2, "https://b.org/y", "20261103130000"),
                ev(3, "https://c.net/z", "20261105140000")]
        self.assertEqual({v["sources_48h"] for v in V.statuts(evts).values()}, {1})

    def test_autre_lieu_ou_autre_famille_ne_compte_pas(self):
        evts = [ev(1, "https://a.com/x"), ev(2, "https://b.org/y", lat="47.1"), ev(3, "https://c.net/z", racine="20")]
        self.assertEqual({v["statut"] for v in V.statuts(evts).values()}, {"non_verifie"})

    def test_un_score_eleve_ne_suffit_pas(self):
        """Fragilité 3.3 : avant, un évènement à une seule source pouvait être « corrobore » par son seul score."""
        self.assertEqual(V.statuts([ev(1, "https://a.com/x")])["1"]["statut"], "non_verifie")


class TestConfirme(unittest.TestCase):
    REFS = [{"source": "ucdp", "id": "42", "date": "2026-11-04", "lat": 50.0, "lon": 36.3}]

    def test_reference_proche(self):
        s = V.statuts([ev(1, "https://a.com/x")], self.REFS)
        self.assertEqual((s["1"]["statut"], s["1"]["reference"]), ("confirme", "ucdp:42"))

    def test_trop_loin_ou_trop_tard(self):
        self.assertEqual(V.statuts([ev(1, "https://a.com/x", lat="48.5")], self.REFS)["1"]["statut"], "non_verifie")
        self.assertEqual(V.statuts([ev(1, "https://a.com/x", jour="20261110")], self.REFS)["1"]["statut"], "non_verifie")

    def test_distance(self):
        self.assertAlmostEqual(V.distance_km(48.8566, 2.3522, 51.5074, -0.1278), 344, delta=2)   # Paris - Londres

    def test_absents_de_gdelt(self):
        refs = self.REFS + [{"source": "acled", "id": "7", "date": "2026-11-04", "lat": -1.68, "lon": 29.22}]
        absents = V.absents_de_gdelt(refs, [ev(1, "https://a.com/x")])
        self.assertEqual([r["id"] for r in absents], ["7"])                       # Goma : rien dans GDELT


class TestClientsAPI(unittest.TestCase):
    def test_sans_identifiant_rien(self):
        self.assertEqual(REF.ucdp("2026-11-01", "2026-11-05", jeton="", version=""), [])
        self.assertEqual(REF.acled("2026-11-01", "2026-11-05", email="", mot_de_passe=""), [])

    def test_ucdp_pagination_et_en_tete(self):
        appels = []

        def faux(url, entetes=None, donnees=None):
            appels.append((url, entetes))
            page = int(url.split("page=")[1].split("&")[0])
            return {"TotalPages": 2, "Result": [{"id": page, "date_start": "2026-11-02 00:00:00.000", "latitude": 1,
                                                 "longitude": 2, "country": "X", "side_a": "A", "side_b": "B", "best": 3}]}
        r = REF.ucdp("2026-11-01", "2026-11-05", jeton="secret", version="26.0.10", lire=faux)
        self.assertEqual([x["id"] for x in r], ["0", "1"])
        self.assertEqual(r[0]["date"], "2026-11-02")
        self.assertEqual(appels[0][1], {"x-ucdp-access-token": "secret"})
        self.assertIn("/gedevents/26.0.10?", appels[0][0])

    def test_acled_jeton_puis_lecture(self):
        appels = []

        def faux(url, entetes=None, donnees=None):
            appels.append((url, entetes, donnees))
            if url == REF.URL_ACLED_JETON:
                return {"access_token": "abc"}
            return {"data": [{"event_id_cnty": "COD1", "event_date": "2026-11-03", "latitude": "-1.6",
                              "longitude": "29.2", "country": "DRC", "actor1": "M23", "actor2": "FARDC", "fatalities": "4"}]}
        r = REF.acled("2026-11-01", "2026-11-05", email="a@b.c", mot_de_passe="x", lire=faux)
        self.assertEqual(r[0]["id"], "COD1")
        self.assertIn(b"grant_type=password", appels[0][2])
        self.assertEqual(appels[1][1], {"Authorization": "Bearer abc"})
        self.assertIn("event_date_where=BETWEEN", appels[1][0])


if __name__ == "__main__":
    unittest.main()
