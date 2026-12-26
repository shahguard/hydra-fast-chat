#!/usr/bin/env python3
"""
HYDRA Persistent Memory Subsystem (Phase G)
===========================================
Strictly separates User-Level Memory and Project-Level Memory in SQLite with:
  - User-level memory (preferences, profile facts, isolated by user_id)
  - Project-level memory (verified state, architectural decisions, isolated by project_id)
  - Conversation retrieval (per user_id + conversation_id)
  - Repository AST skeleton indexing (reusing core.context_optimizer)
  - Task history linkage & provenance tracking (source, timestamp, verified)
  - Context compression for token-budgeted prompt injection
"""

import json
import pathlib
import sqlite3
import time
from contextlib import contextmanager
from typing import Any, Dict, List, Optional

from core.context_optimizer import build_skeleton_map, format_skeleton_map

DEFAULT_MEMORY_DB = pathlib.Path(__file__).resolve().parent.parent.parent / "data" / "hydra_memory.db"


class MemoryStore:
    """SQLite-backed user, project, conversation, and repository memory."""

    def __init__(self, db_path: Optional[pathlib.Path] = None):
        self.db_path = pathlib.Path(db_path or DEFAULT_MEMORY_DB)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    @contextmanager
    def _connect(self):
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        try:
            with conn:
                yield conn
        finally:
            conn.close()

    def _init_schema(self):
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS user_memory (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id TEXT NOT NULL,
                    mem_key TEXT NOT NULL,
                    mem_value TEXT NOT NULL,
                    provenance TEXT NOT NULL,
                    verified INTEGER NOT NULL DEFAULT 0,
                    updated_at REAL NOT NULL,
                    UNIQUE(user_id, mem_key)
                );

                CREATE TABLE IF NOT EXISTS project_memory (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    project_id TEXT NOT NULL,
                    mem_key TEXT NOT NULL,
                    mem_value TEXT NOT NULL,
                    provenance TEXT NOT NULL,
                    verified INTEGER NOT NULL DEFAULT 0,
                    updated_at REAL NOT NULL,
                    UNIQUE(project_id, mem_key)
                );

                CREATE TABLE IF NOT EXISTS conversations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id TEXT NOT NULL,
                    project_id TEXT NOT NULL DEFAULT 'default',
                    conversation_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    model TEXT DEFAULT '',
                    created_at REAL NOT NULL
                );

                CREATE TABLE IF NOT EXISTS repo_index (
                    project_id TEXT PRIMARY KEY,
                    root_path TEXT NOT NULL,
                    skeleton_text TEXT NOT NULL,
                    file_count INTEGER NOT NULL,
                    indexed_at REAL NOT NULL
                );
                """
            )

    # ── User-Level Memory (Strictly Isolated by user_id) ────────────────
    def set_user_memory(
        self,
        user_id: str,
        key: str,
        value: Any,
        provenance: str = "user_explicit",
        verified: bool = True,
    ):
        val_str = json.dumps(value) if not isinstance(value, str) else value
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO user_memory (user_id, mem_key, mem_value, provenance, verified, updated_at)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(user_id, mem_key) DO UPDATE SET
                    mem_value = excluded.mem_value,
                    provenance = excluded.provenance,
                    verified = excluded.verified,
                    updated_at = excluded.updated_at
                """,
                (user_id, key, val_str, provenance, int(verified), time.time()),
            )

    def get_user_memories(self, user_id: str) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT mem_key, mem_value, provenance, verified, updated_at FROM user_memory WHERE user_id = ? ORDER BY updated_at DESC",
                (user_id,),
            ).fetchall()
        return [dict(r) for r in rows]

    # ── Project-Level Memory (Strictly Isolated by project_id) ──────────
    def set_project_memory(
        self,
        project_id: str,
        key: str,
        value: Any,
        provenance: str = "agent_verified",
        verified: bool = False,
    ):
        val_str = json.dumps(value) if not isinstance(value, str) else value
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO project_memory (project_id, mem_key, mem_value, provenance, verified, updated_at)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(project_id, mem_key) DO UPDATE SET
                    mem_value = excluded.mem_value,
                    provenance = excluded.provenance,
                    verified = excluded.verified,
                    updated_at = excluded.updated_at
                """,
                (project_id, key, val_str, provenance, int(verified), time.time()),
            )

    def get_project_memories(self, project_id: str, verified_only: bool = False) -> List[Dict[str, Any]]:
        sql = "SELECT mem_key, mem_value, provenance, verified, updated_at FROM project_memory WHERE project_id = ?"
        if verified_only:
            sql += " AND verified = 1"
        sql += " ORDER BY updated_at DESC"
        with self._connect() as conn:
            rows = conn.execute(sql, (project_id,)).fetchall()
        return [dict(r) for r in rows]

    # ── Conversation History & Retrieval ────────────────────────────────
    def append_message(
        self,
        user_id: str,
        conversation_id: str,
        role: str,
        content: str,
        project_id: str = "default",
        model: str = "",
    ):
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO conversations (user_id, project_id, conversation_id, role, content, model, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (user_id, project_id, conversation_id, role, content, model, time.time()),
            )

    def get_conversation(self, user_id: str, conversation_id: str, limit: int = 30) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT role, content, model, project_id, created_at
                FROM conversations
                WHERE user_id = ? AND conversation_id = ?
                ORDER BY id DESC LIMIT ?
                """,
                (user_id, conversation_id, limit),
            ).fetchall()
        return [dict(r) for r in reversed(rows)]

    def list_conversations(self, user_id: str, limit: int = 25) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT conversation_id, project_id, MAX(created_at) AS last_active, COUNT(*) AS message_count,
                       (SELECT content FROM conversations c2 WHERE c2.user_id = c1.user_id AND c2.conversation_id = c1.conversation_id ORDER BY id ASC LIMIT 1) AS preview
                FROM conversations c1
                WHERE user_id = ?
                GROUP BY conversation_id, project_id
                ORDER BY last_active DESC
                LIMIT ?
                """,
                (user_id, limit),
            ).fetchall()
        return [dict(r) for r in rows]

    # ── Repository AST Indexing ─────────────────────────────────────────
    def index_repository(self, project_id: str, root_path: pathlib.Path, max_chars: int = 8000) -> Dict[str, Any]:
        skeleton = build_skeleton_map(str(root_path))
        formatted = format_skeleton_map(skeleton)
        if len(formatted) > max_chars:
            formatted = formatted[:max_chars] + "\n...[compressed]"
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO repo_index (project_id, root_path, skeleton_text, file_count, indexed_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(project_id) DO UPDATE SET
                    root_path = excluded.root_path,
                    skeleton_text = excluded.skeleton_text,
                    file_count = excluded.file_count,
                    indexed_at = excluded.indexed_at
                """,
                (project_id, str(root_path), formatted, len(skeleton), time.time()),
            )
        return {"project_id": project_id, "file_count": len(skeleton), "chars": len(formatted)}

    def get_compressed_context(self, user_id: str, project_id: str, max_chars: int = 2500) -> str:
        """Build token-budgeted memory context separating user & project namespaces."""
        parts: List[str] = []
        u_mems = self.get_user_memories(user_id)[:5]
        if u_mems:
            parts.append("[User Preferences]: " + "; ".join(f"{m['mem_key']}={m['mem_value']}" for m in u_mems))

        p_mems = self.get_project_memories(project_id, verified_only=True)[:8]
        if p_mems:
            parts.append("[Verified Project State]: " + "; ".join(f"{m['mem_key']}={m['mem_value']}" for m in p_mems))

        with self._connect() as conn:
            row = conn.execute("SELECT skeleton_text FROM repo_index WHERE project_id = ?", (project_id,)).fetchone()
        if row and row["skeleton_text"]:
            parts.append("[Repo Skeleton]:\n" + row["skeleton_text"][: max(500, max_chars // 2)])

        combined = "\n".join(parts)
        return combined[:max_chars]


memory_store = MemoryStore()
