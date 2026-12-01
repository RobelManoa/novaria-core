"""Le retour d'expérience (GES-12, docs/07-gestion/retour-experience.md) et le registre des risques final se tiennent, sans réseau.

    Linux   : python3 -m unittest discover -s scripts/dev -p "test_retour_experience.py"
    Windows : py -3 -m unittest discover -s scripts/dev -p "test_retour_experience.py"

Critère d'acceptation de GES-12 : chaque recommandation est liée à un constat. Le test vérifie :

- chaque action (A-xx) cite au moins un constat (K-xx) qui existe, et chaque constat « Écart » a au moins une action ;
- chaque constat a une preuve et une cause dont la certitude est dite ; chaque action a un responsable, une échéance et un critère ;
- le tableau « Constat vers actions » dit la même chose que le tableau des actions ;
- le registre des risques est cohérent avec le retour d'expérience : références K-xx et A-xx existantes, risques R15 à R19 présents,
  statuts comptés (ouverts, suspendus, clos) égaux à ce que la section 6 annonce, chaque risque relu à la date du 01/12/2026 ;
- les liens relatifs mènent à des fichiers qui existent.

Ce test ne vérifie pas les chiffres du document : `scripts/dev/mesures_projet.py` les recalcule depuis GitHub.
"""

import re
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
GESTION = RACINE / "docs" / "07-gestion"
RETOUR = GESTION / "retour-experience.md"
REGISTRE = GESTION / "registre-risques.md"
RESPONSABLES = {"Daddy", "Manoa", "Les deux"}
LIEN = re.compile(r"\[[^\]]*\]\(([^)\s]+)\)")


def lignes(texte: str, motif: str) -> list[list[str]]:
    """Cellules de chaque ligne de tableau dont la première cellule correspond à `motif`."""
    sortie = []
    for ligne in texte.splitlines():
        if ligne.startswith("|"):
            cellules = [c.strip() for c in ligne.strip().strip("|").split("|")]
            if re.fullmatch(motif, cellules[0].replace("*", "")):
                sortie.append(cellules)
    return sortie


