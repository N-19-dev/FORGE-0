"""
FORGE-0 :: Brain
Mémoire persistante : SQLite + JSON + ChromaDB.
Deux collections ChromaDB :
  - skills    : skills enregistrés (recherche sémantique)
  - lessons   : erreurs passées + fixes (mémoire d'apprentissage cross-sessions)
"""

from __future__ import annotations

import json
import sqlite3
import textwrap
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import chromadb

ROOT = Path(__file__).parent.parent
DATA_DIR = ROOT / "data"
DATA_DIR.mkdir(exist_ok=True)

DB_PATH = DATA_DIR / "forge.db"
SCHEMA_PATH = DATA_DIR / "schema.json"
SKILLS_META_DIR = DATA_DIR / "skills_meta"
SKILLS_META_DIR.mkdir(exist_ok=True)

DEFAULT_SCHEMA: dict[str, Any] = {
    "version": 1,
    "description": "Schéma de métadonnées des skills FORGE-0",
    "columns": {
        "id": {"type": "TEXT", "primary_key": True, "description": "UUID unique du skill"},
        "name": {"type": "TEXT", "not_null": True, "description": "Nom court du skill"},
        "description": {"type": "TEXT", "description": "Ce que fait le skill"},
        "file_path": {"type": "TEXT", "description": "Chemin vers le fichier .py"},
        "dependencies": {"type": "TEXT", "description": "Dépendances JSON (liste)"},
        "status": {"type": "TEXT", "default": "active", "description": "active | deprecated | broken"},
        "created_at": {"type": "TEXT", "description": "ISO-8601 timestamp"},
        "tags": {"type": "TEXT", "description": "Tags JSON pour la catégorisation"},
        "usage_count": {"type": "INTEGER", "default": 0, "description": "Nombre d'utilisations"},
        "last_used": {"type": "TEXT", "description": "Dernière utilisation ISO-8601"},
        "forge_cycle": {"type": "INTEGER", "default": 1, "description": "Cycle de forge (version)"},
    },
    "semantic_keys": ["name", "description", "tags"],
}


class _SafeSQLite:
    """
    Wrapper thread-safe autour d'une connexion SQLite.
    Les lectures (.execute SELECT) sont libres.
    Les écritures (INSERT/UPDATE/DELETE + commit) sont sérialisées.
    """

    def __init__(self, conn: sqlite3.Connection, lock: threading.Lock) -> None:
        self._conn = conn
        self._lock = lock
        self.row_factory = conn.row_factory

    def execute(self, sql: str, params=()) -> sqlite3.Cursor:
        sql_upper = sql.strip().upper()
        if sql_upper.startswith(("INSERT", "UPDATE", "DELETE", "ALTER", "CREATE", "DROP", "PRAGMA")):
            with self._lock:
                return self._conn.execute(sql, params)
        return self._conn.execute(sql, params)

    def commit(self) -> None:
        with self._lock:
            self._conn.commit()


class _SafeCollection:
    """
    Wrapper thread-safe autour d'une collection ChromaDB.
    - Toutes les opérations passent par un verrou global partagé.
    - En cas d'erreur ChromaDB (segment corrompu, HNSW manquant…),
      dégradation gracieuse : les writes sont ignorées, les reads retournent vide.
      Le système continue sans planter.
    """

    def __init__(self, collection, lock: threading.Lock) -> None:
        self._col = collection
        self._lock = lock

    @property
    def name(self) -> str:
        return self._col.name

    def count(self) -> int:
        with self._lock:
            try:
                return self._col.count()
            except BaseException:
                return 0

    def add(self, **kwargs) -> None:
        with self._lock:
            try:
                self._col.add(**kwargs)
            except BaseException as e:
                print(f"  [Brain/ChromaDB] Écriture ignorée ({self._col.name}) : {type(e).__name__}: {e}")

    def upsert(self, **kwargs) -> None:
        with self._lock:
            try:
                self._col.upsert(**kwargs)
            except BaseException as e:
                print(f"  [Brain/ChromaDB] Upsert ignoré ({self._col.name}) : {type(e).__name__}: {e}")

    def delete(self, **kwargs) -> None:
        with self._lock:
            try:
                self._col.delete(**kwargs)
            except BaseException as e:
                print(f"  [Brain/ChromaDB] Suppression ignorée ({self._col.name}) : {type(e).__name__}: {e}")

    def query(self, **kwargs):
        with self._lock:
            try:
                return self._col.query(**kwargs)
            except BaseException as e:
                print(f"  [Brain/ChromaDB] Requête dégradée ({self._col.name}) : {type(e).__name__}: {e}")
                return {"ids": [[]], "documents": [[]], "metadatas": [[]]}

    def get(self, **kwargs):
        with self._lock:
            try:
                return self._col.get(**kwargs)
            except BaseException as e:
                print(f"  [Brain/ChromaDB] Get dégradé ({self._col.name}) : {type(e).__name__}: {e}")
                return {"ids": [], "documents": [], "metadatas": []}


