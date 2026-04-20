# /// script
# requires-python = ">=3.12"
# dependencies = []
# ///

import sys

def salutation_contextuelle(texte: str) -> str:
    texte = texte.strip()
    if not texte:
        return "Bonjour, comment puis-je vous aider aujourd'hui ?"
    texte_lower = texte.lower()
    if texte_lower.startswith("bonjour") and "comment allez-vous" in texte_lower:
        return "Bonjour, je vais bien, merci. Et vous ?"
    return "Bonjour, comment puis-je vous aider aujourd'hui ?"

def main():
    if len(sys.argv) > 1:
        texte = sys.argv[1]
    else:
        texte = "J'ai besoin d'aide"
    print(salutation_contextuelle(texte))

if __name__ == "__main__":
    main()