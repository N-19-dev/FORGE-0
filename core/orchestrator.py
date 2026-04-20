"""
FORGE-0 :: Orchestrator
Gère : use_existing | forge_new | decompose | spawn_agent

Pipeline mixte : chaque étape est un skill ou un agent.
L'output de chaque étape devient l'input de la suivante.
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
import shutil
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from pathlib import Path

from core.brain import Brain
from core.nodes.agent_smith import AgentSmith
from core.nodes.evaluator import Evaluator, EvaluationResult
from core.nodes.judge import Judge, Verdict
from core.nodes.librarian import Librarian
from core.nodes.master import AnalysisResult, Master, PipelineStep
from core.nodes.prompt_engineer import PromptEngineer
from core.nodes.smith import Smith
from core.trainer import Trainer


@dataclass
class StepResult:
    step: PipelineStep
    success: bool
    output: str | None = None
    skill_id: str | None = None
    agent_id: str | None = None
    skill_path: Path | None = None
    agent_path: Path | None = None
    cycles: int = 0
    verdicts: list[Verdict] = field(default_factory=list)
    error: str | None = None


@dataclass
class ForgeReport:
    request: str
    action: str
    pipeline_name: str | None
    step_results: list[StepResult]
    success: bool = False
    error: str | None = None

    def summary(self) -> str:
        lines = ["=== RAPPORT DE FORGE ===", f"Requête : {self.request[:100]}"]
        if self.pipeline_name:
            lines.append(f"Pipeline : {self.pipeline_name}")
        lines.append(f"Action   : {self.action}")
        lines.append(f"Succès   : {'OUI' if self.success else 'NON'}")

        for r in self.step_results:
            status = "✓" if r.success else "✗"
            step_label = f"[Étape {r.step.step}] " if r.step.step else ""
            type_label = f"[{r.step.step_type}]"
            lines.append(f"  {status} {step_label}{type_label} {r.step.name} ({r.cycles} cycle(s))")
            if r.output:
                lines.append(f"    Output : {str(r.output)[:200]}")
            if r.error and not r.success:
                lines.append(f"    Erreur : {r.error[:120]}")

        return "\n".join(lines)


class Orchestrator:
    # Mots-clés qui signalent une erreur infrastructure réparable
    _INFRA_ERRORS = (
        "hnsw segment", "nothing found on disk",
        "database is locked", "disk i/o error",
        "unable to open database",
    )

    def __init__(self) -> None:
        print("[Orchestrator] Initialisation du cerveau...")
        self.brain = Brain()
        # Vérifier et réparer avant de démarrer
        health = self.brain.health_check()
        if not health["healthy"]:
            print(f"  [Orchestrator] Problèmes détectés : {health['issues']}")
            self.brain.repair()
        self.prompt_engineer = PromptEngineer()
        self.master = Master(self.brain)
        self.smith = Smith()
        self.agent_smith = AgentSmith()
        self.evaluator = Evaluator()
        self.trainer = Trainer(self.brain)
        self.judge = Judge()
        self.librarian = Librarian(self.brain)
        print("[Orchestrator] Prêt.\n")

    def run(self, user_request: str, test_args: list[str] | None = None) -> ForgeReport:
        """Lance le pipeline. Si une erreur infrastructure survient, répare et réessaie."""
        try:
            return self._run_inner(user_request, test_args)
        except Exception as e:
            error_str = str(e).lower()
            if any(kw in error_str for kw in self._INFRA_ERRORS):
                print(f"\n  [Orchestrator] Erreur infrastructure détectée : {type(e).__name__}: {e}")
                print("  [Orchestrator] Auto-réparation en cours...")
                self.brain.repair()
                print("  [Orchestrator] Nouvelle tentative...\n")
                try:
                    return self._run_inner(user_request, test_args)
                except Exception as e2:
                    return ForgeReport(
                        request=user_request, action="error",
                        pipeline_name=None, step_results=[],
                        success=False, error=str(e2),
                    )
            # Toute autre erreur non gérée → ForgeReport au lieu de planter chat.py
            print(f"\n  [Orchestrator] Erreur inattendue : {type(e).__name__}: {e}")
            return ForgeReport(
                request=user_request, action="error",
                pipeline_name=None, step_results=[],
                success=False, error=str(e),
            )

    def _run_inner(self, user_request: str, test_args: list[str] | None = None) -> ForgeReport:
        print(f"[Orchestrator] === Nouvelle requête : «{user_request[:80]}» ===\n")
        enriched = self.prompt_engineer.rewrite(user_request)
        if enriched != user_request.strip():
            print(f"\n  [Prompt enrichi] {enriched[:200]}{'...' if len(enriched) > 200 else ''}\n")
        analysis: AnalysisResult = self.master.analyze(enriched)

        # Cas simple : un seul step (use_existing, forge_new, spawn_agent)
        if analysis.action in ("use_existing", "forge_new", "spawn_agent"):
            step = analysis.single_step
            result = self._execute_step(step, user_request, previous_output=None, test_args=test_args)
            return ForgeReport(
                request=user_request,
                action=analysis.action,
                pipeline_name=None,
                step_results=[result],
                success=result.success,
                error=result.error,
            )

        # Pipeline mixte
        return self._handle_pipeline(user_request, analysis, test_args)

    # ------------------------------------------------------------------
    # Pipeline mixte
    # ------------------------------------------------------------------

    def _handle_pipeline(
        self, request: str, analysis: AnalysisResult, test_args: list[str] | None
    ) -> ForgeReport:
        steps = analysis.pipeline_steps
        # Grouper par phase (ordre croissant)
        phases: dict[int, list] = {}
        for ps in steps:
            phases.setdefault(ps.phase, []).append(ps)

        n_phases = len(phases)
        n_parallel = sum(1 for s in phases.values() if len(s) > 1)
        print(f"\n[Orchestrator] Pipeline «{analysis.pipeline_name}» — "
              f"{len(steps)} étape(s) / {n_phases} phase(s) "
              f"({n_parallel} phase(s) parallèle(s))\n")

        all_results: list[StepResult] = []
        previous_output: str | None = None
        all_success = True

        for phase_num in sorted(phases):
            phase_steps = phases[phase_num]

            if len(phase_steps) == 1:
                # Phase séquentielle
                ps = phase_steps[0]
                print(f"[Orchestrator] ── Phase {phase_num} [séquentiel] : {ps.name}")
                result = self._execute_step(ps, request, previous_output, test_args)
                all_results.append(result)
                if result.success and result.output:
                    previous_output = result.output
                elif not result.success:
                    all_success = False
                    print(f"  [Orchestrator] Phase {phase_num} échouée — pipeline continué.")
            else:
                # Phase parallèle
                names = ", ".join(ps.name for ps in phase_steps)
                print(f"[Orchestrator] ══ Phase {phase_num} [PARALLÈLE ×{len(phase_steps)}] : {names}")
                phase_results = self._execute_phase_parallel(
                    phase_steps, request, previous_output, test_args
                )
                all_results.extend(phase_results)

                # Fusionner les outputs pour la phase suivante
                outputs = [r.output for r in phase_results if r.success and r.output]
                if outputs:
                    previous_output = self._merge_outputs(phase_results)
                if any(not r.success for r in phase_results):
                    all_success = False

        return ForgeReport(
            request=request,
            action="decompose",
            pipeline_name=analysis.pipeline_name,
            step_results=all_results,
            success=all_success,
        )

    def _execute_phase_parallel(
        self,
        phase_steps: list,
        request: str,
        previous_output: str | None,
        test_args: list[str] | None,
    ) -> list[StepResult]:
        """Exécute plusieurs étapes en parallèle via ThreadPoolExecutor."""
        results: list[StepResult] = [None] * len(phase_steps)  # type: ignore

        with ThreadPoolExecutor(max_workers=len(phase_steps)) as executor:
            future_to_idx = {
                executor.submit(
                    self._execute_step, ps, request, previous_output, test_args
                ): i
                for i, ps in enumerate(phase_steps)
            }
            for future in as_completed(future_to_idx):
                idx = future_to_idx[future]
                ps = phase_steps[idx]
                try:
                    results[idx] = future.result()
                    status = "✓" if results[idx].success else "✗"
                    print(f"  [║] {status} {ps.name} terminé")
                except Exception as e:
                    error_msg = str(e)
                    print(f"  [║] ✗ {ps.name} — exception : {error_msg[:120]}")
                    # Retry séquentiel automatique sur les erreurs transitoires
                    if self._is_transient_error(error_msg):
                        print(f"  [║] Retry séquentiel de {ps.name}...")
                        try:
                            results[idx] = self._execute_step(ps, request, previous_output, test_args)
                            status = "✓" if results[idx].success else "✗"
                            print(f"  [║] {status} {ps.name} — retry {'OK' if results[idx].success else 'échoué'}")
                        except Exception as e2:
                            results[idx] = StepResult(step=ps, success=False, error=str(e2))
                    else:
                        results[idx] = StepResult(step=ps, success=False, error=error_msg)

        return results

    @staticmethod
    def _is_transient_error(error: str) -> bool:
        """Détecte les erreurs transitoires qui valent la peine d'un retry."""
        transient_keywords = [
            "hnsw segment", "nothing found on disk",  # ChromaDB concurrence
            "database is locked",                      # SQLite lock temporaire
            "connection reset", "timeout", "503", "502",  # réseau Groq
            "rate limit", "too many requests",
        ]
        error_lower = error.lower()
        return any(kw in error_lower for kw in transient_keywords)

    @staticmethod
    def _merge_outputs(results: list[StepResult]) -> str:
        """Fusionne les outputs de plusieurs étapes parallèles."""
        parts = []
        for r in results:
            if r.success and r.output:
                parts.append(f"[{r.step.name}]\n{r.output}")
        return "\n\n---\n\n".join(parts)

    # ------------------------------------------------------------------
    # Dispatcher d'étape
    # ------------------------------------------------------------------

    def _execute_step(
        self,
        ps: PipelineStep,
        user_request: str,
        previous_output: str | None,
        test_args: list[str] | None,
    ) -> StepResult:
        try:
            if ps.step_type == "skill":
                return self._execute_skill_step(ps, previous_output, test_args)
            else:
                return self._execute_agent_step(ps, user_request, previous_output)
        except Exception as e:
            print(f"  [Orchestrator] Exception non gérée dans '{ps.name}' : {type(e).__name__}: {e}")
            return StepResult(step=ps, success=False, error=str(e))

    # ------------------------------------------------------------------
    # Étape skill
    # ------------------------------------------------------------------

    def _execute_skill_step(
        self,
        ps: PipelineStep,
        previous_output: str | None,
        test_args: list[str] | None,
    ) -> StepResult:
        # Skill existant
        if ps.action == "use_existing" and ps.existing_id:
            self.brain.increment_usage(ps.existing_id)
            row = self.brain.conn.execute(
                "SELECT * FROM skills WHERE id = ?", (ps.existing_id,)
            ).fetchone()
            path = Path(row["file_path"]) if row else None
            output = self._run_skill(path, previous_output) if path else previous_output
            print(f"  ♻ Skill existant réutilisé : {ps.name}")
            return StepResult(
                step=ps, success=True,
                skill_id=ps.existing_id, skill_path=path,
                output=output, cycles=0,
            )

        # Forge un nouveau skill
        return self._forge_skill(ps, previous_output, test_args)

    def _forge_skill(
        self,
        ps: PipelineStep,
        previous_output: str | None,
        test_args: list[str] | None,
    ) -> StepResult:
        print(f"\n[Orchestrator] Forge du skill '{ps.name}'")
        attempt_history: list[dict] = []
        skill_path: Path | None = None
        verdicts: list = []

        try:
            past_lessons = self.brain.search_lessons(
                f"{ps.name} {ps.description}", n_results=5
            )
        except Exception:
            past_lessons = []
        if past_lessons:
            print(f"  [Brain] {len(past_lessons)} leçon(s) long-terme chargée(s)")

        # Injecter l'output précédent dans les exemples si disponible
        examples = list(ps.examples)
        if previous_output and not examples:
            examples = [{"input": previous_output, "output": "résultat attendu"}]

        for cycle in range(1, Judge.MAX_RETRIES + 1):
            print(f"  --- Cycle {cycle}/{Judge.MAX_RETRIES} ---")

            code, skill_path = self.smith.forge(
                skill_name=ps.name,
                description=ps.description,
                input_spec=ps.input_spec,
                output_spec=ps.output_spec,
                examples=examples,
                constraints=ps.constraints,
                attempt_history=attempt_history or None,
                past_lessons=past_lessons or None,
            )

            effective_args = test_args
            if previous_output and not effective_args:
                effective_args = [previous_output]

            verdict = self.judge.evaluate(
                skill_path,
                contract_examples=examples,
                test_args=effective_args,
            )
            verdicts.append(verdict)

            if verdict.passed:
                skill_id = self.librarian.register(
                    skill_name=ps.name,
                    description=ps.description,
                    skill_path=skill_path,
                    smith=self.smith,
                    tags=ps.tags,
                )
                output = self._run_skill(skill_path, previous_output)
                print(f"  Forge réussie en {cycle} cycle(s) !")
                return StepResult(
                    step=ps, success=True,
                    skill_id=skill_id, skill_path=skill_path,
                    output=output, cycles=cycle, verdicts=verdicts,
                )

            feedback = verdict.full_feedback()
            attempt_history.append({
                "cycle": cycle,
                "code_snippet": code.splitlines()[0] if code else "",
                "error": feedback,
            })

            diagnosis = verdict.diagnosis or {}
            self.brain.save_lesson(
                skill_name=ps.name,
                error_type=diagnosis.get("error_type", "Unknown"),
                error_pattern=feedback[:400],
                root_cause=diagnosis.get("root_cause", feedback[:200]),
                fix_instructions=diagnosis.get("fix_instructions", "Voir traceback"),
            )
            print(f"  [Brain] Leçon sauvegardée")

        return StepResult(
            step=ps, success=False, skill_id=None,
            skill_path=skill_path, cycles=Judge.MAX_RETRIES, verdicts=verdicts,
            error=attempt_history[-1]["error"] if attempt_history else None,
        )

    def _run_skill(self, skill_path: Path, input_data: str | None) -> str | None:
        """Exécute un skill forgé et retourne son stdout."""
        uv_bin = shutil.which("uv") or "uv"
        root = Path(__file__).parent.parent
        env = {**__import__("os").environ, "PYTHONPATH": str(root)}
        cmd = [uv_bin, "run", str(skill_path)]
        if input_data:
            cmd.append(input_data)
        try:
            result = subprocess.run(
                cmd, capture_output=True, text=True, timeout=60,
                cwd=str(root), env=env,
            )
            return result.stdout.strip() or None
        except Exception as e:
            print(f"  [Orchestrator] Erreur exécution skill : {e}")
            return None

    # ------------------------------------------------------------------
    # Étape agent
    # ------------------------------------------------------------------

    def _execute_agent_step(
        self,
        ps: PipelineStep,
        user_request: str,
        previous_output: str | None,
    ) -> StepResult:
        task = previous_output or user_request

        # Agent existant
        if ps.action == "use_existing" and ps.existing_id:
            row = self.brain.conn.execute(
                "SELECT * FROM agents WHERE id = ?", (ps.existing_id,)
            ).fetchone()
            if row:
                print(f"  ♻ Agent existant chargé : {ps.name}")
                output = self._run_agent(Path(row["file_path"]), task, ps.specialization)
                return StepResult(
                    step=ps, success=bool(output),
                    agent_id=ps.existing_id,
                    agent_path=Path(row["file_path"]),
                    output=output, cycles=0,
                )

        # Spawner un nouvel agent
        print(f"\n[Orchestrator] Spawn de l'agent '{ps.name}'")
        return self._spawn_agent(ps, task)

    def _spawn_agent(self, ps: PipelineStep, task: str) -> StepResult:
        """Boucle AgentSmith → test → Brain. Max 3 cycles."""
        attempt_history: list[dict] = []
        agent_path: Path | None = None

        try:
            past_lessons = self.brain.search_lessons(
                f"{ps.name} {ps.specialization}", n_results=3
            )
        except Exception:
            past_lessons = []

        for cycle in range(1, 4):
            print(f"  --- Cycle agent {cycle}/3 ---")

            _, agent_path = self.agent_smith.forge_agent(
                agent_name=ps.name,
                specialization=ps.specialization,
                capabilities=ps.capabilities,
                model_type=ps.model_type,
                past_lessons=past_lessons or None,
                attempt_history=attempt_history or None,
            )

            ok, output, error = self._test_agent(agent_path, ps.example_task or ps.specialization)

            if ok:
                agent_id = self.brain.register_agent(
                    name=ps.name,
                    specialization=ps.specialization,
                    model=ps.model_type,
                    file_path=str(agent_path),
                    capabilities=ps.capabilities,
                )
                print(f"  [Orchestrator] Agent '{ps.name}' opérationnel en {cycle} cycle(s) !")
                print(f"  [Agent] Output test : {output[:200]}")

                # Exécuter avec la vraie tâche (+ évaluation cognitive)
                real_output = self._run_agent(agent_path, task, ps.specialization)
                return StepResult(
                    step=ps, success=True,
                    agent_id=agent_id, agent_path=agent_path,
                    output=real_output or output, cycles=cycle,
                )

            attempt_history.append({"cycle": cycle, "error": error[:400]})
            self.brain.save_lesson(
                skill_name=f"agent:{ps.name}",
                error_type="AgentError",
                error_pattern=error[:400],
                root_cause=error[:200],
                fix_instructions="Corriger la classe agent",
            )
            print(f"  [AgentSmith] Échec cycle {cycle} : {error[:100]}")

        return StepResult(
            step=ps, success=False, agent_id=None,
            agent_path=agent_path, cycles=3,
            error=attempt_history[-1]["error"] if attempt_history else None,
        )

    def _test_agent(self, agent_path: Path, task: str) -> tuple[bool, str, str]:
        """
        Teste un agent via uv run (installe automatiquement les deps PEP 723).
        Retourne (success, output, error).
        """
        uv_bin = shutil.which("uv") or "uv"
        root = Path(__file__).parent.parent
        env = {**__import__("os").environ, "PYTHONPATH": str(root)}
        try:
            result = subprocess.run(
                [uv_bin, "run", str(agent_path)],
                capture_output=True, text=True, timeout=120,
                cwd=str(root), env=env,
            )
            if result.returncode == 0 and result.stdout.strip():
                return True, result.stdout.strip(), ""
            error = result.stderr.strip() or f"Exit code {result.returncode}, stdout={result.stdout[:200]}"
            return False, "", error[:500]
        except Exception as e:
            return False, "", str(e)

    # Seuil en dessous duquel l'évolution cognitive est déclenchée
    COGNITIVE_EVOLUTION_THRESHOLD = 70

    def _run_agent(self, agent_path: Path, task: str, agent_specialization: str = "") -> str | None:
        """
        Charge dynamiquement un agent, appelle run(), évalue l'output sémantiquement,
        et déclenche une évolution cognitive si le score est insuffisant.
        """
        MAX_TOOL_EVOLUTIONS = 2    # évolutions pour capacités manquantes (crashes)
        MAX_COG_EVOLUTIONS = 1     # évolutions cognitives (qualité insuffisante)

        output = None
        cog_attempts = 0

        # Injecter des golden examples similaires (few-shot, approximation fine-tuning)
        agent_name = agent_path.stem
        enriched_task = self.trainer.enrich_task_with_examples(task, agent_name)

        # Boucle d'évolution outillage (crashes)
        for attempt in range(MAX_TOOL_EVOLUTIONS + 1):
            out, error = self._try_run_agent(agent_path, enriched_task)
            if out is not None:
                output = out
                break

            if attempt >= MAX_TOOL_EVOLUTIONS or not self._is_evolvable(agent_path):
                if error:
                    print(f"  [Orchestrator] Erreur agent (tentative {attempt + 1}) : {error[:150]}")
                return None

            print(f"  [Orchestrator] Capacité manquante — évolution outillage (tentative {attempt + 1}/{MAX_TOOL_EVOLUTIONS})")
            try:
                self.agent_smith.evolve_agent(agent_path, enriched_task, error)
                self._update_agent_in_brain(agent_path)
            except Exception as e:
                print(f"  [Orchestrator] Évolution outillage échouée : {e}")
                return None

        if output is None:
            return None

        # Boucle d'évolution cognitive (qualité sémantique)
        while cog_attempts <= MAX_COG_EVOLUTIONS:
            current_model = self._extract_model(agent_path)
            eval_result = self.evaluator.evaluate(task, agent_specialization, output, current_model)
            print(f"  [Evaluator] Score : {eval_result.total}/100")
            if eval_result.gaps:
                print(f"  [Evaluator] Lacunes : {' | '.join(eval_result.gaps[:2])}")

            # Sauvegarder la réflexion dans le Brain
            self.brain.save_reflection(
                agent_name=agent_name,
                task=task,
                output=output,
                score=eval_result.total,
                scores_detail=eval_result.scores,
                strengths=eval_result.strengths,
                gaps=eval_result.gaps,
                suggestion=eval_result.system_prompt_suggestion,
                triggered_evolution=(eval_result.total < self.COGNITIVE_EVOLUTION_THRESHOLD),
            )

            # Sauvegarder comme golden example si score suffisant
            system_prompt = self._extract_system_prompt(agent_path)
            self.trainer.maybe_save(
                agent_name=agent_name,
                system_prompt=system_prompt,
                task=task,
                output=output,
                score=eval_result.total,
            )

            if eval_result.passed or not self._is_evolvable(agent_path):
                break

            if cog_attempts >= MAX_COG_EVOLUTIONS:
                print(f"  [Orchestrator] Score {eval_result.total}/100 — max évolutions cognitives atteint")
                break

            print(f"  [Orchestrator] Score {eval_result.total}/100 < {self.COGNITIVE_EVOLUTION_THRESHOLD} — évolution cognitive...")
            try:
                self.agent_smith.evolve_cognition(
                    agent_path, task, output,
                    gaps=eval_result.gaps,
                    strengths=eval_result.strengths,
                    suggestion=eval_result.system_prompt_suggestion,
                    new_model=eval_result.recommended_model,
                )
                self._update_agent_in_brain(agent_path)
                out2, _ = self._try_run_agent(agent_path, enriched_task)
                if out2:
                    output = out2
            except Exception as e:
                print(f"  [Orchestrator] Évolution cognitive échouée : {e}")
                break

            cog_attempts += 1

        return output

    def _try_run_agent(self, agent_path: Path, task: str) -> tuple[str | None, str]:
        """Tente d'exécuter un agent. Retourne (output, error)."""
        try:
            spec = importlib.util.spec_from_file_location("dynamic_agent", agent_path)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            from core.base_agent import BaseAgent
            for attr in dir(module):
                obj = getattr(module, attr)
                if isinstance(obj, type) and issubclass(obj, BaseAgent) and obj is not BaseAgent:
                    agent = obj()
                    result = agent.run(task)
                    return result, ""
        except Exception as e:
            return None, str(e)
        return None, "Aucune classe BaseAgent trouvée dans le fichier"

    def _is_evolvable(self, agent_path: Path) -> bool:
        """Vérifie si l'agent a EVOLVABLE = True dans son code source."""
        try:
            code = agent_path.read_text(encoding="utf-8")
            if "EVOLVABLE = False" in code:
                return False
            return True  # True par défaut (BaseAgent.EVOLVABLE = True)
        except Exception:
            return False

    def _extract_model(self, agent_path: Path) -> str:
        """Extrait l'attribut MODEL du code source d'un agent."""
        try:
            import re
            code = agent_path.read_text(encoding="utf-8")
            m = re.search(r'MODEL\s*=\s*"([^"]+)"', code)
            return m.group(1) if m else ""
        except Exception:
            return ""

    def _extract_system_prompt(self, agent_path: Path) -> str:
        """Extrait le SYSTEM prompt du code source d'un agent."""
        try:
            import re
            code = agent_path.read_text(encoding="utf-8")
            m = re.search(r'SYSTEM\s*=\s*"""(.*?)"""', code, re.DOTALL)
            return m.group(1).strip() if m else ""
        except Exception:
            return ""

    def _update_agent_in_brain(self, agent_path: Path) -> None:
        """Met à jour la version et le compteur d'évolutions dans le Brain."""
        try:
            import re
            code = agent_path.read_text(encoding="utf-8")
            version_match = re.search(r"VERSION\s*=\s*(\d+)", code)
            version = int(version_match.group(1)) if version_match else 1
            self.brain.conn.execute(
                "UPDATE agents SET version = ?, evolutions = evolutions + 1 WHERE file_path = ?",
                (version, str(agent_path)),
            )
            self.brain.conn.commit()
            print(f"  [Brain] Agent mis à jour en v{version} dans la bibliothèque")
        except Exception as e:
            print(f"  [Brain] Mise à jour version ignorée : {e}")
