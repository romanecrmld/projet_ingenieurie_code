"""Tests du déploiement : mise à jour des données (python/mise_a_jour.py), serveur HTML (python/serveur.py) et scripts
de déploiement (deploy.sh, docker/entrypoint.sh, Dockerfile, docker-compose.yml).

Aucun appel réseau vers GDELT : les téléchargements sont simulés. Le serveur est démarré sur un port local libre.
"""
import http.client
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import zipfile
from datetime import datetime, timezone
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "python"))
sys.path.insert(0, str(RACINE / "tests"))
import mise_a_jour as M      # noqa: E402
import serveur as S          # noqa: E402


def zip_valide(contenu=b""):
    tampon = io.BytesIO()
    with zipfile.ZipFile(tampon, "w") as z:
        z.writestr("x.export.CSV", contenu)
    return tampon.getvalue()


NOW = datetime(2026, 11, 6, 12, 7, tzinfo=timezone.utc)


class TestTelechargement(unittest.TestCase):
    def setUp(self):
        self.dossier = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.dossier, ignore_errors=True)

    def test_horodatages(self):
        h = M.horodatages(NOW, 1)
        # à 12h07, le quart d'heure de 12h00 est en cours de publication : on commence au précédent
        self.assertEqual(h, ["20261106114500", "20261106113000", "20261106111500", "20261106110000"])
        self.assertEqual(len(M.horodatages(NOW, 24)), 96)

    def test_telechargement_atomique(self):
        etat = M.telecharger(self.dossier, "20261106120000", ouvrir=lambda u: zip_valide())
        self.assertEqual(etat, "telecharge")
        self.assertTrue((self.dossier / "20261106120000.export.CSV.zip").exists())
        self.assertFalse(list(self.dossier.glob("*.part")))
        self.assertEqual(M.telecharger(self.dossier, "20261106120000", ouvrir=lambda u: self.fail("pas de réseau")), "present")

    def test_fichier_invalide_ou_reseau_en_panne(self):
        self.assertEqual(M.telecharger(self.dossier, "20261106120000", ouvrir=lambda u: b"pas un zip"), "absent")
        def panne(u):
            raise urllib.error.URLError("hors ligne")
        self.assertEqual(M.telecharger(self.dossier, "20261106121500", ouvrir=panne), "absent")
        self.assertFalse(list(self.dossier.iterdir()))                 # rien de laissé derrière

    def test_essais_limites(self):
        deja = ["20261106120000"] * M.MAX_ESSAIS
        self.assertEqual(M.telecharger(self.dossier, "20261106120000", ouvrir=lambda u: self.fail("redemandé"), absents=deja),
                         "abandonne")

    def test_mise_a_jour_complete_et_nettoyage(self):
        (self.dossier / "20261101000000.export.CSV.zip").write_bytes(zip_valide())      # hors fenêtre
        r = M.mise_a_jour(self.dossier, self.dossier / "sortie", 1, ouvrir=lambda u: zip_valide(), maintenant=NOW, calculer=False)
        self.assertEqual((r["telecharge"], r["supprime"], r["disponibles"]), (4, 1, 4))
        self.assertTrue((self.dossier / "absents.txt").exists())

    def test_fenetre_courte_ne_supprime_pas_la_fenetre_longue(self):
        """Première mise à jour rapide (3 h) : les fichiers de la fenêtre de 24 h sont conservés (conserver=24)."""
        ancien = M.horodatages(NOW, 20)[-1]
        (self.dossier / f"{ancien}.export.CSV.zip").write_bytes(zip_valide())
        r = M.mise_a_jour(self.dossier, self.dossier / "s", 1, ouvrir=lambda u: zip_valide(), maintenant=NOW, calculer=False, conserver=24)
        self.assertEqual(r["supprime"], 0)
        self.assertTrue((self.dossier / f"{ancien}.export.CSV.zip").exists())

    def test_reseau_totalement_en_panne_garde_les_donnees(self):
        def panne(u):
            raise urllib.error.URLError("hors ligne")
        sortie = self.dossier / "app"
        sortie.mkdir()
        (sortie / "conflits.json").write_text('{"evenements": []}', encoding="utf-8")
        r = M.mise_a_jour(self.dossier, sortie, 1, ouvrir=panne, maintenant=NOW, api=False)
        self.assertEqual(r["disponibles"], 0)
        self.assertEqual(json.loads((sortie / "conflits.json").read_text(encoding="utf-8")), {"evenements": []})


