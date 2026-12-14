"""Independent delayed-feed reconstruction by Alejandro Montejo de Luna."""
import csv
from datetime import date
import json
import math
from pathlib import Path
import subprocess
import unittest

import numpy as np


ROOT = Path(__file__).resolve().parent
GAPS = (0, 1, 2, 7)
METHODS = ("serve_fill", "train_fill", "shift")


def read(name):
    with (ROOT / name).open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


# Get outcomes from the hourly roll-up. Only calendar flags come from day.csv.
HOURS = read("data/from_hours.csv")
HOLIDAYS = {r["dteday"]: int(r["holiday"]) for r in read("data/day.csv")}
DATES = [date.fromisoformat(r["date"]) for r in HOURS]
COUNTS = np.array([int(r["total"]) for r in HOURS])
WORK = [int(d.weekday() < 5 and not HOLIDAYS[d.isoformat()]) for d in DATES]
FIRST = DATES.index(date(2011, 9, 1))
JAN = DATES.index(date(2012, 1, 1))
JUL = DATES.index(date(2012, 7, 1))


def vector(day, missing, shift):
    offsets = np.arange(28, 0, -1)
    if shift:
        offsets += missing
    else:
        offsets[offsets <= missing] += 7
    values = COUNTS[day - offsets] / 1000
    d = DATES[day]
    theta = 2 * math.pi * (d - date(1970, 1, 1)).days / 365.25
    return [1, np.mean(values[-7:]), np.mean(values), values[-1], values[-7],
            math.cos(theta), math.sin(theta), HOLIDAYS[d.isoformat()],
            *(int(d.weekday() == k) for k in range(6))]


def independent(gap, method):
    shift = method == "shift"
    start = 28 + gap
    serving = np.array([vector(i, gap, shift) for i in range(start, len(DATES))])
    training = serving if method != "serve_fill" else np.array(
        [vector(i, 0, False) for i in range(start, len(DATES))])
    penalty = np.eye(serving.shape[1])[1:]
    points, upper = {}, {}
    for i in range(FIRST, len(DATES)):
        if DATES[i].day == 1:
            stop = i - gap
            x = np.vstack((training[:stop-start], penalty))
            y = np.r_[COUNTS[start:stop], np.zeros(len(penalty))]
            weights = np.linalg.lstsq(x, y, rcond=None)[0]
        points[i] = max(1, math.floor(serving[i-start] @ weights + 0.5))
        if i >= JAN:
            errors = sorted(COUNTS[j] - points[j] for j in range(i - gap - 90, i - gap))
            upper[i] = max(0, points[i] + errors[85])
    return points, upper


class LateFeedTests(unittest.TestCase):
    def test_node_and_cli(self):
        for command in (["node", "--test", "late/late.test.cjs"],
                        ["node", "late/experiment.cjs", "--check"]):
            subprocess.run(command, cwd=ROOT, timeout=90, check=True)

    def verify_scores(self, result, span, points, upper):
        def near(obs, expected):
            self.assertLessEqual(abs(obs - expected), 0.005001)
        near(result["mae"], sum(abs(points[i]-COUNTS[i]) for i in span) / len(span))
        passed = True
        for group, flag in (("all", None), ("working", 1), ("off", 0)):
            values = [upper[i]-COUNTS[i] for i in span if flag is None or WORK[i] == flag]
            n, missed = len(values), sum(v < 0 for v in values)
            spare = sum(max(v, 0) for v in values)
            short = sum(max(-v, 0) for v in values)
            g = result[group]
            self.assertEqual((g["days"], g["misses"]), (n, missed))
            near(g["coverage"], 100 * (n-missed) / n)
            near(g["meanSpare"], spare / n)
            near(g["meanShort"], short / n)
            near(g["pinball90"], (spare + 9 * short) / (10*n))
            if flag is not None:
                passed &= (n >= 20 and missed * 10 <= n)
        self.assertEqual(result["action"], "PASS" if passed else "REVIEW")

    def test_all_forecasts_from_hourly_counts(self):
        metrics = json.loads((ROOT / "late/metrics.json").read_text(encoding="utf-8"))
        issued = read("late/issued.csv")
        self.assertEqual(len(metrics), 12)
        self.assertEqual(len(issued), 2208)
        self.assertEqual(WORK, [int(r["work"]) for r in HOURS])
        for gap in GAPS:
            choices = []
            for method in METHODS:
                with self.subTest(gap=gap, method=method):
                    rows = [r for r in issued if int(r["gap"]) == gap and r["method"] == method]
                    self.assertEqual(len(rows), 184)
                    s, = [r for r in metrics if r["gap"] == gap and r["method"] == method]
                    points, upper = independent(gap, method)
                    self.assertEqual(s["cutoff"], DATES[JUL-1-gap].isoformat())
                    self.verify_scores(s["validation"], range(JAN, JUL-gap), points, upper)
                    self.verify_scores(s["julDec"], range(JUL, len(DATES)), points, upper)
                    if s["validation"]["action"] == "PASS":
                        choices.append((s["validation"]["all"]["meanSpare"], method))
                    for i, row in enumerate(rows, JUL):
                        self.assertEqual(row["date"], DATES[i].isoformat())
                        self.assertEqual(row["knownThrough"], DATES[i-1-gap].isoformat())
                        self.assertEqual(row["trainedThrough"], DATES[i-DATES[i].day-gap].isoformat())
                        self.assertEqual(row["calibrationFrom"], DATES[i-90-gap].isoformat())
                        self.assertEqual(int(row["work"]), WORK[i])
                        self.assertEqual(row["holiday"], str(bool(HOLIDAYS[row["date"]])).lower())
                        self.assertEqual(int(row["actual"]), COUNTS[i])
                        self.assertEqual(int(row["point"]), points[i])
                        self.assertEqual(int(row["limit"]), upper[i])
            expected = min(choices, key=lambda x: x[0])[1]
            self.assertEqual([r["method"] for r in metrics if r["gap"] == gap and r["selected"]],
                             [expected])
