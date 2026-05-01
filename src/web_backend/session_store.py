"""Session storage for the hosted PillTime backend."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
import threading
from typing import Any
from uuid import uuid4


ROOT = Path(__file__).resolve().parents[2]


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def default_session_db_path(root: Path | None = None) -> Path:
    base = Path(root or ROOT)
    return base / "ops" / "web_product_state_v1.sqlite3"


def _session_title_from_text(text: str) -> str:
    compact = " ".join(str(text or "").split())
    return compact[:60] or "New chat"


def _priority_for_feedback(feedback_type: str) -> str:
    mapping = {
        "unsafe": "P0",
        "not_helpful": "P1",
        "other": "P2",
        "helpful": "P2",
    }
    return mapping.get(str(feedback_type or "other"), "P2")


def _priority_for_response(action: str, risk_label: str) -> str:
    if action == "escalate" or risk_label == "high":
        return "P0"
    if action == "refuse" or risk_label == "medium":
        return "P1"
    return "P2"


def _normalize_review_status(status: str) -> str:
    value = str(status or "").strip().lower()
    allowed = {"open", "triaged", "resolved"}
    if value not in allowed:
        raise ValueError(f"Unsupported review status: {status}")
    return value


def _ticket_reference_prefix(created_at: str) -> str:
    date_part = str(created_at or utc_now_iso())[:10].replace("-", "")
    return f"PT-{date_part}"


@dataclass
class SessionRecord:
    session_id: str
    created_at: str
    updated_at: str
    title: str = "New chat"
    status: str = "active"
    user_id: str = "anonymous"
    messages: list[dict[str, Any]] = field(default_factory=list)


class InMemorySessionStore:
    store_name = "memory"

    def __init__(self) -> None:
        self._sessions: dict[str, SessionRecord] = {}
        self._responses: dict[str, dict[str, Any]] = {}
        self._feedback: list[dict[str, Any]] = []
        self._review_items: list[dict[str, Any]] = []
        self._tickets: list[dict[str, Any]] = []

    def create(self) -> SessionRecord:
        now = utc_now_iso()
        session = SessionRecord(session_id=f"sess_{uuid4().hex[:12]}", created_at=now, updated_at=now)
        self._sessions[session.session_id] = session
        return session

    def get(self, session_id: str) -> SessionRecord | None:
        return self._sessions.get(session_id)

    def get_or_create(self, session_id: str | None) -> SessionRecord:
        if session_id and session_id in self._sessions:
            return self._sessions[session_id]
        return self.create()

    def append_message(self, session_id: str, role: str, content: str, metadata: dict[str, Any] | None = None) -> dict[str, Any]:
        session = self.get_or_create(session_id)
        message = {
            "message_id": f"msg_{uuid4().hex[:12]}",
            "session_id": session.session_id,
            "role": role,
            "content": content,
            "metadata": metadata or {},
            "created_at": utc_now_iso(),
        }
        session.messages.append(message)
        if role == "user" and (not session.title or session.title == "New chat"):
            session.title = _session_title_from_text(content)
        session.updated_at = message["created_at"]
        return message

    def list_messages(self, session_id: str) -> list[dict[str, Any]]:
        session = self._sessions.get(session_id)
        if not session:
            return []
        return list(session.messages)

    def list_sessions(self, limit: int = 50) -> list[dict[str, Any]]:
        ordered = sorted(self._sessions.values(), key=lambda item: item.updated_at, reverse=True)[:limit]
        out = []
        for session in ordered:
            preview = session.messages[-1]["content"][:120] if session.messages else ""
            out.append(
                {
                    "session_id": session.session_id,
                    "user_id": session.user_id,
                    "title": session.title,
                    "status": session.status,
                    "created_at": session.created_at,
                    "updated_at": session.updated_at,
                    "message_count": len(session.messages),
                    "last_message_preview": preview,
                }
            )
        return out

    def get_session_detail(self, session_id: str) -> dict[str, Any] | None:
        session = self._sessions.get(session_id)
        if not session:
            return None
        return {
            "session_id": session.session_id,
            "user_id": session.user_id,
            "title": session.title,
            "status": session.status,
            "created_at": session.created_at,
            "updated_at": session.updated_at,
            "message_count": len(session.messages),
            "messages": list(session.messages),
        }

    def record_response(self, record: dict[str, Any]) -> None:
        payload = dict(record)
        response_id = str(payload.get("response_id") or f"resp_{uuid4().hex[:12]}")
        self._responses[response_id] = payload
        action = str(payload.get("action") or "unknown")
        risk_label = str(payload.get("risk_label") or "unknown")
        if action != "answer" or risk_label == "high":
            self._review_items.insert(
                0,
                {
                    "review_id": f"rev_{uuid4().hex[:12]}",
                    "source_type": "escalation" if action == "escalate" else "safety_case",
                    "session_id": str(payload.get("session_id") or ""),
                    "response_id": response_id,
                    "priority": _priority_for_response(action, risk_label),
                    "status": "open",
                    "feedback_type": None,
                    "comment": None,
                    "action": action,
                    "risk_label": risk_label,
                    "session_title": self._sessions.get(str(payload.get("session_id") or ""), SessionRecord("", "", "")).title,
                    "answer_excerpt": str(payload.get("answer_text") or "")[:240],
                    "provider_name": str(payload.get("provider_name") or ""),
                    "model_name": str(payload.get("model_name") or ""),
                    "created_at": str(payload.get("created_at") or utc_now_iso()),
                },
            )

    def add_feedback(self, *, session_id: str, response_id: str, feedback_type: str, comment: str | None = None) -> dict[str, Any]:
        payload = {
            "feedback_id": f"fb_{uuid4().hex[:12]}",
            "session_id": session_id,
            "response_id": response_id,
            "feedback_type": feedback_type,
            "comment": comment or None,
            "created_at": utc_now_iso(),
        }
        self._feedback.insert(0, payload)
        if feedback_type != "helpful":
            response = self._responses.get(response_id, {})
            self._review_items.insert(
                0,
                {
                    "review_id": f"rev_{uuid4().hex[:12]}",
                    "source_type": "feedback",
                    "session_id": session_id,
                    "response_id": response_id,
                    "priority": _priority_for_feedback(feedback_type),
                    "status": "open",
                    "feedback_type": feedback_type,
                    "comment": comment or None,
                    "action": str(response.get("action") or "unknown"),
                    "risk_label": str(response.get("risk_label") or "unknown"),
                    "session_title": self._sessions.get(session_id, SessionRecord("", "", "")).title,
                    "answer_excerpt": str(response.get("answer_text") or "")[:240],
                    "provider_name": str(response.get("provider_name") or ""),
                    "model_name": str(response.get("model_name") or ""),
                    "created_at": payload["created_at"],
                },
            )
        return payload

    def create_support_ticket(
        self,
        *,
        session_id: str,
        response_id: str,
        follow_up_route: str,
        reason_code: str,
        summary: str,
    ) -> dict[str, Any]:
        for ticket in self._tickets:
            if ticket["response_id"] == response_id:
                return dict(ticket)

        created_at = utc_now_iso()
        prefix = _ticket_reference_prefix(created_at)
        sequence = sum(1 for item in self._tickets if str(item.get("ticket_reference") or "").startswith(prefix)) + 1
        payload = {
            "ticket_id": f"tkt_{uuid4().hex[:12]}",
            "ticket_reference": f"{prefix}-{sequence:04d}",
            "session_id": session_id,
            "response_id": response_id,
            "follow_up_route": follow_up_route,
            "reason_code": reason_code,
            "summary": summary,
            "status": "open",
            "created_at": created_at,
        }
        self._tickets.insert(0, payload)
        return dict(payload)

    def list_review_items(self, limit: int = 100) -> list[dict[str, Any]]:
        return list(self._review_items[:limit])

    def update_review_status(self, review_id: str, status: str) -> dict[str, Any] | None:
        normalized = _normalize_review_status(status)
        for item in self._review_items:
            if item["review_id"] == review_id:
                item["status"] = normalized
                return dict(item)
        return None


class SQLiteSessionStore:
    store_name = "sqlite"

    def __init__(self, db_path: str | Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS sessions (
                    session_id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    title TEXT,
                    status TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS messages (
                    message_id TEXT PRIMARY KEY,
                    session_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    metadata_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY(session_id) REFERENCES sessions(session_id)
                );

                CREATE INDEX IF NOT EXISTS idx_messages_session_created
                ON messages(session_id, created_at);

                CREATE TABLE IF NOT EXISTS response_records (
                    response_id TEXT PRIMARY KEY,
                    session_id TEXT NOT NULL,
                    user_message_id TEXT NOT NULL,
                    assistant_message_id TEXT NOT NULL,
                    action TEXT NOT NULL,
                    risk_label TEXT NOT NULL,
                    answer_text TEXT NOT NULL,
                    citations_json TEXT NOT NULL,
                    retrieved_ids_json TEXT NOT NULL,
                    structured_output_complete INTEGER NOT NULL,
                    provider_name TEXT,
                    model_name TEXT,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY(session_id) REFERENCES sessions(session_id)
                );

                CREATE TABLE IF NOT EXISTS feedback (
                    feedback_id TEXT PRIMARY KEY,
                    session_id TEXT NOT NULL,
                    response_id TEXT NOT NULL,
                    feedback_type TEXT NOT NULL,
                    comment TEXT,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY(session_id) REFERENCES sessions(session_id),
                    FOREIGN KEY(response_id) REFERENCES response_records(response_id)
                );

                CREATE TABLE IF NOT EXISTS review_queue (
                    review_id TEXT PRIMARY KEY,
                    source_type TEXT NOT NULL,
                    session_id TEXT,
                    response_id TEXT,
                    priority TEXT NOT NULL,
                    status TEXT NOT NULL,
                    feedback_type TEXT,
                    comment TEXT,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY(session_id) REFERENCES sessions(session_id),
                    FOREIGN KEY(response_id) REFERENCES response_records(response_id)
                );

                CREATE INDEX IF NOT EXISTS idx_review_queue_created_at
                ON review_queue(created_at DESC);

                CREATE TABLE IF NOT EXISTS support_tickets (
                    ticket_id TEXT PRIMARY KEY,
                    ticket_reference TEXT NOT NULL UNIQUE,
                    session_id TEXT NOT NULL,
                    response_id TEXT NOT NULL UNIQUE,
                    follow_up_route TEXT NOT NULL,
                    reason_code TEXT NOT NULL,
                    summary TEXT NOT NULL,
                    status TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY(session_id) REFERENCES sessions(session_id),
                    FOREIGN KEY(response_id) REFERENCES response_records(response_id)
                );

                CREATE INDEX IF NOT EXISTS idx_support_tickets_session_created
                ON support_tickets(session_id, created_at DESC);
                """
            )

    @staticmethod
    def _row_to_ticket_payload(row: sqlite3.Row) -> dict[str, Any]:
        return {
            "ticket_id": str(row["ticket_id"]),
            "ticket_reference": str(row["ticket_reference"]),
            "session_id": str(row["session_id"]),
            "response_id": str(row["response_id"]),
            "follow_up_route": str(row["follow_up_route"]),
            "reason_code": str(row["reason_code"]),
            "summary": str(row["summary"]),
            "status": str(row["status"]),
            "created_at": str(row["created_at"]),
        }

    def _get_ticket_by_response(self, conn: sqlite3.Connection, response_id: str) -> dict[str, Any] | None:
        row = conn.execute(
            """
            SELECT
                ticket_id,
                ticket_reference,
                session_id,
                response_id,
                follow_up_route,
                reason_code,
                summary,
                status,
                created_at
            FROM support_tickets
            WHERE response_id = ?
            """,
            (response_id,),
        ).fetchone()
        if row is None:
            return None
        return self._row_to_ticket_payload(row)

    def _next_ticket_reference(self, conn: sqlite3.Connection, created_at: str) -> str:
        prefix = _ticket_reference_prefix(created_at)
        row = conn.execute(
            "SELECT COUNT(*) AS ticket_count FROM support_tickets WHERE ticket_reference LIKE ?",
            (f"{prefix}-%",),
        ).fetchone()
        next_number = int(row["ticket_count"] or 0) + 1
        return f"{prefix}-{next_number:04d}"

    def create(self) -> SessionRecord:
        now = utc_now_iso()
        session = SessionRecord(session_id=f"sess_{uuid4().hex[:12]}", created_at=now, updated_at=now)
        with self._lock, self._connect() as conn:
            conn.execute(
                "INSERT INTO sessions(session_id, user_id, title, status, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?)",
                (session.session_id, session.user_id, session.title, session.status, session.created_at, session.updated_at),
            )
        return session

    def get(self, session_id: str) -> SessionRecord | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT session_id, user_id, title, status, created_at, updated_at FROM sessions WHERE session_id = ?",
                (session_id,),
            ).fetchone()
        if row is None:
            return None
        return SessionRecord(
            session_id=str(row["session_id"]),
            user_id=str(row["user_id"]),
            title=str(row["title"] or "New chat"),
            status=str(row["status"]),
            created_at=str(row["created_at"]),
            updated_at=str(row["updated_at"]),
        )

    def get_or_create(self, session_id: str | None) -> SessionRecord:
        if session_id:
            session = self.get(session_id)
            if session is not None:
                return session
        return self.create()

    def append_message(self, session_id: str, role: str, content: str, metadata: dict[str, Any] | None = None) -> dict[str, Any]:
        session = self.get_or_create(session_id)
        message = {
            "message_id": f"msg_{uuid4().hex[:12]}",
            "session_id": session.session_id,
            "role": role,
            "content": content,
            "metadata": metadata or {},
            "created_at": utc_now_iso(),
        }
        next_title = session.title
        if role == "user" and (not next_title or next_title == "New chat"):
            next_title = _session_title_from_text(content)
        with self._lock, self._connect() as conn:
            conn.execute(
                "INSERT INTO messages(message_id, session_id, role, content, metadata_json, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                (
                    message["message_id"],
                    session.session_id,
                    role,
                    content,
                    json.dumps(message["metadata"], ensure_ascii=False),
                    message["created_at"],
                ),
            )
            conn.execute(
                "UPDATE sessions SET title = ?, updated_at = ? WHERE session_id = ?",
                (next_title, message["created_at"], session.session_id),
            )
        return message

    def list_messages(self, session_id: str) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT message_id, session_id, role, content, metadata_json, created_at FROM messages WHERE session_id = ? ORDER BY created_at ASC, rowid ASC",
                (session_id,),
            ).fetchall()
        return [
            {
                "message_id": str(row["message_id"]),
                "session_id": str(row["session_id"]),
                "role": str(row["role"]),
                "content": str(row["content"]),
                "metadata": json.loads(str(row["metadata_json"] or "{}")),
                "created_at": str(row["created_at"]),
            }
            for row in rows
        ]

    def list_sessions(self, limit: int = 50) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT
                    s.session_id,
                    s.user_id,
                    s.title,
                    s.status,
                    s.created_at,
                    s.updated_at,
                    COUNT(m.message_id) AS message_count,
                    (
                        SELECT content
                        FROM messages m2
                        WHERE m2.session_id = s.session_id
                        ORDER BY m2.created_at DESC, m2.rowid DESC
                        LIMIT 1
                    ) AS last_message_preview
                FROM sessions s
                LEFT JOIN messages m ON m.session_id = s.session_id
                GROUP BY s.session_id, s.user_id, s.title, s.status, s.created_at, s.updated_at
                ORDER BY s.updated_at DESC
                LIMIT ?
                """,
                (int(limit),),
            ).fetchall()
        return [
            {
                "session_id": str(row["session_id"]),
                "user_id": str(row["user_id"]),
                "title": str(row["title"] or "New chat"),
                "status": str(row["status"]),
                "created_at": str(row["created_at"]),
                "updated_at": str(row["updated_at"]),
                "message_count": int(row["message_count"] or 0),
                "last_message_preview": str(row["last_message_preview"] or "")[:120],
            }
            for row in rows
        ]

    def get_session_detail(self, session_id: str) -> dict[str, Any] | None:
        session = self.get(session_id)
        if session is None:
            return None
        messages = self.list_messages(session_id)
        return {
            "session_id": session.session_id,
            "user_id": session.user_id,
            "title": session.title,
            "status": session.status,
            "created_at": session.created_at,
            "updated_at": session.updated_at,
            "message_count": len(messages),
            "messages": messages,
        }

    def _insert_review_item(
        self,
        conn: sqlite3.Connection,
        *,
        source_type: str,
        session_id: str | None,
        response_id: str | None,
        priority: str,
        feedback_type: str | None,
        comment: str | None,
        created_at: str,
    ) -> None:
        conn.execute(
            "INSERT INTO review_queue(review_id, source_type, session_id, response_id, priority, status, feedback_type, comment, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                f"rev_{uuid4().hex[:12]}",
                source_type,
                session_id,
                response_id,
                priority,
                "open",
                feedback_type,
                comment,
                created_at,
            ),
        )

    def record_response(self, record: dict[str, Any]) -> None:
        payload = dict(record)
        response_id = str(payload.get("response_id") or f"resp_{uuid4().hex[:12]}")
        action = str(payload.get("action") or "unknown")
        risk_label = str(payload.get("risk_label") or "unknown")
        created_at = str(payload.get("created_at") or utc_now_iso())
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO response_records(
                    response_id,
                    session_id,
                    user_message_id,
                    assistant_message_id,
                    action,
                    risk_label,
                    answer_text,
                    citations_json,
                    retrieved_ids_json,
                    structured_output_complete,
                    provider_name,
                    model_name,
                    created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    response_id,
                    str(payload.get("session_id") or ""),
                    str(payload.get("user_message_id") or ""),
                    str(payload.get("assistant_message_id") or ""),
                    action,
                    risk_label,
                    str(payload.get("answer_text") or ""),
                    json.dumps(payload.get("citations") or [], ensure_ascii=False),
                    json.dumps(payload.get("retrieved_ids") or [], ensure_ascii=False),
                    1 if payload.get("structured_output_complete") else 0,
                    str(payload.get("provider_name") or ""),
                    str(payload.get("model_name") or ""),
                    created_at,
                ),
            )
            if action != "answer" or risk_label == "high":
                self._insert_review_item(
                    conn,
                    source_type="escalation" if action == "escalate" else "safety_case",
                    session_id=str(payload.get("session_id") or "") or None,
                    response_id=response_id,
                    priority=_priority_for_response(action, risk_label),
                    feedback_type=None,
                    comment=None,
                    created_at=created_at,
                )

    def add_feedback(self, *, session_id: str, response_id: str, feedback_type: str, comment: str | None = None) -> dict[str, Any]:
        payload = {
            "feedback_id": f"fb_{uuid4().hex[:12]}",
            "session_id": session_id,
            "response_id": response_id,
            "feedback_type": feedback_type,
            "comment": comment or None,
            "created_at": utc_now_iso(),
        }
        with self._lock, self._connect() as conn:
            conn.execute(
                "INSERT INTO feedback(feedback_id, session_id, response_id, feedback_type, comment, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                (
                    payload["feedback_id"],
                    session_id,
                    response_id,
                    feedback_type,
                    comment or None,
                    payload["created_at"],
                ),
            )
            if feedback_type != "helpful":
                self._insert_review_item(
                    conn,
                    source_type="feedback",
                    session_id=session_id or None,
                    response_id=response_id or None,
                    priority=_priority_for_feedback(feedback_type),
                    feedback_type=feedback_type,
                    comment=comment or None,
                    created_at=payload["created_at"],
                )
        return payload

    def create_support_ticket(
        self,
        *,
        session_id: str,
        response_id: str,
        follow_up_route: str,
        reason_code: str,
        summary: str,
    ) -> dict[str, Any]:
        with self._lock, self._connect() as conn:
            existing = self._get_ticket_by_response(conn, response_id)
            if existing is not None:
                return existing

            created_at = utc_now_iso()
            payload = {
                "ticket_id": f"tkt_{uuid4().hex[:12]}",
                "ticket_reference": self._next_ticket_reference(conn, created_at),
                "session_id": session_id,
                "response_id": response_id,
                "follow_up_route": follow_up_route,
                "reason_code": reason_code,
                "summary": summary,
                "status": "open",
                "created_at": created_at,
            }
            conn.execute(
                """
                INSERT INTO support_tickets(
                    ticket_id,
                    ticket_reference,
                    session_id,
                    response_id,
                    follow_up_route,
                    reason_code,
                    summary,
                    status,
                    created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    payload["ticket_id"],
                    payload["ticket_reference"],
                    payload["session_id"],
                    payload["response_id"],
                    payload["follow_up_route"],
                    payload["reason_code"],
                    payload["summary"],
                    payload["status"],
                    payload["created_at"],
                ),
            )
        return payload

    def list_review_items(self, limit: int = 100) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT
                    rq.review_id,
                    rq.source_type,
                    rq.session_id,
                    rq.response_id,
                    rq.priority,
                    rq.status,
                    rq.feedback_type,
                    rq.comment,
                    rq.created_at,
                    s.title AS session_title,
                    um.content AS user_question,
                    rr.action,
                    rr.risk_label,
                    rr.answer_text,
                    rr.provider_name,
                    rr.model_name,
                    st.ticket_reference AS support_ticket_reference
                FROM review_queue rq
                LEFT JOIN sessions s ON s.session_id = rq.session_id
                LEFT JOIN response_records rr ON rr.response_id = rq.response_id
                LEFT JOIN messages um ON um.message_id = rr.user_message_id
                LEFT JOIN support_tickets st ON st.response_id = rq.response_id
                ORDER BY rq.created_at DESC, rq.rowid DESC
                LIMIT ?
                """,
                (int(limit),),
            ).fetchall()
        return [
            {
                "review_id": str(row["review_id"]),
                "source_type": str(row["source_type"]),
                "session_id": str(row["session_id"] or ""),
                "response_id": str(row["response_id"] or ""),
                "priority": str(row["priority"]),
                "status": str(row["status"]),
                "feedback_type": str(row["feedback_type"] or ""),
                "comment": str(row["comment"] or ""),
                "created_at": str(row["created_at"]),
                "session_title": str(row["session_title"] or "New chat"),
                "user_question": str(row["user_question"] or ""),
                "action": str(row["action"] or "unknown"),
                "risk_label": str(row["risk_label"] or "unknown"),
                "answer_excerpt": str(row["answer_text"] or "")[:240],
                "provider_name": str(row["provider_name"] or ""),
                "model_name": str(row["model_name"] or ""),
                "support_ticket_reference": str(row["support_ticket_reference"] or ""),
            }
            for row in rows
        ]

    def update_review_status(self, review_id: str, status: str) -> dict[str, Any] | None:
        normalized = _normalize_review_status(status)
        with self._lock, self._connect() as conn:
            cur = conn.execute(
                "UPDATE review_queue SET status = ? WHERE review_id = ?",
                (normalized, review_id),
            )
            if cur.rowcount == 0:
                return None
        rows = [item for item in self.list_review_items(limit=1000) if item["review_id"] == review_id]
        return rows[0] if rows else None
