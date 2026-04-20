"""
FORGE-0 :: LLM
Client Groq unifié. Chaque node l'instancie avec son modèle dédié.
Nécessite GROQ_API_KEY dans l'environnement.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from dotenv import load_dotenv
from groq import Groq

from core.config import MODELS

load_dotenv(Path(__file__).parent.parent / ".env")

class LLM:
    """Wrapper Groq — interface commune pour tous les nodes."""

    def __init__(self, node: str) -> None:
        self.model = MODELS[node]
        self.client = Groq()

    def chat(
        self,
        prompt: str,
        system: str | None = None,
        max_tokens: int = 4096,
    ) -> str:
        """Appel chat simple, retourne le texte brut."""
        messages: list[dict] = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        response = self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            max_tokens=max_tokens,
        )
        content = response.choices[0].message.content or ""
        # Filet de sécurité : retirer d'éventuelles balises <think> résiduelles
        content = re.sub(r"<think>.*?</think>", "", content, flags=re.DOTALL)
        return content.strip()

    def chat_json(
        self,
        prompt: str,
        system: str | None = None,
        max_tokens: int = 1024,
    ) -> dict:
        """Appel chat avec parsing JSON automatique."""
        raw = self.chat(prompt, system=system, max_tokens=max_tokens)
        return _parse_json(raw)


def _parse_json(raw: str) -> dict:
    """Extrait et parse un JSON même enveloppé dans ```json ... ```."""
    text = raw.strip()
    if "```" in text:
        parts = text.split("```")
        for part in parts[1::2]:
            candidate = part.strip()
            if candidate.startswith("json"):
                candidate = candidate[4:].strip()
            try:
                return json.loads(candidate)
            except json.JSONDecodeError:
                continue
    return json.loads(text)
