"""
FORGE-0 :: Librarian (L'Organisateur)
Enregistre les skills validés. Fait évoluer le schéma via Gemma-2B.

SLM : Gemma-2B — rapidité d'indexation et auto-optimisation mémoire.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from core.brain import Brain
    from core.nodes.smith import Smith


class Librarian:
    """L'Organisateur — archive et fait évoluer le schéma. Utilise Gemma-2B."""

    SCHEMA_REVIEW_INTERVAL = 5

    def __init__(self, brain: "Brain") -> None:
        self.brain = brain
        self._registration_count = 0

    def register(
        self,
        skill_name: str,
        description: str,
        skill_path: Path,
        smith: "Smith",
        tags: list[str] | None = None,
    ) -> str:
        """Enregistre un skill validé. Retourne le skill_id."""
        print(f"  [Librarian/gemma:2b] Enregistrement de '{skill_name}'...")

        code = skill_path.read_text(encoding="utf-8")
        deps = smith.extract_dependencies(code)

        skill_id = self.brain.register_skill(
            name=skill_name,
            description=description,
            file_path=str(skill_path),
            dependencies=deps,
            tags=tags or [],
        )

        self._registration_count += 1
        print(f"  [Librarian] Skill enregistré : {skill_id[:8]}...")

        if self._registration_count % self.SCHEMA_REVIEW_INTERVAL == 0:
            self._review_schema()
            self.brain.distill_lessons()

        return skill_id

    def _review_schema(self) -> None:
        """Gemma-2B analyse si le schéma doit évoluer."""
        print("  [Librarian] Analyse de l'évolution du schéma (Gemma-2B)...")
        all_skills = self.brain.get_all_skills()
        if not all_skills:
            return

        context_parts = []
        for s in all_skills[:10]:
            tags_str = s.get("tags", "[]")
            try:
                tags_list = json.loads(tags_str) if isinstance(tags_str, str) else tags_str
            except Exception:
                tags_list = []
            context_parts.append(
                f"- {s['name']}: {s.get('description', 'N/A')} [tags: {', '.join(tags_list)}]"
            )

        evolution = self.brain.evolve_schema("\n".join(context_parts))
        if evolution.get("needs_evolution"):
            print(f"  [Librarian] Schéma mis à jour : {evolution.get('reasoning', '')[:100]}")
        else:
            print("  [Librarian] Schéma optimal, pas de modification nécessaire.")

    def force_schema_review(self) -> dict:
        """Déclenche manuellement une revue du schéma."""
        all_skills = self.brain.get_all_skills()
        context = "\n".join(
            f"- {s['name']}: {s.get('description', '')}" for s in all_skills
        ) or "Aucun skill enregistré."
        return self.brain.evolve_schema(context)

    def list_skills(self) -> list[dict]:
        return self.brain.get_all_skills()
