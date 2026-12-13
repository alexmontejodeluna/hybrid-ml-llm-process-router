import csv
from datetime import date, timedelta
from io import StringIO
from unittest import TestCase

import numpy as np

from forecast import METHODS, TEST, best, decision, export, features, fit, recent, replay
from source import aggregate, clock, parse


def sample():
    dates = [date(2024, 1, 1) + timedelta(days=i) for i in range(160)]
    days = [d for d in dates if d.weekday() < 5 and d.day != 18]
    counts = np.random.default_rng(42).integers(20, 200, size=(len(days), 28))
    return days, counts


class GridTests(TestCase):
    def test_incomplete_tail_is_excluded(self):
        rows = np.ones((2, 169), dtype=int)
        rows[:, -1] = 9999
        result = aggregate(rows)
        self.assertEqual(result.shape, (2, 28))
        self.assertTrue(np.all(result == 6))

    def test_no_hidden_padding(self):
        with self.assertRaises(ValueError):
            aggregate(np.ones((2, 168)))
        with self.assertRaises(ValueError):
            parse("03/03/2003\n07:00 0")

    def test_boundaries(self):
        self.assertEqual([clock(0), clock(27), clock(28)], ["07:00", "20:30", "21:00"])
        self.assertEqual(clock(168, 5), "21:00")

    def test_earliest_tie(self):
        self.assertEqual(best([1] * 28, 2), 0)
        self.assertEqual(best([0.1, 0.2, 0.1] + [0] * 25, 2), 0)

    def test_final_window_and_no_wrap(self):
        p = [9] + [0] * 25 + [5, 6]
        self.assertEqual(decision(p, p, 2), [26, 11])
        self.assertEqual(best(p, 1), 0)
        with self.assertRaises(ValueError):
            best(p, 0)

    def test_decision_does_not_pick_with_actuals(self):
        prediction = [0] * 26 + [3, 5]
        actual = [100] + [1] * 27
        self.assertEqual(decision(actual, prediction, 2), [26, 2])


class TimeTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.days, cls.counts = sample()
        cls.base = replay(cls.days, cls.counts)

    def test_same_weekday_with_gaps(self):
        ids = recent(self.days[:-1], self.days[-1])
        self.assertEqual(len(ids), 4)
        self.assertTrue(all(self.days[i].weekday() == self.days[-1].weekday() for i in ids))

    def test_no_current_day_features(self):
        with self.assertRaises(ValueError):
            features(self.days, self.counts, self.days[-1])
        with self.assertRaises(ValueError):
            features(self.days[:-1], self.counts, self.days[-1])

    def test_no_future_leak(self):
        changed = self.counts.copy()
        changed[-20:] = changed[-20:, ::-1] + 900
        other = replay(self.days, changed)
        self.assertEqual(other["days"][:-20], self.base["days"][:-20])
        for duration in ["30", "60", "90"]:
            for name in METHODS:
                picks = [r["days"][-20]["picks"][duration][name][0] for r in (self.base, other)]
                self.assertEqual(*picks)

    def test_calendar_order(self):
        with self.assertRaises(ValueError):
            replay(self.days[::-1], self.counts)
        with self.assertRaises(ValueError):
            fit(self.days[:4], self.counts[:4])

    def test_actual_upper_bound(self):
        for d in self.base["days"]:
            for selections in d["picks"].values():
                self.assertTrue(all(selections[m][1] <= selections["oracle"][1] for m in METHODS))

    def test_totals_and_tradeoffs(self):
        self.assertEqual(len(self.base["days"]), TEST)
        for minutes, summary in self.base["summary"].items():
            for method, v in summary.items():
                self.assertEqual(v["wins"] + v["losses"] + v["ties"], TEST)
                self.assertEqual(v["delta"], v["calls"] - summary["weekday"]["calls"])
                self.assertEqual(v["calls"], sum(d["picks"][minutes][method][1] for d in self.base["days"]))

    def test_fixed_calendar_stays_fixed(self):
        for minutes in self.base["summary"]:
            ids = {row["picks"][minutes]["fixed"][0] for row in self.base["days"]}
            self.assertEqual(len(ids), 1)

    def test_export_is_a_schedule_not_an_answer_key(self):
        with self.assertRaises(ValueError):
            export(self.base, StringIO(), "oracle", 60)
        with self.assertRaises(ValueError):
            export(self.base, StringIO(), "ridge", 45)
        for m in METHODS:
            out = StringIO()
            export(self.base, out, m, 60)
            rows = list(csv.DictReader(StringIO(out.getvalue())))
            self.assertEqual(len(rows), TEST)
            self.assertEqual(set(rows[0]), {"service_date", "local_start", "local_end", "method"})
            self.assertTrue(all(r["method"] == m for r in rows))
