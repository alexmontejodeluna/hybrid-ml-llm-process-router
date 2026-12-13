"""Round-trip the actual export, then exercise the local approval boundary."""
import csv
from io import StringIO
import json
import sqlite3
from unittest import TestCase

from forecast import export
from review import REPORT, decide, initialize, stage

DATA = json.loads(REPORT.read_text(encoding="utf-8"))


def feed(method="ridge", minutes=60):
    stream = StringIO()
    export(DATA, stream, method, minutes)
    stream.seek(0)
    return stream


class ReviewTests(TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        initialize(self.db, 60)

    def plan(self):
        return self.db.execute("SELECT * FROM schedule ORDER BY day").fetchall()

    def first(self):
        return self.db.execute(
            "SELECT token,day FROM changes ORDER BY day LIMIT 1").fetchone()

    def test_stage_and_retry_do_not_edit_the_plan(self):
        before = self.plan()
        self.assertEqual(stage(self.db, feed()), dict(unchanged=24, created=16, known=0))
        self.assertEqual(stage(self.db, feed()), dict(unchanged=24, created=0, known=16))
        self.assertEqual(self.plan(), before)

    def test_all_three_durations(self):
        for minutes, expected in [(30, 23), (60, 16), (90, 19)]:
            db = sqlite3.connect(":memory:")
            self.addCleanup(db.close)
            initialize(db, minutes)
            self.assertEqual(stage(db, feed(minutes=minutes), minutes)["created"], expected)

    def test_malformed_or_enriched_csv_is_not_staged(self):
        raw = list(csv.reader(feed()))
        for defect in ("extra", "missing", "duplicate", "time", "method", "oracle"):
            with self.subTest(defect=defect):
                rows = [r[:] for r in raw]
                if defect == "extra":
                    for row in rows:
                        row.append("extra")
                if defect == "missing":
                    rows.pop()
                if defect == "duplicate":
                    rows[-1] = rows[1]
                if defect == "time":
                    rows[-1][2] = "22:00"
                if defect == "method":
                    rows[-1][-1] = "weekday"
                if defect == "oracle":
                    for row in rows[1:]:
                        row[-1] = "oracle"
                stream = StringIO()
                csv.writer(stream).writerows(rows)
                stream.seek(0)
                with self.assertRaises(ValueError):
                    stage(self.db, stream)
                self.assertIsNone(self.first())

    def test_partial_plan_rolls_back_all_proposals(self):
        with self.db:
            self.db.execute("DELETE FROM schedule WHERE day=(SELECT MAX(day) FROM schedule)")
        with self.assertRaises(ValueError):
            stage(self.db, feed())
        self.assertIsNone(self.first())

    def test_reject_survives_replay(self):
        before = self.plan()
        stage(self.db, feed())
        token, _ = self.first()
        self.assertEqual(decide(self.db, token, False), "rejected")
        self.assertEqual(stage(self.db, feed())["created"], 0)
        self.assertEqual(decide(self.db, token, True), "rejected")
        self.assertEqual(self.plan(), before)

    def test_approval_is_single_use_and_initialization_preserves_edits(self):
        before = self.plan()
        stage(self.db, feed())
        token, day = self.first()
        for _ in range(2):
            self.assertEqual(decide(self.db, token, True), "approved")
        initialize(self.db, 60)
        changed = [b for a, b in zip(before, self.plan()) if a != b]
        self.assertEqual(changed, [(day, "10:30", "11:30", 60, 2)])
        self.assertEqual(stage(self.db, feed()), dict(unchanged=25, created=0, known=15))
        with self.assertRaises(ValueError):
            initialize(self.db, 30)

    def test_same_time_but_newer_revision_requires_new_review(self):
        stage(self.db, feed())
        token, day = self.first()
        with self.db:
            self.db.execute("UPDATE schedule SET version=version+1 WHERE day=?", (day,))
        before = self.plan()
        self.assertEqual(decide(self.db, token, True), "stale")
        self.assertEqual(before, self.plan())
        self.assertEqual(stage(self.db, feed())["created"], 1)

    def test_another_approval_invalidates_competing_suggestion(self):
        stage(self.db, feed())
        stage(self.db, feed("median4"))
        one, two = self.db.execute("""SELECT a.token,b.token FROM changes a JOIN changes b
            ON a.day=b.day WHERE a.method='ridge' AND b.method='median4' LIMIT 1""").fetchone()
        self.assertEqual(decide(self.db, one, True), "approved")
        after = self.plan()
        self.assertEqual(decide(self.db, two, True), "stale")
        self.assertEqual(after, self.plan())

    def test_no_write_on_unknown_id(self):
        before = self.plan()
        with self.assertRaises(ValueError):
            decide(self.db, "missing", True)
        self.assertEqual(before, self.plan())
