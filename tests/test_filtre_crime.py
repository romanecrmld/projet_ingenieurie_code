"""Tests du filtre « criminalité locale » (regles.py, point 2.1 de reprise/qualite/FRAGILITES.md).

Lancer : python3 -m unittest discover -s tests
Liste d'adresses connues (piste 4) : des conflits à garder, des faits divers à retirer, des cas qui
trompaient l'ancien filtre par fragments. Aucune donnée GDELT nécessaire.
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "python"))
import regles as R                       # noqa: E402
from gdelt_schema import COLONNES_EVENTS  # noqa: E402


def evenement(url, pays="", **champs):
    e = {c: "" for c in COLONNES_EVENTS}
    e.update({"SOURCEURL": "https://exemple.org/" + url, "ActionGeo_CountryCode": pays, "EventCode": "190",
              "EventRootCode": "19"})
    e.update(champs)
    return e


ARME = dict(Actor1Type1Code="REB")       # un acteur armé

# (adresse, pays FIPS du lieu, champs, motif attendu) : motif None = l'évènement est gardé
FAITS_DIVERS_RETIRES = [
    ("man-charged-with-murder-after-stabbing", "US", {}, "crime"),
    ("gang-members-arrested-in-london", "UK", {}, "crime"),
    ("trial-of-former-president-begins", "US", {}, "crime"),
    ("suspected-thief-caught-on-camera", "US", {}, "crime"),
    ("two-suspected-in-robbery", "US", {}, "crime"),
    ("deputies-respond-to-shooting", "US", {}, "crime"),
    ("life-imprisonment-for-man-who-killed-girlfriend", "SF", {}, "crime"),
    ("accidental-shooting-at-gun-range", "US", {}, "crime"),
    ("drugged-driver-crashes-car", "US", {}, "crime"),
    ("gang-leader-sentenced-in-glasgow", "UK", {}, "crime"),
    ("kidnappers-demand-ransom-in-lagos", "US", {}, "crime_ambigu"),         # lieu hors zone armée : retiré
    ("cartel-informant-arrested-in-texas", "US", {}, "crime"),
    ("drug-bust-in-ohio", "US", {}, "crime_ambigu"),
]

CONFLITS_GARDES = [
    ("haiti-gang-attack-kills-12", "HA", ARME),
    ("nigeria-bandits-kidnap-students", "NI", ARME),
    ("matamoros-cartel-raid-six-dead", "MX", dict(EventCode="195")),         # code de conflit
    ("gunmen-kidnap-two-in-plateau", "NI", ARME),
]

FAUX_POSITIFS_DE_L_ANCIEN_FILTRE = [
    "industrial-park-reopens",           # « trial »
    "courtesy-visit-to-the-minister",    # « court »
    "titans-injury-report-for-sunday",   # « jury »
    "sussex-strategy-group-hosts-party",  # « sex- »
    "sensex-rises-350-points",           # « sex- »
    "driver-discharged-from-hospital",   # « charged »
]


class TestFiltreCrime(unittest.TestCase):
    def setUp(self):
        self.sauve = (R.CRIME_MOTS_ENTIERS, R.CRIME_ZONES_ARMEES, R.CRIME_AMBIGUS_EXIGE_CONFLIT, R.CONFLIT_MOTS_ENTIERS)
        R.CRIME_MOTS_ENTIERS = R.CRIME_ZONES_ARMEES = R.CRIME_AMBIGUS_EXIGE_CONFLIT = R.CONFLIT_MOTS_ENTIERS = True

    def tearDown(self):
        (R.CRIME_MOTS_ENTIERS, R.CRIME_ZONES_ARMEES, R.CRIME_AMBIGUS_EXIGE_CONFLIT, R.CONFLIT_MOTS_ENTIERS) = self.sauve

    def test_faits_divers_retires(self):
        for url, pays, champs, attendu in FAITS_DIVERS_RETIRES:
            with self.subTest(url=url):
                self.assertEqual(R.motif_crime_local(evenement(url, pays, **champs))[0], attendu)

    def test_conflits_armes_gardes(self):
        for url, pays, champs in CONFLITS_GARDES:
            with self.subTest(url=url):
                self.assertIsNone(R.motif_crime_local(evenement(url, pays, **champs))[0])

    def test_piste_1_mots_entiers(self):
        """Les fragments qui trompaient l'ancien filtre ne retirent plus rien."""
        for url in FAUX_POSITIFS_DE_L_ANCIEN_FILTRE:
            with self.subTest(url=url):
                self.assertIsNone(R.motif_crime_local(evenement(url, "US"))[0])
                R.CRIME_MOTS_ENTIERS = False                                 # l'ancien filtre se trompait
                self.assertIsNotNone(R.motif_crime_local(evenement(url, "US"))[0])
                R.CRIME_MOTS_ENTIERS = True

    def test_piste_2_zone_armee_sans_conflit_retire(self):
        """Piste 2b : en zone de violence armée, un mot ambigu sans acteur armé ni code de conflit retire quand même."""
        e = evenement("governor-seeks-death-penalty-for-kidnappers", "NI", Actor1Type1Code="GOV")
        self.assertEqual(R.motif_crime_local(e)[0], "crime_ambigu")
        R.CRIME_AMBIGUS_EXIGE_CONFLIT = False
        self.assertIsNone(R.motif_crime_local(e)[0])                         # piste 2 seule : gardé

    def test_piste_2_pays_de_l_acteur_compte(self):
        """Une dépêche américaine sur un acteur haïtien n'est pas retirée : le pays de l'acteur compte."""
        e = evenement("haitian-gang-attack-kills-12", "US", Actor1CountryCode="HTI", Actor1Type1Code="REB")
        self.assertEqual(R.pays_concernes(e) & R.ZONES_VIOLENCE_ARMEE_CRIMINELLE, {"HA"})
        self.assertIsNone(R.motif_crime_local(e)[0])

    def test_piste_3_trace_du_motif(self):
        motif, mot = R.motif_ecartement(evenement("man-arrested-after-stabbing", "US"))
        self.assertEqual((motif, mot), ("crime", "arrested"))
        self.assertEqual(R.motif_ecartement(evenement("army-shells-city", "UP", **ARME))[0], "garde")
        self.assertEqual(R.motif_ecartement(evenement("quiet-day", "US", EventCode="010", EventRootCode="01"))[0],
                         "code_non_conflit")

    def test_ancien_comportement_disponible(self):
        R.CRIME_MOTS_ENTIERS = False
        self.assertEqual(R.motif_crime_local(evenement("haiti-gang-attack-kills-12", "HA", **ARME))[0], "crime_ancien")

    def test_2_2_couple_annule_le_filtre(self):
        """Point 2.2, corrigé le 06/11/2026 : « coup » ne trouve plus « couple »."""
        self.assertTrue(R.est_crime_local(evenement("couple-charged-with-theft", "US")))

    def test_2_2_crisis_annule_le_filtre(self):
        """Point 2.2, corrigé : « isis » ne trouve plus « crisis »."""
        self.assertTrue(R.est_crime_local(evenement("man-arrested-after-crisis-talks", "US")))


    def test_2_2_mots_entiers(self):
        """Les mots de conflit entiers protègent toujours un conflit ; les fragments ne protègent plus un fait divers."""
        gardes = ["man-arrested-after-coup-attempt", "soldiers-arrested-for-murder-in-gaza", "court-martial-of-army-officer",
                  "isis-suspect-arrested", "war-crimes-trial-opens", "drone-strike-suspect-killed"]
        retires = ["award-winning-chef-charged-with-theft", "warrant-issued-for-arrest-of-singer",
                   "bombay-court-sentences-man", "shell-company-owner-jailed", "couple-arrested-in-crisis-hotline-scam"]
        for url in gardes:
            with self.subTest(url=url):
                self.assertFalse(R.est_crime_local(evenement(url, "US")))
        for url in retires:
            with self.subTest(url=url):
                self.assertTrue(R.est_crime_local(evenement(url, "US")))
        R.CONFLIT_MOTS_ENTIERS = False                     # l'ancien comportement laissait passer ces faits divers
        self.assertFalse(R.est_crime_local(evenement("award-winning-chef-charged-with-theft", "US")))
        R.CONFLIT_MOTS_ENTIERS = True


if __name__ == "__main__":
    unittest.main()
