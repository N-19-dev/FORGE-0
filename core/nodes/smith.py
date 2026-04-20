"""
FORGE-0 :: The Smith (Le Forgeron)
Génère des scripts Python avec PEP 723 inline script metadata.
Reçoit le contrat enrichi (exemples, contraintes) + l'historique
complet des tentatives précédentes pour éviter de répéter les mêmes erreurs.

SLM : moonshotai/kimi-k2-instruct
"""

from __future__ import annotations

import textwrap
from pathlib import Path

from core.llm import LLM

SKILLS_DIR = Path(__file__).parent.parent.parent / "skills"
SKILLS_DIR.mkdir(exist_ok=True)


SMITH_SYSTEM = textwrap.dedent("""
    Tu es The Smith, le générateur de code de FORGE-0.
    Ta seule mission : produire un script Python autonome, correct et testable.

    RÈGLES ABSOLUES :
    1. Le script DOIT commencer par un bloc PEP 723 :
       # /// script
       # requires-python = ">=3.12"
       # dependencies = [
       #   "package>=version",
       # ]
       # ///
       Si aucune dépendance externe, dependencies = []

    2. Le script doit avoir une fonction main() et if __name__ == "__main__":.

    3. CRITIQUE — exécution sans argument : le bloc __main__ doit fonctionner
       SANS argument en ligne de commande. Utilise sys.argv avec fallback :
         n = int(sys.argv[1]) if len(sys.argv) > 1 else <valeur_test_par_défaut>
       Le script doit produire un output et terminer avec exit code 0 sans aucun argument.

    3b. Si l'input est un objet complexe (liste, dict), accepte-le comme JSON string en arg :
         import json, sys
         data = json.loads(sys.argv[1]) if len(sys.argv) > 1 else <structure_par_defaut>
        Ne jamais crasher si sys.argv[1] est absent.

    4. Respecte scrupuleusement les exemples input/output fournis dans le contrat.
       Ton code DOIT produire exactement ces outputs pour ces inputs.

    5. Retourne UNIQUEMENT le code Python brut. Premier caractère = #.
       Aucune balise markdown, aucune explication.

    6. Si un historique de tentatives est fourni, analyse chaque erreur passée
       et assure-toi de ne PAS reproduire les mêmes problèmes.
""")


class Smith:
    """Forgeron : génère des scripts avec mémoire des tentatives. Utilise kimi-k2-instruct."""

    def __init__(self) -> None:
        self.llm = LLM("smith")

    def forge(
        self,
        skill_name: str,
        description: str,
        input_spec: str,
        output_spec: str,
        examples: list[dict] | None = None,
        constraints: list[str] | None = None,
        attempt_history: list[dict] | None = None,
        past_lessons: list[dict] | None = None,
    ) -> tuple[str, Path]:
        """
        Forge un skill Python.
        attempt_history : liste de toutes les tentatives précédentes
          [{"cycle": 1, "error": "...", "code_snippet": "...première ligne..."}]
        Retourne (code_source, chemin_fichier).
        """
        prompt = self._build_prompt(
            skill_name, description, input_spec, output_spec,
            examples, constraints, attempt_history, past_lessons,
        )

        cycle = len(attempt_history) + 1 if attempt_history else 1
        print(f"  [Smith/{self.llm.model}] Forge '{skill_name}' (cycle {cycle})...")

        code = self.llm.chat(prompt, system=SMITH_SYSTEM, max_tokens=4096)

        if "# /// script" not in code:
            code = self._inject_pep723_header([]) + "\n\n" + code

        safe_name = skill_name.lower().replace(" ", "_").replace("-", "_")
        skill_path = SKILLS_DIR / f"{safe_name}.py"
        skill_path.write_text(code, encoding="utf-8")

        print(f"  [Smith] Skill écrit : {skill_path.name}")
        return code, skill_path

    def _build_prompt(
        self,
        skill_name: str,
        description: str,
        input_spec: str,
        output_spec: str,
        examples: list[dict] | None,
        constraints: list[str] | None,
        attempt_history: list[dict] | None,
        past_lessons: list[dict] | None,
    ) -> str:
        sections = [
            "=== CONTRAT DU SKILL ===",
            f"Nom         : {skill_name}",
            f"Description : {description}",
            f"Input       : {input_spec}",
            f"Output      : {output_spec}",
        ]

        if examples:
            sections.append("\n=== EXEMPLES CONCRETS (à respecter impérativement) ===")
            for i, ex in enumerate(examples, 1):
                sections.append(f"  Exemple {i} → Input: {ex.get('input')} | Output attendu: {ex.get('output')}")

        if constraints:
            sections.append("\n=== CONTRAINTES TECHNIQUES ===")
            for c in constraints:
                sections.append(f"  • {c}")

        if past_lessons:
            sections.append(f"\n=== MÉMOIRE LONG-TERME : {len(past_lessons)} LEÇON(S) PASSÉE(S) ===")
            sections.append("Ces erreurs ont déjà été faites sur des skills similaires. NE PAS REPRODUIRE :")
            for lesson in past_lessons:
                seen = lesson.get("times_seen", 1)
                sections.append(
                    f"  • [{lesson.get('error_type', '?')}] (vu {seen}x) "
                    f"Cause : {lesson.get('root_cause', '')[:150]} "
                    f"→ Fix : {lesson.get('fix_applied', '')[:150]}"
                )

        if attempt_history:
            sections.append(f"\n=== HISTORIQUE SESSION : {len(attempt_history)} TENTATIVE(S) ===")
            sections.append("Erreurs de CETTE session à ne pas répéter :")
            for attempt in attempt_history:
                sections.append(f"\n  [Cycle {attempt['cycle']}]")
                if attempt.get("code_snippet"):
                    sections.append(f"  Code (début) : {attempt['code_snippet'][:200]}")
                if attempt.get("error"):
                    sections.append(f"  Erreur       : {attempt['error'][:400]}")

        return "\n".join(sections)

    @staticmethod
    def _inject_pep723_header(dependencies: list[str]) -> str:
        deps = "\n".join(f'#   "{d}",' for d in dependencies)
        return textwrap.dedent(f"""
            # /// script
            # requires-python = ">=3.12"
            # dependencies = [
            {deps}
            # ]
            # ///
        """).strip()

    def extract_dependencies(self, code: str) -> list[str]:
        """Extrait les dépendances du bloc PEP 723."""
        deps: list[str] = []
        in_block = False
        in_deps = False
        for line in code.splitlines():
            stripped = line.strip()
            if stripped == "# /// script":
                in_block = True
                continue
            if in_block and stripped == "# ///":
                break
            if in_block and "dependencies" in stripped and "[" in stripped:
                in_deps = True
                continue
            if in_deps and "]" in stripped:
                in_deps = False
                continue
            if in_deps and stripped.startswith("#"):
                dep = stripped.lstrip("#").strip().strip('",').strip("'")
                if dep:
                    deps.append(dep)
        return deps
