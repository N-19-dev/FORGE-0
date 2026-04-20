"""
FORGE-0 :: BaseAgent
Interface que tout agent dynamique doit respecter.
Les agents forgés dans agents/ héritent de cette classe.
"""

from __future__ import annotations

from abc import ABC, abstractmethod


class BaseAgent(ABC):
    """
    Contrat minimal d'un agent FORGE-0.

    Attributs de classe à définir dans chaque agent forgé :
      NAME           : identifiant unique (snake_case)
      SPECIALIZATION : description de la spécialité
      MODEL          : modèle Groq à utiliser
      SYSTEM         : system prompt spécialisé
      EVOLVABLE      : l'agent peut réécrire son propre code si besoin (défaut True)
      VERSION        : numéro de version, incrémenté à chaque évolution
    """

    NAME: str = "base_agent"
    SPECIALIZATION: str = ""
    MODEL: str = "llama-3.3-70b-versatile"
    SYSTEM: str = "Tu es un assistant IA."
    EVOLVABLE: bool = True   # peut s'auto-modifier
    VERSION: int = 1         # incrémenté à chaque évolution

    @abstractmethod
    def run(self, task: str, context: dict | None = None) -> str:
        """
        Exécute la tâche et retourne une réponse textuelle.

        Args:
            task    : la tâche à accomplir (texte libre)
            context : données contextuelles optionnelles
        Returns:
            Réponse structurée (texte, JSON, markdown selon la spécialité)
        """
        ...

    def __repr__(self) -> str:
        return f"<Agent {self.NAME} v{self.VERSION} [{self.MODEL}]>"
