# /// script
# requires-python = ">=3.12"
# dependencies = []
# ///

import json
import sys
from typing import List, Dict


def generate_summary(word_count: int, top_words: List[str]) -> Dict[str, object]:
    """
    Génère un résumé statistique basé sur le nombre de mots et les mots les plus fréquents.

    Args:
        word_count: Nombre total de mots.
        top_words: Liste des 5 mots les plus fréquents.

    Returns:
        Dict contenant le résumé statistique formaté.
    """
    if word_count < 0:
        raise ValueError("word_count doit être positif")
    if len(top_words) != 5:
        raise ValueError("top_words doit contenir exactement 5 mots")
    summary = {
        "total_words": word_count,
        "top_words": top_words,
        "summary": f"Analyse de {word_count} mots avec '{top_words[0]}' comme mot le plus fréquent."
    }
    return summary


def main() -> None:
    """Point d'entrée principal."""
    word_count = int(sys.argv[1]) if len(sys.argv) > 1 else 42
    top_words = sys.argv[2].split(',') if len(sys.argv) > 2 else ['le', 'de', 'et', 'à', 'un']
    summary = generate_summary(word_count, top_words)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()