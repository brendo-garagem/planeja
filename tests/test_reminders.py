import datetime as dt
import unittest

from planeja.db import Entry
from planeja.reminders import due_reminders, reminder_key, reminder_text

TODAY = dt.date(2027, 1, 5)


def e(id_, start, dur=60, status="planned", day=TODAY):
    return Entry(id_, 1, day, start, dur, status)


class DueRemindersTest(unittest.TestCase):
    def test_fires_lead_minutes_before(self):
        blocks = [e(1, 12 * 60)]
        self.assertEqual(due_reminders(blocks, TODAY, 12 * 60 - 11, 10, set()), [])
        self.assertEqual([b.id for b in due_reminders(blocks, TODAY, 12 * 60 - 10, 10, set())], [1])

    def test_grace_window_then_stops(self):
        blocks = [e(1, 600)]
        self.assertEqual(len(due_reminders(blocks, TODAY, 591, 10, set())), 1)
        self.assertEqual(due_reminders(blocks, TODAY, 592, 10, set()), [])

    def test_not_twice(self):
        block = e(1, 600)
        sent = {reminder_key(block)}
        self.assertEqual(due_reminders([block], TODAY, 590, 10, sent), [])

    def test_only_planned_and_today(self):
        blocks = [e(1, 600, status="done"), e(2, 600, status="skipped"), e(3, 600, day=TODAY + dt.timedelta(days=1))]
        self.assertEqual(due_reminders(blocks, TODAY, 590, 10, set()), [])

    def test_lead_zero_and_early_morning(self):
        self.assertEqual(len(due_reminders([e(1, 600)], TODAY, 600, 0, set())), 1)
        self.assertEqual(len(due_reminders([e(1, 5)], TODAY, 0, 10, set())), 1)  # 00:05 com 10 min

    def test_moved_block_is_new_reminder(self):
        sent = {reminder_key(e(1, 600))}
        self.assertEqual(len(due_reminders([e(1, 660)], TODAY, 650, 10, sent)), 1)

    def test_text(self):
        self.assertEqual(reminder_text(10, 600, 590), "Começa em 10 minutos")
        self.assertEqual(reminder_text(0, 600, 600), "Começa agora")
        self.assertEqual(reminder_text(5, 600, 599), "Começa em 1 minuto")


if __name__ == "__main__":
    unittest.main()
