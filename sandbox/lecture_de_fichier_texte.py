# /// script
# requires-python = ">=3.12"
# dependencies = []
# ///

import sys
from pathlib import Path


def lire_fichier(chemin: str) -> str:
    """Lit le contenu d'un fichier texte.

    Args:
        chemin: Chemin vers le fichier à lire.

    Returns:
        Contenu du fichier sous forme de chaîne de caractères.

    Raises:
        FileNotFoundError: Si le fichier n'existe pas.
        PermissionError: Si les permissions sont insuffisantes.
        OSError: Pour toute autre erreur d'E/S.
    """
    try:
        return Path(chemin).read_text(encoding="utf-8")
    except FileNotFoundError:
        raise FileNotFoundError(f"Le fichier '{chemin}' est introuvable.")
    except PermissionError:
        raise PermissionError(f"Permissions insuffisantes pour lire le fichier '{chemin}'.")
    except OSError as e:
        raise OSError(f"Erreur lors de la lecture du fichier '{chemin}': {e}")


def main() -> None:
    """Point d'entrée du script."""
    chemin = sys.argv[1] if len(sys.argv) > 1 else "exemple.txt"
    try:
        contenu = lire_fichier(chemin)
        print(contenu, end="")
    except Exception as exc:
        print(f"Erreur : {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()