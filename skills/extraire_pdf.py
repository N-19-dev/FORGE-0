# /// script
# requires-python = ">=3.12"
# dependencies = []
# ///

import json
import sys
import tempfile
import os

def extraire_pdf(message: dict) -> str:
    """
    Extrait le PDF joint au message et retourne le chemin d'accès au fichier extrait.
    """
    # Vérifier que le message contient un PDF
    if "pdf" not in message:
        raise ValueError("Aucun fichier PDF trouvé dans le message")
    
    # Récupérer le contenu PDF (base64 ou bytes)
    pdf_data = message["pdf"]
    
    # Créer un fichier temporaire pour stocker le PDF
    with tempfile.NamedTemporaryFile(delete=False, suffix='.pdf') as tmp_file:
        if isinstance(pdf_data, str):
            # Si c'est une chaîne base64, la décoder
            import base64
            tmp_file.write(base64.b64decode(pdf_data))
        else:
            # Sinon écrire directement les bytes
            tmp_file.write(pdf_data)
        
        return tmp_file.name

def main():
    # Récupérer le message depuis les arguments ou utiliser un message par défaut
    if len(sys.argv) > 1:
        message = json.loads(sys.argv[1])
    else:
        # Message par défaut avec un PDF vide pour les tests
        message = {"pdf": b"PDF vide pour test"}
    
    try:
        extracted_path = extraire_pdf(message)
        print(extracted_path)
    except Exception as e:
        print(f"Erreur: {e}", file=sys.stderr)
        sys.exit(1)

if __name__ == "__main__":
    main()