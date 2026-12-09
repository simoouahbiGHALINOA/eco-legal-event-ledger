# eco-legal-event-ledger

An offline-first Python service for recording legal matter and case events as an append-only, tamper-evident SHA-256 chain. Each event identifies its matter and may reference a case and document.

## Install

Python 3.11 or later is required.

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -e ".[dev]"
```

## Use the CLI

```powershell
python -m eco_legal_event_ledger --db matters.sqlite3 append `
  --matter-id MAT-2026-001 --case-id CASE-17 --document-id DOC-9 `
  --type filing.received --actor "clerk@example.test" `
  --occurred-at 2026-05-01T10:30:00+00:00 `
  --details '{"court":"Example Court"}'
python -m eco_legal_event_ledger --db matters.sqlite3 list --matter-id MAT-2026-001
python -m eco_legal_event_ledger --db matters.sqlite3 verify
```

`append` validates identifiers, event types, JSON details, and timezone-aware ISO-8601 timestamps. The ledger assigns a sequence and event UUID. `verify` checks sequence continuity, canonical payloads, and every digest; it exits nonzero if verification fails. The SQLite schema also rejects event updates and deletions.

## Python API

```python
from eco_legal_event_ledger import EcoLegalEventLedgerStore

ledger = EcoLegalEventLedgerStore("matters.sqlite3")
entry = ledger.append(
    matter_id="MAT-2026-001",
    case_id="CASE-17",
    event_type="filing.received",
    actor="clerk@example.test",
    occurred_at="2026-05-01T10:30:00+00:00",
    details={"court": "Example Court"},
)
assert ledger.verify()
```

See [architecture](docs/architecture.md) and the [project page](https://simoouahbighalinoa.github.io/eco-legal-event-ledger/).

## Development

```powershell
python -m unittest discover -s tests -v
ruff check .
python -m compileall -q src tests
python -m pip wheel --no-deps --no-build-isolation . -w dist
python -m eco_legal_event_ledger --help
```

## Security and scope

This is a local ledger component, not a complete case-management or legal-compliance system. Hash chaining detects modifications; it does not encrypt data, authenticate actors, provide access control, or establish legal admissibility. Do not store confidential client documents or sensitive personal information in event details without an appropriately secured deployment and a reviewed retention policy. Distributed replication and external integrations are out of scope.
