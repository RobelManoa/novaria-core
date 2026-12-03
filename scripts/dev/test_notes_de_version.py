"""Les notes de version v1.0.0 (GES-13, docs/07-gestion/notes-de-version-v1.0.0.md) disent la même chose que le code, sans réseau.

    Linux   : python3 -m unittest discover -s scripts/dev -p "test_notes_de_version.py"
    Windows : py -3 -m unittest discover -s scripts/dev -p "test_notes_de_version.py"

Critère d'acceptation de GES-13 : la version déployée correspond au tag. Ce test garde ce qui peut l'être hors ligne :

- la version annoncée par chaque service déployé (`app_version`, champ `version` de `/health`) et celle de son `pyproject.toml` sont
  celles des notes ; un changement de l'un sans l'autre fait échouer le test ;
- la révision (`GIT_SHA`) est injectée au build dans chaque service et dans le simulateur ;
- les notes donnent la commande qui relie le tag à la révision déployée (`v1.0.0^{commit}`), pour Linux et pour Windows ;
- les notes disent ce qui n'est pas vérifié, et leurs liens mènent à des fichiers qui existent.

Ce test ne prouve pas que le tag existe ni que la pile démarre : la commande de la section 5 des notes le prouve, tag posé.
"""

import re
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
NOTES = RACINE / "docs" / "07-gestion" / "notes-de-version-v1.0.0.md"
SERVICES = ("collecte", "traitement", "alerte", "reponse")
LIEN = re.compile(r"\[[^\]]*\]\(([^)\s]+)\)")


class Notes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.texte = NOTES.read_text(encoding="utf-8")
        cls.version = re.search(r"Notes de version : Novaria Core v(\d+\.\d+\.\d+)", cls.texte).group(1)

    def test_le_fichier_porte_la_version_de_son_nom(self):
        self.assertEqual(NOTES.name, f"notes-de-version-v{self.version}.md")

    def test_chaque_service_deploye_annonce_la_version_des_notes(self):
        for service in SERVICES:
            config = (RACINE / "services" / service / "app" / "core" / "config.py").read_text(encoding="utf-8")
            projet = (RACINE / "services" / service / "pyproject.toml").read_text(encoding="utf-8")
            with self.subTest(service=service):
                self.assertRegex(config, rf'(?m)^    app_version: str = "{re.escape(self.version)}"$', "app_version diffère des notes")
                self.assertRegex(projet, rf'(?m)^version = "{re.escape(self.version)}"$', "pyproject.toml diffère des notes")

    def test_le_champ_version_de_health_vient_de_app_version(self):
        for service in SERVICES:
            sante = (RACINE / "services" / service / "app" / "api" / "v1" / "health.py").read_text(encoding="utf-8")
            with self.subTest(service=service):
                self.assertIn('"version": settings.app_version', sante)
                self.assertIn('"revision": settings.git_sha', sante)

    def test_la_revision_est_injectee_au_build_de_chaque_service_et_du_simulateur(self):
        compose = (RACINE / "docker-compose.yml").read_text(encoding="utf-8")
        self.assertGreaterEqual(len(re.findall(r'GIT_SHA: "\$\{GIT_SHA:-local\}"', compose)), 5, "GIT_SHA doit être passé au build des services et du simulateur")

    def test_les_notes_donnent_le_lien_tag_revision_pour_les_deux_systemes(self):
        self.assertIn(f"v{self.version}^{{commit}}", self.texte)
        self.assertIn("GIT_SHA=$(git rev-parse", self.texte)  # Linux
        self.assertIn("$env:GIT_SHA = (git rev-parse", self.texte)  # Windows
        self.assertIn("annotée", self.texte, "l'étiquette annotée a deux SHA : il faut dire lequel lire")

    def test_les_notes_disent_ce_qui_n_est_pas_verifie(self):
        section = self.texte.split("## 6. Limites connues et non vérifié")[1].split("\n## ")[0]
        self.assertIn("Windows", section)
        self.assertRegex(section, r"[Nn]on vérifié")
        self.assertIn("personne extérieure", section)

    def test_le_champ_critere_et_la_preuve_sont_cites(self):
        self.assertIn("la version déployée correspond au tag", self.texte)
        self.assertIn("Release GitHub", self.texte)

    def test_les_liens_relatifs_existent(self):
        for cible in LIEN.findall(self.texte):
            if re.match(r"(?:https?:|mailto:|#)", cible):
                continue
            self.assertTrue((NOTES.parent / cible.split("#")[0]).resolve().exists(), f"lien mort : {cible}")


if __name__ == "__main__":
    unittest.main()
