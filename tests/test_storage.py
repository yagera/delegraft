import tempfile
import unittest
from pathlib import Path

from delegraft.core import AgentEvent, State
from delegraft.storage import Store


class StorageTests(unittest.TestCase):
    def test_persistence_recovery_and_deduplication(self):
        with tempfile.TemporaryDirectory() as directory:
            db = Path(directory) / "state.sqlite3"
            store = Store(db)
            store.create("task")
            store.move("task", State.CREATED, State.QUEUED)
            store.move("task", State.QUEUED, State.RUNNING)
            event = AgentEvent("text", {"type": "text"})
            self.assertTrue(store.append("task", "one", event))
            self.assertFalse(store.append("task", "one", event))
            store.close()
            store = Store(db)
            self.assertEqual(store.recover(), 1)
            self.assertEqual(store.state("task"), State.INTERRUPTED)
            self.assertEqual(len(store.events("task")), 1)
            store.close()

    def test_compare_and_swap(self):
        store = Store(Path(":memory:"))
        store.create("task")
        store.move("task", State.CREATED, State.QUEUED)
        with self.assertRaises(ValueError):
            store.move("task", State.CREATED, State.QUEUED)
        store.close()

    def test_worker_event_content_and_identifier_are_not_persisted(self):
        with tempfile.TemporaryDirectory() as directory:
            db = Path(directory) / "state.sqlite3"
            store = Store(db)
            store.create("task")
            secret = "synthetic_secret_DO_NOT_STORE"
            event = AgentEvent(secret, {"message": secret, "nested": {"token": secret}})
            self.assertTrue(store.append("task", secret, event))
            self.assertFalse(store.append("task", secret, event))
            self.assertEqual(store.events("task")[0][1:], ("other", {"type": "other"}))
            row = store.connection.execute(
                "SELECT event_key,kind,raw FROM events"
            ).fetchone()
            self.assertNotIn(secret, str(row))
            store.close()
            self.assertNotIn(secret.encode(), db.read_bytes())
