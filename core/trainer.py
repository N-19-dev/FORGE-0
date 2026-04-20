"""
FORGE-0 :: Trainer
Collecte les golden examples et les exporte en formats standards
pour un vrai fine-tuning (OpenAI, HuggingFace, Axolotl…).

Aussi utilisé pour injecter des few-shot examples dans les agents
en live (approximation du fine-tuning sans infrastructure GPU).
"""

from __future__ import annotations

import json
from pathlib import Path
from datetime import datetime, timezone

DATA_DIR = Path(__file__).parent.parent / "data"
EXPORTS_DIR = DATA_DIR / "training_exports"
EXPORTS_DIR.mkdir(parents=True, exist_ok=True)

# Score minimum pour qu'un exemple soit conservé comme donnée d'entraînement
GOLDEN_THRESHOLD = 80


class Trainer:
    """Gère la collecte et l'export des données d'entraînement."""

    def __init__(self, brain) -> None:
        self.brain = brain

    # ------------------------------------------------------------------
    # Collecte automatique
    # ------------------------------------------------------------------

    def maybe_save(
        self,
        agent_name: str,
        system_prompt: str,
        task: str,
        output: str,
        score: int,
    ) -> bool:
        """
        Sauvegarde en golden example si score ≥ GOLDEN_THRESHOLD.
        Retourne True si sauvegardé.
        """
        if score < GOLDEN_THRESHOLD:
            return False
        self.brain.save_training_sample(
            agent_name=agent_name,
            system_prompt=system_prompt,
            task=task,
            output=output,
            score=score,
        )
        print(f"  [Trainer] Golden example sauvegardé — {agent_name} score {score}/100")
        return True

    # ------------------------------------------------------------------
    # Few-shot injection (approximation du fine-tuning, disponible immédiatement)
    # ------------------------------------------------------------------

    def enrich_task_with_examples(self, task: str, agent_name: str) -> str:
        """
        Injecte 1-2 golden examples similaires dans le contexte de la tâche.
        Le modèle voit des exemples de haute qualité → reproduit le pattern.
        """
        examples = self.brain.search_golden_examples(task, agent_name, n=2)
        if not examples:
            return task

        shots = []
        for ex in examples:
            shots.append(
                f"---\nTâche de référence :\n{ex['task'][:400]}\n\n"
                f"Réponse de référence (score {ex['score']}/100) :\n{ex['output'][:800]}"
            )

        header = (
            f"=== EXEMPLES DE HAUTE QUALITÉ ({len(shots)}) ===\n"
            "Ces exemples montrent le niveau de réponse attendu.\n\n"
            + "\n\n".join(shots)
            + "\n\n=== TÂCHE ACTUELLE ===\n"
        )
        print(f"  [Trainer] {len(shots)} golden example(s) injecté(s) en few-shot")
        return header + task

    # ------------------------------------------------------------------
    # Export pour vrai fine-tuning
    # ------------------------------------------------------------------

    def export_openai_jsonl(
        self, agent_name: str | None = None, min_score: int = GOLDEN_THRESHOLD
    ) -> Path:
        """
        Exporte les golden examples au format OpenAI fine-tuning (JSONL).
        Compatible : gpt-3.5-turbo, gpt-4o-mini, et tout modèle OpenAI.

        Format :
        {"messages": [
          {"role": "system", "content": "..."},
          {"role": "user", "content": "..."},
          {"role": "assistant", "content": "..."}
        ]}
        """
        samples = self.brain.export_training_data(agent_name, min_score)
        if not samples:
            print("  [Trainer] Aucun golden example à exporter.")
            return EXPORTS_DIR / "empty.jsonl"

        slug = agent_name or "all_agents"
        ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        out_path = EXPORTS_DIR / f"openai_{slug}_{ts}.jsonl"

        with open(out_path, "w", encoding="utf-8") as f:
            for s in samples:
                record = {
                    "messages": [
                        {"role": "system", "content": s["system_prompt"] or ""},
                        {"role": "user", "content": s["task"]},
                        {"role": "assistant", "content": s["output"]},
                    ]
                }
                f.write(json.dumps(record, ensure_ascii=False) + "\n")

        print(f"  [Trainer] Export OpenAI → {out_path} ({len(samples)} exemples)")
        return out_path

    def export_huggingface_jsonl(
        self, agent_name: str | None = None, min_score: int = GOLDEN_THRESHOLD
    ) -> Path:
        """
        Exporte au format HuggingFace / Axolotl (ShareGPT-style).
        Compatible : LLaMA, Mistral, Qwen, fine-tuning local ou via HF.

        Format :
        {"conversations": [
          {"from": "system", "value": "..."},
          {"from": "human", "value": "..."},
          {"from": "gpt", "value": "..."}
        ]}
        """
        samples = self.brain.export_training_data(agent_name, min_score)
        if not samples:
            print("  [Trainer] Aucun golden example à exporter.")
            return EXPORTS_DIR / "empty.jsonl"

        slug = agent_name or "all_agents"
        ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        out_path = EXPORTS_DIR / f"hf_{slug}_{ts}.jsonl"

        with open(out_path, "w", encoding="utf-8") as f:
            for s in samples:
                record = {
                    "conversations": [
                        {"from": "system", "value": s["system_prompt"] or ""},
                        {"from": "human", "value": s["task"]},
                        {"from": "gpt", "value": s["output"]},
                    ],
                    "metadata": {
                        "agent": s["agent_name"],
                        "score": s["score"],
                    },
                }
                f.write(json.dumps(record, ensure_ascii=False) + "\n")

        print(f"  [Trainer] Export HuggingFace → {out_path} ({len(samples)} exemples)")
        return out_path

    # ------------------------------------------------------------------
    # Stats
    # ------------------------------------------------------------------

    def stats(self) -> dict:
        """Retourne les statistiques du dataset d'entraînement."""
        rows = self.brain.export_training_data(min_score=0)
        if not rows:
            return {"total": 0}

        by_agent: dict[str, list[int]] = {}
        for r in rows:
            by_agent.setdefault(r["agent_name"], []).append(r["score"])

        return {
            "total": len(rows),
            "golden": sum(1 for r in rows if r["score"] >= GOLDEN_THRESHOLD),
            "avg_score": round(sum(r["score"] for r in rows) / len(rows), 1),
            "by_agent": {
                name: {
                    "count": len(scores),
                    "avg": round(sum(scores) / len(scores), 1),
                    "best": max(scores),
                }
                for name, scores in by_agent.items()
            },
        }
