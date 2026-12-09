import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from eco_legal_event_ledger import EcoLegalEventLedgerStore


class EventLedgerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = Path(self.temp_dir.name) / "ledger.sqlite3"
        self.store = EcoLegalEventLedgerStore(self.database)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def append_event(self, **overrides: object) -> dict[str, object]:
        values: dict[str, object] = {
            "matter_id": "MAT-2026-001",
            "case_id": "CASE-17",
            "document_id": "DOC-9",
            "event_type": "filing.received",
            "actor": "clerk@example.test",
            "occurred_at": "2026-05-01T10:30:00+00:00",
            "details": {"court": "Example Court"},
        }
        values.update(overrides)
        return self.store.append(**values)  # type: ignore[arg-type]

    def test_append_chains_events_and_filters_by_matter(self) -> None:
        first = self.append_event()
        second = self.append_event(
            matter_id="MAT-2026-002", event_type="hearing.scheduled"
        )
        self.append_event(event_type="order.entered")

        self.assertEqual(first["sequence"], 1)
        self.assertEqual(second["sequence"], 2)
        self.assertEqual(len(self.store.events_for_matter("MAT-2026-001")), 2)
        self.assertTrue(self.store.verify())

    def test_database_rejects_update_and_delete(self) -> None:
        self.append_event()
        with closing(sqlite3.connect(self.database)) as connection, connection:
            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute("UPDATE events SET event_json = '{}' WHERE sequence = 1")
            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute("DELETE FROM events WHERE sequence = 1")

    def test_integrity_check_detects_tampering(self) -> None:
        self.append_event()
        with closing(sqlite3.connect(self.database)) as connection, connection:
            connection.execute("DROP TRIGGER events_no_update")
            connection.execute(
                "UPDATE events SET event_json = '{}' WHERE sequence = 1"
            )
        self.assertFalse(self.store.verify())

    def test_rejects_invalid_matter_and_naive_timestamp(self) -> None:
        with self.assertRaisesRegex(ValueError, "matter_id"):
            self.append_event(matter_id="../private")
        with self.assertRaisesRegex(ValueError, "timezone"):
            self.append_event(occurred_at="2026-05-01T10:30:00")

    def test_rejects_non_json_details(self) -> None:
        with self.assertRaisesRegex(ValueError, "JSON-compatible"):
            self.append_event(details={"amount": float("nan")})


if __name__ == "__main__":
    unittest.main()
