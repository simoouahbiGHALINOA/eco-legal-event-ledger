"""Command-line tools for the legal matter event ledger."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from typing import Any

from . import EcoLegalEventLedgerStore


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Append and verify legal matter events.")
    parser.add_argument("--db", default="legal-events.sqlite3", help="SQLite database path")
    commands = parser.add_subparsers(dest="command")

    append = commands.add_parser("append", help="append one immutable matter event")
    append.add_argument("--matter-id", required=True)
    append.add_argument("--case-id")
    append.add_argument("--document-id")
    append.add_argument("--type", dest="event_type", required=True)
    append.add_argument("--actor", required=True)
    append.add_argument(
        "--occurred-at",
        default=datetime.now(timezone.utc).isoformat(),
        help="timezone-aware ISO-8601 datetime (defaults to current UTC time)",
    )
    append.add_argument("--details", default="{}", help="JSON object with event details")

    commands.add_parser("verify", help="verify the complete integrity chain")
    list_events = commands.add_parser("list", help="list events for a matter")
    list_events.add_argument("--matter-id", required=True)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    if args.command is None:
        parser.print_help()
        return 0

    store = EcoLegalEventLedgerStore(args.db)
    try:
        if args.command == "append":
            details: Any = json.loads(args.details)
            record = store.append(
                matter_id=args.matter_id,
                case_id=args.case_id,
                document_id=args.document_id,
                event_type=args.event_type,
                actor=args.actor,
                occurred_at=args.occurred_at,
                details=details,
            )
            print(json.dumps(record, indent=2, ensure_ascii=False))
            return 0
        if args.command == "verify":
            valid = store.verify()
            print(json.dumps({"valid": valid}))
            return 0 if valid else 1
        records = store.events_for_matter(args.matter_id)
        print(json.dumps(records, indent=2, ensure_ascii=False))
        return 0
    except (ValueError, json.JSONDecodeError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
