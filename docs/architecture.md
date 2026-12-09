# Architecture

## Event model

Each event is a canonical JSON object with a generated `event_id`, required `matter_id`, event type, actor, timezone-aware occurrence time, and optional `case_id`, `document_id`, and JSON-object `details`. Identifiers have a bounded, conservative character set; event types are lowercase names. Payloads are serialized with sorted keys, compact separators, UTF-8, and non-finite numbers disabled.

## Persistence and integrity

SQLite stores an ordered `events` table:

| Column | Purpose |
| --- | --- |
| `sequence` | Contiguous, monotonically increasing ledger position |
| `event_json` | Canonical serialized event |
| `previous_hash` | Digest of the immediately preceding event (zero hash for the first) |
| `digest` | SHA-256 over a versioned domain prefix, sequence, previous digest, and payload |

Appending opens an immediate transaction before reading the current tail, so concurrent writers serialize sequence assignment. Database triggers reject ordinary updates and deletes. Verification independently checks sequence continuity, canonical serialization, link continuity, and each digest.

## Interfaces

`EcoLegalEventLedgerStore` supports append, integrity verification, and matter-scoped event retrieval. The CLI exposes those operations as `append`, `verify`, and `list`; the Python package has no runtime dependencies beyond the standard library.

## Trust boundaries and limitations

The hash chain detects accidental or direct record tampering but is not a digital signature, access-control system, encryption mechanism, or external timestamp authority. A database owner could alter data and recompute the entire chain. Backups, authorization, encryption at rest, retention, and legal-hold procedures belong to a secured deployment. The static project page contains no case data.
