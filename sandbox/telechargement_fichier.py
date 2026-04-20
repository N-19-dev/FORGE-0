# /// script
# requires-python = ">=3.12"
# dependencies = []
# ///

import os
import shutil
import sys
import json

def main():
    # Lecture des arguments
    if len(sys.argv) > 1:
        raw = sys.argv[1]
        try:
            parsed = json.loads(raw)
            source = parsed.get("source", "dummy.pdf")
            dest = parsed.get("dest", "downloads/dummy.pdf")
        except Exception:
            parts = raw.split(", ")
            if len(parts) == 2:
                source, dest = parts
            else:
                source, dest = "dummy.pdf", "downloads/dummy.pdf"
    else:
        source, dest = "dummy.pdf", "downloads/dummy.pdf"

    # Créer le répertoire de destination si nécessaire
    os.makedirs(os.path.dirname(dest), exist_ok=True)

    # Si le fichier source n'existe pas, le créer
    if not os.path.exists(source):
        with open(source, "wb") as f:
            f.write(b"%PDF-1.4 dummy content")

    # Copier le fichier
    shutil.copy2(source, dest)
    print("Fichier téléchargé")

if __name__ == "__main__":
    main()