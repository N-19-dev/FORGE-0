"""
FORGE-0 :: Interface de chat interactive
Lance : uv run chat.py

Vous pouvez :
  - Taper une requête en langage naturel
  - Glisser un chemin de fichier/dossier dans votre message
  - Préfixer un chemin avec @ pour le forcer : @/path/to/file.py
"""

from __future__ import annotations

import os
import sys
import uuid
from pathlib import Path

ROOT = os.path.dirname(os.path.abspath(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from core.context_loader import build_context_block, extract_paths_from_input
from core.conversation_memory import ConversationMemory
from core.model_registry import ModelRegistry
from core.orchestrator import Orchestrator

BANNER = """
╔══════════════════════════════════════════════════════╗
║              FORGE-0  —  Système multi-agent         ║
║   Parlez-moi de ce que vous voulez construire.       ║
║   Vous pouvez glisser des fichiers dans le message.  ║
╚══════════════════════════════════════════════════════╝
  Commandes : exit | skills | agents | memory | help
"""

HELP = """
Exemples de requêtes :
  "analyse ce code python pour des failles"
  "convertis des CSV en JSON"
  "crée un agent qui résume des articles"

Avec des fichiers :
  "audite ce fichier /chemin/vers/code.py"
  "analyse le projet @/chemin/vers/mon_projet/"
  "que fait ce PDF ? /chemin/vers/doc.pdf"
  Ou glissez simplement le fichier dans le terminal (drag & drop).
"""


def print_library(orchestrator: Orchestrator) -> None:
    agents = orchestrator.brain.get_all_agents()
    skills = orchestrator.librarian.list_skills()
    print(f"\n  Skills ({len(skills)}) :", ", ".join(s["name"] for s in skills) or "aucun")
    print(f"  Agents ({len(agents)}) :", ", ".join(a["name"] for a in agents) or "aucun")
    print()


def print_memory(memory: ConversationMemory) -> None:
    count = memory.collection.count()
    print(f"\n  Mémoire conversationnelle : {count} échange(s) indexé(s)")
    if count > 0:
        rows = memory.brain.conn.execute(
            "SELECT summary, created_at FROM conversation_turns ORDER BY created_at DESC LIMIT 5"
        ).fetchall()
        for r in rows:
            ts = r["created_at"][:16].replace("T", " ") if r["created_at"] else "?"
            print(f"  [{ts}] {r['summary'][:100]}")
    print()


def main() -> None:
    print(BANNER)
    orchestrator = Orchestrator()
    memory = ConversationMemory(orchestrator.brain)
    session_id = str(uuid.uuid4())
    print_library(orchestrator)

    while True:
        try:
            raw = input("Vous > ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nAu revoir.")
            break

        if not raw:
            continue

        if raw.lower() in ("exit", "quit", "q"):
            print("Au revoir.")
            break

        if raw.lower() in ("skills", "agents", "library", "biblio"):
            print_library(orchestrator)
            continue

        if raw.lower() in ("memory", "mémoire", "souvenirs", "historique"):
            print_memory(memory)
            continue

        if raw.lower() in ("help", "aide", "?"):
            print(HELP)
            continue

        if raw.lower() in ("training", "train", "dataset"):
            stats = orchestrator.trainer.stats()
            print(f"\n  Dataset d'entraînement :")
            print(f"    Total     : {stats.get('total', 0)} exemples")
            print(f"    Golden    : {stats.get('golden', 0)} (score ≥ 80)")
            print(f"    Score moy : {stats.get('avg_score', '-')}/100")
            for agent, info in stats.get("by_agent", {}).items():
                print(f"    {agent} : {info['count']} ex. | avg {info['avg']} | best {info['best']}")
            print()
            continue

        if raw.lower() in ("models", "modèles", "registry"):
            registry = ModelRegistry()
            for mtype in ("text", "thinking", "vision", "audio", "tts"):
                items = registry.list_by_type(mtype)
                if items:
                    print(f"\n  [{mtype.upper()}]")
                    for m in items:
                        print(f"    {m['id']:<55} {', '.join(m.get('use_cases', [])[:2])}")
            print()
            continue

        if raw.lower() == "sync models":
            registry = ModelRegistry()
            new = registry.sync_from_groq()
            print(f"  {len(new)} nouveau(x) modèle(s) : {new or 'aucun'}\n")
            continue

        if raw.lower().startswith("export"):
            parts = raw.split()
            agent_filter = parts[1] if len(parts) > 1 else None
            fmt = parts[2] if len(parts) > 2 else "openai"
            if fmt == "hf":
                path = orchestrator.trainer.export_huggingface_jsonl(agent_filter)
            else:
                path = orchestrator.trainer.export_openai_jsonl(agent_filter)
            print(f"  Export → {path}\n")
            continue

        print()

        # Réponse conversationnelle directe — pas de pipeline
        if orchestrator.prompt_engineer.is_conversational(raw):
            # Chercher un contexte mémoire pertinent même pour les conversations
            mem_ctx = memory.get_context(raw)
            reply = orchestrator.prompt_engineer.chat_reply(
                f"{mem_ctx}\n\n{raw}" if mem_ctx else raw
            )
            print(f"FORGE-0 > {reply}\n")
            memory.save_turn_async(session_id, raw, reply)
            continue

        # Chercher des souvenirs pertinents pour cette requête
        mem_context = memory.get_context(raw)
        if mem_context:
            print(f"  [Mémoire] Contexte passé trouvé\n")

        # Extraire les chemins fichiers/dossiers de la saisie
        clean_text, paths = extract_paths_from_input(raw)

        # Construire le contexte fichier si nécessaire
        context_block = ""
        if paths:
            labels = [str(p) for p in paths]
            print(f"  [ContextLoader] Chargement de {len(paths)} fichier(s) : {', '.join(labels)}")
            try:
                context_block = build_context_block(paths)
                print(f"  [ContextLoader] ✓ {len(context_block)} caractères chargés\n")
            except Exception as e:
                print(f"  [ContextLoader] Erreur : {e}\n")

        # Assembler la requête finale (mémoire + fichiers + texte)
        parts_req = [clean_text or raw]
        if mem_context:
            parts_req.insert(0, mem_context)
        if context_block:
            parts_req.append(context_block)
        request = "\n\n".join(parts_req)

        report = orchestrator.run(request)
        print(f"\n{report.summary()}")

        # Afficher l'output final
        final = next(
            (r.output for r in reversed(report.step_results) if r.output),
            None,
        )
        if final:
            print("\n─── Résultat ───")
            print(final[:2000])
            if len(final) > 2000:
                print(f"  [...] ({len(final)} caractères au total)")

        # Sauvegarder l'échange en mémoire (non-bloquant)
        forge_reply = final or (report.error or "Pipeline exécuté.")
        memory.save_turn_async(session_id, raw, forge_reply[:500])

        print()


if __name__ == "__main__":
    main()
