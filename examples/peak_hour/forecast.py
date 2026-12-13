"""Next-observed-day forecast. Fit only on the prefix. Predict one day at a time."""
from dataclasses import dataclass
import argparse
import csv
import json
from pathlib import Path

import numpy as np

from source import HERE, load_data, clock, DIGEST

TEST = 40
METHODS = ("fixed", "weekday", "median4", "ridge")
LENGTHS = (1, 2, 3)


def recent(days, date):
    if not days or days[-1] >= date:
        raise ValueError("Only completed days are allowed")
    return [i for i, d in enumerate(days) if d.weekday() == date.weekday()][-4:]


def features(days, counts, date):
    """One feature row per half-hour. No realized volume from the target day."""
    ids = recent(days, date)
    if len(days) != len(counts) or len(ids) != 4:
        raise ValueError("Incomplete history")
    week = counts[ids]
    median = np.median(week, axis=0)
    five = counts[-5:].mean(axis=0)
    calendar = [int(date.weekday() == k) for k in range(5)]
    calendar += [int(date.day <= 3), int(date.day >= 28), (date - days[-1]).days]
    signals = [*calendar, counts[-1].sum(), five.sum(), median.sum()]
    x = np.column_stack((np.eye(28), np.tile(signals, (28, 1)),
                         counts[-1], five, week[-1], median, week.mean(axis=0),
                         week.std(axis=0), five - counts[-10:-5].mean(axis=0)))
    return x, median


@dataclass
class Model:
    fixed: np.ndarray
    by_weekday: np.ndarray
    center: np.ndarray
    scale: np.ndarray
    intercept: float
    weights: np.ndarray

    def predict(self, days, counts, date):
        x, median = features(days, counts, date)
        estimate = self.intercept + ((x - self.center) / self.scale) @ self.weights
        profiles = (self.fixed, self.by_weekday[date.weekday()], median, estimate)
        return {name: np.maximum(0, np.round(p, 3)) for name, p in zip(METHODS, profiles)}


def fit(days, counts):
    if len(days) != len(counts) or len(days) < 30:
        raise ValueError("Too little training history")
    xx, yy = [], []
    for i, day in enumerate(days):
        if i and len(recent(days[:i], day)) == 4:
            xx.append(features(days[:i], counts[:i], day)[0])
            yy.append(counts[i])
    x, y = np.vstack(xx), np.concatenate(yy)
    center, scale = x.mean(axis=0), x.std(axis=0)
    scale[scale < 1e-10] = 1
    z = (x - center) / scale
    # Fixed L2 penalty. No hyperparameter search on the test period.
    weights = np.linalg.solve(z.T @ z + 100 * np.eye(z.shape[1]), z.T @ (y - y.mean()))
    weekday = np.array([d.weekday() for d in days])
    means = np.array([counts[weekday == k].mean(axis=0) for k in range(5)])
    return Model(counts.mean(axis=0), means, center, scale, float(y.mean()), weights)


def best(profile, width):
    if width not in LENGTHS or len(profile) != 28:
        raise ValueError("Use 28 observations and 1, 2 or 3 consecutive intervals")
    # Integer thousandths avoid platform-dependent rounding of equal sums.
    units = np.rint(np.asarray(profile) * 1000).astype(np.int64)
    totals = np.convolve(units, np.ones(width, dtype=int), mode="valid")
    return int(np.argmax(totals))


def decision(actual, profile, width):
    start = best(profile, width)
    return [start, int(sum(actual[start:start+width]))]


def replay(days, counts):
    if len(days) != len(counts) or days != sorted(set(days)):
        raise ValueError("Dates must be unique, sorted and aligned")
    cut = len(days) - TEST
    model = fit(days[:cut], counts[:cut])
    records = []
    errors = {m: [] for m in METHODS}
    for i in range(cut, len(days)):
        profiles = model.predict(days[:i], counts[:i], days[i])
        observed = counts[i]
        for m in METHODS:
            errors[m].extend(abs(observed - profiles[m]))
        profiles["oracle"] = observed
        records.append(dict(date=days[i].isoformat(), actual=observed.tolist(),
                            picks={str(w * 30): {m: decision(observed, p, w)
                                   for m, p in profiles.items()} for w in LENGTHS}))
    return {"source_sha256": DIGEST, "train_days": cut, "train_end": days[cut-1].isoformat(),
            "mae": {m: round(float(np.mean(e)), 2) for m, e in errors.items()},
            "summary": summarise(records), "days": records}


def summarise(records):
    output = {}
    for minutes in ("30", "60", "90"):
        tables = [r["picks"][minutes] for r in records]
        output[minutes] = {}
        for m in (*METHODS, "oracle"):
            deltas = [t[m][1] - t["weekday"][1] for t in tables]
            output[minutes][m] = dict(
                calls=sum(t[m][1] for t in tables), delta=sum(deltas),
                different=sum(t[m][0] != t["weekday"][0] for t in tables),
                wins=sum(d > 0 for d in deltas), losses=sum(d < 0 for d in deltas),
                ties=deltas.count(0))
    return output


def export(report, handle, method, minutes):
    """Portable schedule for a planning system. No actuals or hindsight selections."""
    if method not in METHODS or minutes not in (30, 60, 90):
        raise ValueError("Invalid production method or duration")
    writer = csv.writer(handle, lineterminator="\n")
    writer.writerow(["service_date", "local_start", "local_end", "method"])
    for row in report["days"]:
        i = row["picks"][str(minutes)][method][0]
        writer.writerow([row["date"], clock(i), clock(i + minutes // 30), method])


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--csv", type=Path)
    cli.add_argument("--method", choices=METHODS, default="weekday")
    cli.add_argument("--minutes", type=int, choices=(30, 60, 90), default=60)
    args = cli.parse_args()
    output = replay(*load_data())
    ref = HERE / "results.json"
    if args.save:
        ref.write_text(json.dumps(output, ensure_ascii=False, separators=(",", ":"))+"\n",
                       encoding="utf-8")
    elif output != json.loads(ref.read_text(encoding="utf-8")):
        raise RuntimeError("Published decisions differ")
    if args.csv:
        with args.csv.open("x", encoding="utf-8", newline="") as out:
            export(output, out, args.method, args.minutes)
    print("REPORT", output["mae"])
    for k, v in output["summary"]["60"].items():
        print("SUMMARY", k, v)
