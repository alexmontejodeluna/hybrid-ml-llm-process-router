"""Pair two objectives on identical demand profiles and a fixed one-hour budget."""
import argparse
import json
from pathlib import Path

from forecast import TEST, fit
from source import DIGEST, HERE, load_data

FOLDER = Path(__file__).resolve().parent
SCENARIOS = (95, 100, 105)
EXTRA = 60
POLICIES = ("none", "weekly_peak", "weekly_queue", "ridge_peak", "ridge_queue")


def capacity(training, percent):
    """Integer half-up rounding, derived only from the training period."""
    if percent not in SCENARIOS or not len(training):
        raise ValueError("Invalid capacity scenario")
    denominator = 100 * len(training)
    return [(int(total) * percent + denominator // 2) // denominator
            for total in training.sum(axis=0)]


def trace(volume, available, start=None, extra=EXTRA):
    """A snapshot after each bucket. No carry-over of unused capacity."""
    if (len(volume) != 28 or len(available) != 28 or extra < 0
            or (start is not None and (type(start) is not int or not 0 <= start <= 26))):
        raise ValueError("Expected 28 buckets and a valid one-hour slot")
    queue = 0
    history = []
    for i, (count, slots) in enumerate(zip(volume, available)):
        if count < 0 or slots < 0:
            raise ValueError("Negative demand or capacity")
        bonus = extra if start is not None and start <= i < start + 2 else 0
        queue = max(0, queue + count - slots - bonus)
        history.append(queue)
    return history


def choose(profile, slots):
    """No observed demand input. Match the original model's 0.001 precision."""
    units = [round(float(v) * 1000) for v in profile]
    supply = [v * 1000 for v in slots]
    scores = []
    for i in range(27):
        pending = trace(units, supply, i, EXTRA * 1000)
        scores.append((sum(pending), -sum(units[i:i + 2]), i))
    return [min(scores, key=lambda x: x[1:])[2], min(scores)[2]]


def prepare(days, counts):
    if len(days) != len(counts) or days != sorted(set(days)) or len(days) <= TEST:
        raise ValueError("Need dated history")
    cut = len(days) - TEST
    model = fit(days[:cut], counts[:cut])
    supply = {str(p): capacity(counts[:cut], p) for p in SCENARIOS}
    records = []
    for i in range(cut, len(days)):
        profiles = model.predict(days[:i], counts[:i], days[i])
        slots = {k: [None, *choose(profiles["weekday"], c), *choose(profiles["ridge"], c)]
                 for k, c in supply.items()}
        records.append(dict(day=days[i].isoformat(), starts=slots, calls=counts[i].tolist()))
    return dict(extra=EXTRA, capacity=supply, policies=list(POLICIES), days=records)


def outcomes(data, key):
    """Sum queue snapshots, including the final one. Lower is better."""
    groups = {p: [] for p in POLICIES}
    closing = {p: 0 for p in POLICIES}
    for day in data["days"]:
        for p, start in zip(POLICIES, day["starts"][key], strict=True):
            line = trace(day["calls"], data["capacity"][key], start, data["extra"])
            groups[p].append(sum(line))
            closing[p] += line[-1]
    result = {}
    for p, totals in groups.items():
        reference = groups["ridge_peak"]
        result[p] = dict(area=sum(totals), closing=closing[p],
                         better=sum(a < b for a, b in zip(totals, reference)),
                         tie=sum(a == b for a, b in zip(totals, reference)),
                         worse=sum(a > b for a, b in zip(totals, reference)))
    return result


def reproduce():
    data = prepare(*load_data())
    original = json.loads((HERE / "results.json").read_text(encoding="utf-8"))
    if original["source_sha256"] != DIGEST:
        raise ValueError("Different source")
    for d, old in zip(data["days"], original["days"], strict=True):
        if (d["day"], d["calls"]) != (old["date"], old["actual"]):
            raise ValueError("Original day mismatch")
        for starts in d["starts"].values():
            if starts[1::2] != [old["picks"]["60"][m][0] for m in ("weekday", "ridge")]:
                raise ValueError("Peak decisions changed")
    data["summary"] = {k: outcomes(data, k) for k in data["capacity"]}
    return data


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--build", action="store_true", help="Regenerate the static replay")
    args = parser.parse_args()
    data = reproduce()
    raw = json.dumps(data, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    template = (FOLDER / "view.html.in").read_text(encoding="utf-8")
    if template.count("__REPORT__") != 1:
        raise ValueError("Expected exactly one placeholder")
    page = template.replace("__REPORT__", raw)
    target = FOLDER / "index.html"
    if args.build:
        target.write_text(page, encoding="utf-8")
    elif target.read_text(encoding="utf-8") != page:
        raise ValueError("Replay diverges from the published dashboard")
    for key, scores in data["summary"].items():
        print("BACKLOG", key, scores["ridge_peak"], scores["ridge_queue"])


if __name__ == "__main__":
    main()
