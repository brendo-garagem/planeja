import datetime as dt
import sqlite3
import tempfile
import unittest
from pathlib import Path

from planeja.db import ACTIVITY_COLORS, Database


class DatabaseTest(unittest.TestCase):
    def setUp(self):
        self.db = Database(":memory:")

    def tearDown(self):
        self.db.close()

    def test_starts_empty(self):
        self.assertEqual(self.db.activities(), [])

    def test_entry_crud(self):
        act = self.db.activities() or [self.db.activity(self.db.add_activity("Estudar", 45, "#000000"))]
        day = dt.date(2027, 1, 5)
        eid = self.db.add_entry(act[0].id, day, 600, 45)
        self.db.set_entry_status(eid, "done")
        [entry] = self.db.entries_between(day, day)
        self.assertEqual((entry.start_min, entry.end_min, entry.status), (600, 645, "done"))
        self.db.delete_entry(eid)
        self.assertEqual(self.db.entries_between(day, day), [])

    def test_delete_activity_with_history_archives(self):
        aid = self.db.add_activity("Estudar", 45, "#000000")
        self.db.add_entry(aid, dt.date(2027, 1, 5), 600, 45)
        self.db.delete_activity(aid)
        self.assertNotIn(aid, [a.id for a in self.db.activities()])
        self.assertTrue(self.db.activity(aid).archived)
        self.assertEqual(len(self.db.entries_between(dt.date(2027, 1, 5), dt.date(2027, 1, 5))), 1)

    def test_delete_unused_activity_removes(self):
        aid = self.db.add_activity("Teste", 10, "#000000")
        self.db.delete_activity(aid)
        self.assertIsNone(self.db.activity(aid))

    def test_find_activity_ignores_case_and_prefers_active(self):
        old = self.db.add_activity("Academia", 60, "#000000")
        self.db.add_entry(old, dt.date(2027, 1, 5), 600, 60)
        self.db.delete_activity(old)  # arquivada
        self.assertEqual(self.db.find_activity("  ACADEMIA ").id, old)
        new = self.db.add_activity("academia", 30, "#111111")
        self.assertEqual(self.db.find_activity("Academia").id, new)

    def test_next_free_color_skips_used(self):
        self.db.add_activity("A", 10, ACTIVITY_COLORS[0])
        self.assertEqual(self.db.next_free_color(), ACTIVITY_COLORS[1])

    def test_settings(self):
        self.assertEqual(self.db.setting("lead", "10"), "10")
        self.db.set_setting("lead", "5")
        self.assertEqual(self.db.setting("lead", "10"), "5")

    def test_migration_removes_unused_seed_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "v01.db"
            db = Database(path)
            used = db.add_activity("Cozinhar", 60, "#f2542d")
            db.add_activity("Mercado", 60, "#2fa84f")
            db.add_activity("Minha coisa", 30, "#000000")
            db.add_entry(used, dt.date(2027, 1, 5), 600, 60)
            db.conn.execute("INSERT INTO meta(key, value) VALUES ('seeded', '1')")
            db.conn.commit()
            db.close()
            db = Database(path)  # abre de novo: migração roda
            names = sorted(a.name for a in db.activities())
            self.assertEqual(names, ["Cozinhar", "Minha coisa"])
            db.close()


if __name__ == "__main__":
    unittest.main()
