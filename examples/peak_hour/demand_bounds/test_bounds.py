"""Independent numerical and integration checks. Alejandro Montejo de Luna."""
import csv
from datetime import date
import json
import math
from pathlib import Path
import subprocess
import unittest

import numpy as np

HERE = Path(__file__).resolve().parent


def read(filename):
    with (HERE / filename).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


class TestBounds(unittest.TestCase):
    def test_node(self):
        for command in (["node", "--test", "bounds.test.cjs"], ["node", "run.cjs"]):
            subprocess.run(command, cwd=HERE, check=True, timeout=60)

    def test_independent_daily_limits(self):
        # A separate SVD least-squares fit, with no forecast or residual imported from JS.
        days = read("data/day.csv")
        published = read("results/daily.csv")
        counts = np.array([int(r["cnt"]) for r in days])
        design, residuals = [], []
        for i in range(28, len(days)):
            d = date.fromisoformat(days[i]["dteday"])
            theta = 2 * math.pi * (d - date(1970, 1, 1)).days / 365.25
            features = [1, counts[i-7:i].mean()/1000, counts[i-28:i].mean()/1000,
                        counts[i-1]/1000, counts[i-7]/1000, math.cos(theta),
                        math.sin(theta), int(days[i]["holiday"])]
            features += [int(d.isoweekday() == k) for k in range(1, 7)]
            if d >= date(2011, 9, 1):
                if d.day == 1:
                    penalty = np.eye(len(features))[1:]
                    coef = np.linalg.lstsq(np.vstack((design, penalty)),
                                          np.r_[counts[28:i], np.zeros(len(penalty))],
                                          rcond=None)[0]
                p = max(1, math.floor(np.dot(coef, features) + .5))
                if d.year == 2012:
                    row = published[i-365]
                    self.assertEqual(row["date"], d.isoformat())
                    self.assertEqual(int(row["actual"]), counts[i])
                    self.assertEqual(int(row["point"]), p)
                    errors = sorted(residuals[-90:])
                    self.assertEqual(int(row["pooled"]), max(0, p + errors[81]))
                    if d.month >= 7:
                        self.assertEqual(int(row["chosen"]), max(0, p + errors[85]))
                residuals.append(counts[i]-p)
            design.append(features)
        self.assertEqual(len(published), 366)

    def test_exit_codes_and_privacy(self):
        dates = read("data/day.csv")
        holidays = {r["dteday"]: bool(int(r["holiday"])) for r in dates}
        rows = read("results/daily.csv")[182:]
        for key, status in [("chosen", 0), ("pooled", 2), ("byDay", 2), ("invalid", 1)]:
            payload = {"from": rows[0]["date"], "through": rows[-1]["date"],
                       "days": [dict(date=r["date"], holiday=holidays[r["date"]],
                                     actual=int(r["actual"]), limit=int(r.get(key, -1)),
                                     note="SYNTHETIC_MARKER") for r in rows]}
            cp = subprocess.run(["node", "gate.cjs"], cwd=HERE, text=True, capture_output=True,
                                input=json.dumps(payload), timeout=15)
            self.assertEqual(cp.returncode, status)
            self.assertNotIn("SYNTHETIC_MARKER", cp.stdout + cp.stderr)
            self.assertEqual(json.loads(cp.stdout)["action"], ["PASS", "INVALID", "REVIEW"][status])
