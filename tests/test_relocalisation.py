"""Tests de la relocalisation (regles.py) : conditions A1 et A2, conservation des deux lieux (A4).

Lancer : python3 -m unittest discover -s tests
Évènements fabriqués à la main : aucune donnée GDELT nécessaire.
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "python"))
import regles as R                       # noqa: E402
from gdelt_schema import COLONNES_EVENTS  # noqa: E402


def evenement(**champs):
    """Évènement vide de 61 colonnes, situé à Washington, dont on modifie quelques champs."""
    e = {c: "" for c in COLONNES_EVENTS}
    e.update({"EventCode": "190", "EventRootCode": "19", "NumArticles": "3", "DATEADDED": "20261105120000",
              "Day": "20261105", "ActionGeo_Type": "3", "ActionGeo_FullName": "Washington, District of Columbia, United States",
              "ActionGeo_CountryCode": "US", "ActionGeo_ADM1Code": "USDC", "ActionGeo_Lat": "38.9", "ActionGeo_Long": "-77.0"})
    e.update(champs)
    return e


IRAN_ARME = dict(Actor1CountryCode="IRN", Actor1Name="IRANIAN", Actor1Type1Code="MIL",
                 Actor2CountryCode="USA", Actor2Name="UNITED STATES")


class TestRelocalisation(unittest.TestCase):
    def setUp(self):
        self.sauve = (R.RELOC_EXIGE_CONFLIT, R.RELOC_EXIGE_PAYS_DANS_URL, R.RELOC_CONFLIT_ELARGI_PAYS, R.RELOC_SECONDE_CHANCE)
        R.RELOC_EXIGE_CONFLIT, R.RELOC_EXIGE_PAYS_DANS_URL, R.RELOC_CONFLIT_ELARGI_PAYS, R.RELOC_SECONDE_CHANCE = True, True, True, True

    def tearDown(self):
        R.RELOC_EXIGE_CONFLIT, R.RELOC_EXIGE_PAYS_DANS_URL, R.RELOC_CONFLIT_ELARGI_PAYS, R.RELOC_SECONDE_CHANCE = self.sauve

    def test_deplace_si_conflit_et_adresse_sur_le_pays(self):
        e = R.relocaliser(evenement(SOURCEURL="https://x.com/iranian-drone-shot-down", **IRAN_ARME))
        self.assertEqual(e["lieu_motif"], "deplace")
        self.assertEqual(e["ActionGeo_CountryCode"], "IR")
        self.assertEqual(e["lieu_corrige"], "1")

    def test_a4_les_deux_lieux_sont_conserves(self):
        e = R.relocaliser(evenement(SOURCEURL="https://x.com/iranian-drone-shot-down", **IRAN_ARME))
        self.assertEqual(e["lieu_gdelt_pays"], "US")
        self.assertEqual(e["lieu_gdelt_nom"], "Washington, District of Columbia, United States")
        self.assertEqual(e["lieu_acteur_pays"], "IR")

    def test_a1_refus_si_adresse_sans_le_pays(self):
        e = R.relocaliser(evenement(SOURCEURL="https://x.com/opinion/88795", **IRAN_ARME))
        self.assertEqual(e["lieu_motif"], "refus_url_sans_pays")
        self.assertEqual(e["ActionGeo_CountryCode"], "US")          # pas déplacé
        self.assertNotIn("lieu_corrige", e)
        self.assertEqual(e["lieu_acteur_pays"], "IR")                # mais le lieu alternatif est gardé

    def test_a2_refus_sans_conflit(self):
        """Article d'économie : acteur chinois sans type, deux acteurs du même pays, code vague."""
        e = R.relocaliser(evenement(SOURCEURL="https://x.com/china-economy-grows", Actor1CountryCode="CHN",
                                    Actor1Name="CHINA", Actor1Type1Code="GOV"))
        self.assertEqual(e["lieu_motif"], "refus_pas_de_conflit")
        self.assertEqual(e["ActionGeo_CountryCode"], "US")

    def test_a2_elargi_deux_pays_en_conflit(self):
        """RUSSIA contre UKRAINE sans type d'acteur, code 190 : frappe russe, donc déplacé."""
        ev = evenement(SOURCEURL="https://x.com/russian-strike-on-dnipro", Actor1CountryCode="RUS", Actor1Name="RUSSIA",
                       Actor2CountryCode="UKR", Actor2Name="UKRAINE")
        self.assertEqual(R.relocaliser(ev)["lieu_motif"], "deplace")
        R.RELOC_CONFLIT_ELARGI_PAYS = R.RELOC_SECONDE_CHANCE = False    # sans seconde chance, le mot « strike » sauverait le cas
        self.assertEqual(R.relocaliser(ev)["lieu_motif"], "refus_pas_de_conflit")

    def test_seconde_chance(self):
        """Iran seul (acteur d'État) : refusé par A2, mais l'adresse parle de l'Iran et de frappes -> déplacé."""
        ev = evenement(SOURCEURL="https://x.com/us-strikes-iran-qeshm-island", Actor1CountryCode="IRN", Actor1Name="IRAN",
                       Actor1Type1Code="GOV")
        e = R.relocaliser(ev)
        self.assertEqual(e["lieu_motif"], "deplace_seconde_chance")
        self.assertEqual(e["lieu_corrige"], "1")
        R.RELOC_SECONDE_CHANCE = False
        self.assertEqual(R.relocaliser(ev)["lieu_motif"], "refus_pas_de_conflit")

    def test_seconde_chance_exige_pays_et_mot_de_conflit(self):
        sans_conflit = evenement(SOURCEURL="https://x.com/iran-us-midterm-elections", Actor1CountryCode="IRN",
                                 Actor1Name="IRAN", Actor1Type1Code="GOV")
        self.assertEqual(R.relocaliser(sans_conflit)["lieu_motif"], "refus_pas_de_conflit")
        sans_pays = evenement(SOURCEURL="https://x.com/workers-strike-over-pay", Actor1CountryCode="IRN",
                              Actor1Name="IRAN", Actor1Type1Code="GOV")
        self.assertEqual(R.relocaliser(sans_pays)["lieu_motif"], "refus_pas_de_conflit")

    def test_mot_de_conflit_entier(self):
        """« award » ne contient pas « war » : les mots de conflit sont des mots entiers."""
        self.assertFalse(R.url_a_mot_de_conflit(evenement(SOURCEURL="https://x.com/award-winning-film")))
        self.assertTrue(R.url_a_mot_de_conflit(evenement(SOURCEURL="https://x.com/missile-launched")))

    def test_indices_enregistres(self):
        e = R.relocaliser(evenement(SOURCEURL="https://x.com/iranian-drone-shot-down", **IRAN_ARME))
        self.assertEqual((e["lieu_cat_acteurs"], e["lieu_pays_url"], e["lieu_mot_conflit_url"], e["lieu_methode"]),
                         ("arme", "1", "1", "centre_pays"))

    def test_conditions_coupables(self):
        R.RELOC_EXIGE_CONFLIT = R.RELOC_EXIGE_PAYS_DANS_URL = False
        e = R.relocaliser(evenement(SOURCEURL="https://x.com/opinion/88795", **IRAN_ARME))
        self.assertEqual(e["lieu_motif"], "deplace")                 # ancien comportement

    def test_pas_de_lieu_alternatif_hors_etats_unis(self):
        ev = evenement(SOURCEURL="https://x.com/iranian-drone", ActionGeo_CountryCode="IR", **IRAN_ARME)
        self.assertIs(R.relocaliser(ev), ev)
        self.assertNotIn("lieu_motif", ev)

    def test_acteur_americain_seul_pas_de_lieu_alternatif(self):
        ev = evenement(SOURCEURL="https://x.com/shooting-in-dc", Actor1CountryCode="USA", Actor1Type1Code="MIL")
        self.assertNotIn("lieu_motif", R.relocaliser(ev))

    def test_lieu_a_afficher(self):
        e = R.relocaliser(evenement(SOURCEURL="https://x.com/opinion/88795", **IRAN_ARME))
        self.assertEqual(R.lieu_a_afficher(e)[2], "Washington, District of Columbia, United States")
        self.assertEqual(R.lieu_a_afficher(e, "acteur")[2], "Iran")

    def test_lexique_pays_demonymes_et_theatres(self):
        """ref/mots_pays.csv : un article sur le détroit d'Ormuz ou sur Gaza parle bien de l'Iran ou de la Palestine."""
        iran = evenement(SOURCEURL="https://x.com/cargo-vessel-targeted-near-hormuz-strait", **IRAN_ARME)
        self.assertTrue(R.article_parle_du_pays(iran))
        gaza = evenement(SOURCEURL="https://x.com/hamas-rafah-ceasefire", Actor1CountryCode="PSE", Actor1Name="PALESTINIAN")
        self.assertTrue(R.article_parle_du_pays(gaza))

    def test_lexique_evite_les_homonymes(self):
        """Pas de « georgia », « niger » ou « jordan » dans le lexique : États-Unis, Nigeria et basketteur."""
        self.assertNotIn("georgia", R.mots_pays().get("GEO", []))
        self.assertNotIn("niger", R.mots_pays().get("NER", []))
        self.assertNotIn("jordan", R.mots_pays().get("JOR", []))

    def test_mot_court_doit_etre_entier(self):
        israel = evenement(SOURCEURL="https://x.com/idf-strikes-south-lebanon", Actor1CountryCode="ISR", Actor1Type1Code="MIL")
        self.assertTrue(R.article_parle_du_pays(israel))                    # « idf » entier
        autre = evenement(SOURCEURL="https://x.com/idfa-documentary-festival", Actor1CountryCode="ISR", Actor1Type1CountryCode="")
        self.assertFalse(R.article_parle_du_pays(autre))                    # « idfa » n'est pas « idf »

    def test_termes_pays(self):
        t = R._termes_pays({"Actor1CountryCode": "UKR", "Actor1Name": "UKRAINIAN", "Actor1Geo_FullName": "Kyiv, Ukraine"}, "1")
        self.assertTrue({"ukrain", "ukrainian", "kyiv"} <= t)


if __name__ == "__main__":
    unittest.main()
