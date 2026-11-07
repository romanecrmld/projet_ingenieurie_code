"""Tests des règles de score et de filtrage (regles.py), étape 6 de l'ordre de correction de reprise/qualite/FRAGILITES.md.

Lancer : python3 -m unittest discover -s tests
Les valeurs attendues du score sont calculées à la main à partir des poids de regles.POIDS (voir les commentaires).
Aucune donnée GDELT nécessaire.
"""
import math
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "python"))
import regles as R                       # noqa: E402
from gdelt_schema import COLONNES_EVENTS, lire_ligne  # noqa: E402
from titres import titre_url            # noqa: E402


def ev(url="https://exemple.org/army-shells-city", code="190", **champs):
    e = {c: "" for c in COLONNES_EVENTS}
    e.update({"SOURCEURL": url, "EventCode": code, "EventRootCode": code[:2], "ActionGeo_Lat": "10.0",
              "ActionGeo_Type": "4", "ActionGeo_CountryCode": "UP", "NumArticles": "10",
              "Day": "20261105", "DATEADDED": "20261105120000"})
    e.update(champs)
    return e


ARME = dict(Actor1Type1Code="MIL")


class TestReglagesCoherents(unittest.TestCase):
    def test_poids_somment_a_100(self):
        self.assertEqual(sum(R.POIDS.values()), 100)

    def test_seuils_ordonnes(self):
        self.assertLess(R.SEUIL_CANDIDAT, R.SEUIL_AFFICHAGE)
        self.assertTrue(0 < R.SEUIL_ZONE_ACTIVE < 1)

    def test_codes_sans_chevauchement_conflit_ambigu(self):
        self.assertFalse(R.CODES_CONFLIT & {"190"})
        self.assertTrue({"190", "193"} <= R.CODES_AMBIGUS)


class TestCategorieActeurs(unittest.TestCase):
    def test_categories(self):
        cas = [
            (dict(Actor1Type1Code="REB"), "arme"),
            (dict(Actor2Type2Code="MIL"), "arme"),
            (dict(Actor1CountryCode="RUS", Actor2CountryCode="UKR"), "pays"),
            (dict(Actor1CountryCode="RUS", Actor2CountryCode="RUS"), "vide"),     # même pays : pas un conflit entre pays
            (dict(Actor1Type1Code="GOV"), "etat"),
            (dict(Actor1KnownGroupCode="HAM"), "etat"),
            (dict(Actor1Type1Code="COP", Actor2Type1Code="CVL"), "fait_divers"),
            (dict(Actor1Type1Code="MED"), "autre"),
            ({}, "vide"),
        ]
        for champs, attendu in cas:
            with self.subTest(champs=champs):
                self.assertEqual(R.categorie_acteurs(ev(**champs)), attendu)

    def test_arme_l_emporte_sur_fait_divers(self):
        self.assertEqual(R.categorie_acteurs(ev(Actor1Type1Code="COP", Actor2Type1Code="REB")), "arme")


class TestFiltreStrict(unittest.TestCase):
    def test_codes(self):
        self.assertTrue(R.passe_filtre_strict(ev(code="190")))
        self.assertTrue(R.passe_filtre_strict(ev(code="195")))                   # 195 : code de conflit
        self.assertTrue(R.passe_filtre_strict(ev(code="1831")))                  # attentat
        self.assertFalse(R.passe_filtre_strict(ev(code="180")))                  # famille 18 sans acteur armé
        self.assertFalse(R.passe_filtre_strict(ev(code="1822", Actor1Type1Code="COP")))

    def test_famille_18_avec_acteur_arme_garde(self):
        """Une frappe de l'armée birmane était codée 182 « agression physique » (calibrage du 03/11/2026)."""
        self.assertTrue(R.passe_filtre_strict(ev(code="182", **ARME)))

    def test_est_candidat(self):
        self.assertTrue(R.est_candidat(ev(code="190")))
        self.assertFalse(R.est_candidat(ev(code="190", ActionGeo_Lat="")))       # non localisé
        self.assertFalse(R.est_candidat(ev(code="040")))                         # famille hors conflit