class RetourExperience(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.texte = RETOUR.read_text(encoding="utf-8")
        quatre = [c for c in lignes(cls.texte, r"K-\d\d") if len(c) == 4]
        cls.constats = {c[0]: c for c in quatre if c[1] in ("Réussite", "Écart")}  # ID, type, constat, preuve
        cls.causes = {c[0]: c for c in quatre if c[2].startswith(("Établie", "Probable", "Non établie"))}  # ID, cause, certitude, effet
        cls.actions = [c for c in lignes(cls.texte, r"A-\d\d") if len(c) == 6]
        cls.registre = REGISTRE.read_text(encoding="utf-8")

    def test_il_y_a_des_constats_et_des_actions(self):
        self.assertGreaterEqual(len(self.constats), 10)
        self.assertGreaterEqual(len(self.actions), 10)
        self.assertEqual(sorted(self.constats), [f"K-{i:02d}" for i in range(1, len(self.constats) + 1)], "numéros de constats avec un trou")

    def test_chaque_constat_a_un_type_une_preuve_une_cause_et_sa_certitude(self):
        for k, c in self.constats.items():
            self.assertTrue(c[2] and c[3], f"{k} : constat ou preuve vide")
        for k in self.constats:
            self.assertIn(k, self.causes, f"{k} : pas de ligne « cause et certitude »")
            self.assertTrue(self.causes[k][1] and self.causes[k][3], f"{k} : cause ou effet vide")

    def test_chaque_action_a_responsable_echeance_critere_et_cite_un_constat_qui_existe(self):
        for a in self.actions:
            self.assertTrue(all(a), f"{a[0]} : cellule vide")
            self.assertIn(a[3], RESPONSABLES, f"{a[0]} : responsable invalide")
            cites = re.findall(r"K-\d\d", a[1])
            self.assertTrue(cites, f"{a[0]} : aucun constat cité")
            for k in cites:
                self.assertIn(k, self.constats, f"{a[0]} cite {k}, qui n'existe pas")

    def test_chaque_ecart_a_au_moins_une_action(self):
        cites = {k for a in self.actions for k in re.findall(r"K-\d\d", a[1])}
        for k, c in self.constats.items():
            if c[1] == "Écart":
                self.assertIn(k, cites, f"{k} est un écart sans action")

    def test_le_tableau_constat_vers_actions_dit_la_meme_chose_que_les_actions(self):
        attendu: dict[str, set[str]] = {}
        for a in self.actions:
            for k in re.findall(r"K-\d\d", a[1]):
                attendu.setdefault(k, set()).add(a[0])
        bloc = self.texte.split("### Constat vers actions")[1].split("\n## ")[0]
        lu = {c[0]: set(re.findall(r"A-\d\d", c[1])) for c in lignes(bloc, r"K-\d\d") if len(c) == 2}
        self.assertEqual(lu, attendu)

    def test_les_liens_relatifs_existent(self):
        for fichier in (RETOUR, REGISTRE):
            for cible in LIEN.findall(fichier.read_text(encoding="utf-8")):
                if re.match(r"(?:https?:|mailto:|#)", cible):
                    continue
                self.assertTrue((fichier.parent / cible.split("#")[0]).resolve().exists(), f"{fichier.name} : lien mort {cible}")


class RegistreFinal(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.retour = RETOUR.read_text(encoding="utf-8")
        cls.registre = REGISTRE.read_text(encoding="utf-8")
        cls.risques = {r[0]: r for r in lignes(cls.registre, r"R\d+") if len(r) == 8}
        cls.constats = set(re.findall(r"(?m)^\| (K-\d\d) \| (?:Réussite|Écart) \|", cls.retour))
        cls.actions = set(re.findall(r"(?m)^\| (A-\d\d) \|", cls.retour))

    def test_les_dix_neuf_risques_sont_la_et_aucune_ligne_n_a_ete_supprimee(self):
        self.assertEqual(sorted(self.risques, key=lambda r: int(r[1:])), [f"R{i}" for i in range(1, 20)])

    def test_les_risques_ajoutes_par_la_revue_finale_sont_la(self):
        for r in ("R15", "R16", "R17", "R18", "R19"):
            self.assertIn("01/12/2026", self.risques[r][7], r)
            self.assertIn(r, self.registre.split("## Origine des risques")[1], f"{r} absent de la table d'origine")

    def test_chaque_risque_a_ete_relu_le_01_12_2026(self):
        for r, cellules in self.risques.items():
            self.assertIn("01/12/2026", cellules[7], f"{r} : statut non relu à la date de la revue finale")

    def test_les_statuts_comptes_sont_ceux_que_le_retour_d_experience_annonce(self):
        statuts = [c[7].split()[0].strip(",:(") for c in self.risques.values()]
        compte = {s: statuts.count(s) for s in ("Ouvert", "Suspendu", "Clos")}
        self.assertEqual(sum(compte.values()), len(self.risques), f"statut inconnu : {statuts}")
        annonce = re.search(r"(\d+) ouverts, (\d+) suspendu, (\d+) clos", self.retour)
        self.assertIsNotNone(annonce)
        self.assertEqual((compte["Ouvert"], compte["Suspendu"], compte["Clos"]), tuple(int(x) for x in annonce.groups()))
        self.assertTrue(self.risques["R12"][7].startswith("Clos"), "R12 doit être clos avec sa preuve")

    def test_les_references_du_registre_existent_dans_le_retour_d_experience(self):
        for k in re.findall(r"\bK-\d\d\b", self.registre):
            self.assertIn(k, self.constats, f"le registre cite {k}, absent du retour d'expérience")
        for a in re.findall(r"\bA-\d\d\b", self.registre):
            self.assertIn(a, self.actions, f"le registre cite {a}, absent du retour d'expérience")
        for r in re.findall(r"\bR\d+\b", self.retour):
            self.assertIn(r, self.risques, f"le retour d'expérience cite {r}, absent du registre")

    def test_la_section_6_traite_chaque_risque(self):
        section = self.retour.split("## 6. Mise à jour du registre des risques")[1].split("\n## ")[0]
        for r in self.risques:
            self.assertRegex(section, rf"\| \**{r}\b", f"{r} absent de la section 6")


if __name__ == "__main__":
    unittest.main()
