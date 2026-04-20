"""
FORGE-0 :: AgentSmith
Forge des classes Python d'agents spécialisés (≠ skills).
Un agent a : son propre modèle Groq, un system prompt expert,
et une méthode run() conforme à BaseAgent.

SLM : moonshotai/kimi-k2-instruct (précision syntaxique)
"""

from __future__ import annotations

import re
import textwrap
from pathlib import Path

from core.llm import LLM

AGENTS_DIR = Path(__file__).parent.parent.parent / "agents"
AGENTS_DIR.mkdir(exist_ok=True)

AGENT_SMITH_SYSTEM = textwrap.dedent("""
    Tu es AgentSmith de FORGE-0. Tu forges des classes Python d'agents IA spécialisés.

    RÈGLES ABSOLUES :

    0. Le fichier DOIT commencer par un bloc PEP 723 (AVANT toute importation) :
       # /// script
       # requires-python = ">=3.12"
       # dependencies = [
       #   "groq>=0.9",
       #   "python-dotenv>=1.0",
       #   "autre-dep>=version",
       # ]
       # ///
       Inclus TOUTES les dépendances pip nécessaires à cet agent (groq et python-dotenv
       sont toujours requis). Si l'agent fait du web scraping, ajoute "httpx" ou
       "beautifulsoup4". Si il fait du NLP, ajoute "nltk" ou "spacy", etc.

    1. Ensuite le pattern EXACT pour les imports système :
       import sys
       from pathlib import Path
       sys.path.insert(0, str(Path(__file__).parent.parent))
       from core.base_agent import BaseAgent

    2. La classe doit hériter de BaseAgent et définir :
       NAME           = "nom_snake_case"
       SPECIALIZATION = "description de la spécialité"
       MODEL          = "llama-3.3-70b-versatile"  # ou autre modèle Groq disponible
       SYSTEM         = \"\"\"system prompt ultra-spécialisé et détaillé\"\"\"

    3. Elle DOIT implémenter run(self, task: str, context: dict | None = None) -> str
       avec ce pattern EXACT pour l'appel LLM :
       from dotenv import load_dotenv
       load_dotenv(Path(__file__).parent.parent / ".env")
       from groq import Groq
       client = Groq()
       messages = []
       if context:
           messages.append({"role": "user", "content": f"Contexte: {context}"})
       messages.append({"role": "user", "content": task})
       # Les modèles thinking utilisent reasoning_format="hidden" :
       # le modèle raisonne en interne (chain-of-thought) mais retourne
       # uniquement la réponse finale — plus de précision sans bruit.
       THINKING_MODELS = {"qwen-qwq-32b", "deepseek-r1-distill-qwen-32b"}
       extra_kwargs = {"reasoning_format": "hidden"} if self.MODEL in THINKING_MODELS else {}
       response = client.chat.completions.create(
           model=self.MODEL,
           messages=[{"role": "system", "content": self.SYSTEM}] + messages,
           max_tokens=16000,
           **extra_kwargs,
       )
       return response.choices[0].message.content.strip()

    4. Ajoute un bloc de test à la fin :
       if __name__ == "__main__":
           agent = NomDeLaClasse()
           result = agent.run("tâche de test simple")
           print(result[:200])

    5. Retourne UNIQUEMENT le code Python brut. Premier caractère = #.
       Aucune balise markdown, aucune explication.
""")

# Modèles Groq disponibles pour les agents (choix selon spécialité)
AVAILABLE_MODELS = {
    "reasoning":  "llama-3.3-70b-versatile",
    "fast":       "llama-3.1-8b-instant",
    "coding":     "moonshotai/kimi-k2-instruct",
    "multimodal": "meta-llama/llama-4-scout-17b-16e-instruct",
    "creative":   "moonshotai/kimi-k2-instruct",
    "thinking":   "qwen-qwq-32b",   # Raisonnement chaîne-de-pensée natif
}

# Modèles qui supportent reasoning_format sur Groq
THINKING_MODELS = {"qwen-qwq-32b", "deepseek-r1-distill-qwen-32b"}


