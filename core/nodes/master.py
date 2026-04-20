"""
FORGE-0 :: Master (L'Architecte)
Décide entre : use_existing | forge_new | decompose | spawn_agent

Les pipelines (decompose) peuvent mélanger skills et agents.
Chaque étape déclare son type : "skill" ou "agent".
Les étapes de même "phase" tournent EN PARALLÈLE.
Les phases s'enchaînent séquentiellement (output phase N → input phase N+1).

SLM : llama-3.3-70b-versatile
"""

from __future__ import annotations

import json
import textwrap
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from core.llm import LLM

if TYPE_CHECKING:
    from core.brain import Brain


MASTER_SYSTEM = textwrap.dedent("""
    Tu es le Master Architect de FORGE-0, un système d'IA multi-agent auto-évolutif.

    RÈGLES DE DÉCISION :
    - "use_existing"  : un skill/agent existant répond exactement à la requête
    - "forge_new"     : tâche simple, un script Python déterministe suffit
    - "spawn_agent"   : tâche nécessitant RAISONNEMENT EXPERT continu (audit sécurité,
                        conseil archi, NLP avancé, recherche, interprétation complexe)
    - "decompose"     : tâche complexe → pipeline MIXTE de N étapes ordonnées.
                        Chaque étape est soit un SKILL (logique Python pure)
                        soit un AGENT (raisonnement LLM spécialisé).
                        L'OUTPUT de chaque étape devient l'INPUT de la suivante.

    RÈGLE POUR LES PIPELINES : utilise un AGENT quand une étape requiert du jugement,
    de l'interprétation ou une expertise qu'un script Python ne peut pas fournir.
    Utilise un SKILL pour la logique déterministe (parsing, calculs, formatage).

    RÈGLE DE PARALLÉLISME — champ "phase" (entier ≥ 1) :
    - Les étapes qui PARTAGENT le même numéro de phase s'exécutent EN PARALLÈLE.
    - Les phases s'enchaînent dans l'ordre croissant (1 → 2 → 3 …).
    - L'output de toutes les étapes d'une phase est FUSIONNÉ et devient
      l'input de la phase suivante.
    - Utilise des phases parallèles quand les étapes sont INDÉPENDANTES
      (ne dépendent pas l'une de l'autre). Exemple : analyser plusieurs
      aspects d'un même document simultanément.
    - Si une étape dépend du résultat d'une autre, mets-la dans une phase
      SUPÉRIEURE (phase suivante).

    RÈGLE model_type POUR LES AGENTS :
    - "thinking"   : tâches nécessitant un RAISONNEMENT PROFOND (audit, diagnostic,
                     analyse multi-étapes, problèmes ambigus) → qwen-qwq-32b (CoT natif)
    - "reasoning"  : tâches expertes sans chaîne de pensée explicite → llama-3.3-70b
    - "coding"     : génération ou analyse de code → kimi-k2-instruct
    - "fast"       : tâches simples et rapides → llama-3.1-8b
    - "multimodal" : tâches avec images ou données structurées → llama-4-scout

    Réponds UNIQUEMENT avec un JSON valide :
    {
      "action": "use_existing" | "forge_new" | "decompose" | "spawn_agent",
      "reasoning": "explication",

      // Si use_existing :
      "resource_id": "uuid",
      "resource_name": "nom",
      "resource_type": "skill" | "agent",

      // Si forge_new (skill simple) :
      "skill_name": "nom",
      "description": "description précise",
      "input_spec": "format exact",
      "output_spec": "format exact",
      "tags": ["tag"],
      "examples": [{"input": "val", "output": "résultat"}],
      "constraints": ["contrainte"],

      // Si spawn_agent (agent simple) :
      "agent_name": "nom_snake_case",
      "specialization": "expertise précise en une phrase",
      "capabilities": ["cap1", "cap2"],
      "model_type": "reasoning|fast|coding|multimodal|thinking",
      "example_task": "exemple de tâche",

      // Si decompose (pipeline mixte) :
      "pipeline_name": "nom du pipeline",
      "pipeline_description": "ce que le pipeline accomplit",
      "steps": [
        {
          "step": 1,
          "phase": 1,
          "step_type": "skill",
          "name": "nom de l'étape",
          "description": "ce que fait cette étape",
          "input_spec": "format de l'input (ou 'output phase précédente')",
          "output_spec": "format de l'output",
          "examples": [{"input": "val", "output": "résultat"}],
          "constraints": ["contrainte"],
          "tags": ["tag"],
          "check_existing": true
        },
        {
          "step": 2,
          "phase": 2,
          "step_type": "agent",
          "name": "nom_agent_A",
          "specialization": "expertise A",
          "capabilities": ["cap1"],
          "model_type": "thinking",
          "check_existing": true
        },
        {
          "step": 3,
          "phase": 2,
          "step_type": "agent",
          "name": "nom_agent_B",
          "specialization": "expertise B (indépendante de A)",
          "capabilities": ["cap2"],
          "model_type": "reasoning",
          "check_existing": true
        },
        {
          "step": 4,
          "phase": 3,
          "step_type": "agent",
          "name": "synthese_agent",
          "specialization": "synthèse des résultats des étapes 2 et 3",
          "capabilities": ["cap3"],
          "model_type": "reasoning",
          "check_existing": true
        }
      ]
    }
""")


