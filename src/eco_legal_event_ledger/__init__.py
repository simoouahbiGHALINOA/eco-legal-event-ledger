"""Append-only, verifiable events for legal matters and cases."""

from __future__ import annotations

import hashlib
import json
import re
import sqlite3
import uuid
from contextlib import closing
from datetime import datetime
from pathlib import Path
from typing import Any

_ZERO_HASH = "0" * 64
_HASH_PREFIX = b"eco-legal-event-ledger:v1|"
_IDENTIFIER = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")
_EVENT_TYPE = re.compile(r"^[a-z][a-z0-9_.-]{0,63}$")


def _validate_identifier(value: str, field: str, *, optional: bool = False) -> str | None:
    if optional and value is None:
        return None
    if not isinstance(value, str) or not _IDENTIFIER.fullmatch(value):
        raise ValueError(f"{field} must be 1-128 safe identifier characters")
    return value


def _canonical_json(value: Any) -> str:
    try:
        return json.dumps(
            value,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        )
    except (TypeError, ValueError) as error:
        raise ValueError("event details must contain only JSON-compatible values") from error


def _event_digest(sequence: int, previous_hash: str, event_json: str) -> str:
    body = f"{sequence}|{previous_hash}|{event_json}".encode("utf-8")
    return hashlib.sha256(_HASH_PREFIX + body).hexdigest()


class EcoLegalEventLedgerStore:
    """Persist legal matter events as an append-only, SHA-256 hash chain."""

    def __init__(self, database: str | Path) -> None:
        self.database = str(database)
        with closing(sqlite3.connect(self.database)) as connection, connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS events (
                    sequence INTEGER PRIMARY KEY,
                    event_json TEXT NOT NULL,
                    previous_hash TEXT NOT NULL,
                    digest TEXT NOT NULL UNIQUE
                )
                """
            )
            connection.execute(
                """
                CREATE TRIGGER IF NOT EXISTS events_no_update
                BEFORE UPDATE ON events
                BEGIN
                    SELECT RAISE(ABORT, 'ledger events are append-only');
                END
                """
            )
            connection.execute(
                """
                CREATE TRIGGER IF NOT EXISTS events_no_delete
                BEFORE DELETE ON events
                BEGIN
                    SELECT RAISE(ABORT, 'ledger events are append-only');
                END
                """
            )

    def append(
        self,
        *,
        matter_id: str,
        event_type: str,
        actor: str,
        occurred_at: str,
        case_id: str | None = None,
        document_id: str | None = None,
        details: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Validate and atomically append one event to the integrity chain."""
        matter_id = _validate_identifier(matter_id, "matter_id")  # type: ignore[assignment]
        case_id = _validate_identifier(case_id, "case_id", optional=True)
        document_id = _validate_identifier(document_id, "document_id", optional=True)
        if not isinstance(event_type, str) or not _EVENT_TYPE.fullmatch(event_type):
            raise ValueError("event_type must be a lowercase event name")
        if not isinstance(actor, str) or not actor.strip() or len(actor) > 200:
            raise ValueError("actor must be a non-empty string of at most 200 characters")
        if not isinstance(occurred_at, str):
            raise ValueError("occurred_at must be an ISO-8601 datetime with a timezone")
        try:
            timestamp = datetime.fromisoformat(occurred_at.replace("Z", "+00:00"))
        except ValueError as error:
            raise ValueError("occurred_at must be an ISO-8601 datetime with a timezone") from error
        if timestamp.tzinfo is None or timestamp.utcoffset() is None:
            raise ValueError("occurred_at must include a timezone")
        if details is None:
            details = {}
        if not isinstance(details, dict):
            raise ValueError("details must be a JSON object")

        event: dict[str, Any] = {
            "event_id": str(uuid.uuid4()),
            "matter_id": matter_id,
            "case_id": case_id,
            "document_id": document_id,
            "event_type": event_type,
            "actor": actor.strip(),
            "occurred_at": timestamp.isoformat(),
            "details": details,
        }
        event_json = _canonical_json(event)

        connection = sqlite3.connect(self.database, timeout=30)
        try:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                "SELECT sequence, digest FROM events ORDER BY sequence DESC LIMIT 1"
            ).fetchone()
            sequence = 1 if row is None else row[0] + 1
            previous_hash = _ZERO_HASH if row is None else row[1]
            digest = _event_digest(sequence, previous_hash, event_json)
            connection.execute(
                """
                INSERT INTO events(sequence, event_json, previous_hash, digest)
                VALUES (?, ?, ?, ?)
                """,
                (sequence, event_json, previous_hash, digest),
            )
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()
        return {
            "sequence": sequence,
            "event": event,
            "previous_hash": previous_hash,
            "digest": digest,
        }

    def events_for_matter(self, matter_id: str) -> list[dict[str, Any]]:
        """Return a matter's events in ledger sequence order."""
        matter_id = _validate_identifier(matter_id, "matter_id")  # type: ignore[assignment]
        with closing(sqlite3.connect(self.database)) as connection, connection:
            rows = connection.execute(
                "SELECT sequence, event_json, previous_hash, digest "
                "FROM events ORDER BY sequence"
            ).fetchall()
        return [
            {
                "sequence": sequence,
                "event": json.loads(event_json),
                "previous_hash": previous_hash,
                "digest": digest,
            }
            for sequence, event_json, previous_hash, digest in rows
            if json.loads(event_json)["matter_id"] == matter_id
        ]

    def verify(self) -> bool:
        """Check sequence continuity, canonical payloads, and every chain digest."""
        with closing(sqlite3.connect(self.database)) as connection, connection:
            rows = connection.execute(
                "SELECT sequence, event_json, previous_hash, digest "
                "FROM events ORDER BY sequence"
            ).fetchall()

        previous_hash = _ZERO_HASH
        for expected_sequence, row in enumerate(rows, start=1):
            sequence, event_json, stored_previous, digest = row
            if sequence != expected_sequence or stored_previous != previous_hash:
                return False
            try:
                event = json.loads(event_json)
                if not isinstance(event, dict) or _canonical_json(event) != event_json:
                    return False
            except (json.JSONDecodeError, ValueError):
                return False
            calculated = _event_digest(sequence, previous_hash, event_json)
            if digest != calculated:
                return False
            previous_hash = digest
        return True


__all__ = ["EcoLegalEventLedgerStore"]