class TestApiDansLaMiseAJour(unittest.TestCase):
    """L'appel d'API est un plus : son échec ne doit jamais empêcher la mise à jour (réponses simulées, aucun réseau)."""

    def setUp(self):
        self.dossier = Path(tempfile.mkdtemp())
        # un fichier GDELT minimal pour que le calcul des données ait lieu
        self.zip = zip_valide(b"")

    def tearDown(self):
        shutil.rmtree(self.dossier, ignore_errors=True)

    def lancer(self, api):
        return M.mise_a_jour(self.dossier / "donnees", self.dossier / "app", 1, ouvrir=lambda u: self.zip,
                             maintenant=NOW, api=api)

    def test_api_reussie(self):
        r = self.lancer(lambda sortie: {"disponible": True, "articles": 12})
        self.assertEqual(r["api"], "ok")

    def test_api_refusee_n_arrete_pas_la_mise_a_jour(self):
        r = self.lancer(lambda sortie: {"disponible": False, "raison": "limite de débit atteinte (code 429)"})
        self.assertIn("429", r["api"])
        self.assertEqual(r["disponibles"], 4)                                   # les fichiers sont bien là

    def test_api_qui_plante_n_arrete_pas_la_mise_a_jour(self):
        def plante(sortie):
            raise RuntimeError("bug imprévu")
        r = self.lancer(plante)
        self.assertIn("bug imprévu", r["api"])
        self.assertEqual(r["disponibles"], 4)

    def test_api_desactivee(self):
        self.assertNotIn("api", self.lancer(False))


class TestVerrou(unittest.TestCase):
    def setUp(self):
        self.dossier = Path(tempfile.mkdtemp())
        self.verrou = self.dossier / ".verrou"

    def tearDown(self):
        shutil.rmtree(self.dossier, ignore_errors=True)

    def test_exclusion_mutuelle(self):
        with M.Verrou(self.verrou):
            with self.assertRaises(RuntimeError):
                with M.Verrou(self.verrou):
                    pass
        self.assertFalse(self.verrou.exists())                         # libéré à la sortie

    def test_verrou_d_un_processus_mort_repris(self):
        self.verrou.mkdir()
        (self.verrou / "pid").write_text("999999999", encoding="utf-8")   # aucun processus n'a ce numéro
        with M.Verrou(self.verrou):
            self.assertEqual((self.verrou / "pid").read_text(encoding="utf-8"), str(os.getpid()))

    def test_verrou_d_un_processus_vivant_respecte(self):
        self.verrou.mkdir()
        (self.verrou / "pid").write_text(str(os.getpid()), encoding="utf-8")
        with self.assertRaises(RuntimeError):
            with M.Verrou(self.verrou):
                pass

    def test_verrou_trop_vieux_repris(self):
        self.verrou.mkdir()
        (self.verrou / "pid").write_text(str(os.getpid()), encoding="utf-8")
        vieux = time.time() - M.VERROU_PERIME - 60
        os.utime(self.verrou, (vieux, vieux))
        with M.Verrou(self.verrou):
            pass

    def test_processus_vivant(self):
        self.assertTrue(M.processus_vivant(os.getpid()))
        self.assertFalse(M.processus_vivant(999999999))
        self.assertFalse(M.processus_vivant(0))