@dataclass
class PipelineStep:
    """Étape unifiée d'un pipeline — skill ou agent."""
    step: int
    step_type: str          # "skill" | "agent"
    name: str
    phase: int = 1          # étapes de même phase → exécution parallèle
    description: str = ""
    # Champs skill
    input_spec: str = ""
    output_spec: str = ""
    examples: list[dict] = field(default_factory=list)
    constraints: list[str] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)
    # Champs agent
    specialization: str = ""
    capabilities: list[str] = field(default_factory=list)
    model_type: str = "reasoning"
    example_task: str = ""
    # Commun
    existing_id: str | None = None
    action: str = "forge_new"  # forge_new | use_existing | spawn_agent
    reasoning: str = ""


@dataclass
class AnalysisResult:
    """Résultat complet de l'analyse du Master."""
    action: str
    reasoning: str
    # Pour forge_new / use_existing / spawn_agent simples :
    single_step: PipelineStep | None = None
    # Pour decompose :
    pipeline_steps: list[PipelineStep] = field(default_factory=list)
    pipeline_name: str | None = None
    pipeline_description: str | None = None


class Master:
    """L'Architecte. Utilise llama-3.3-70b-versatile."""

    def __init__(self, brain: "Brain") -> None:
        self.brain = brain
        self.llm = LLM("master")

    def analyze(self, user_request: str) -> AnalysisResult:
        print(f"  [Master/{self.llm.model}] Analyse : «{user_request[:80]}»")

        skill_candidates = self.brain.search_skill(user_request, n_results=4)
        agent_candidates = self.brain.search_agent(user_request, n_results=3)

        context = json.dumps({
            "skills": [{k: v for k, v in s.items()
                        if k in ("id", "name", "description", "tags")}
                       for s in skill_candidates],
            "agents": [{k: v for k, v in a.items()
                        if k in ("id", "name", "specialization")}
                       for a in agent_candidates],
        }, indent=2, ensure_ascii=False)

        prompt = textwrap.dedent(f"""
            REQUÊTE :
            {user_request}

            RESSOURCES DISPONIBLES :
            {context}

            Produis le plan d'exécution optimal.
        """)

        data = self.llm.chat_json(prompt, system=MASTER_SYSTEM, max_tokens=2048)
        action = data.get("action", "forge_new")
        reasoning = data.get("reasoning", "")
        print(f"  [Master] Décision : {action} — {reasoning[:80]}")

        # --- use_existing ---
        if action == "use_existing":
            rtype = data.get("resource_type", "skill")
            step = PipelineStep(
                step=0, step_type=rtype,
                name=data.get("resource_name", ""),
                existing_id=data.get("resource_id"),
                action="use_existing",
            )
            return AnalysisResult(action=action, reasoning=reasoning, single_step=step)

        # --- forge_new (skill simple) ---
        if action == "forge_new":
            step = PipelineStep(
                step=0, step_type="skill",
                name=data.get("skill_name", "unknown"),
                description=data.get("description", ""),
                input_spec=data.get("input_spec", ""),
                output_spec=data.get("output_spec", ""),
                tags=data.get("tags", []),
                examples=data.get("examples", []),
                constraints=data.get("constraints", []),
                action="forge_new", reasoning=reasoning,
            )
            return AnalysisResult(action=action, reasoning=reasoning, single_step=step)

        # --- spawn_agent (agent simple) ---
        if action == "spawn_agent":
            existing_id = self._find_existing_agent(
                data.get("agent_name", ""), agent_candidates
            )
            step = PipelineStep(
                step=0, step_type="agent",
                name=data.get("agent_name", "specialized_agent"),
                specialization=data.get("specialization", ""),
                capabilities=data.get("capabilities", []),
                model_type=data.get("model_type", "reasoning"),
                example_task=data.get("example_task", ""),
                existing_id=existing_id,
                action="use_existing" if existing_id else "spawn_agent",
                reasoning=reasoning,
            )
            if existing_id:
                print(f"  [Master] Agent existant : {step.name}")
            else:
                print(f"  [Master] Nouvel agent : {step.name} — {step.specialization}")
            return AnalysisResult(action=action, reasoning=reasoning, single_step=step)

        # --- decompose (pipeline mixte) ---
        steps: list[PipelineStep] = []
        for idx, s in enumerate(data.get("steps", [])):
            stype = s.get("step_type", "skill")
            existing_id = None
            if s.get("check_existing"):
                if stype == "skill":
                    existing_id = self._find_existing_skill(s.get("name", ""), skill_candidates)
                else:
                    existing_id = self._find_existing_agent(s.get("name", ""), agent_candidates)

            if stype == "skill":
                ps = PipelineStep(
                    step=s.get("step", 0), step_type="skill",
                    phase=s.get("phase", idx + 1),
                    name=s.get("name", ""),
                    description=s.get("description", ""),
                    input_spec=s.get("input_spec", ""),
                    output_spec=s.get("output_spec", ""),
                    examples=s.get("examples", []),
                    constraints=s.get("constraints", []),
                    tags=s.get("tags", []),
                    existing_id=existing_id,
                    action="use_existing" if existing_id else "forge_new",
                    reasoning=reasoning,
                )
            else:
                ps = PipelineStep(
                    step=s.get("step", 0), step_type="agent",
                    phase=s.get("phase", idx + 1),
                    name=s.get("name", ""),
                    specialization=s.get("specialization", ""),
                    capabilities=s.get("capabilities", []),
                    model_type=s.get("model_type", "reasoning"),
                    existing_id=existing_id,
                    action="use_existing" if existing_id else "spawn_agent",
                    reasoning=reasoning,
                )
            steps.append(ps)

        # Grouper par phase pour affichage
        from itertools import groupby
        phases = {}
        for ps in steps:
            phases.setdefault(ps.phase, []).append(ps)

        print(f"  [Master] Pipeline mixte : {len(steps)} étape(s) en {len(phases)} phase(s)")
        for phase_num in sorted(phases):
            phase_steps = phases[phase_num]
            parallel = "║ parallèle" if len(phase_steps) > 1 else "│ séquentiel"
            print(f"    Phase {phase_num} [{parallel}]")
            for ps in phase_steps:
                icon = "♻" if ps.existing_id else ("⚒" if ps.step_type == "skill" else "🤖")
                print(f"      Étape {ps.step} [{icon} {ps.step_type}] : {ps.name}")

        return AnalysisResult(
            action="decompose", reasoning=reasoning,
            pipeline_steps=steps,
            pipeline_name=data.get("pipeline_name"),
            pipeline_description=data.get("pipeline_description"),
        )

    def _find_existing_skill(self, name: str, candidates: list[dict]) -> str | None:
        nl = name.lower()
        for c in candidates:
            if nl in c.get("name", "").lower():
                return c["id"]
        return None

    def _find_existing_agent(self, name: str, candidates: list[dict]) -> str | None:
        nl = name.lower()
        for c in candidates:
            if nl in c.get("name", "").lower():
                return c["id"]
        return None
