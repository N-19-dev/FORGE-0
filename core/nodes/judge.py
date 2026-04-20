"""
FORGE-0 :: Judge (Le Critique)
Teste un skill forgé dans le sandbox via `uv run`.
Deux niveaux de validation :
  1. Exécution standalone (exit code 0)
  2. Cas de test fonctionnels générés à partir du contrat (exemples + test_case)

SLM : llama-3.1-8b-instant
"""

from __future__ import annotations

import shutil
import subprocess
import textwrap
from dataclasses import dataclass, field
from pathlib import Path

from core.llm import LLM

SANDBOX_DIR = Path(__file__).parent.parent.parent / "sandbox"
SANDBOX_DIR.mkdir(exist_ok=True)


JUDGE_DIAGNOSE_SYSTEM = textwrap.dedent("""
    Tu es le Judge de FORGE-0, expert en debugging Python.
    Analyse le traceback et produis un diagnostic structuré.

    Réponds UNIQUEMENT avec un JSON valide :
    {
      "root_cause": "cause principale en une phrase",
      "error_type": "ImportError|SyntaxError|RuntimeError|LogicError|Other",
      "fix_instructions": "instructions précises pour corriger",
      "missing_dependencies": ["dep1"]
    }
""")

JUDGE_VALIDATE_SYSTEM = textwrap.dedent("""
    Tu es le Judge de FORGE-0. On t'a donné l'output réel d'un script
    et l'output attendu. Dis si c'est sémantiquement correct.

    Réponds UNIQUEMENT avec un JSON valide :
    {
      "valid": true | false,
      "reasoning": "explication courte"
    }
""")


@dataclass
class TestResult:
    """Résultat d'un cas de test fonctionnel."""
    args: list[str]
    expected: str
    actual_output: str
    passed: bool
    reasoning: str = ""


@dataclass
class Verdict:
    """Résultat complet du jugement d'un skill."""
    passed: bool
    stdout: str
    stderr: str
    traceback: str | None
    diagnosis: dict | None
    return_code: int
    skill_path: Path
    test_results: list[TestResult] = field(default_factory=list)

    def full_feedback(self) -> str:
        """Feedback complet pour le Smith (erreurs + tests échoués)."""
        parts = []
        if self.traceback:
            parts.append(f"ERREUR D'EXÉCUTION :\n{self.traceback}")
        if self.diagnosis:
            parts.append(
                f"[Diagnostic]\n"
                f"Cause : {self.diagnosis.get('root_cause', '')}\n"
                f"Type  : {self.diagnosis.get('error_type', '')}\n"
                f"Fix   : {self.diagnosis.get('fix_instructions', '')}\n"
                f"Deps manquantes : {self.diagnosis.get('missing_dependencies', [])}"
            )
        failed_tests = [t for t in self.test_results if not t.passed]
        if failed_tests:
            parts.append("TESTS FONCTIONNELS ÉCHOUÉS :")
            for t in failed_tests:
                parts.append(
                    f"  args={t.args}\n"
                    f"  attendu  : {t.expected}\n"
                    f"  obtenu   : {t.actual_output[:200]}\n"
                    f"  raison   : {t.reasoning}"
                )
        return "\n\n".join(parts)