class AgentSmith:
    """Forge des agents spécialisés (classes Python avec LLM intégré)."""

    def __init__(self) -> None:
        self.llm = LLM("smith")  # kimi-k2 pour la précision syntaxique

    def forge_agent(
        self,
        agent_name: str,
        specialization: str,
        capabilities: list[str],
        model_type: str = "reasoning",
        past_lessons: list[dict] | None = None,
        attempt_history: list[dict] | None = None,
    ) -> tuple[str, Path]:
        """
        Forge un agent spécialisé.
        Retourne (code_source, chemin_fichier).
        """
        model = AVAILABLE_MODELS.get(model_type, AVAILABLE_MODELS["reasoning"])
        prompt = self._build_prompt(
            agent_name, specialization, capabilities, model,
            past_lessons, attempt_history,
        )

        cycle = len(attempt_history) + 1 if attempt_history else 1
        print(f"  [AgentSmith/{self.llm.model}] Forge de l'agent '{agent_name}' (cycle {cycle})...")

        code = self.llm.chat(prompt, system=AGENT_SMITH_SYSTEM, max_tokens=4096)

        safe_name = agent_name.lower().replace(" ", "_").replace("-", "_")
        agent_path = AGENTS_DIR / f"{safe_name}.py"
        agent_path.write_text(code, encoding="utf-8")

        print(f"  [AgentSmith] Agent écrit : {agent_path.name}")
        return code, agent_path

    def _build_prompt(
        self,
        agent_name: str,
        specialization: str,
        capabilities: list[str],
        model: str,
        past_lessons: list[dict] | None,
        attempt_history: list[dict] | None,
    ) -> str:
        caps = "\n".join(f"  - {c}" for c in capabilities)
        sections = [
            "=== CONTRAT DE L'AGENT ===",
            f"Nom            : {agent_name}",
            f"Spécialisation : {specialization}",
            f"Modèle Groq    : {model}",
            f"Capacités requises :\n{caps}",
            "",
            "Le system prompt de l'agent doit être ULTRA-SPÉCIALISÉ pour cette expertise.",
            "Il doit contenir : rôle précis, contraintes métier, format de réponse attendu.",
        ]

        if past_lessons:
            sections.append(f"\n=== MÉMOIRE LONG-TERME : {len(past_lessons)} LEÇON(S) ===")
            for lesson in past_lessons:
                sections.append(
                    f"  • [{lesson.get('error_type', '?')}] "
                    f"{lesson.get('root_cause', '')[:120]} "
                    f"→ Fix: {lesson.get('fix_applied', '')[:120]}"
                )

        if attempt_history:
            sections.append(f"\n=== ERREURS SESSION ({len(attempt_history)} cycle(s)) ===")
            for a in attempt_history:
                sections.append(f"  [Cycle {a['cycle']}] {a.get('error', '')[:300]}")

        return "\n".join(sections)

    # ------------------------------------------------------------------
    # Auto-évolution : réécriture du code d'un agent existant
    # ------------------------------------------------------------------

    EVOLVE_SYSTEM = textwrap.dedent("""
        Tu es AgentSmith en mode ÉVOLUTION. Un agent déjà en production a échoué
        sur une tâche à cause d'une CAPACITÉ MANQUANTE. Ton rôle est de réécrire
        son code source pour ajouter cette capacité, sans casser ce qui existait.

        RÈGLES :
        1. Conserve TOUTES les règles de forge initiales (PEP 723, BaseAgent, run(), etc.)
        2. Incrémente VERSION de 1 dans la classe.
        3. Ajoute la capacité manquante de façon minimale et propre.
        4. Si de nouvelles dépendances sont nécessaires, ajoute-les dans le bloc PEP 723.
        5. Retourne UNIQUEMENT le code Python complet réécrit. Premier caractère = #.
           Aucune balise markdown, aucune explication.
    """)

    def evolve_agent(
        self,
        agent_path: Path,
        task: str,
        error: str,
    ) -> tuple[str, Path]:
        """
        Réécrit le code d'un agent pour corriger une limitation détectée à l'exécution.
        Retourne (nouveau_code, même chemin).
        """
        current_code = agent_path.read_text(encoding="utf-8")

        # Extraire la version actuelle pour l'incrémenter
        version_match = re.search(r"VERSION\s*=\s*(\d+)", current_code)
        current_version = int(version_match.group(1)) if version_match else 1

        prompt = textwrap.dedent(f"""
            === AGENT À FAIRE ÉVOLUER ===
            Fichier : {agent_path.name}
            Version actuelle : {current_version}
            Version cible : {current_version + 1}

            === CODE ACTUEL ===
            {current_code}

            === TÂCHE QUI A ÉCHOUÉ ===
            {task[:500]}

            === ERREUR OBTENUE ===
            {error[:800]}

            === OBJECTIF ===
            Réécris le code de l'agent pour qu'il soit capable d'accomplir cette tâche.
            Identifie la capacité manquante, ajoute-la proprement, incrémente VERSION.
        """)

        print(f"  [AgentSmith] Évolution de '{agent_path.name}' v{current_version} → v{current_version + 1}...")
        new_code = self.llm.chat(prompt, system=self.EVOLVE_SYSTEM, max_tokens=6000)

        agent_path.write_text(new_code, encoding="utf-8")
        print(f"  [AgentSmith] ✓ Agent évolué : {agent_path.name} (v{current_version + 1})")
        return new_code, agent_path

    # ------------------------------------------------------------------
    # Évolution cognitive : réécriture du SYSTEM prompt (la vraie cognition)
    # ------------------------------------------------------------------

    COGNITIVE_EVOLVE_SYSTEM = textwrap.dedent("""
        Tu es AgentSmith en mode ÉVOLUTION COGNITIVE. Tu améliores la COGNITION
        d'un agent IA en réécrivant son SYSTEM prompt — sa façon de penser,
        pas juste ses outils.

        Le SYSTEM prompt EST le modèle mental de l'agent. Le réécrire, c'est
        réellement changer ce qu'il comprend de son rôle et comment il raisonne.

        CONTEXTE : l'agent a produit un output évalué insuffisant. Tu as :
        - Son SYSTEM prompt actuel
        - La tâche qu'il devait accomplir
        - Son output
        - Les lacunes identifiées par l'évaluateur
        - Une suggestion d'amélioration

        RÈGLES :
        1. Réécris UNIQUEMENT le contenu du SYSTEM prompt (la chaîne entre triple guillemets).
        2. Adresse CHAQUE lacune identifiée de façon explicite et actionnable.
        3. Garde ce qui fonctionnait (les forces).
        4. Sois précis sur le FORMAT de réponse attendu — c'est souvent là que ça pèche.
        5. Ajoute des exemples de raisonnement si la profondeur était insuffisante.
        6. Retourne UNIQUEMENT le nouveau SYSTEM prompt (texte brut, pas de code Python).
           Aucune balise markdown, aucune explication.
    """)

    def evolve_cognition(
        self,
        agent_path: Path,
        task: str,
        output: str,
        gaps: list[str],
        strengths: list[str],
        suggestion: str,
        new_model: str | None = None,
    ) -> tuple[str, Path]:
        """
        Réécrit le SYSTEM prompt de l'agent basé sur un feedback sémantique.
        C'est l'évolution cognitive — changer comment l'agent pense, pas juste ce qu'il fait.
        Retourne (nouveau_code_complet, même chemin).
        """
        current_code = agent_path.read_text(encoding="utf-8")

        # Extraire le SYSTEM prompt actuel
        system_match = re.search(r'SYSTEM\s*=\s*"""(.*?)"""', current_code, re.DOTALL)
        current_system = system_match.group(1).strip() if system_match else "(non trouvé)"

        version_match = re.search(r"VERSION\s*=\s*(\d+)", current_code)
        current_version = int(version_match.group(1)) if version_match else 1

        prompt = textwrap.dedent(f"""
            === SYSTEM PROMPT ACTUEL ===
            {current_system}

            === TÂCHE QUI A SOUS-PERFORMÉ ===
            {task[:600]}

            === OUTPUT PRODUIT ===
            {output[:1000]}

            === FORCES À CONSERVER ===
            {chr(10).join(f'• {s}' for s in strengths)}

            === LACUNES À CORRIGER ===
            {chr(10).join(f'• {g}' for g in gaps)}

            === SUGGESTION DE L'ÉVALUATEUR ===
            {suggestion}

            Réécris le SYSTEM prompt pour adresser ces lacunes précisément.
        """)

        print(f"  [AgentSmith] Évolution cognitive de '{agent_path.name}' v{current_version} → v{current_version + 1}...")
        new_system = self.llm.chat(prompt, system=self.COGNITIVE_EVOLVE_SYSTEM, max_tokens=2048)

        # Remplacer le SYSTEM prompt dans le code source
        new_code = re.sub(
            r'(SYSTEM\s*=\s*""").*?(""")',
            f'\\1{new_system.strip()}\\2',
            current_code,
            count=1,
            flags=re.DOTALL,
        )

        # Changer de modèle si recommandé (changement de modalité)
        if new_model:
            from core.model_registry import ModelRegistry
            registry = ModelRegistry()
            api_pattern = registry.get_api_pattern(new_model)

            # Remplacer l'attribut MODEL
            new_code = re.sub(
                r'MODEL\s*=\s*"[^"]*"',
                f'MODEL = "{new_model}"',
                new_code,
                count=1,
            )

            # Si le modèle a un pattern API spécifique, remplacer le corps de run()
            if api_pattern:
                # Remplacer tout ce qui est dans run() après la définition
                new_code = re.sub(
                    r'(def run\(self.*?->.*?:\n)(.*?)(\n    def |\nif __name__)',
                    f'\\1{textwrap.indent(api_pattern, "        ")}\n\\3',
                    new_code,
                    count=1,
                    flags=re.DOTALL,
                )
            print(f"  [AgentSmith] Modèle changé → {new_model}")

        # Incrémenter VERSION
        new_code = re.sub(
            r"VERSION\s*=\s*\d+",
            f"VERSION = {current_version + 1}",
            new_code,
            count=1,
        )

        agent_path.write_text(new_code, encoding="utf-8")
        print(f"  [AgentSmith] ✓ Cognition évoluée : {agent_path.name} (v{current_version + 1})")
        return new_code, agent_path
