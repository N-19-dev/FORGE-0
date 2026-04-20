"""
FORGE-0 :: ContextLoader
Charge n'importe quel fichier ou dossier et retourne son contenu
sous forme de texte structuré injectable dans une requête.

Formats supportés :
  Texte  : .py .js .ts .jsx .tsx .java .c .cpp .go .rs .rb .php
            .txt .md .rst .csv .json .yaml .yml .toml .xml .html .css .sh
  PDF    : .pdf (pypdf)
  Word   : .docx (python-docx)
  Dossier: récursif, fichiers texte uniquement, troncature si trop volumineux
"""

from __future__ import annotations

from pathlib import Path

# Extensions lisibles directement comme texte
TEXT_EXTENSIONS = {
    ".py", ".js", ".ts", ".jsx", ".tsx", ".java", ".c", ".cpp", ".h",
    ".go", ".rs", ".rb", ".php", ".swift", ".kt", ".scala",
    ".txt", ".md", ".rst", ".csv", ".json", ".yaml", ".yml",
    ".toml", ".xml", ".html", ".htm", ".css", ".scss", ".sh",
    ".bash", ".zsh", ".fish", ".env", ".ini", ".cfg", ".conf",
    ".sql", ".graphql", ".proto",
}

# Taille max par fichier et total pour un dossier (en caractères)
MAX_FILE_CHARS = 30_000
MAX_FOLDER_CHARS = 80_000
MAX_FOLDER_FILES = 40


def load(path: str | Path) -> str:
    """
    Charge un fichier ou dossier et retourne son contenu texte formaté.
    Lève ValueError si le chemin n'existe pas ou le format n'est pas supporté.
    """
    p = Path(path).expanduser().resolve()
    if not p.exists():
        raise ValueError(f"Chemin introuvable : {p}")

    if p.is_dir():
        return _load_folder(p)

    ext = p.suffix.lower()

    if ext in TEXT_EXTENSIONS:
        return _load_text_file(p)

    if ext == ".pdf":
        return _load_pdf(p)

    if ext == ".docx":
        return _load_docx(p)

    raise ValueError(
        f"Format '{ext}' non supporté. "
        f"Formats acceptés : texte, .pdf, .docx, dossiers."
    )


def extract_paths_from_input(user_input: str) -> tuple[str, list[Path]]:
    """
    Extrait les chemins de fichiers/dossiers d'une saisie utilisateur.
    Supporte :
      - chemins préfixés par @  → @/path/to/file.py
      - mots qui sont des chemins existants → /home/user/code.py
    Retourne (texte_nettoyé, liste_de_chemins_valides).
    """
    words = user_input.split()
    found_paths: list[Path] = []
    clean_words: list[str] = []

    for word in words:
        candidate = word.lstrip("@")
        try:
            p = Path(candidate).expanduser().resolve()
            if p.exists():
                found_paths.append(p)
                continue  # ne pas garder le mot dans le texte final
        except Exception:
            pass
        clean_words.append(word)

    return " ".join(clean_words).strip(), found_paths


def build_context_block(paths: list[Path]) -> str:
    """
    Charge plusieurs chemins et retourne un bloc de contexte formaté
    prêt à être injecté dans une requête.
    """
    if not paths:
        return ""

    blocks: list[str] = ["=== FICHIERS / CONTEXTE FOURNIS PAR L'UTILISATEUR ===\n"]
    for p in paths:
        try:
            content = load(p)
            blocks.append(content)
        except ValueError as e:
            blocks.append(f"[{p.name}] Impossible de charger : {e}")

    return "\n\n".join(blocks)


# ------------------------------------------------------------------
# Loaders internes
# ------------------------------------------------------------------

def _load_text_file(p: Path) -> str:
    try:
        text = p.read_text(encoding="utf-8", errors="replace")
    except Exception as e:
        raise ValueError(f"Erreur lecture {p.name} : {e}")

    truncated = ""
    if len(text) > MAX_FILE_CHARS:
        text = text[:MAX_FILE_CHARS]
        truncated = f"\n[... tronqué à {MAX_FILE_CHARS} caractères]"

    return f"### Fichier : {p.name}\n```\n{text}\n```{truncated}"


def _load_pdf(p: Path) -> str:
    try:
        from pypdf import PdfReader
    except ImportError:
        raise ValueError("pypdf non installé. Lancez : uv add pypdf")

    try:
        reader = PdfReader(str(p))
        pages_text: list[str] = []
        for i, page in enumerate(reader.pages):
            t = page.extract_text() or ""
            if t.strip():
                pages_text.append(f"[Page {i + 1}]\n{t.strip()}")

        full = "\n\n".join(pages_text)
    except Exception as e:
        raise ValueError(f"Erreur lecture PDF {p.name} : {e}")

    truncated = ""
    if len(full) > MAX_FILE_CHARS:
        full = full[:MAX_FILE_CHARS]
        truncated = f"\n[... tronqué à {MAX_FILE_CHARS} caractères]"

    return f"### PDF : {p.name} ({len(reader.pages)} page(s))\n{full}{truncated}"


def _load_docx(p: Path) -> str:
    try:
        from docx import Document
    except ImportError:
        raise ValueError("python-docx non installé. Lancez : uv add python-docx")

    try:
        doc = Document(str(p))
        paragraphs = [para.text for para in doc.paragraphs if para.text.strip()]
        full = "\n".join(paragraphs)
    except Exception as e:
        raise ValueError(f"Erreur lecture DOCX {p.name} : {e}")

    truncated = ""
    if len(full) > MAX_FILE_CHARS:
        full = full[:MAX_FILE_CHARS]
        truncated = f"\n[... tronqué à {MAX_FILE_CHARS} caractères]"

    return f"### Document Word : {p.name}\n{full}{truncated}"


def _load_folder(folder: Path) -> str:
    """Charge récursivement les fichiers texte d'un dossier."""
    # Ignorer les dossiers courants non pertinents
    SKIP_DIRS = {
        ".git", "__pycache__", "node_modules", ".venv", "venv",
        "env", "dist", "build", ".next", ".cache", "coverage",
    }

    collected: list[tuple[Path, str]] = []
    total_chars = 0

    for f in sorted(folder.rglob("*")):
        # Ignorer les dossiers blacklistés
        if any(part in SKIP_DIRS for part in f.parts):
            continue
        if not f.is_file():
            continue
        if f.suffix.lower() not in TEXT_EXTENSIONS:
            continue
        if len(collected) >= MAX_FOLDER_FILES:
            break

        try:
            text = f.read_text(encoding="utf-8", errors="replace")
        except Exception:
            continue

        relative = f.relative_to(folder)
        snippet = text[:MAX_FILE_CHARS]
        collected.append((relative, snippet))
        total_chars += len(snippet)

        if total_chars >= MAX_FOLDER_CHARS:
            break

    if not collected:
        return f"### Dossier : {folder.name}/\n(aucun fichier texte trouvé)"

    blocks = [f"### Dossier : {folder.name}/ ({len(collected)} fichier(s))\n"]
    for rel_path, content in collected:
        blocks.append(f"#### {rel_path}\n```\n{content}\n```")

    result = "\n\n".join(blocks)
    if total_chars >= MAX_FOLDER_CHARS:
        result += f"\n\n[... dossier tronqué — limite {MAX_FOLDER_CHARS} caractères atteinte]"

    return result
