#!/usr/bin/env python3
"""
HYDRA Commercial Platform Auth, RBAC, Quotas & Accounting (Phase I)
===================================================================
Provides multi-user authentication (bcrypt + HMAC-SHA256 tokens),
role-based access control (admin, developer, user), per-user API keys,
daily token quotas, usage accounting, and SQLite backup/recovery.
No fake payment/billing flows.
"""

import base64
import hashlib
import hmac
import json
import os
import pathlib
import secrets
import shutil
import sqlite3
import time
from typing import Any, Dict, List, Optional, Tuple

import bcrypt

DEFAULT_PLATFORM_DB = pathlib.Path(__file__).resolve().parent.parent / "data" / "hydra_platform.db"
SECRET_KEY_ENV = "HYDRA_JWT_SECRET"

TIER_QUOTAS = {
    "free": 50_000,
    "pro": 500_000,
    "enterprise": 5_000_000,
}


def _get_signing_secret() -> bytes:
    secret = os.environ.get(SECRET_KEY_ENV, "")
    if not secret:
        # Ephemeral per-process fallback if env var unset (never hardcoded in repo)
        secret = os.environ.setdefault(SECRET_KEY_ENV, secrets.token_hex(32))
    return secret.encode("utf-8")


def _today_key() -> str:
    return time.strftime("%Y-%m-%d", time.gmtime())


