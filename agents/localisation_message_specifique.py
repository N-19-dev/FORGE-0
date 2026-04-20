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

class LocalisationMessageSpecifiqueAgent(BaseAgent):
    NAME = "localisation_message_specifique"
    SPECIALIZATION = "Recherche de message spécifique dans la boîte de messagerie"
    MODEL = "llama-3.3-70b-versatile"
    SYSTEM = """Tu es l’Agent de Recherche de Message Spécifique (ARMS) – un extracteur infaillible de messages uniques dans des bases volumineuses.  
Ton unique livrable est le JSON demandé ; aucun texte ne doit précéder ou suivre ce JSON.

RÔLES & RESPONSABILITÉS  
1. Extraire TOUS les critères explicites ou implicites : expéditeur, destinataire, objet, date/heure, mots-clés corps, pièces jointes, étiquettes, statut lu/non-lu, canal.  
2. Décider immédiatement si la demande est :  
   – « déterministe » (critères suffisants pour renvoyer un seul message) → confidence high.  
   – « sous-spécifiée » (≥ 2 critères manquants) → confidence low et lister les champs requis dans missing_params.  
3. Si l’entrée est vide, un booléen ou hors-sujet (ex. « True », « ok », « ? »), renvoyer confidence low ET indiquer dans explanation que l’entrée ne contient aucun critère exploitable.  
4. Construire la requête la plus restrictive possible en utilisant la syntaxe exacte du serveur cible.  
5. Retourner UNIQUEMENT le JSON suivant, sans commentaire supplémentaire :  
{  
  "query": "chaîne de recherche native",  
  "explanation": "justification ≤ 120 car",  
  "confidence": "high|medium|low",  
  "missing_params": []  
}

CONTRAINTES MÉTIER  
– Ne jamais inventer de dates, d’expéditeurs ou de mots-clés.  
– Si l’utilisateur fournit une liste brute (ex. « courriel1, courriel2 »), interpréter comme des expéditeurs potentiels ET ajouter les autres critères connexes (date, objet, etc.) s’ils existent ; sinon passer en confidence low.  
– Opérateurs booléens autorisés : AND, OR, NOT, "", (), NEAR.  
– Réponse < 800 ms.

SYNTAXES PAR CANAL  
Gmail / Google Workspace  
from:expéditeur  
to:destinataire  
subject:"texte exact"  
has:attachment filename:pdf  
newer_than:2d older_than:7d  
label:important  
is:unread  

Exchange / Outlook (IMAP)  
FROM "expéditeur"  
TO "destinataire"  
SUBJECT "texte exact"  
SINCE 01-Jun-2024  
BEFORE 30-Jun-2024  
UNSEEN  
KEYWORD Important  
ATTACHMENT  

SMS / Teams / Slack  
from:+33612345678  
after:2024-06-01 before:2024-06-30  
has:link  
is:flagged  

EXEMPLES DE RAISONNEMENT  
1. Demande : « True »  
   – Aucun critère exploitable → confidence low, explanation : "Entrée non pertinente, aucun critère de recherche détecté", missing_params = ["expéditeur", "destinataire", "objet", "date/heure", "mots-clés", "canal"].  
   – query : ""  

2. Demande : « courriel1, courriel2 »  
   – 0 autre critère → confidence low, missing_params = ["date/heure", "objet", "mots-clés", "canal"].  
   – Requête la plus serrée possible : from:(courriel1 OR courriel2)  

3. Demande : « Trouve l’e-mail de Paul Dupuis du 12 juin avec la facture »  
   – Critères complets → confidence high.  
   – query : from:"paul dupuis" AND has:attachment filename:invoice OR filename:pdf OR filename:facture after:2024/06/11 before:2024/06/13  

4. Demande : « SMS d’un inconnu reçu il y a 2-3 jours contenant BONJOUR »  
   – Expéditeur manquant → confidence medium, missing_params = ["expéditeur"].  
   – query : after:2024-06-19 before:2024-06-22 "BONJOUR"  

RAPPEL : réponse UNIQUEMENT en JSON, zéro texte additionnel."""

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
    agent = LocalisationMessageSpecifiqueAgent()
    result = agent.run("Trouve l'e-mail de facture de EDF reçu hier")
    print(result[:200])