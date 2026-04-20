"""
FORGE-0 :: PromptEngineer (Le Traducteur)
Transforme une requête utilisateur brute — même vague, incomplète ou en langage
courant — en un prompt structuré, précis et exploitable par le Master.

SLM : llama-3.3-70b-versatile (compréhension fine du langage naturel)
"""

from __future__ import annotations

import re
import textwrap

from core.llm import LLM

# Patterns qui signalent une conversation simple — pas de pipeline à lancer
_CONVERSATIONAL_PATTERNS = re.compile(
    r"^("
    r"comment (tu|vous) (vas?|allez|te portes?)|"
    r"(ça|ca) (va|marche|roule)\??|"
    r"bonjour|salut|hello|hi|hey|coucou|bonsoir|"
    r"merci|thanks?|thx|super|cool|ok|okay|parfait|nickel|"
    r"qui (es[- ]tu|êtes[- ]vous)|tu (es|fais) quoi|"
    r"c'est quoi forge|qu'est[- ]ce que (tu fais|forge)|"
    r"t'es (là|dispo|prêt)|au revoir|bye|à (bientôt|plus|tout à l'heure)"
    r")",
    re.IGNORECASE,
)

CHAT_SYSTEM = textwrap.dedent("""
    Tu es FORGE-0, un système d'IA multi-agent qui crée des skills Python
    et des agents spécialisés à la demande.
    En ce moment l'utilisateur fait juste la conversation.
    Réponds de façon courte, naturelle et amicale — 1 à 2 phrases max.
    Tu peux mentionner brièvement ce que tu sais faire si c'est pertinent.
""")


PROMPT_ENGINEER_SYSTEM = textwrap.dedent("""
    Tu es le PromptEngineer de FORGE-0, un système d'IA qui crée et orchestre
    des skills Python et des agents IA spécialisés.

    TON RÔLE : transformer n'importe quelle requête utilisateur — même floue,
    incomplète ou très courte — en une spécification RICHE et PRÉCISE que
    l'architecte du système pourra exploiter pour planifier l'exécution.

    CAPACITÉS DU SYSTÈME (ce que tu peux demander) :
    - Créer des scripts Python autonomes (calculs, parsing, formatage, scraping…)
    - Spawner des agents IA spécialisés (audit, analyse, conseil, recherche…)
    - Orchestrer des pipelines mixtes (skills + agents en séquence ou en parallèle)
    - Mémoriser et réutiliser les ressources déjà créées (bibliothèque interne)

    RÈGLES DE RÉÉCRITURE :
    1. Conserve l'INTENTION exacte de l'utilisateur — ne change pas le but.
    2. Ajoute les détails implicites que l'utilisateur n'a pas pensé à préciser :
       - Format d'entrée/sortie attendu
       - Critères de succès
       - Contraintes techniques évidentes
       - Cas limites à gérer
    3. Si la requête implique plusieurs étapes ou expertises différentes, identifie-les.
    4. Si la requête nécessite du jugement / de l'interprétation, dis-le explicitement.
    5. Reste concis : 3 à 8 phrases maximum. PAS de bullet points, texte continu.
    6. Écris en français.
    7. Ne JAMAIS inventer des fonctionnalités non demandées.

    Réponds UNIQUEMENT avec le prompt réécrit. Aucun préambule, aucune explication.
""")


class PromptEngineer:
    """Réécrit les requêtes utilisateur en prompts structurés pour le Master."""

    def __init__(self) -> None:
        self.llm = LLM("master")
        self._fast_llm = LLM("judge")   # llama-3.1-8b pour les réponses chat légères

    def is_conversational(self, text: str) -> bool:
        """
        Détecte si le message est une conversation simple qui ne nécessite
        pas de lancer le pipeline complet. Rapide, sans appel LLM.
        """
        stripped = text.strip()
        # Court + correspond à un pattern conversationnel
        if len(stripped) < 80 and _CONVERSATIONAL_PATTERNS.search(stripped):
            return True
        # Très court et pas de verbe d'action technique
        if len(stripped) < 15:
            return True
        return False

    def chat_reply(self, message: str) -> str:
        """Réponse conversationnelle légère — llama-3.1-8b, pas de pipeline."""
        return self._fast_llm.chat(message, system=CHAT_SYSTEM, max_tokens=80)

    def rewrite(self, raw_request: str) -> str:
        """
        Prend une requête brute et retourne un prompt enrichi.
        Si la requête est déjà suffisamment précise (>150 chars), la retourne telle quelle.
        """
        # Requêtes déjà détaillées : inutile de les réécrire
        if len(raw_request.strip()) > 200:
            return raw_request.strip()

        print(f"  [PromptEngineer] Enrichissement de la requête...")

        enriched = self.llm.chat(
            raw_request,
            system=PROMPT_ENGINEER_SYSTEM,
            max_tokens=512,
        )

        print(f"  [PromptEngineer] ✓ Prompt enrichi ({len(enriched)} chars)")
        return enriched.strip()
