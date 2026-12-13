from datetime import date, timedelta
from unittest import TestCase

import numpy as np

from capacity.replay import capacity, choose, outcomes, prepare, trace


class QueueTests(TestCase):
    def test_idle_capacity_expires_and_excess_waits(self):
        demand = [0, 130, 70] + [0] * 25
        self.assertEqual(trace(demand, [100] * 28)[:3], [0, 30, 0])

    def test_one_hour_includes_exactly_two_buckets(self):
        self.assertEqual(trace([160] * 28, [100] * 28, 26)[-3:], [1560, 1560, 1560])
        self.assertEqual(trace([160] * 28, [100] * 28, 0)[:3], [0, 0, 60])

    def test_capacity_rounds_half_up(self):
        self.assertEqual(capacity(np.array([[0, 1], [1, 2]]), 100), [1, 2])

    def test_policy_can_move_support_away_from_a_busy_but_covered_hour(self):
        demand = [20, 20, 0, 100, 100] + [0] * 23
        slots = [0, 0, 50] + [110] * 25
        self.assertEqual(choose(demand, slots), [3, 0])

    def test_tied_areas_use_peak_then_first_start(self):
        self.assertEqual(choose([0, 7, 7, 7] + [0] * 24, [100] * 28), [1, 1])

    def test_no_negative_counts_or_partial_slots(self):
        for start in [-1, 27, 0.5]:
            with self.assertRaises(ValueError):
                trace([0] * 28, [1] * 28, start)
        with self.assertRaises(ValueError):
            trace([-1] * 28, [1] * 28)
        with self.assertRaises(ValueError):
            trace([1] * 27, [1] * 28)

    def test_summary_is_paired_against_peak(self):
        data = {"extra": 60, "capacity": {"100": [100] * 28}, "days": [
            {"calls": [200] * 28, "starts": {"100": [None, 26, 0, 26, 0]}},
            {"calls": [0] * 28, "starts": {"100": [None, 3, 4, 3, 4]}}]}
        result = outcomes(data, "100")
        q = result["ridge_queue"]
        self.assertEqual((q["better"], q["worse"], q["tie"]), (1, 0, 1))
        self.assertEqual(q["closing"], 2680)
        self.assertLess(q["area"], result["ridge_peak"]["area"])

    def test_future_and_same_day_demand_never_choose_their_own_slots(self):
        dates = [date(2023, 1, 2) + timedelta(days=i) for i in range(150)]
        dates = [d for d in dates if d.weekday() < 5]
        counts = np.random.default_rng(42).integers(50, 180, size=(len(dates), 28))
        original = prepare(dates, counts)
        counts[-5:] += 500
        changed = prepare(dates, counts)
        self.assertEqual(original["capacity"], changed["capacity"])
        self.assertEqual(original["days"][:-5], changed["days"][:-5])
        self.assertEqual(original["days"][-5]["starts"], changed["days"][-5]["starts"])
        self.assertNotEqual(original["days"][-5]["calls"], changed["days"][-5]["calls"])