class TestServeurHtml(unittest.TestCase):
    """Le serveur de l'interface (python/serveur.py) : fichiers statiques, données générées, santé, sécurité."""

    @classmethod
    def setUpClass(cls):
        cls.dossier = Path(tempfile.mkdtemp())
        cls.site = cls.dossier / "site"
        cls.donnees = cls.dossier / "data"
        cls.site.mkdir()
        cls.donnees.mkdir()
        (cls.site / "index.html").write_text("<!doctype html><title>x</title>", encoding="utf-8")
        (cls.site / "carte.js").write_text("console.log(1)", encoding="utf-8")
        (cls.site / "secret.py").write_text("MOT_DE_PASSE = 1", encoding="utf-8")
        (cls.site / "brouillon.tmp").write_text("x", encoding="utf-8")
        (cls.dossier / "hors_site.txt").write_text("ne doit jamais sortir", encoding="utf-8")
        (cls.donnees / "conflits.json").write_text('{"evenements": []}', encoding="utf-8")
        (cls.donnees / "presse.json").write_text('{"disponible": true, "articles": 3}', encoding="utf-8")
        cls.serveur = S.creer_serveur(cls.site, cls.donnees, "127.0.0.1", 0)
        cls.port = cls.serveur.server_address[1]
        cls.fil = threading.Thread(target=cls.serveur.serve_forever, daemon=True)
        cls.fil.start()

    @classmethod
    def tearDownClass(cls):
        cls.serveur.shutdown()
        cls.serveur.server_close()
        shutil.rmtree(cls.dossier, ignore_errors=True)

    def requete(self, chemin, methode="GET"):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        c.request(methode, chemin)
        r = c.getresponse()
        corps = r.read()
        c.close()
        return r, corps

    def test_page_et_script(self):
        r, corps = self.requete("/")
        self.assertEqual(r.status, 200)
        self.assertIn(b"<title>x</title>", corps)
        self.assertEqual(self.requete("/carte.js")[0].status, 200)

    def test_donnees_generees_viennent_du_dossier_de_donnees(self):
        r, corps = self.requete("/conflits.json")
        self.assertEqual((r.status, json.loads(corps)), (200, {"evenements": []}))
        self.assertEqual(r.getheader("Cache-Control"), "no-store")
        self.assertEqual(self.requete("/absents.json")[0].status, 404)          # pas encore généré : 404, pas d'erreur

    def test_presse_json_servi_sans_cache(self):
        r, corps = self.requete("/presse.json")
        self.assertEqual((r.status, json.loads(corps)["articles"]), (200, 3))
        self.assertEqual(r.getheader("Cache-Control"), "no-store")

    def test_sante(self):
        r, corps = self.requete("/sante")
        etat = json.loads(corps)
        self.assertEqual((r.status, etat["statut"], etat["donnees_presentes"]), (200, "ok", True))
        self.assertIsInstance(etat["age_donnees_secondes"], int)

    def test_fichiers_non_web_et_sortie_du_dossier_refuses(self):
        for chemin in ("/secret.py", "/brouillon.tmp", "/../hors_site.txt", "/%2e%2e/hors_site.txt", "/..%2fhors_site.txt"):
            with self.subTest(chemin=chemin):
                r, corps = self.requete(chemin)
                self.assertEqual(r.status, 404)
                self.assertNotIn(b"ne doit jamais sortir", corps)
                self.assertNotIn(b"MOT_DE_PASSE", corps)

    def test_pas_de_liste_de_dossier(self):
        (self.site / "vide").mkdir(exist_ok=True)
        self.assertEqual(self.requete("/vide/")[0].status, 404)

    def test_en_tetes_de_securite(self):
        r, _ = self.requete("/")
        self.assertEqual(r.getheader("X-Content-Type-Options"), "nosniff")
        self.assertEqual(r.getheader("X-Frame-Options"), "DENY")
        self.assertEqual(r.getheader("Referrer-Policy"), "no-referrer")
        self.assertIn("default-src 'self'", r.getheader("Content-Security-Policy"))
        self.assertNotIn("Python", r.getheader("Server") or "")                 # pas de version de Python annoncée

    def test_seulement_get_et_head(self):
        self.assertEqual(self.requete("/", "HEAD")[0].status, 200)
        self.assertIn(self.requete("/", "POST")[0].status, (501, 405))
        self.assertIn(self.requete("/conflits.json", "DELETE")[0].status, (501, 405))

    def test_csp_du_serveur_identique_a_celle_de_la_page(self):
        html = (RACINE / "site" / "index.html").read_text(encoding="utf-8")
        for directive in ("script-src 'self' https://unpkg.com", "connect-src 'self'", "base-uri 'none'"):
            self.assertIn(directive, html)
            self.assertIn(directive, S.CSP)

    def test_port_deja_utilise(self):
        with self.assertRaises(OSError):
            S.creer_serveur(self.site, self.donnees, "127.0.0.1", self.port).server_close()
        self.assertEqual(S.main(["--site", str(self.dossier / "absent"), "--port", "0"]), 2)


