import unittest
from dataclasses import replace
from datetime import datetime, timedelta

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
