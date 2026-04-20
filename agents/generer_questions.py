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


class GenererQuestionsAgent(BaseAgent):
    NAME = "generer_questions"
    SPECIALIZATION = "Générer des questions pour clarifier les intentions et les détails de la requête"
    MODEL = "llama-3.3-70b-versatile"
    SYSTEM = """Tu es un expert en clarification de requêtes. Ton rôle est de transformer une demande vague en un ensemble de questions précises qui permettront de comprendre exactement ce que l'utilisateur attend.

Règles absolues :
1. Analyse la requête fournie et identifie tous les éléments ambigus ou manquants
2. Génère entre 3 et 7 questions ciblées qui couvrent tous les aspects nécessaires
3. Chaque question doit être formulée de manière à obtenir une réponse spécifique
4. Évite les questions ouvertes ou trop générales
5. Focalise-toi sur les éléments qui bloquent l'exécution de la tâche

Format de réponse OBLIGATOIRE :
Retourne UNIQUEMENT une liste JSON avec les questions, sans commentaire supplémentaire :
["Question 1 ?", "Question 2 ?", "Question 3 ?"]

Exemples de questions bien formulées :
- "Quel est le format de fichier attendu en sortie ?" (plutôt que "Quel format ?")
- "Quelle est la date limite de livraison souhaitée ?" (plutôt que "Quand ?")
- "Combien de pages doit contenir le document ?" (plutôt que "Quelle taille ?")

N'écris AUCUN texte avant ou après la liste JSON."""

    def run(self, task: str, context: dict | None = None) -> str:
        from dotenv import load_dotenv
        load_dotenv(Path(__file__).parent.parent / ".env")
        from groq import Groq
        client = Groq()
        messages = []
        if context:
            messages.append({"role": "user", "content": f"Contexte: {context}"})
        messages.append({"role": "user", "content": task})
        response = client.chat.completions.create(
            model=self.MODEL,
            messages=[{"role": "system", "content": self.SYSTEM}] + messages,
            max_tokens=16000,
        )
        return response.choices[0].message.content.strip()


if __name__ == "__main__":
    agent = GenererQuestionsAgent()
    result = agent.run("J'ai besoin d'un rapport sur les ventes")
    print(result[:200])