class Judge:
    """Le Critique — exécution + validation fonctionnelle. Utilise llama-3.1-8b-instant."""

    MAX_RETRIES = 3

    def __init__(self) -> None:
        self.llm = LLM("judge")

    def evaluate(
        self,
        skill_path: Path,
        contract_examples: list[dict] | None = None,
        test_args: list[str] | None = None,
    ) -> Verdict:
        """
        Étape 1 : exécution standalone.
        Étape 2 : si des exemples/test_case sont fournis, validation fonctionnelle.
        """
        sandbox_path = SANDBOX_DIR / skill_path.name
        shutil.copy2(skill_path, sandbox_path)

        print(f"  [Judge/{self.llm.model}] Test de {skill_path.name}...")

        # --- Étape 1 : exécution standalone ---
        uv_bin = shutil.which("uv") or "uv"
        base_verdict = self._run(sandbox_path, uv_bin, test_args or [])

        if not base_verdict.passed:
            return base_verdict

        # --- Étape 2 : validation fonctionnelle sur les exemples uniquement ---
        # Le test_case généré par le Master contient souvent des placeholders
        # ("data", "arg1"...) qui causent de faux négatifs — on l'ignore.
        test_results: list[TestResult] = []

        # Exemples du contrat
        if contract_examples:
            for ex in contract_examples[:2]:  # max 2 exemples pour limiter les appels
                args = self._parse_input_as_args(ex.get("input", ""))
                if not args:
                    continue
                tr = self._run_test_case(
                    sandbox_path, uv_bin,
                    args=args,
                    expected=str(ex.get("output", "")),
                )
                test_results.append(tr)
                print(f"  [Judge] Exemple '{ex.get('input')}' : {'PASS' if tr.passed else 'FAIL'}")

        all_tests_passed = all(t.passed for t in test_results) if test_results else True
        overall_passed = base_verdict.passed and all_tests_passed

        if overall_passed:
            print(f"  [Judge] SUCCÈS (standalone + {len(test_results)} test(s) fonctionnel(s))")
        else:
            print(f"  [Judge] ÉCHEC fonctionnel — {sum(1 for t in test_results if not t.passed)} test(s) raté(s)")

        return Verdict(
            passed=overall_passed,
            stdout=base_verdict.stdout,
            stderr=base_verdict.stderr,
            traceback=base_verdict.traceback,
            diagnosis=base_verdict.diagnosis,
            return_code=base_verdict.return_code,
            skill_path=sandbox_path,
            test_results=test_results,
        )

    def _run(self, sandbox_path: Path, uv_bin: str, extra_args: list[str]) -> Verdict:
        """Lance le script et retourne un Verdict brut."""
        cmd = [uv_bin, "run", str(sandbox_path)] + extra_args
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        except subprocess.TimeoutExpired:
            tb = "TimeoutExpired: le script a dépassé 30 secondes."
            return Verdict(False, "", tb, tb, None, -1, sandbox_path)
        except Exception as e:
            return Verdict(False, "", str(e), str(e), None, -1, sandbox_path)

        passed = result.returncode == 0
        raw_tb = self._extract_traceback(result.stderr) if not passed else None
        diagnosis = None

        if not passed:
            print(f"  [Judge] ÉCHEC standalone (code {result.returncode}) — diagnostic...")
            diagnosis = self._diagnose(raw_tb or result.stderr)
        else:
            if result.stdout.strip():
                print(f"  [Judge] Output standalone : {result.stdout.strip()[:150]}")

        # Construire le feedback enrichi pour le Smith
        tb_enriched = raw_tb
        if not passed and diagnosis:
            tb_enriched = (
                f"{raw_tb or result.stderr}\n\n"
                f"[Diagnostic]\n"
                f"Cause : {diagnosis.get('root_cause', '')}\n"
                f"Type  : {diagnosis.get('error_type', '')}\n"
                f"Fix   : {diagnosis.get('fix_instructions', '')}\n"
                f"Deps manquantes : {diagnosis.get('missing_dependencies', [])}"
            )

        return Verdict(
            passed=passed,
            stdout=result.stdout,
            stderr=result.stderr,
            traceback=tb_enriched,
            diagnosis=diagnosis,
            return_code=result.returncode,
            skill_path=sandbox_path,
        )

    def _run_test_case(
        self,
        sandbox_path: Path,
        uv_bin: str,
        args: list[str] | str,
        expected: str,
    ) -> TestResult:
        """Exécute le skill avec des args spécifiques et valide l'output."""
        import json as _json
        if isinstance(args, str):
            args = [args]
        # S'assurer que chaque arg est une string (JSON-encode les objets complexes)
        args = [a if isinstance(a, str) else _json.dumps(a, ensure_ascii=False) for a in args]
        cmd = [uv_bin, "run", str(sandbox_path)] + args
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=20)
            actual = result.stdout.strip()
        except Exception as e:
            return TestResult(args=args, expected=expected, actual_output=str(e),
                              passed=False, reasoning=str(e))

        if result.returncode != 0:
            return TestResult(args=args, expected=expected,
                              actual_output=result.stderr[:200],
                              passed=False, reasoning=f"Exit code {result.returncode}")

        # Vérification rapide par inclusion
        if expected and expected in actual:
            return TestResult(args=args, expected=expected, actual_output=actual,
                              passed=True, reasoning="Output contient la valeur attendue")

        # Validation sémantique par LLM si la vérification simple échoue
        try:
            prompt = (
                f"Output attendu : {expected}\n"
                f"Output obtenu  : {actual[:500]}\n"
                f"Est-ce sémantiquement correct ?"
            )
            result_json = self.llm.chat_json(prompt, system=JUDGE_VALIDATE_SYSTEM, max_tokens=256)
            valid = result_json.get("valid", False)
            reasoning = result_json.get("reasoning", "")
        except Exception:
            valid = False
            reasoning = "Validation LLM échouée"

        return TestResult(args=args, expected=expected, actual_output=actual,
                          passed=valid, reasoning=reasoning)

    def _diagnose(self, traceback: str) -> dict | None:
        if not traceback:
            return None
        try:
            prompt = f"Traceback Python :\n\n{traceback[:2000]}"
            return self.llm.chat_json(prompt, system=JUDGE_DIAGNOSE_SYSTEM, max_tokens=512)
        except Exception as e:
            print(f"  [Judge] Diagnostic échoué : {e}")
            return None

    @staticmethod
    def _parse_input_as_args(input_val: object) -> list[str]:
        """
        Convertit n'importe quel input en liste d'args CLI (strings).
        - dict/list → JSON string (le skill doit accepter json en arg)
        - "N=10"    → ["10"]
        - "10"      → ["10"]
        """
        import json as _json

        if isinstance(input_val, (dict, list)):
            return [_json.dumps(input_val, ensure_ascii=False)]

        s = str(input_val).strip()
        if not s:
            return []

        # Tenter de détecter si c'est du JSON embarqué dans une string
        stripped = s.strip()
        if stripped.startswith(("{", "[")):
            try:
                parsed = _json.loads(stripped)
                return [_json.dumps(parsed, ensure_ascii=False)]
            except _json.JSONDecodeError:
                pass

        # "N=10" → ["10"]
        if "=" in s and not s.startswith("{"):
            s = s.split("=", 1)[1].strip()

        return [s]

    @staticmethod
    def _extract_traceback(stderr: str) -> str | None:
        if not stderr:
            return None
        lines = stderr.splitlines()
        for i, line in enumerate(lines):
            if line.startswith("Traceback") or line.startswith("  File"):
                return "\n".join(lines[i:])
        return stderr if stderr.strip() else None

    def cleanup_sandbox(self) -> None:
        for f in SANDBOX_DIR.iterdir():
            if f.is_file():
                f.unlink()
