"""
FORGE-0 :: Evaluator (Le Critique)
Évalue sémantiquement la qualité d'un output d'agent — pas juste "ça tourne",
mais "est-ce que ça répond vraiment à ce qui était demandé ?".

4 dimensions : Complétude | Précision | Profondeur | Format
Score total : 0-100

SLM : llama-3.3-70b-versatile (jugement fin)
"""

from __future__ import annotations

import textwrap
from dataclasses import dataclass, field

from core.llm import LLM


EVALUATOR_SYSTEM = textwrap.dedent("""
    Tu es un évaluateur expert de FORGE-0. Tu analyses la qualité réelle d'un
    output d'agent IA — pas si le code tourne, mais si la réponse est vraiment bonne.

    Tu reçois :
    - La tâche demandée
    - La spécialisation de l'agent
    - Le modèle LLM actuellement utilisé
    - L'output produit

    Évalue sur 4 dimensions (0-25 chacune) :
    1. Complétude  : tout ce qui était demandé est-il couvert ?
    2. Précision   : ce qui est dit est-il correct, pertinent, sans hallucination ?
    3. Profondeur  : l'analyse va-t-elle assez loin, ou reste-t-elle superficielle ?
    4. Format      : la réponse est-elle structurée, lisible et directement utilisable ?

    Détecte aussi si la tâche nécessite une MODALITÉ DIFFÉRENTE :
    - Si la tâche implique des images/OCR/screenshots mais que le modèle est texte → signale "vision"
    - Si la tâche implique de l'audio/voix/transcription → signale "audio"
    - Si la tâche implique une synthèse vocale → signale "tts"
    - Si la tâche est très complexe et nécessite du raisonnement profond → signale "thinking"
    - Si aucun changement de modalité n'est nécessaire → "none"

    Réponds UNIQUEMENT avec ce JSON :
    {
      "scores": {
        "completeness": 0-25,
        "precision": 0-25,
        "depth": 0-25,
        "format": 0-25
      },
      "total": 0-100,
      "strengths": ["point fort 1", "point fort 2"],
      "gaps": ["lacune 1", "lacune 2"],
      "system_prompt_suggestion": "En une phrase : comment améliorer le SYSTEM prompt de l'agent pour corriger ces lacunes ?",
      "needed_modality": "none" | "vision" | "audio" | "tts" | "thinking" | "coding",
      "modality_reason": "pourquoi ce changement de modalité est nécessaire (ou '' si none)"
    }
""")


@dataclass
class EvaluationResult:
    total: int                          # 0-100
    scores: dict[str, int]             # par dimension
    strengths: list[str] = field(default_factory=list)
    gaps: list[str] = field(default_factory=list)
    system_prompt_suggestion: str = ""
    recommended_model: str | None = None   # modèle suggéré si le type est inadapté
    recommended_model_reason: str = ""

    @property
    def passed(self) -> bool:
        return self.total >= 70

    @property
    def needs_deep_evolution(self) -> bool:
        return self.total < 50

    def summary(self) -> str:
        lines = [f"Score : {self.total}/100"]
        for dim, score in self.scores.items():
            bar = "█" * (score // 5) + "░" * (5 - score // 5)
            lines.append(f"  {dim:<12} [{bar}] {score}/25")
        if self.gaps:
            lines.append("Lacunes : " + " | ".join(self.gaps))
        if self.recommended_model:
            lines.append(f"Modèle recommandé : {self.recommended_model} — {self.recommended_model_reason}")
        return "\n".join(lines)


class Evaluator:
    """Juge sémantique — score la qualité réelle d'un output d'agent."""

    SKIP_THRESHOLD = 20   # outputs trop courts → pas évaluables

    def __init__(self) -> None:
        self.llm = LLM("master")

    def evaluate(
        self,
        task: str,
        agent_specialization: str,
        output: str,
        current_model: str = "",
    ) -> EvaluationResult:
        """
        Évalue la qualité sémantique d'un output.
        Retourne un EvaluationResult avec score 0-100 et feedback structuré.
        """
        if not output or len(output.strip()) < self.SKIP_THRESHOLD:
            return EvaluationResult(
                total=0, scores={},
                gaps=["Output vide ou trop court pour être évalué"],
            )

        prompt = textwrap.dedent(f"""
            TÂCHE DEMANDÉE :
            {task[:1000]}

            SPÉCIALISATION DE L'AGENT :
            {agent_specialization}

            MODÈLE UTILISÉ :
            {current_model or "inconnu"}

            OUTPUT PRODUIT :
            {output[:3000]}
        """)

        data = self.llm.chat_json(prompt, system=EVALUATOR_SYSTEM, max_tokens=600)

        scores = data.get("scores", {})
        needed_modality = data.get("needed_modality", "none")

        # Résoudre la recommandation de modèle via le registre
        recommended_model = None
        recommended_reason = ""
        if needed_modality and needed_modality != "none":
            from core.model_registry import ModelRegistry
            registry = ModelRegistry()
            rec = registry.recommend(needed_modality, current_model)
            if rec:
                recommended_model = rec["model_id"]
                recommended_reason = data.get("modality_reason", "")
                print(f"  [Evaluator] Modèle recommandé : {recommended_model} ({needed_modality})")

        return EvaluationResult(
            total=data.get("total", sum(scores.values())),
            scores=scores,
            strengths=data.get("strengths", []),
            gaps=data.get("gaps", []),
            system_prompt_suggestion=data.get("system_prompt_suggestion", ""),
            recommended_model=recommended_model,
            recommended_model_reason=recommended_reason,
        )
