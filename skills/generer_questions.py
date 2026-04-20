# /// script
# requires-python = ">=3.12"
# dependencies = []
# ///

import json
import sys
from typing import Any


def generer_questions(analyse: str) -> list[str]:
    """
    Génère des questions pour clarifier une requête vague.

    Args:
        analyse: Texte décrivant l'analyse initiale de la requête.

    Returns:
        Liste de questions à poser à l'utilisateur.
    """
    if "vague" in analyse.lower():
        return [
            "Quel est l'objectif principal de votre demande ?",
            "Quels sont les formats d'entrée et de sortie attendus ?",
        ]
    return []


def main() -> None:
    # Fallback par défaut si aucun argument fourni
    default_input = "requête vague"
    if len(sys.argv) > 1:
        analyse = sys.argv[1]
    else:
        analyse = default_input

    questions = generer_questions(analyse)
    print(json.dumps(questions, ensure_ascii=False))


if __name__ == "__main__":
    main()