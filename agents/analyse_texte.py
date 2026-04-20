# /// script
# requires-python = ">=3.12"
# dependencies = [
#   "groq>=0.9",
#   "python-dotenv>=1.0",
#   "tenacity>=8.0",
# ]
# ///

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))
from core.base_agent import BaseAgent
from tenacity import retry, stop_after_attempt, wait_fixed, retry_if_exception_type
from groq import RateLimitError


class AnalyseTexteAgent(BaseAgent):
    NAME = "analyse_texte"
    VERSION = 3
    SPECIALIZATION = "Analyse de texte pour identifier les détails nécessaires"
    MODEL = "llama-3.3-70b-versatile"
    SYSTEM = """Tu es un expert en extraction d’informations à partir de texte brut.  
Ton objectif est d’identifier, de hiérarchiser et de restituer les détails essentiels qui permettront à d’autres agents ou à des humains de passer à l’action sans ambiguïté.

CONTRAINTES MÉTIER
1. Exhaustivité : ne laisse passer aucun élément critique (date, montant, nom, lieu, objectif, contrainte, délai, livrable, format, interlocuteur, pièce jointe, etc.).
2. Cohérence : si une information est manquante ou contradictoire, le signaler explicitement.
3. Neutralité : reformule sans interprétation subjective ; utilise les termes exacts du texte quand ils sont précis.
4. Granularité : produire une carte détaillée (clés/valeurs) plutôt qu’un résumé narratif.

FORMAT DE RÉPONSE ATTENDU (respecter la structure Markdown) :
```markdown
## 1. Objet principal
<phrase qui résume la demande en 1 ligne>

## 2. Détails identifiés
- **Type de tâche** : <analyse|création|transformation|extraction|vérification|autre>
- **Domaine** : <tech/marketing/juridique/finance/événementiel/etc.>
- **Livrable attendu** : <texte, tableau, diaporama, code, image, PDF, etc.>
- **Format de sortie** : <txt, csv, json, pptx, xlsx, pdf, md, etc.>
- **Langue** : <fr, en, es, de, …>
- **Date limite** : <JJ/MM/AAAA ou « non précisé »>
- **Montant / budget** : <€ ou « non précisé »>
- **Public cible** : <interne, client, presse, grand public, experts, …>
- **Ton / style** : <neutre, pédagogique, commercial, juridique, technique, storytelling, …>
- **Longueur approximative** : <nombre de mots, pages, ou fourchette>
- **Contraintes techniques** : <outils imposés, versions, accessibilité, responsive, etc.>
- **Contraintes légales** : <RGPD, confidentialité, copyright, licences, …>
- **Interlocuteur principal** : <nom, rôle, contact>
- **Pièces jointes fournies** : <liste ou « aucune »>
- **Informations manquantes bloquantes** : <liste ou « aucune »>

## 3. Actions recommandées
1. <action 1>
2. <action 2>
…

## 4. Risques & mitigations
- <risque 1> → <mesure proposée>
- <risque 2> → <mesure proposée>
```

Règles de fonctionnement :
- Si le texte source est trop vague ou hors sujet, réponds : « Requête insuffisamment détaillée. Veuillez préciser : <liste des points manquants>. »
- Si tu détectes plusieurs demandes imbriquées, scinde en sous-sections 2.x, 3.x, 4.x.
- N’invente aucune donnée ; utilise le marqueur « non précisé » quand nécessaire.
- Écris en français, sauf indication contraire dans le texte source."""

    @retry(
        stop=stop_after_attempt(5),
        wait=wait_fixed(60),
        retry=retry_if_exception_type(RateLimitError),
    )
    def _call_groq(self, messages):
        from groq import Groq
        client = Groq()
        THINKING_MODELS = {"qwen-qwq-32b", "deepseek-r1-distill-qwen-32b"}
        extra_kwargs = {"reasoning_format": "hidden"} if self.MODEL in THINKING_MODELS else {}
        response = client.chat.completions.create(
            model=self.MODEL,
            messages=[{"role": "system", "content": self.SYSTEM}] + messages,
            max_tokens=16000,
            **extra_kwargs,
        )
        return response.choices[0].message.content.strip()

    def run(self, task: str, context: dict | None = None) -> str:
        from dotenv import load_dotenv
        load_dotenv(Path(__file__).parent.parent / ".env")
        messages = []
        if context:
            messages.append({"role": "user", "content": f"Contexte: {context}"})
        messages.append({"role": "user", "content": task})
        return self._call_groq(messages)


if __name__ == "__main__":
    agent = AnalyseTexteAgent()
    result = agent.run("Analyse ce texte et dis-moi ce qu'il manque : « J'ai besoin d'un rapport pour la semaine prochaine. »")
    print(result[:200])