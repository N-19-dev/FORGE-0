"""
FORGE-0 :: ConversationMemory
Mémoire conversationnelle cross-sessions, optimisée :
  - Chaque échange est résumé en 1-2 phrases (fast LLM)
  - Stocké dans SQLite (texte complet) + ChromaDB (résumé indexé)
  - Injection sélective : seulement les N tours les plus pertinents sémantiquement
  - Pas d'injection si rien de pertinent → 0 tokens gaspillés
"""

from __future__ import annotations

import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path

from core.brain import Brain, _SafeCollection

SUMMARIZE_SYSTEM = (
    "Tu es un compresseur de mémoire. Résume cet échange en 1-2 phrases "
    "très concises (max 120 caractères). Garde l'essentiel : ce que l'utilisateur "
    "voulait + ce que FORGE-0 a fait/répondu. Écris en français."
)

# Similarité minimum pour injecter un souvenir (0 à 1)
MIN_RELEVANCE = 0.45
# Nombre max d'échanges passés injectés dans le contexte
MAX_INJECTED = 2
# Longueur max du résumé injecté par échange
SNIPPET_LEN = 150


class ConversationMemory:
    """Gère la mémoire conversationnelle cross-sessions."""

    def __init__(self, brain: Brain) -> None:
        self.brain = brain
        self._lock = threading.Lock()
        self._init_table()
        self._init_collection()
        self._fast_llm = None  # lazy init pour éviter l'import circulaire

    # ------------------------------------------------------------------
    # Init
    # ------------------------------------------------------------------

    def _init_table(self) -> None:
        self.brain.conn.execute("""
            CREATE TABLE IF NOT EXISTS conversation_turns (
                id          TEXT PRIMARY KEY,
                session_id  TEXT NOT NULL,
                user_msg    TEXT NOT NULL,
                forge_reply TEXT NOT NULL,
                summary     TEXT,
                created_at  TEXT
            )
        """)
        self.brain.conn.commit()

    def _init_collection(self) -> None:
        self.collection = _SafeCollection(
            self.brain.chroma.get_or_create_collection(
                "conversations", metadata={"hnsw:space": "cosine"}
            ),
            self.brain._write_lock,
        )

    def _get_llm(self):
        if self._fast_llm is None:
            from core.llm import LLM
            self._fast_llm = LLM("judge")  # llama-3.1-8b : rapide et léger
        return self._fast_llm

    # ------------------------------------------------------------------
    # Sauvegarde d'un échange (non-bloquant — appelé après la réponse)
    # ------------------------------------------------------------------

    def save_turn(
        self,
        session_id: str,
        user_msg: str,
        forge_reply: str,
    ) -> None:
        """Résume l'échange et le persiste. Appelé en arrière-plan."""
        try:
            summary = self._summarize(user_msg, forge_reply)
            turn_id = str(uuid.uuid4())
            now = datetime.now(timezone.utc).isoformat()

            self.brain.conn.execute(
                """INSERT INTO conversation_turns
                   (id, session_id, user_msg, forge_reply, summary, created_at)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (turn_id, session_id, user_msg[:1000], forge_reply[:2000], summary, now),
            )
            self.brain.conn.commit()

            # Indexer le résumé pour la recherche sémantique
            self.collection.upsert(
                ids=[turn_id],
                documents=[summary],
                metadatas=[{"session_id": session_id, "created_at": now}],
            )
        except Exception as e:
            print(f"  [Memory] Sauvegarde ignorée : {e}")

    def _summarize(self, user_msg: str, forge_reply: str) -> str:
        """Résume un échange en 1-2 phrases via le LLM rapide."""
        try:
            prompt = (
                f"Utilisateur : {user_msg[:300]}\n"
                f"FORGE-0 : {forge_reply[:400]}"
            )
            summary = self._get_llm().chat(
                prompt, system=SUMMARIZE_SYSTEM, max_tokens=80
            )
            return summary.strip()[:200]
        except Exception:
            # Fallback : résumé mécanique sans LLM
            return f"[{user_msg[:60]}] → {forge_reply[:60]}"

    # ------------------------------------------------------------------
    # Récupération du contexte pertinent
    # ------------------------------------------------------------------

    def get_context(self, query: str) -> str:
        """
        Recherche les échanges passés les plus pertinents pour cette requête.
        Retourne un bloc de contexte prêt à injecter, ou "" si rien de pertinent.
        Optimisé : 0 tokens si aucun souvenir pertinent.
        """
        count = self.collection.count()
        if count == 0:
            return ""

        try:
            results = self.collection.query(
                query_texts=[query],
                n_results=min(MAX_INJECTED + 2, count),
                include=["documents", "distances"],
            )
        except Exception:
            return ""

        ids = results.get("ids", [[]])[0]
        docs = results.get("documents", [[]])[0]
        dists = results.get("distances", [[]])[0]

        if not ids:
            return ""

        # Filtrer par pertinence (distance cosine : plus petit = plus proche)
        relevant = [
            doc for doc, dist in zip(docs, dists)
            if dist <= (1 - MIN_RELEVANCE)  # cosine distance → similarity
        ][:MAX_INJECTED]

        if not relevant:
            return ""

        lines = ["[Mémoire conversationnelle]"]
        for mem in relevant:
            lines.append(f"• {mem[:SNIPPET_LEN]}")

        return "\n".join(lines)

    # ------------------------------------------------------------------
    # Sauvegarde asynchrone (ne bloque pas la réponse à l'utilisateur)
    # ------------------------------------------------------------------

    def save_turn_async(
        self,
        session_id: str,
        user_msg: str,
        forge_reply: str,
    ) -> None:
        """Lance la sauvegarde dans un thread daemon — non bloquant."""
        t = threading.Thread(
            target=self.save_turn,
            args=(session_id, user_msg, forge_reply),
            daemon=True,
        )
        t.start()