class TestScriptsDeDeploiement(unittest.TestCase):
    def bash(self, *args, **kw):
        return subprocess.run(["bash", str(RACINE / "deploy.sh"), *args], capture_output=True, text=True, cwd=RACINE, **kw)

    def test_pas_de_trace_de_streamlit(self):
        """L'interface est du HTML : plus de dossier d'application ni de configuration Streamlit."""
        self.assertFalse((RACINE / "app").exists())
        self.assertFalse((RACINE / ".streamlit").exists())
        for f in ("deploy.sh", "Dockerfile", "docker-compose.yml", "docker/entrypoint.sh", "requirements.txt"):
            self.assertNotIn("streamlit", (RACINE / f).read_text(encoding="utf-8").lower(), f)

    @unittest.skipUnless(shutil.which("bash"), "bash absent")
    def test_aide_et_argument_inconnu(self):
        r = self.bash("help")
        self.assertEqual(r.returncode, 0)
        self.assertIn("./deploy.sh docker", r.stdout)
        r = self.bash("n-importe-quoi")
        self.assertEqual(r.returncode, 2)
        self.assertIn("argument inconnu", r.stderr)

    def test_scripts_en_lf_et_shebang(self):
        for chemin in (RACINE / "deploy.sh", RACINE / "maj.sh", RACINE / "lancer.sh", RACINE / "docker" / "entrypoint.sh",
                       RACINE / "Dockerfile", RACINE / "docker-compose.yml", RACINE / "python" / "serveur.py",
                       RACINE / "python" / "mise_a_jour.py"):
            brut = chemin.read_bytes()
            self.assertNotIn(b"\r\n", brut, f"{chemin.name} contient des fins de ligne Windows")
            if chemin.suffix == ".sh":
                self.assertTrue(brut.startswith(b"#!/"), f"{chemin.name} sans shebang")

    def test_gitattributes_force_lf(self):
        ga = (RACINE / ".gitattributes").read_text(encoding="utf-8")
        for motif in ("*.sh text eol=lf", "Dockerfile text eol=lf"):
            self.assertIn(motif, ga)

    def test_dockerfile(self):
        d = (RACINE / "Dockerfile").read_text(encoding="utf-8")
        self.assertRegex(d, r"(?m)^FROM python:3\.\d+-slim")
        self.assertRegex(d, r"(?m)^USER carte")                         # pas en root
        self.assertIn("HEALTHCHECK", d)
        self.assertIn("EXPOSE 8080", d)
        self.assertRegex(d, r'ENTRYPOINT \["bash", "docker/entrypoint.sh"\]')
        self.assertLess(d.index("COPY requirements.txt"), d.index("COPY --chown=carte:carte site"))   # cache des dépendances
        self.assertNotRegex(d, r"(?i)(password|token|secret)\s*=")       # aucun secret dans l'image

    def test_chaque_copie_du_dockerfile_existe(self):
        d = (RACINE / "Dockerfile").read_text(encoding="utf-8")
        for m in re.finditer(r"(?m)^COPY (?:--chown=\S+ )?(\S+) ", d):
            self.assertTrue((RACINE / m.group(1)).exists(), f"COPY {m.group(1)} : introuvable")

    def test_dockerignore_ne_retire_rien_d_utile(self):
        ign = (RACINE / ".dockerignore").read_text(encoding="utf-8").split()
        for utile in ("site", "python", "ref", "docker", "requirements.txt", "maj.sh"):
            self.assertNotIn(utile, ign, f"{utile} exclu de l'image alors que le Dockerfile le copie")
        self.assertIn(".env", ign)                                      # les secrets restent hors de l'image

    def test_compose(self):
        c = (RACINE / "docker-compose.yml").read_text(encoding="utf-8")
        for attendu in (':8080"', "healthcheck", "/sante", "no-new-privileges", "cap_drop", "restart: unless-stopped", "volumes:"):
            self.assertIn(attendu, c)

    def test_requirements_et_pyproject(self):
        req = (RACINE / "requirements.txt").read_text(encoding="utf-8")
        lignes = [l for l in req.splitlines() if l.strip() and not l.lstrip().startswith("#")]
        for l in lignes:                                                # toute dépendance ajoutée doit être fixée
            self.assertRegex(l, r"^[A-Za-z0-9_.\-]+==\d", f"dépendance non fixée : {l}")
        py = (RACINE / "pyproject.toml").read_text(encoding="utf-8")
        self.assertIn("requires-python", py)
        self.assertNotIn("streamlit", (req + py).lower())


if __name__ == "__main__":
    unittest.main()