class TestScore(unittest.TestCase):
    def test_score_calcule_a_la_main(self):
        """Acteur armé (30) + code 190 ambigu (20 x 0,5 = 10) + 10 articles (20) + importance neutre (10 x 0,5 = 5)
        + ville hors États-Unis (10) + zone 0 = 75."""
        s, c = R.score(ev(**ARME), 0.0)
        self.assertEqual(s, 75.0)
        self.assertEqual(c["acteurs"], 1.0)
        self.assertEqual(c["lieu"], 1.0)

    def test_code_de_conflit_vaut_plus_que_190(self):
        self.assertGreater(R.score(ev(code="195", **ARME), 0)[0], R.score(ev(code="190", **ARME), 0)[0])

    def test_zone_active_ajoute_au_plus_10_points(self):
        sans, avec = R.score(ev(**ARME), 0.0)[0], R.score(ev(**ARME), 1.0)[0]
        self.assertEqual(avec - sans, R.POIDS["zone"])
        self.assertEqual(R.score(ev(**ARME), 5.0)[0], avec)                      # plafonné à 1

    def test_couverture_plafonnee(self):
        un, dix, mille = (R.score(ev(NumArticles=n, **ARME), 0)[0] for n in ("1", "10", "1000"))
        self.assertLess(un, dix)
        self.assertEqual(dix, mille)                                             # plafond à 10 articles
        self.assertAlmostEqual(R.score(ev(NumArticles="1", **ARME), 0)[1]["couverture"], math.log(2) / math.log(11))

    def test_etats_unis_sans_points_de_lieu(self):
        self.assertEqual(R.score(ev(ActionGeo_Type="3", **ARME), 0)[1]["lieu"], 0.0)

    def test_malus_anciennete(self):
        recent = R.score(ev(**ARME), 0)[0]
        vieux = R.score(ev(Day="20261020", **ARME), 0)[0]                        # 16 jours d'écart
        self.assertEqual(recent - vieux, R.MALUS_ANCIENNETE)
        self.assertEqual(R.score(ev(Day="20261020", **ARME), 1.0)[0], R.score(ev(**ARME), 1.0)[0])   # zone active : pas de malus

    def test_date_invalide_sans_malus(self):
        self.assertIsNone(R.ecart_jours(ev(Day="n/a")))
        self.assertEqual(R.score(ev(Day="n/a", **ARME), 0)[0], R.score(ev(**ARME), 0)[0])

    def test_borne_0_100(self):
        for e in (ev(), ev(**ARME), ev(code="195", NumArticles="9999", **ARME)):
            s = R.score(e, 1.0)[0]
            self.assertTrue(0 <= s <= 100)

    def test_pertinence_aux_seuils(self):
        self.assertEqual(R.pertinence(R.SEUIL_AFFICHAGE), "pertinent")
        self.assertEqual(R.pertinence(R.SEUIL_AFFICHAGE - 0.1), "a_verifier")
        self.assertEqual(R.pertinence(R.SEUIL_CANDIDAT), "a_verifier")
        self.assertEqual(R.pertinence(R.SEUIL_CANDIDAT - 0.1), "rejete")

    def test_fait_divers_ne_passe_pas_le_seuil(self):
        e = ev(code="190", Actor1Type1Code="COP", ActionGeo_Type="3", NumArticles="1")
        self.assertEqual(R.pertinence(R.score(e, 0)[0]), "rejete")


class TestZone(unittest.TestCase):
    def test_cle_zone(self):
        self.assertEqual(R.cle_zone(ev(ActionGeo_ADM1Code="UP12")), "UP12")
        self.assertEqual(R.cle_zone(ev(ActionGeo_ADM1Code="")), "UP")           # pays si région inconnue

    def test_compte_pour_zone(self):
        self.assertTrue(R.compte_pour_zone(ev(code="190", **ARME)))
        self.assertFalse(R.compte_pour_zone(ev(code="190", ActionGeo_CountryCode="US", **ARME)))   # États-Unis exclus
        self.assertFalse(R.compte_pour_zone(ev(code="190", ActionGeo_Type="1", **ARME)))           # lieu trop vague
        self.assertFalse(R.compte_pour_zone(ev(code="190", Actor1CountryCode="CAN", Actor2CountryCode="USA")))  # 2 pays + 190
        self.assertTrue(R.compte_pour_zone(ev(code="195", Actor1CountryCode="RUS", Actor2CountryCode="UKR")))


class TestBlog(unittest.TestCase):
    def test_blogs_et_tribunes(self):
        for url in ("https://monblog.blogspot.com/2026/guerre", "https://x.org/opinion/editorials/war-debate",
                    "https://blog.exemple.org/war", "https://x.org/commentary/why-we-fight", "https://x.org/tag/gaza"):
            with self.subTest(url=url):
                self.assertTrue(R.est_blog(ev(url)))

    def test_articles_et_liveblog_gardes(self):
        for url in ("https://www.bbc.co.uk/news/world-middle-east-1234", "https://x.org/category/world/airstrike-kills-5",
                    "https://x.org/world/gaza-liveblog-day-3"):
            with self.subTest(url=url):
                self.assertFalse(R.est_blog(ev(url)))


class TestTitreUrl(unittest.TestCase):
    def test_titres(self):
        self.assertEqual(titre_url("https://x.org/2026/11/army-shells-city-in-ukraine"), "army shells city in ukraine")
        self.assertEqual(titre_url("https://x.org/news/article-2026-strike-hits-port.html"), "article strike hits port")   # les nombres de 4 chiffres (années, identifiants) sont retirés

    def test_adresses_sans_titre(self):
        self.assertIsNone(titre_url("https://x.org/"))
        self.assertIsNone(titre_url("https://x.org/stories/202611040151.html"))        # identifiant seul
        self.assertIsNone(titre_url("https://x.org/a/b"))


class TestLireLigne(unittest.TestCase):
    def test_61_colonnes(self):
        self.assertEqual(len(lire_ligne("\t".join(["x"] * 61))), 61)

    def test_format_inattendu(self):
        for n in (60, 62, 0):
            with self.subTest(n=n), self.assertRaises(ValueError):
                lire_ligne("\t".join(["x"] * n))


class TestNettoyage(unittest.TestCase):
    def test_nettoyer_garde_un_conflit_et_ecarte_un_fait_divers(self):
        self.assertIsNotNone(R.nettoyer(ev("https://x.org/army-shells-city", code="190", **ARME)))
        self.assertIsNone(R.nettoyer(ev("https://x.org/man-charged-with-murder", code="190")))
        self.assertIsNone(R.nettoyer(ev("https://x.org/quiet-day", code="180")))


if __name__ == "__main__":
    unittest.main()
