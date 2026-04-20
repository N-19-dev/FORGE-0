# /// script
# requires-python = ">=3.12"
# dependencies = []
# ///

import sys
from collections import Counter
import re
from typing import List, Tuple


def analyze_word_frequency(text: str) -> List[Tuple[str, int]]:
    """
    Analyse la fréquence des mots dans un texte et retourne les 5 mots les plus fréquents.
    
    Args:
        text: Le texte à analyser
        
    Returns:
        Liste de tuples (mot, fréquence) triée par fréquence décroissante
    """
    # Nettoyer le texte : convertir en minuscules et extraire les mots
    words = re.findall(r'\b\w+\b', text.lower())
    
    # Compter les occurrences
    word_counts = Counter(words)
    
    # Retourner les 5 mots les plus fréquents
    return word_counts.most_common(5)


def main() -> None:
    """Fonction principale du script."""
    # Utiliser un texte de test par défaut si aucun fichier n'est fourni
    test_text = """Python est un langage de programmation puissant et simple. 
    Python peut être utilisé pour beaucoup de choses différentes. 
    Python est populaire dans le développement web, la science des données et l'automatisation."""
    
    # Si un argument est fourni, essayer de lire le fichier
    if len(sys.argv) > 1:
        try:
            with open(sys.argv[1], 'r', encoding='utf-8') as file:
                text = file.read()
        except FileNotFoundError:
            print(f"Erreur : Le fichier '{sys.argv[1]}' n'existe pas.")
            sys.exit(1)
        except IOError:
            print(f"Erreur : Impossible de lire le fichier '{sys.argv[1]}'.")
            sys.exit(1)
    else:
        text = test_text
    
    # Analyser la fréquence des mots
    top_words = analyze_word_frequency(text)
    
    # Afficher les résultats
    print("Top 5 des mots les plus fréquents :")
    for word, count in top_words:
        print(f"{word}: {count}")


if __name__ == "__main__":
    main()