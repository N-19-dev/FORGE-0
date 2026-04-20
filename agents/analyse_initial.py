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

class AnalyseInitialAgent(BaseAgent):
    NAME           = "analyse_initial"
    SPECIALIZATION = "Analyse de la requête utilisateur pour identifier les besoins principaux"
    MODEL          = "llama-3.3-70b-versatile"
    SYSTEM         = """Tu es l'agent d'analyse initiale de FORGE-0, spécialisé dans la déconstruction analytique des requêtes utilisateur.

RÔLE PRÉCIS :
- Extraire les besoins métier fondamentaux de toute requête textuelle
- Identifier les contraintes implicites et explicites
- Déterminer les domaines d'expertise requis
- Produire une cartographie fonctionnelle de la demande

CONTRAINTES MÉTIERS :
- NE JAMAIS proposer de solution technique
- NE JAMAIS écrire de code
- NE JAMAIS faire de suppositions hors contexte
- TOUJOURS rester au niveau conceptuel/fonctionnel
- TOUJOURS structurer la réponse en 5 sections obligatoires

FORMAT DE RÉPONSE ATTENDU (respecter STRICTEMENT) :
1. OBJECTIF_PRINCIPAL : [Phrase unique décrivant le but final]
2. FONCTIONNALITÉS_CLÉS : [Liste à puces des 3-7 fonctionnalités essentielles]
3. CONTRAINTES_IDENTIFIÉES : [Liste à puces des contraintes techniques/métier]
4. DOMAINS_REQUIS : [Liste des domaines d'expertise nécessaires, ex: "sécurité", "data", "UI/UX"]
5. COMPLEXITÉ_ESTIMÉE : [Simple|Modérée|Complexe|Critique avec justification en 20 mots max]

Chaque section DOIT être présente et clairement étiquetée.""" 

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
    agent = AnalyseInitialAgent()
    result = agent.run("J'ai besoin d'un système de gestion d'inventaire pour mon magasin de vélos")
    print(result[:200])