#!/usr/bin/env python3
"""Recalcule depuis GitHub les chiffres du retour d'expérience (docs/07-gestion/retour-experience.md, issue GES-12).

    Linux   : python3 scripts/dev/mesures_projet.py [--jobs] [--json] [--depot PROPRIETAIRE/NOM]
    Windows : py -3 scripts/dev/mesures_projet.py [--jobs] [--json] [--depot PROPRIETAIRE/NOM]

Lecture seule : l'outil appelle `gh` (GitHub CLI, déjà connecté) et n'écrit rien dans GitHub ni dans le dépôt.
`--jobs` ajoute le détail des jobs de la CI qui ont échoué : un appel par exécution en échec, environ deux minutes.

Les mesures sont des faits d'un jour (rapport daté). Une issue « fermée » n'est pas une issue « livrée » : la date de
fermeture dit quand quelqu'un a fermé l'issue, pas quand le livrable est arrivé dans `main`.
"""

from __future__ import annotations

import argparse
import collections
import datetime as dt
import json
import re
import statistics
import subprocess
import sys

DEPOT = "RobelManoa/novaria-core"
ROBOTS = {"app/dependabot"}
CONTROLES = {"sonarqube", "snyk", "docker", "gitleaks"}  # contrôles de sécurité et de qualité de la CI
BRANCHES_PROTEGEES = {"main"}
RE_FERME = re.compile(r"(?i)\b(?:closes|fixes|resolves)\s+#\d+")


def instant(texte: str) -> dt.datetime:
    return dt.datetime.fromisoformat(texte.replace("Z", "+00:00"))


def mesurer(issues: list[dict], jalons: list[dict], prs: list[dict], runs: list[dict], jobs: dict[str, list[str]] | None = None) -> dict:
    """Toutes les mesures à partir des données brutes de GitHub (fonction pure, testée sans réseau)."""
    sortie: dict = {}

    # --- issues ---
    echeances = {j["title"]: (j.get("due_on") or "")[:10] for j in jalons}
    par_jalon: dict[str, dict] = {}
    for i in issues:
        nom = (i.get("milestone") or {}).get("title", "-")
        bloc = par_jalon.setdefault(nom, {"ouvertes": 0, "fermees": 0, "fermees_apres_echeance": 0, "derniere_fermeture": ""})
        if i["state"] == "closed":
            bloc["fermees"] += 1
            jour = (i.get("closed_at") or "")[:10]
            bloc["derniere_fermeture"] = max(bloc["derniere_fermeture"], jour)
            if echeances.get(nom) and jour > echeances[nom]:
                bloc["fermees_apres_echeance"] += 1
        else:
            bloc["ouvertes"] += 1
    sortie["issues"] = {
        "total": len(issues),
        "fermees": sum(1 for i in issues if i["state"] == "closed"),
        "creees_avant_le_18_10": sum(1 for i in issues if i["created_at"][:10] < "2026-10-18"),
        "derniere_creation": max((i["created_at"][:10] for i in issues), default=""),
        "derniere_fermeture": max((i["closed_at"][:10] for i in issues if i.get("closed_at")), default=""),
        "par_jalon": dict(sorted(par_jalon.items())),
    }

    # --- pull requests ---
    humaines = [p for p in prs if p["author"]["login"] not in ROBOTS and p["state"] == "MERGED"]
    par_base: dict[str, dict] = {}
    for p in humaines:
        bloc = par_base.setdefault(p["baseRefName"], {"fusionnees": 0, "approuvees_par_l_autre": 0, "fusionnees_par_leur_auteur": 0})
        bloc["fusionnees"] += 1
        auteur = p["author"]["login"]
        if any(r["state"] == "APPROVED" and r["author"]["login"] != auteur for r in p.get("reviews", [])):
            bloc["approuvees_par_l_autre"] += 1
        if (p.get("mergedBy") or {}).get("login") == auteur:
            bloc["fusionnees_par_leur_auteur"] += 1
    delais = [(instant(p["mergedAt"]) - instant(p["createdAt"])).total_seconds() / 3600 for p in humaines]
    sortie["pull_requests"] = {
        "total": len(prs),
        "humaines_fusionnees": len(humaines),
        "par_auteur": dict(collections.Counter(p["author"]["login"] for p in humaines)),
        "par_branche_cible": dict(sorted(par_base.items())),
        "avec_closes": sum(1 for p in humaines if RE_FERME.search(p.get("body") or "")),
        "delai_median_heures": round(statistics.median(delais), 1) if delais else None,
        "robots": sum(1 for p in prs if p["author"]["login"] in ROBOTS),
    }

    # --- CI ---
    echecs = [r for r in runs if r["conclusion"] == "failure"]
    ci = {"executions": len(runs), "echecs": len(echecs), "annulees": sum(1 for r in runs if r["conclusion"] == "cancelled"),
          "par_evenement": {e: dict(collections.Counter(r["conclusion"] for r in runs if r["event"] == e)) for e in sorted({r["event"] for r in runs})}}
    if jobs is not None:
        compte = collections.Counter(nom for r in echecs for nom in jobs.get(str(r["databaseId"]), []))
        seulement_controles = [r for r in echecs if jobs.get(str(r["databaseId"])) and set(jobs[str(r["databaseId"])]) <= CONTROLES]
        ci["jobs_en_echec"] = dict(compte.most_common())
        ci["echecs_uniquement_sur_controles"] = len(seulement_controles)
    sortie["ci"] = ci
    return sortie