class Brain:
    """Cerveau de FORGE-0 : mémoire des skills + mémoire des erreurs."""

    def __init__(self) -> None:
        self.schema = self._load_schema()
        self._write_lock = threading.Lock()   # SQLite + ChromaDB : pas thread-safe en écriture
        raw_conn = self._init_db()
        self.conn = _SafeSQLite(raw_conn, self._write_lock)
        self.chroma = chromadb.PersistentClient(path=str(DATA_DIR / "chroma"))
        self.collection = _SafeCollection(
            self.chroma.get_or_create_collection("skills", metadata={"hnsw:space": "cosine"}),
            self._write_lock,
        )
        self.lessons_collection = _SafeCollection(
            self.chroma.get_or_create_collection("lessons", metadata={"hnsw:space": "cosine"}),
            self._write_lock,
        )
        self.agents_collection = _SafeCollection(
            self.chroma.get_or_create_collection("agents", metadata={"hnsw:space": "cosine"}),
            self._write_lock,
        )
        self._init_agents_table(self.conn)
        self._init_reflections_table(self.conn)
        self._init_training_table(self.conn)
        self.reflections_collection = _SafeCollection(
            self.chroma.get_or_create_collection("reflections", metadata={"hnsw:space": "cosine"}),
            self._write_lock,
        )
        self.training_collection = _SafeCollection(
            self.chroma.get_or_create_collection("training_samples", metadata={"hnsw:space": "cosine"}),
            self._write_lock,
        )

    # ------------------------------------------------------------------
    # Schema
    # ------------------------------------------------------------------

    def _load_schema(self) -> dict[str, Any]:
        if SCHEMA_PATH.exists():
            with open(SCHEMA_PATH) as f:
                return json.load(f)
        schema = DEFAULT_SCHEMA.copy()
        self._save_schema(schema)
        return schema

    def _save_schema(self, schema: dict[str, Any]) -> None:
        with open(SCHEMA_PATH, "w") as f:
            json.dump(schema, f, indent=2, ensure_ascii=False)

    def _init_db(self) -> sqlite3.Connection:
        conn = sqlite3.connect(DB_PATH, check_same_thread=False)
        conn.execute("PRAGMA journal_mode=WAL")
        conn.row_factory = sqlite3.Row
        self._sync_table(conn)
        self._init_lessons_table(conn)
        return conn

    def _sync_table(self, conn: sqlite3.Connection) -> None:
        cols = self.schema["columns"]
        col_defs: list[str] = []
        for col_name, meta in cols.items():
            parts = [col_name, meta["type"]]
            if meta.get("primary_key"):
                parts.append("PRIMARY KEY")
            if meta.get("not_null"):
                parts.append("NOT NULL")
            if "default" in meta:
                default = meta["default"]
                parts.append(f"DEFAULT '{default}'" if isinstance(default, str) else f"DEFAULT {default}")
            col_defs.append(" ".join(parts))
        conn.execute(f"CREATE TABLE IF NOT EXISTS skills ({', '.join(col_defs)})")
        conn.commit()
        existing = {row[1] for row in conn.execute("PRAGMA table_info(skills)")}
        for col_name, meta in cols.items():
            if col_name not in existing:
                conn.execute(f"ALTER TABLE skills ADD COLUMN {col_name} {meta['type']}")
        conn.commit()

    def _init_agents_table(self, conn: sqlite3.Connection) -> None:
        """Table des agents dynamiques forgés."""
        conn.execute("""
            CREATE TABLE IF NOT EXISTS agents (
                id             TEXT PRIMARY KEY,
                name           TEXT NOT NULL,
                specialization TEXT,
                model          TEXT,
                file_path      TEXT,
                capabilities   TEXT,
                status         TEXT DEFAULT 'active',
                created_at     TEXT,
                usage_count    INTEGER DEFAULT 0,
                version        INTEGER DEFAULT 1,
                evolutions     INTEGER DEFAULT 0
            )
        """)
        conn.commit()
        # Migration : ajouter les colonnes manquantes si la table existait déjà
        existing = {row[1] for row in conn.execute("PRAGMA table_info(agents)")}
        for col, definition in [
            ("version", "INTEGER DEFAULT 1"),
            ("evolutions", "INTEGER DEFAULT 0"),
            ("usage_count", "INTEGER DEFAULT 0"),
        ]:
            if col not in existing:
                conn.execute(f"ALTER TABLE agents ADD COLUMN {col} {definition}")
        conn.commit()

    def register_agent(
        self,
        name: str,
        specialization: str,
        model: str,
        file_path: str,
        capabilities: list[str],
    ) -> str:
        """Enregistre un agent forgé dans SQLite + ChromaDB."""
        agent_id = str(uuid.uuid4())
        now = datetime.now(timezone.utc).isoformat()
        self.conn.execute(
            "INSERT OR REPLACE INTO agents VALUES (?, ?, ?, ?, ?, ?, 'active', ?, 0)",
            (agent_id, name, specialization, model, file_path,
             json.dumps(capabilities), now),
        )
        self.conn.commit()
        doc = f"{name} | {specialization} | {' '.join(capabilities)}"
        self.agents_collection.upsert(
            ids=[agent_id],
            documents=[doc],
            metadatas=[{"name": name, "model": model, "file": file_path}],
        )
        return agent_id

    def search_agent(self, query: str, n_results: int = 3) -> list[dict]:
        """Recherche sémantique dans les agents disponibles."""
        count = self.agents_collection.count()
        if count == 0:
            return []
        results = self.agents_collection.query(
            query_texts=[query],
            n_results=min(n_results, count),
        )
        agents = []
        if results["ids"] and results["ids"][0]:
            for agent_id in results["ids"][0]:
                row = self.conn.execute(
                    "SELECT * FROM agents WHERE id = ?", (agent_id,)
                ).fetchone()
                if row:
                    agents.append(dict(row))
        return agents

    def get_all_agents(self) -> list[dict]:
        rows = self.conn.execute(
            "SELECT * FROM agents WHERE status = 'active'"
        ).fetchall()
        return [dict(r) for r in rows]

    def _init_reflections_table(self, conn: sqlite3.Connection) -> None:
        """Table des réflexions post-exécution — feedback sémantique par agent."""
        conn.execute("""
            CREATE TABLE IF NOT EXISTS reflections (
                id              TEXT PRIMARY KEY,
                agent_name      TEXT NOT NULL,
                task            TEXT,
                output_snippet  TEXT,
                score           INTEGER,
                score_detail    TEXT,
                strengths       TEXT,
                gaps            TEXT,
                suggestion      TEXT,
                triggered_evolution INTEGER DEFAULT 0,
                created_at      TEXT
            )
        """)
        conn.commit()

    def save_reflection(
        self,
        agent_name: str,
        task: str,
        output: str,
        score: int,
        scores_detail: dict,
        strengths: list[str],
        gaps: list[str],
        suggestion: str,
        triggered_evolution: bool = False,
    ) -> str:
        """Sauvegarde une réflexion post-exécution dans SQLite + ChromaDB."""
        rid = str(uuid.uuid4())
        now = datetime.now(timezone.utc).isoformat()
        gaps_text = " | ".join(gaps)
        strengths_text = " | ".join(strengths)

        self.conn.execute(
            """INSERT INTO reflections
               (id, agent_name, task, output_snippet, score, score_detail,
                strengths, gaps, suggestion, triggered_evolution, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (rid, agent_name, task[:500], output[:300], score,
             json.dumps(scores_detail), strengths_text, gaps_text,
             suggestion, int(triggered_evolution), now),
        )
        self.conn.commit()

        # Indexation sémantique pour retrouver des patterns similaires
        self.reflections_collection.add(
            ids=[rid],
            documents=[f"{agent_name} {task[:200]} {gaps_text}"],
            metadatas=[{"agent_name": agent_name, "score": score}],
        )
        return rid

    def get_agent_reflections(self, agent_name: str, limit: int = 10) -> list[dict]:
        """Retourne les dernières réflexions d'un agent (pour guider son évolution)."""
        rows = self.conn.execute(
            """SELECT * FROM reflections WHERE agent_name = ?
               ORDER BY created_at DESC LIMIT ?""",
            (agent_name, limit),
        ).fetchall()
        return [dict(r) for r in rows]

    def get_agent_avg_score(self, agent_name: str) -> float | None:
        """Score moyen d'un agent sur ses dernières exécutions."""
        row = self.conn.execute(
            "SELECT AVG(score) FROM reflections WHERE agent_name = ?",
            (agent_name,),
        ).fetchone()
        return row[0] if row and row[0] is not None else None

    # ------------------------------------------------------------------
    # Training Data — golden examples pour few-shot et fine-tuning
    # ------------------------------------------------------------------

    def _init_training_table(self, conn: sqlite3.Connection) -> None:
        """Table des golden examples (score ≥ seuil) — données d'entraînement."""
        conn.execute("""
            CREATE TABLE IF NOT EXISTS training_samples (
                id              TEXT PRIMARY KEY,
                agent_name      TEXT NOT NULL,
                system_prompt   TEXT,
                task            TEXT NOT NULL,
                output          TEXT NOT NULL,
                score           INTEGER,
                created_at      TEXT,
                used_count      INTEGER DEFAULT 0
            )
        """)
        conn.commit()

    def save_training_sample(
        self,
        agent_name: str,
        system_prompt: str,
        task: str,
        output: str,
        score: int,
    ) -> str:
        """Sauvegarde un golden example dans SQLite + ChromaDB."""
        sid = str(uuid.uuid4())
        now = datetime.now(timezone.utc).isoformat()
        self.conn.execute(
            """INSERT INTO training_samples
               (id, agent_name, system_prompt, task, output, score, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (sid, agent_name, system_prompt, task, output, score, now),
        )
        self.conn.commit()
        # Indexer la tâche pour la recherche sémantique few-shot
        self.training_collection.add(
            ids=[sid],
            documents=[task[:512]],
            metadatas=[{"agent_name": agent_name, "score": score}],
        )
        return sid

    def search_golden_examples(
        self, task: str, agent_name: str, n: int = 2
    ) -> list[dict]:
        """
        Retrouve les N golden examples les plus proches sémantiquement
        pour le même agent — utilisés comme few-shot dans le contexte.
        """
        try:
            results = self.training_collection.query(
                query_texts=[task[:512]],
                n_results=min(n, 5),
                where={"agent_name": agent_name},
            )
        except Exception:
            return []

        ids = results["ids"][0] if results["ids"] else []
        if not ids:
            return []

        examples = []
        for eid in ids:
            row = self.conn.execute(
                "SELECT * FROM training_samples WHERE id = ?", (eid,)
            ).fetchone()
            if row:
                self.conn.execute(
                    "UPDATE training_samples SET used_count = used_count + 1 WHERE id = ?",
                    (eid,),
                )
                examples.append(dict(row))
        self.conn.commit()
        return examples

    def export_training_data(
        self, agent_name: str | None = None, min_score: int = 80
    ) -> list[dict]:
        """
        Retourne tous les golden examples au format brut.
        Utilisé par Trainer pour l'export JSONL.
        """
        if agent_name:
            rows = self.conn.execute(
                "SELECT * FROM training_samples WHERE agent_name = ? AND score >= ? ORDER BY score DESC",
                (agent_name, min_score),
            ).fetchall()
        else:
            rows = self.conn.execute(
                "SELECT * FROM training_samples WHERE score >= ? ORDER BY score DESC",
                (min_score,),
            ).fetchall()
        return [dict(r) for r in rows]

    def _init_lessons_table(self, conn: sqlite3.Connection) -> None:
        """Table des leçons apprises — persiste entre les sessions."""
        conn.execute("""
            CREATE TABLE IF NOT EXISTS lessons (
                id          TEXT PRIMARY KEY,
                skill_type  TEXT,
                error_type  TEXT,
                error_pattern TEXT,
                root_cause  TEXT,
                fix_applied TEXT,
                times_seen  INTEGER DEFAULT 1,
                created_at  TEXT,
                last_seen   TEXT
            )
        """)
        conn.commit()

    # ------------------------------------------------------------------
    # Lesson Memory
    # ------------------------------------------------------------------

    def save_lesson(
        self,
        skill_name: str,
        error_type: str,
        error_pattern: str,
        root_cause: str,
        fix_instructions: str,
    ) -> str:
        """
        Persiste une leçon tirée d'un échec de forge.
        Si un pattern similaire existe déjà, incrémente times_seen.
        """
        now = datetime.now(timezone.utc).isoformat()

        # Vérifier si une leçon similaire existe (même error_type + root_cause courts)
        existing = self.conn.execute(
            "SELECT id, times_seen FROM lessons WHERE error_type = ? AND root_cause = ?",
            (error_type, root_cause[:200]),
        ).fetchone()

        if existing:
            self.conn.execute(
                "UPDATE lessons SET times_seen = times_seen + 1, last_seen = ? WHERE id = ?",
                (now, existing["id"]),
            )
            self.conn.commit()
            return existing["id"]

        lesson_id = str(uuid.uuid4())
        self.conn.execute(
            "INSERT INTO lessons VALUES (?, ?, ?, ?, ?, ?, 1, ?, ?)",
            (lesson_id, skill_name, error_type, error_pattern[:500],
             root_cause[:300], fix_instructions[:500], now, now),
        )
        self.conn.commit()

        # Indexer dans ChromaDB pour la recherche sémantique
        doc = f"{skill_name} | {error_type} | {root_cause} | fix: {fix_instructions}"
        self.lessons_collection.upsert(
            ids=[lesson_id],
            documents=[doc],
            metadatas=[{"error_type": error_type, "skill_type": skill_name}],
        )

        return lesson_id

    def search_lessons(self, query: str, n_results: int = 5) -> list[dict]:
        """
        Recherche sémantique dans les leçons passées.
        Retourne les erreurs les plus pertinentes pour la requête courante.
        """
        count = self.lessons_collection.count()
        if count == 0:
            return []

        results = self.lessons_collection.query(
            query_texts=[query],
            n_results=min(n_results, count),
        )
        lessons = []
        if results["ids"] and results["ids"][0]:
            for lesson_id in results["ids"][0]:
                row = self.conn.execute(
                    "SELECT * FROM lessons WHERE id = ?", (lesson_id,)
                ).fetchone()
                if row:
                    lessons.append(dict(row))
        return lessons

    def get_all_lessons(self) -> list[dict]:
        rows = self.conn.execute(
            "SELECT * FROM lessons ORDER BY times_seen DESC"
        ).fetchall()
        return [dict(r) for r in rows]

    def distill_lessons(self) -> str:
        """
        Le Librarian demande à Gemma-2B de synthétiser les leçons en
        principes généraux de code (appelé tous les N enregistrements).
        Sauvegarde le résultat dans data/principles.md.
        """
        from core.llm import LLM  # noqa: PLC0415
        llm = LLM("librarian")

        lessons = self.get_all_lessons()
        if not lessons:
            return ""

        lessons_str = "\n".join(
            f"- [{l['error_type']}] (vu {l['times_seen']}x) "
            f"Cause: {l['root_cause']} → Fix: {l['fix_applied']}"
            for l in lessons[:20]
        )

        principles = llm.chat(
            prompt=f"Leçons apprises :\n{lessons_str}\n\nSynthétise en 5-10 règles de code Python à toujours respecter.",
            system="Tu es un expert Python. Synthétise les erreurs passées en règles concises et actionnables.",
            max_tokens=1024,
        )

        principles_path = DATA_DIR / "principles.md"
        principles_path.write_text(
            f"# Principes FORGE-0 (distillés automatiquement)\n\n{principles}\n",
            encoding="utf-8",
        )
        print(f"  [Brain] Principes distillés → {principles_path}")
        return principles

    # ------------------------------------------------------------------
    # Schema Evolution
    # ------------------------------------------------------------------

    def evolve_schema(self, skills_context: str) -> dict[str, Any]:
        from core.llm import LLM  # noqa: PLC0415
        llm = LLM("librarian")
        current_schema_str = json.dumps(self.schema, indent=2, ensure_ascii=False)
        system = textwrap.dedent("""
            Tu es le Librarian de FORGE-0. Analyse si le schéma doit évoluer.
            Réponds UNIQUEMENT avec un JSON valide :
            {
              "needs_evolution": true/false,
              "reasoning": "explication courte",
              "new_columns": {
                "nom_colonne": {"type": "TEXT|INTEGER|REAL", "description": "...", "default": "val"}
              },
              "new_semantic_keys": ["key1"],
              "schema_version_bump": 1
            }
        """)
        prompt = f"SCHÉMA :\n{current_schema_str}\n\nSKILLS :\n{skills_context}"
        evolution = llm.chat_json(prompt, system=system, max_tokens=1024)

        if evolution.get("needs_evolution"):
            for col_name, col_meta in evolution.get("new_columns", {}).items():
                if col_name not in self.schema["columns"]:
                    self.schema["columns"][col_name] = col_meta
                    print(f"  [Brain] Nouvelle colonne : {col_name}")
            for key in evolution.get("new_semantic_keys", []):
                if key not in self.schema["semantic_keys"]:
                    self.schema["semantic_keys"].append(key)
            self.schema["version"] += evolution.get("schema_version_bump", 1)
            self._save_schema(self.schema)
            self._sync_table(self.conn)
            print(f"  [Brain] Schéma v{self.schema['version']}")
        return evolution

    # ------------------------------------------------------------------
    # Skills CRUD
    # ------------------------------------------------------------------

    def register_skill(
        self,
        name: str,
        description: str,
        file_path: str,
        dependencies: list[str],
        tags: list[str] | None = None,
    ) -> str:
        skill_id = str(uuid.uuid4())
        now = datetime.now(timezone.utc).isoformat()
        row = {
            "id": skill_id, "name": name, "description": description,
            "file_path": file_path, "dependencies": json.dumps(dependencies),
            "status": "active", "created_at": now, "tags": json.dumps(tags or []),
            "usage_count": 0, "last_used": None, "forge_cycle": 1,
        }
        known = set(self.schema["columns"].keys())
        row = {k: v for k, v in row.items() if k in known}
        placeholders = ", ".join(["?"] * len(row))
        cols = ", ".join(row.keys())
        self.conn.execute(
            f"INSERT OR REPLACE INTO skills ({cols}) VALUES ({placeholders})",
            list(row.values()),
        )
        self.conn.commit()
        meta_path = SKILLS_META_DIR / f"{skill_id}.json"
        with open(meta_path, "w") as f:
            json.dump({**row, "file_path": file_path}, f, indent=2, ensure_ascii=False)
        semantic_text = self._build_semantic_text(row)
        self.collection.upsert(
            ids=[skill_id],
            documents=[semantic_text],
            metadatas=[{"name": name, "status": "active", "file": file_path}],
        )
        return skill_id

    def _build_semantic_text(self, row: dict) -> str:
        keys = self.schema.get("semantic_keys", ["name", "description"])
        parts = []
        for k in keys:
            val = row.get(k)
            if val and isinstance(val, str):
                try:
                    parsed = json.loads(val)
                    if isinstance(parsed, list):
                        val = " ".join(str(x) for x in parsed)
                except (json.JSONDecodeError, TypeError):
                    pass
                parts.append(val)
        return " | ".join(parts)

    def search_skill(self, query: str, n_results: int = 3) -> list[dict]:
        count = self.collection.count()
        if count == 0:
            return []
        results = self.collection.query(
            query_texts=[query],
            n_results=min(n_results, count),
        )
        skills = []
        if results["ids"] and results["ids"][0]:
            for skill_id in results["ids"][0]:
                row = self.conn.execute(
                    "SELECT * FROM skills WHERE id = ?", (skill_id,)
                ).fetchone()
                if row:
                    skills.append(dict(row))
        return skills

    def get_all_skills(self) -> list[dict]:
        rows = self.conn.execute("SELECT * FROM skills WHERE status = 'active'").fetchall()
        return [dict(r) for r in rows]

    def increment_usage(self, skill_id: str) -> None:
        now = datetime.now(timezone.utc).isoformat()
        self.conn.execute(
            "UPDATE skills SET usage_count = usage_count + 1, last_used = ? WHERE id = ?",
            (now, skill_id),
        )
        self.conn.commit()

    # ------------------------------------------------------------------
    # Auto-diagnostic et auto-réparation
    # ------------------------------------------------------------------

    def health_check(self) -> dict:
        """
        Vérifie l'état réel de ChromaDB en testant une vraie requête
        ET en vérifiant que les fichiers HNSW existent sur disque.
        """
        issues = []
        collections_status = {}
        chroma_dir = DATA_DIR / "chroma"
        hnsw_dirs = {d.name for d in chroma_dir.iterdir() if d.is_dir()} if chroma_dir.exists() else set()

        named_cols = {
            "skills": self.collection,
            "lessons": self.lessons_collection,
            "agents": self.agents_collection,
            "reflections": self.reflections_collection,
            "training_samples": self.training_collection,
        }

        for name, col in named_cols.items():
            try:
                # Test réel : requête sur une chaîne vide
                with self._write_lock:
                    result = col._col.query(query_texts=["test"], n_results=1)
                count = col._col.count()
                collections_status[name] = f"OK ({count} docs)"
            except Exception as e:
                collections_status[name] = f"CORROMPU: {e}"
                issues.append(f"{name}: {e}")

        # Vérifier aussi que les fichiers HNSW existent pour les collections peuplées
        if len(hnsw_dirs) == 0 and any("OK" in v for v in collections_status.values()):
            # Collections "OK" mais aucun répertoire HNSW → corruption silencieuse
            issues.append("Répertoires HNSW manquants sur disque")

        return {
            "healthy": len(issues) == 0,
            "issues": issues,
            "collections": collections_status,
        }

    def repair(self) -> dict:
        """
        Reconstruit ChromaDB entièrement depuis SQLite.
        Appelé automatiquement quand une erreur infrastructure est détectée.
        """
        import shutil

        print("  [Brain] Réparation ChromaDB en cours...")
        repaired = {"skills": 0, "agents": 0, "lessons": 0, "errors": []}

        try:
            # Supprimer et recréer les répertoires HNSW corrompus
            chroma_dir = DATA_DIR / "chroma"
            for item in chroma_dir.iterdir():
                if item.is_dir():  # UUID directories = HNSW segments
                    shutil.rmtree(item)

            # Recréer le client et toutes les collections
            self.chroma = chromadb.PersistentClient(path=str(chroma_dir))
            self.collection = _SafeCollection(
                self.chroma.get_or_create_collection("skills", metadata={"hnsw:space": "cosine"}),
                self._write_lock,
            )
            self.lessons_collection = _SafeCollection(
                self.chroma.get_or_create_collection("lessons", metadata={"hnsw:space": "cosine"}),
                self._write_lock,
            )
            self.agents_collection = _SafeCollection(
                self.chroma.get_or_create_collection("agents", metadata={"hnsw:space": "cosine"}),
                self._write_lock,
            )
            self.reflections_collection = _SafeCollection(
                self.chroma.get_or_create_collection("reflections", metadata={"hnsw:space": "cosine"}),
                self._write_lock,
            )
            self.training_collection = _SafeCollection(
                self.chroma.get_or_create_collection("training_samples", metadata={"hnsw:space": "cosine"}),
                self._write_lock,
            )

            # Réindexer les skills
            rows = self.conn.execute(
                "SELECT id, name, description, tags FROM skills WHERE status = 'active'"
            ).fetchall()
            for r in rows:
                tags = json.loads(r["tags"]) if r["tags"] else []
                doc = f"{r['name']} | {r['description']} | {' '.join(tags)}"
                self.collection.upsert(ids=[r["id"]], documents=[doc], metadatas=[{"name": r["name"]}])
            repaired["skills"] = len(rows)

            # Réindexer les agents
            rows = self.conn.execute(
                "SELECT id, name, specialization, capabilities FROM agents WHERE status = 'active'"
            ).fetchall()
            for r in rows:
                caps = json.loads(r["capabilities"]) if r["capabilities"] else []
                doc = f"{r['name']} | {r['specialization']} | {' '.join(caps)}"
                self.agents_collection.upsert(ids=[r["id"]], documents=[doc], metadatas=[{"name": r["name"]}])
            repaired["agents"] = len(rows)

            # Réindexer les leçons
            rows = self.conn.execute(
                "SELECT id, skill_type, error_type, root_cause, fix_applied FROM lessons"
            ).fetchall()
            for r in rows:
                doc = f"{r['skill_type']} | {r['error_type']} | {r['root_cause']} | fix: {r['fix_applied']}"
                self.lessons_collection.upsert(
                    ids=[r["id"]], documents=[doc[:500]], metadatas=[{"error_type": r["error_type"]}]
                )
            repaired["lessons"] = len(rows)

            print(f"  [Brain] Réparation terminée — {repaired['skills']} skills, "
                  f"{repaired['agents']} agents, {repaired['lessons']} leçons réindexés")

        except Exception as e:
            repaired["errors"].append(str(e))
            print(f"  [Brain] Erreur réparation : {e}")

        return repaired
