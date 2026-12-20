from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from backend.app.gate2.contracts import compute_audit_hash
from backend.app.gate2.governance import ApprovalRequest, verify_audit_chain
from backend.app.db.session import get_database_url


def _resolve_sqlite_path(database_url: str | None = None) -> Path:
    url = database_url or get_database_url()
    if url.startswith("sqlite:///"):
        raw = url.removeprefix("sqlite:///")
        path = Path(raw)
        if not path.is_absolute():
            path = Path.cwd() / path
        return path
    return Path.cwd() / "data" / "nexsus.db"


class Gate2SQLiteStore:
    def __init__(self, database_url: str | None = None) -> None:
        self.db_path = _resolve_sqlite_path(database_url)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_tables()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        return conn

    def _init_tables(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS gate2_approvals (
                    request_id TEXT PRIMARY KEY,
                    case_id TEXT NOT NULL,
                    action TEXT NOT NULL,
                    proposed_by TEXT NOT NULL,
                    status TEXT NOT NULL,
                    approved_by TEXT,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS gate2_kill_switch_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    actor_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    enabled INTEGER NOT NULL,
                    reason TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS gate2_audit_chain (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    prev_hash TEXT NOT NULL,
                    entry_hash TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                """
            )

    def create_approval(self, item: ApprovalRequest) -> dict[str, Any]:
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO gate2_approvals
                (request_id, case_id, action, proposed_by, status, approved_by, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (item.request_id, item.case_id, item.action, item.proposed_by, item.status, item.approved_by, now),
            )
        return item.__dict__

    def get_approval(self, request_id: str) -> ApprovalRequest | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT request_id, case_id, action, proposed_by, status, approved_by FROM gate2_approvals WHERE request_id = ?",
                (request_id,),
            ).fetchone()
        if row is None:
            return None
        return ApprovalRequest(
            request_id=row["request_id"],
            case_id=row["case_id"],
            action=row["action"],
            proposed_by=row["proposed_by"],
            status=row["status"],
            approved_by=row["approved_by"],
        )

    def approve_request(self, request_id: str, approved_by: str) -> ApprovalRequest | None:
        item = self.get_approval(request_id)
        if item is None:
            return None
        item.approved_by = approved_by
        item.status = "approved"
        with self._connect() as conn:
            conn.execute(
                "UPDATE gate2_approvals SET status = ?, approved_by = ? WHERE request_id = ?",
                (item.status, item.approved_by, request_id),
            )
        return item

    def append_kill_switch(self, actor_id: str, role: str, enabled: bool, reason: str) -> dict[str, Any]:
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO gate2_kill_switch_history (actor_id, role, enabled, reason, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (actor_id, role, 1 if enabled else 0, reason, now),
            )
        return {"actor_id": actor_id, "role": role, "enabled": enabled, "reason": reason, "created_at": now}

    def list_kill_switch_history(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT actor_id, role, enabled, reason, created_at FROM gate2_kill_switch_history ORDER BY id ASC"
            ).fetchall()
        return [
            {
                "actor_id": r["actor_id"],
                "role": r["role"],
                "enabled": bool(r["enabled"]),
                "reason": r["reason"],
                "created_at": r["created_at"],
            }
            for r in rows
        ]

    def append_audit(self, payload: dict[str, Any]) -> dict[str, Any]:
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            last = conn.execute("SELECT entry_hash FROM gate2_audit_chain ORDER BY id DESC LIMIT 1").fetchone()
            prev_hash = str(last["entry_hash"]) if last else "GENESIS"
            entry_hash = compute_audit_hash(prev_hash, payload)
            conn.execute(
                """
                INSERT INTO gate2_audit_chain (prev_hash, entry_hash, payload_json, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (prev_hash, entry_hash, json.dumps(payload, sort_keys=True), now),
            )
        return {**payload, "prev_hash": prev_hash, "entry_hash": entry_hash, "created_at": now}

    def verify_audit(self) -> dict[str, Any]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT prev_hash, entry_hash, payload_json FROM gate2_audit_chain ORDER BY id ASC"
            ).fetchall()
        entries = [
            {**json.loads(r["payload_json"]), "prev_hash": r["prev_hash"], "entry_hash": r["entry_hash"]}
            for r in rows
        ]
        return verify_audit_chain(entries)