def rapport(m: dict) -> str:
    i, p, c = m["issues"], m["pull_requests"], m["ci"]
    lignes = [
        f"Issues : {i['fermees']} fermées sur {i['total']} ; {i['creees_avant_le_18_10']} créées avant le 18/10 ; dernière création {i['derniere_creation']}, dernière fermeture {i['derniere_fermeture']}",
        "Par jalon (ouvertes / fermées / fermées après l'échéance / dernière fermeture) :",
    ]
    lignes += [f"  {nom[:44]:44} {b['ouvertes']:3} {b['fermees']:3} {b['fermees_apres_echeance']:3}  {b['derniere_fermeture']}" for nom, b in i["par_jalon"].items()]
    lignes += [
        f"Pull requests : {p['total']} au total dont {p['robots']} de robots ; {p['humaines_fusionnees']} humaines fusionnées {p['par_auteur']} ; délai médian {p['delai_median_heures']} h ; {p['avec_closes']} avec « Closes #n »",
        "Par branche cible (fusionnées / approuvées par l'autre membre / fusionnées par leur auteur) :",
    ]
    lignes += [f"  {nom:14} {b['fusionnees']:3} {b['approuvees_par_l_autre']:3} {b['fusionnees_par_leur_auteur']:3}" for nom, b in p["par_branche_cible"].items()]
    lignes.append(f"CI : {c['executions']} exécutions, {c['echecs']} en échec ({100 * c['echecs'] / max(1, c['executions']):.1f} %), {c['annulees']} annulées ; par événement {c['par_evenement']}")
    if "jobs_en_echec" in c:
        lignes.append(f"  jobs en échec {c['jobs_en_echec']} ; exécutions en échec uniquement sur sonarqube, snyk, docker ou gitleaks : {c['echecs_uniquement_sur_controles']}")
    return "\n".join(lignes)


# --- lecture de GitHub (gh) ---------------------------------------------------------------------------------


def gh(*arguments: str) -> str:
    resultat = subprocess.run(["gh", *arguments], capture_output=True, text=True, encoding="utf-8", check=False)
    if resultat.returncode != 0:
        raise SystemExit(f"gh {' '.join(arguments[:3])}… a échoué : {resultat.stderr.strip()[:200]}")
    return resultat.stdout


def charger(depot: str, avec_jobs: bool) -> tuple:
    lignes = gh("api", "--paginate", f"repos/{depot}/issues?state=all&per_page=100", "--jq", ".[] | select(.pull_request|not)")
    issues = [json.loads(l) for l in lignes.splitlines() if l.strip()]
    jalons = json.loads(gh("api", f"repos/{depot}/milestones?state=all&per_page=50"))
    prs = json.loads(gh("pr", "list", "--repo", depot, "--state", "all", "--limit", "500", "--json", "number,title,state,createdAt,mergedAt,baseRefName,author,mergedBy,reviews,body"))
    runs = json.loads(gh("run", "list", "--repo", depot, "--workflow", "ci.yml", "--limit", "500", "--json", "conclusion,event,headBranch,createdAt,databaseId"))
    jobs = None
    if avec_jobs:
        jobs = {}
        for r in (r for r in runs if r["conclusion"] == "failure"):
            sortie = gh("api", f"repos/{depot}/actions/runs/{r['databaseId']}/jobs?per_page=100", "--jq", '[.jobs[] | select(.conclusion=="failure") | .name]')
            jobs[str(r["databaseId"])] = json.loads(sortie or "[]")
    return issues, jalons, prs, runs, jobs


def main(argv: list[str] | None = None) -> int:
    parseur = argparse.ArgumentParser(description="Recalcule les chiffres du retour d'expérience depuis GitHub (lecture seule).")
    parseur.add_argument("--depot", default=DEPOT, help=f"dépôt GitHub (défaut : {DEPOT})")
    parseur.add_argument("--jobs", action="store_true", help="détail des jobs de CI en échec (un appel par exécution en échec)")
    parseur.add_argument("--json", action="store_true", help="sortie JSON au lieu du rapport texte")
    arguments = parseur.parse_args(argv)
    mesures = mesurer(*charger(arguments.depot, arguments.jobs))
    mesures["mesure_le"] = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    print(json.dumps(mesures, ensure_ascii=False, indent=2) if arguments.json else f"Mesures du {mesures['mesure_le']}, dépôt {arguments.depot}\n" + rapport(mesures))
    return 0


if __name__ == "__main__":
    sys.exit(main())