class PlatformAuthStore:
    def __init__(self, db_path: Optional[pathlib.Path] = None):
        self.db_path = pathlib.Path(db_path or DEFAULT_PLATFORM_DB)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self):
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS users (
                    user_id TEXT PRIMARY KEY,
                    email TEXT UNIQUE NOT NULL,
                    password_hash TEXT NOT NULL,
                    role TEXT NOT NULL DEFAULT 'user',
                    tier TEXT NOT NULL DEFAULT 'free',
                    daily_token_quota INTEGER NOT NULL DEFAULT 50000,
                    is_active INTEGER NOT NULL DEFAULT 1,
                    created_at REAL NOT NULL
                );

                CREATE TABLE IF NOT EXISTS api_keys (
                    key_id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    key_prefix TEXT NOT NULL,
                    key_hash TEXT NOT NULL UNIQUE,
                    label TEXT NOT NULL DEFAULT 'default',
                    created_at REAL NOT NULL,
                    revoked INTEGER NOT NULL DEFAULT 0
                );

                CREATE TABLE IF NOT EXISTS usage_ledger (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id TEXT NOT NULL,
                    usage_date TEXT NOT NULL,
                    provider TEXT NOT NULL,
                    model TEXT NOT NULL,
                    prompt_tokens INTEGER NOT NULL,
                    completion_tokens INTEGER NOT NULL,
                    total_tokens INTEGER NOT NULL,
                    cost_usd REAL NOT NULL DEFAULT 0.0,
                    created_at REAL NOT NULL
                );
                """
            )

    def register_user(
        self,
        email: str,
        password: str,
        role: str = "user",
        tier: str = "free",
    ) -> Dict[str, Any]:
        if role not in ("admin", "developer", "user"):
            raise ValueError("Invalid role")
        if tier not in TIER_QUOTAS:
            raise ValueError("Invalid subscription tier")

        user_id = f"usr_{secrets.token_hex(8)}"
        pw_hash = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")
        quota = TIER_QUOTAS[tier]

        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO users (user_id, email, password_hash, role, tier, daily_token_quota, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (user_id, email.lower().strip(), pw_hash, role, tier, quota, time.time()),
            )
        return {"user_id": user_id, "email": email.lower().strip(), "role": role, "tier": tier, "daily_token_quota": quota}

    def authenticate_user(self, email: str, password: str) -> Optional[Dict[str, Any]]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM users WHERE email = ? AND is_active = 1",
                (email.lower().strip(),),
            ).fetchone()
        if not row:
            return None
        if not bcrypt.checkpw(password.encode("utf-8"), row["password_hash"].encode("utf-8")):
            return None
        return {
            "user_id": row["user_id"],
            "email": row["email"],
            "role": row["role"],
            "tier": row["tier"],
            "daily_token_quota": row["daily_token_quota"],
        }

    def issue_token(self, user: Dict[str, Any], ttl_sec: int = 86400) -> str:
        payload = {
            "sub": user["user_id"],
            "email": user["email"],
            "role": user["role"],
            "exp": int(time.time()) + ttl_sec,
        }
        b64 = base64.urlsafe_b64encode(json.dumps(payload).encode("utf-8")).decode("ascii").rstrip("=")
        sig = hmac.new(_get_signing_secret(), b64.encode("ascii"), hashlib.sha256).hexdigest()
        return f"{b64}.{sig}"

    def verify_token(self, token: str) -> Optional[Dict[str, Any]]:
        try:
            b64, sig = token.split(".", 1)
            expected = hmac.new(_get_signing_secret(), b64.encode("ascii"), hashlib.sha256).hexdigest()
            if not hmac.compare_digest(sig, expected):
                return None
            padded = b64 + "=" * (-len(b64) % 4)
            payload = json.loads(base64.urlsafe_b64decode(padded.encode("ascii")).decode("utf-8"))
            if payload.get("exp", 0) < time.time():
                return None
            return self.get_user(payload["sub"])
        except Exception:
            return None

    def get_user(self, user_id: str) -> Optional[Dict[str, Any]]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT user_id, email, role, tier, daily_token_quota, is_active, created_at FROM users WHERE user_id = ? AND is_active = 1",
                (user_id,),
            ).fetchone()
        return dict(row) if row else None

    def create_api_key(self, user_id: str, label: str = "default") -> Dict[str, Any]:
        raw_key = f"hydra-sk-{secrets.token_urlsafe(24)}"
        key_hash = hashlib.sha256(raw_key.encode("utf-8")).hexdigest()
        key_id = f"key_{secrets.token_hex(6)}"
        prefix = raw_key[:14]
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO api_keys (key_id, user_id, key_prefix, key_hash, label, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                (key_id, user_id, prefix, key_hash, label, time.time()),
            )
        return {"key_id": key_id, "api_key": raw_key, "prefix": prefix, "label": label}

    def verify_api_key(self, raw_key: str) -> Optional[Dict[str, Any]]:
        key_hash = hashlib.sha256(raw_key.encode("utf-8")).hexdigest()
        with self._connect() as conn:
            row = conn.execute(
                "SELECT user_id FROM api_keys WHERE key_hash = ? AND revoked = 0",
                (key_hash,),
            ).fetchone()
        if not row:
            return None
        return self.get_user(row["user_id"])

    def list_api_keys(self, user_id: str) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT key_id, key_prefix, label, created_at, revoked FROM api_keys WHERE user_id = ? ORDER BY created_at DESC",
                (user_id,),
            ).fetchall()
        return [dict(r) for r in rows]

    def revoke_api_key(self, user_id: str, key_id: str) -> bool:
        with self._connect() as conn:
            cur = conn.execute(
                "UPDATE api_keys SET revoked = 1 WHERE user_id = ? AND key_id = ?",
                (user_id, key_id),
            )
        return cur.rowcount > 0

    def check_quota(self, user_id: str) -> Tuple[bool, int, int]:
        user = self.get_user(user_id)
        if not user:
            return False, 0, 0
        quota = int(user["daily_token_quota"])
        with self._connect() as conn:
            row = conn.execute(
                "SELECT COALESCE(SUM(total_tokens), 0) AS used FROM usage_ledger WHERE user_id = ? AND usage_date = ?",
                (user_id, _today_key()),
            ).fetchone()
        used = int(row["used"]) if row else 0
        return (used < quota), used, quota

    def record_usage(
        self,
        user_id: str,
        provider: str,
        model: str,
        prompt_tokens: int,
        completion_tokens: int,
        cost_usd: float = 0.0,
    ):
        total = prompt_tokens + completion_tokens
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO usage_ledger (user_id, usage_date, provider, model, prompt_tokens, completion_tokens, total_tokens, cost_usd, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (user_id, _today_key(), provider, model, prompt_tokens, completion_tokens, total, cost_usd, time.time()),
            )

    def get_user_usage_summary(self, user_id: str) -> Dict[str, Any]:
        ok, used_today, daily_limit = self.check_quota(user_id)
        with self._connect() as conn:
            tot = conn.execute(
                "SELECT COUNT(*) AS calls, COALESCE(SUM(total_tokens), 0) AS tokens, COALESCE(SUM(cost_usd), 0.0) AS cost FROM usage_ledger WHERE user_id = ?",
                (user_id,),
            ).fetchone()
            by_prov = conn.execute(
                "SELECT provider, model, COUNT(*) AS calls, SUM(total_tokens) AS tokens, ROUND(SUM(cost_usd), 6) AS cost_usd FROM usage_ledger WHERE user_id = ? GROUP BY provider, model",
                (user_id,),
            ).fetchall()
        return {
            "quota_ok": ok,
            "used_today": used_today,
            "daily_limit": daily_limit,
            "total_calls": tot["calls"],
            "total_tokens": tot["tokens"],
            "total_cost_usd": round(float(tot["cost"]), 6),
            "by_model": [dict(r) for r in by_prov],
        }

    def admin_summary(self) -> Dict[str, Any]:
        with self._connect() as conn:
            u_cnt = conn.execute("SELECT COUNT(*) AS c FROM users").fetchone()["c"]
            today_toks = conn.execute(
                "SELECT COALESCE(SUM(total_tokens), 0) AS t, COALESCE(SUM(cost_usd), 0.0) AS cost FROM usage_ledger WHERE usage_date = ?",
                (_today_key(),),
            ).fetchone()
            by_provider = conn.execute(
                "SELECT provider, COUNT(*) AS calls, SUM(total_tokens) AS tokens FROM usage_ledger GROUP BY provider"
            ).fetchall()
        return {
            "total_users": u_cnt,
            "today_tokens": today_toks["t"],
            "today_cost_usd": round(float(today_toks["cost"]), 6),
            "by_provider": [dict(r) for r in by_provider],
        }

    def export_backup(self, dest_path: pathlib.Path) -> str:
        dest = pathlib.Path(dest_path)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(self.db_path, dest)
        return str(dest)


auth_store = PlatformAuthStore()
