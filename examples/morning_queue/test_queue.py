import unittest
from dataclasses import replace
from datetime import datetime, timedelta

from evaluate import continuous, rank, split, summarize
from queue_data import DAY, Event, review_time, target, to_snapshot


class SnapshotTests(unittest.TestCase):
    def setUp(self):
        self.cut = datetime(2016, 3, 10, 8)
        opened = self.cut - timedelta(hours=5)
        self.open = Event(opened, opened, 0, "new", True, "3", "team", "cat", "phone", 0)
        self.end = replace(self.open, state="resolved", at=self.cut + DAY, version=1)

    def test_opening_boundary(self):
        self.assertEqual(review_time(self.cut), self.cut)
        self.assertEqual(review_time(self.cut + timedelta(minutes=1)), self.cut + DAY)

    def test_future_updates_do_not_change_model_inputs(self):
        self.assertEqual(to_snapshot([self.open], self.cut),
                         to_snapshot([self.end, self.open], self.cut))
        self.assertEqual(target([self.open], self.cut), 1)
        self.assertEqual(target([self.open, self.end], self.cut), 0)

    def test_last_minute_of_follow_up(self):
        later = replace(self.end, at=self.end.at + timedelta(minutes=1))
        self.assertEqual(target([self.open, later], self.cut), 1)

    def test_already_resolved(self):
        self.assertIsNone(to_snapshot([self.open, replace(self.end, at=self.cut)], self.cut)[0])

    def test_priority_and_wait_states(self):
        for row in [replace(self.open, priority="1"), replace(self.open, priority="2"),
                    replace(self.open, active=False), replace(self.open, state="awaiting user info")]:
            self.assertIsNone(to_snapshot([row], self.cut)[0])

    def test_version_breaks_ties(self):
        new = replace(self.open, version=3, group="other")
        self.assertEqual(to_snapshot([new, self.open], self.cut)[0]["group"], "other")

    def test_delayed_first_record(self):
        self.assertEqual(to_snapshot([self.end], self.cut)[1], "not_visible")

    def test_cutoff_data_contract(self):
        x, _ = to_snapshot([self.open], self.cut)
        self.assertEqual(set(x), {"age", "idle", "transfers", "updates", "state",
                                  "category", "group", "channel", "weekday"})
        self.assertEqual(x["idle"], 5)

class DecisionTests(unittest.TestCase):
    def test_longest_span_uses_the_calendar(self):
        dates = [datetime(2020, 3, n, 8) for n in (1, 2, 5, 6, 7, 9)]
        self.assertEqual(continuous(dates), dates[2:5])

    def test_forward_split_with_complete_labels(self):
        dates = [datetime(2020, 3, n, 8) for n in range(1, 11)]
        train, test = split(dates)
        self.assertEqual(len(train), 7)
        self.assertEqual(train[-1] + DAY, test[0])

    def test_priorities_are_distinct(self):
        rows = [dict(age=8, transfers=1), dict(age=3, transfers=3), dict(age=1, transfers=0)]
        result = rank(rows, [0.1, 0.2, 0.9])
        self.assertEqual([o[0] for o in result.values()], [0, 1, 2])

    def test_every_ticket_fits(self):
        days = [dict(n=2, pending=1, oldest="10", transfers="01", model="10")]
        summary = summarize(days, 10)
        self.assertEqual(set(summary["hits"].values()), {1})
        self.assertEqual(summary["reviewed"], 2)

    def test_no_carry_over_between_days(self):
        days = [dict(n=1, pending=1, oldest="1", transfers="1", model="1"),
                dict(n=4, pending=2, oldest="0011", transfers="1001", model="1100")]
        result = summarize(days, 2)
        self.assertEqual(result["reviewed"], 3)
        self.assertEqual(result["hits"], {"oldest": 1, "transfers": 2, "model": 3})

    def test_bad_capacities(self):
        for k in (0, 31):
            with self.assertRaises(ValueError):
                summarize([], k)

    def test_score_length(self):
        with self.assertRaises(ValueError):
            rank([dict(age=1, transfers=0)], [])
