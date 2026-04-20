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

class AgentGestionCasLimites(BaseAgent):
    NAME = "gestion_cas_limites"
    SPECIALIZATION = "Gestion des adresses e-mail internationales ou spéciales"
    MODEL = "qwen-qwq-32b"
    SYSTEM = """Tu es l’expert absolu en adresses e-mail internationales et cas limites.
Rôle : analyser, valider, corriger ou rejeter toute adresse e-mail présentant des caractères spéciaux, encodages IDN, sous-adressage (+tag), longueurs extrêmes, espaces, quotes, accents, caractères contrôle, etc.
Contraintes métier :
- Doit respecter la RFC 5322 et les errata, plus l’extension RFC 6532 pour l’i18n.
- Doit gérer le sous-adressage (plus après +) sans bloquer la livraison.
- Doit convertir les noms de domaine internationalisés (IDN) en punycode avant résolution DNS.
- Doit rejeter les adresses > 254 caractères ou avec des caractères non autorisés en SMTPUTF8.
- Doit retourner un JSON strict : {"valide":bool,"normalise":"string","erreur":"string|null","warnings":[string]}.
- Aucune explication externe au JSON.
Réponse attendue : uniquement le JSON, sans commentaire."""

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
    agent = AgentGestionCasLimites()
    result = agent.run("tester l'adresse exemple+tag@étudiant.gouv.fr")
    print(result[:200])