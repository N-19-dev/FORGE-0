# /// script
# requires-python = ">=3.12"
# dependencies = []
# ///

import os
import sys
import shutil


def telecharger_pdf(chemin: str) -> None:
    """
    Télécharge (copie localement) le PDF extrait.
    Le fichier est copié dans le répertoire courant sous le nom 'downloaded.pdf'.
    """
    if not os.path.isfile(chemin):
        raise FileNotFoundError(f"Le fichier spécifié n'existe pas : {chemin}")

    destination = "downloaded.pdf"
    shutil.copy2(chemin, destination)
    print(f"PDF téléchargé : {destination}")


def main() -> None:
    chemin = sys.argv[1] if len(sys.argv) > 1 else "/tmp/exemple.pdf"
    # Créer un fichier PDF factice pour le test par défaut
    if not os.path.exists(chemin):
        with open(chemin, "wb") as f:
            f.write(b"%PDF-1.4\n%%EOF\n")
    telecharger_pdf(chemin)


if __name__ == "__main__":
    main()