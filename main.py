"""
FORGE-0 :: main.py
Test : pipeline mixte skill + agent avec flux de données entre étapes.

Requête : analyser un dépôt Python (liste de fichiers + code) pour détecter
des vulnérabilités OWASP — un skill extrait les métadonnées, un agent expert
réalise l'audit approfondi.
"""

from __future__ import annotations

import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from core.orchestrator import Orchestrator


def main() -> None:
    orchestrator = Orchestrator()

    # Cette requête force un pipeline mixte :
    # - Étape skill : extraire et structurer le code Python à auditer
    # - Étape agent : expert en sécurité qui analyse et rapporte les vulnérabilités OWASP
    report = orchestrator.run(
        "Je veux auditer un projet Python pour des vulnérabilités de sécurité OWASP. "
        "D'abord, crée un skill qui prend du code Python brut et extrait les blocs "
        "de code suspects (injections SQL, secrets hardcodés, eval(), exec(), "
        "deserialisation non sécurisée) avec leur localisation. "
        "Ensuite, utilise un agent expert en sécurité applicative pour analyser ces "
        "blocs extraits, évaluer leur criticité (CRITIQUE/HAUTE/MOYENNE/FAIBLE), "
        "proposer des corrections concrètes avec code sécurisé, et produire un "
        "rapport de sécurité final avec un score /100."
    )

    print(f"\n{report.summary()}")

    # Afficher l'output final du pipeline
    final = next(
        (r.output for r in reversed(report.step_results) if r.output),
        None,
    )
    if final:
        print("\n=== OUTPUT FINAL DU PIPELINE ===")
        print(final[:1000])

    agents = orchestrator.brain.get_all_agents()
    print(f"\nAgents dans la bibliothèque : {len(agents)}")
    for a in agents:
        print(f"  • {a['name']} — {a['specialization'][:60]}")

    skills = orchestrator.librarian.list_skills()
    print(f"\nSkills dans la bibliothèque : {len(skills)}")
    for s in skills:
        print(f"  • {s['name']}")


if __name__ == "__main__":
    main()
