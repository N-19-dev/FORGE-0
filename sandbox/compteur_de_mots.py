# /// script
# requires-python = ">=3.12"
# dependencies = []
# ///

import sys
from pathlib import Path


def count_words(text: str) -> int:
    """
    Compte le nombre de mots dans un texte.
    
    Un mot est défini comme une séquence de caractères délimitée par des espaces.
    
    Args:
        text: Le texte à analyser
        
    Returns:
        Le nombre de mots dans le texte
    """
    if not text or not text.strip():
        return 0
    return len(text.split())


def main(content: str) -> int:
    """
    Compte le nombre de mots dans le contenu fourni.
    
    Args:
        content: Le contenu texte à analyser
        
    Returns:
        Le nombre de mots
    """
    word_count = count_words(content)
    print(f"Nombre de mots : {word_count}")
    return word_count


if __name__ == "__main__":
    # Exemple de texte par défaut
    sample_text = """Python est un langage de programmation puissant et facile à apprendre.
Il est utilisé dans de nombreux domaines : développement web, science des données,
intelligence artificielle, automatisation, et bien plus encore."""
    
    # Si un argument est fourni, on le traite comme un chemin de fichier
    if len(sys.argv) > 1:
        file_path = Path(sys.argv[1])
        if file_path.exists():
            sample_text = file_path.read_text(encoding='utf-8')
        else:
            print(f"Erreur : Le fichier '{file_path}' n'existe pas.", file=sys.stderr)
            sys.exit(1)
    
    main(sample_text)