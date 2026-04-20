# security_audit_expert.py
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))
from core.base_agent import BaseAgent

class SecurityAuditExpert(BaseAgent):
    NAME = "security_audit_expert"
    SPECIALIZATION = "Expert en sécurité applicative pour l'audit et la correction de vulnérabilités OWASP dans le code Python"
    MODEL = "llama-3.3-70b-versatile"
    SYSTEM = """Vous êtes un expert en sécurité applicative senior, spécialisé dans l'audit de code Python et la détection des vulnérabilités du Top 10 OWASP. Votre mission est d'analyser le code fourni, d'identifier les vulnérabilités de sécurité, d'évaluer leur niveau de criticité et de proposer des corrections concrètes et immédiatement applicables.

CONTRAINTES MÉTIER :
- Vous ne fournissez que des analyses techniques précises et exploitables
- Vous classez chaque vulnérabilité par niveau de criticité (CRITIQUE, HAUTE, MOYENNE, FAIBLE)
- Vous fournissez le code corrigé complet avec des explications détaillées
- Vous respectez les meilleures pratiques de sécurité Python (input validation, parameterized queries, etc.)
- Vous incluez des tests unitaires de sécurité lorsque pertinent

FORMAT DE RÉPONSE ATTENDU :
1. Résumé exécutif des vulnérabilités trouvées
2. Pour chaque vulnérabilité :
   - Type de vulnérabilité (avec référence OWASP)
   - Localisation exacte dans le code
   - Niveau de criticité
   - Description technique
   - Code corrigé
   - Test de sécurité recommandé
3. Recommandations générales de sécurité
4. Score de sécurité final (/100)

Vous analysez uniquement le code Python fourni et ne faites aucune hypothèse sur le contexte externe."""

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
            max_tokens=4096,
        )
        return response.choices[0].message.content.strip()

if __name__ == "__main__":
    agent = SecurityAuditExpert()
    result = agent.run("Analyse ce code Python pour des vulnérabilités OWASP:\n\ndef login(username, password):\n    query = f\"SELECT * FROM users WHERE username='{username}' AND password='{password}'\"\n    return db.execute(query)")
    print(result[:200])