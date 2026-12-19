import datetime as dt
import unittest

from planeja.db import Entry
from planeja.suggest import learn_habits, suggest_week

TARGET = dt.date(2027, 1, 4)  # segunda-feira
COOK, CLEAN, GYM = 1, 2, 3


def e(activity, weeks_ago, weekday, start, dur=60, status="planned"):
    day = TARGET - dt.timedelta(weeks=weeks_ago) + dt.timedelta(days=weekday)
    return Entry(0, activity, day, start, dur, status)


class LearnHabitsTest(unittest.TestCase):
    def test_no_history_no_habits(self):
        self.assertEqual(learn_habits([], TARGET), [])

    def test_one_week_equals_copy(self):
        h = learn_habits([e(COOK, 1, 0, 12 * 60)], TARGET)
        self.assertEqual(len(h), 1)
        self.assertEqual((h[0].weekday, h[0].start_min, h[0].confidence), (0, 720, 1.0))

    def test_median_time_and_duration(self):
        hist = [
            e(COOK, 1, 2, 19 * 60, 50),
            e(COOK, 2, 2, 19 * 60 + 20, 60),
            e(COOK, 3, 2, 18 * 60 + 50, 60),
        ]
        h = learn_habits(hist, TARGET)
        self.assertEqual(len(h), 1)
        self.assertEqual(h[0].start_min, 19 * 60)
        self.assertEqual(h[0].duration_min, 60)
        self.assertEqual(h[0].weeks_seen, 3)

    def test_two_daily_occurrences_become_two_habits(self):
        hist = []
        for w in (1, 2, 3):
            hist += [e(COOK, w, 0, 12 * 60), e(COOK, w, 0, 19 * 60)]
        starts = sorted(h.start_min for h in learn_habits(hist, TARGET))
        self.assertEqual(starts, [720, 1140])

    def test_two_habits_kept_even_if_usually_only_one_happens(self):
        # almoço em 4 de 5 semanas, jantar em 3 de 5: a maioria das semanas teve só 1,
        # mas os dois horários são frequentes por si e devem ser sugeridos.
        hist = [e(COOK, w, 3, 12 * 60) for w in (1, 2, 3, 5)]
        hist += [e(COOK, w, 3, 19 * 60) for w in (1, 3, 4)]
        starts = sorted(h.start_min for h in learn_habits(hist, TARGET))
        self.assertEqual(starts, [720, 1140])

    def test_rare_exception_is_ignored(self):
        # usei o app 4 semanas; limpar na terça só aconteceu 1 vez
        hist = [e(COOK, w, 0, 720) for w in (1, 2, 3, 4)] + [e(CLEAN, 3, 1, 600)]
        acts = {h.activity_id for h in learn_habits(hist, TARGET)}
        self.assertEqual(acts, {COOK})

    def test_weeks_without_use_do_not_dilute(self):
        # semanas 2-5 sem nada (férias): hábito das semanas 1 e 6 continua valendo
        hist = [e(COOK, 1, 0, 720), e(COOK, 6, 0, 720)]
        self.assertEqual(len(learn_habits(hist, TARGET)), 1)

    def test_recent_change_wins(self):
        # antigo: academia às 7h (semanas 3-6); recente: às 18h (semanas 1-2)
        hist = [e(GYM, w, 0, 7 * 60) for w in (3, 4, 5, 6)] + [
            e(GYM, w, 0, 18 * 60) for w in (1, 2)
        ]
        starts = [h.start_min for h in learn_habits(hist, TARGET)]
        self.assertEqual(starts, [18 * 60])

    def test_single_change_week_keeps_old_habit(self):
        # uma única semana fora do padrão não derruba o hábito antigo
        hist = [e(GYM, w, 0, 7 * 60) for w in (2, 3, 4, 5, 6)] + [e(GYM, 1, 0, 18 * 60)]
        starts = [h.start_min for h in learn_habits(hist, TARGET)]
        self.assertEqual(starts, [7 * 60])

    def test_skipped_does_not_count(self):
        hist = [e(CLEAN, w, 5, 600, status="skipped") for w in (1, 2, 3)]
        self.assertEqual(learn_habits(hist, TARGET), [])

    def test_outside_window_ignored(self):
        self.assertEqual(learn_habits([e(COOK, 9, 0, 720)], TARGET), [])
        self.assertEqual(learn_habits([e(COOK, 0, 0, 720)], TARGET), [])  # própria semana-alvo


class ReadinessTest(unittest.TestCase):
    def test_needs_four_planned_weeks(self):
        from planeja.suggest import is_ready, planned_weeks

        hist = [e(COOK, w, 0, 720) for w in (1, 2, 3)]
        self.assertEqual(planned_weeks(hist, TARGET), 3)
        self.assertFalse(is_ready(hist, TARGET))
        hist.append(e(COOK, 5, 2, 720))  # semanas não precisam ser seguidas
        self.assertTrue(is_ready(hist, TARGET))

    def test_target_week_itself_does_not_count(self):
        from planeja.suggest import planned_weeks

        hist = [e(COOK, w, 0, 720) for w in (0, 1)]
        self.assertEqual(planned_weeks(hist, TARGET), 1)


class SuggestWeekTest(unittest.TestCase):
    def test_dates_land_in_target_week(self):
        hist = [e(COOK, w, 3, 720) for w in (1, 2)]
        s = suggest_week(hist, [], TARGET)
        self.assertEqual([x.date for x in s], [TARGET + dt.timedelta(days=3)])

    def test_existing_entry_not_duplicated(self):
        hist = [e(COOK, w, 0, 720) for w in (1, 2)]
        existing = [Entry(9, COOK, TARGET, 750, 60)]
        self.assertEqual(suggest_week(hist, existing, TARGET), [])

    def test_conflict_is_shifted(self):
        hist = [e(CLEAN, w, 0, 600) for w in (1, 2)]
        existing = [Entry(9, GYM, TARGET, 570, 60)]  # 9:30–10:30
        [s] = suggest_week(hist, existing, TARGET)
        self.assertEqual(s.start_min, 630)
        self.assertEqual(s.shifted_from, 600)
        self.assertFalse(s.conflict)

    def test_unsolvable_conflict_is_flagged(self):
        hist = [e(CLEAN, w, 0, 600) for w in (1, 2)]
        existing = [Entry(9, GYM, TARGET, 6 * 60, 8 * 60)]  # 6h–14h ocupado
        [s] = suggest_week(hist, existing, TARGET)
        self.assertTrue(s.conflict)

    def test_suggestions_do_not_overlap_each_other(self):
        hist = []
        for w in (1, 2, 3):
            hist += [e(COOK, w, 0, 600), e(CLEAN, w, 0, 600)]
        s = suggest_week(hist, [], TARGET)
        self.assertEqual(len(s), 2)
        a, b = s
        self.assertLessEqual(a.end_min, b.start_min)

    def test_archived_activity_filtered(self):
        hist = [e(COOK, 1, 0, 720), e(CLEAN, 1, 1, 600)]
        s = suggest_week(hist, [], TARGET, active_activity_ids={CLEAN})
        self.assertEqual([x.activity_id for x in s], [CLEAN])

    def test_skip_past_days(self):
        hist = [e(COOK, 1, d, 720) for d in range(7)]
        s = suggest_week(hist, [], TARGET, skip_before=TARGET + dt.timedelta(days=4))
        self.assertEqual(len(s), 3)


if __name__ == "__main__":
    unittest.main()
