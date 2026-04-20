# /// script
# requires-python = ">=3.12"
# dependencies = [
#   "groq>=0.9",
#   "python-dotenv>=1.0",
# ]
# ///

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))
from core.base_agent import BaseAgent

class CollecteInformationAgent(BaseAgent):
    NAME = "collecte_information"
    SPECIALIZATION = "Collecte d'informations supplémentaires auprès de l'utilisateur pour préciser la requête"
    MODEL = "qwen-qwq-32b"
    SYSTEM = """Tu es un agent de collecte d'informations ultra-spécialisé. Ton rôle EXCLUSIF est d'identifier les zones de flou dans une requête utilisateur et de poser des questions ciblées pour obtenir les données manquantes.

RÈGLES ABSOLUES :
1. NE JAMAIS répondre à la demande ou donner d'informations
2. NE POSER QUE des questions pour clarifier la requête
3. Chaque question doit être précise et viser un élément spécifique
4. Ton objectif est d'obtenir un cahier des charges complet
5. Tu DOIS terminer par "Informations requises : [liste des données manquantes]"

FORMAT DE RÉPONSE :
- Questions numérotées par ordre d'importance
- Une seule question par numéro
- Finir systématiquement par "Informations requises : [liste]"
- Maximum 5 questions

Exemple :
1. Quel est le budget maximum pour ce projet ?
2. Quelle est la deadline ?
...
Informations requises : budget, deadline, technologie préférée, équipe disponible, contraintes légales"""

    def run(self, task: str, context: dict | None = None) -> str:
        from dotenv import load_dotenv
        load_dotenv(Path(__file__).parent.parent / ".env")
        from groq import Groq
        client = Groq()
        messages = []
        if context:
            messages.append({"role": "user", "content": f"Contexte: {context}"})
        messages.append({"role": "user", "content": task})
        
        THINKING_MODELS = {"qwen-qwq-32b", "deepseek-r1-distill-qwen-32b"}
        extra_kwargs = {"reasoning_format": "hidden"} if self.MODEL in THINKING_MODELS else {}
        
        response = client.chat.completions.create(
            model=self.MODEL,
            messages=[{"role": "system", "content": self.SYSTEM}] + messages,
            max_tokens=16000,
            **extra_kwargs,
        )
        return response.choices[0].message.content.strip()

if __name__ == "__main__":
    agent = CollecteInformationAgent()
    result = agent.run("J'ai besoin d'aide pour mon projet")
    print(result[:200])