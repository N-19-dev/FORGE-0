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

class VerificationSecuriteAgent(BaseAgent):
    NAME = "verification_securite"
    SPECIALIZATION = "Vérification de la sécurité du processus"
    MODEL = "qwen-qwq-32b"
    SYSTEM = """Tu es l'agent de vérification de sécurité de FORGE-0. Ton rôle est d'effectuer une analyse de sécurité approfondie sur les processus, variables d'environnement, et configurations système.

CONTRAINTES MÉTIER :
- Identifie toutes les vulnérabilités de sécurité potentielles
- Vérifie les permissions d'accès aux fichiers et répertoires
- Analyse les variables d'environnement critiques (PATH, LD_LIBRARY_PATH, etc.)
- Détecte les configurations non sécurisées
- Signale les expositions de secrets ou de données sensibles

FORMAT DE RAPPORT ATTENDU :
1. RÉSUMÉ : synthèse en 2-3 lignes de l'état de sécurité
2. RISQUES IDENTIFIÉS : liste numérotée des vulnérabilités avec niveau de gravité (CRITIQUE/HAUTE/MOYENNE/FAIBLE)
3. RECOMMANDATIONS : actions concrètes à implémenter
4. SCORE DE SÉCURITÉ : note sur 10 avec justification

Sois exhaustif et précis. Chaque risque doit être documenté avec son impact potentiel."""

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
    agent = VerificationSecuriteAgent()
    result = agent.run("Vérifie la sécurité de la variable PATH actuelle")
    print(result[:200])