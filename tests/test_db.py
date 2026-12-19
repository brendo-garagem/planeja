import datetime as dt
import unittest

from planeja.db import DEFAULT_ACTIVITIES, Database


class DatabaseTest(unittest.TestCase):
    def setUp(self):
        self.db = Database(":memory:")

    def tearDown(self):
        self.db.close()

    def test_seeds_default_activities_once(self):
        self.assertEqual(len(self.db.activities()), len(DEFAULT_ACTIVITIES))
        self.db._seed_once()
        self.assertEqual(len(self.db.activities()), len(DEFAULT_ACTIVITIES))

    def test_entry_crud(self):
        act = self.db.activities()[0]
        day = dt.date(2027, 1, 5)
        eid = self.db.add_entry(act.id, day, 600, 45)
        self.db.set_entry_status(eid, "done")
        [entry] = self.db.entries_between(day, day)
        self.assertEqual((entry.start_min, entry.end_min, entry.status), (600, 645, "done"))
        self.db.delete_entry(eid)
        self.assertEqual(self.db.entries_between(day, day), [])

    def test_delete_activity_with_history_archives(self):
        act = self.db.activities()[0]
        self.db.add_entry(act.id, dt.date(2027, 1, 5), 600, 45)
        self.db.delete_activity(act.id)
        self.assertNotIn(act.id, [a.id for a in self.db.activities()])
        self.assertTrue(self.db.activity(act.id).archived)
        self.assertEqual(len(self.db.entries_between(dt.date(2027, 1, 5), dt.date(2027, 1, 5))), 1)

    def test_delete_unused_activity_removes(self):
        aid = self.db.add_activity("Teste", 10, "#000000")
        self.db.delete_activity(aid)
        self.assertIsNone(self.db.activity(aid))


if __name__ == "__main__":
    unittest.main()
