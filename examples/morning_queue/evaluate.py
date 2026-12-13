"""Chronological decision replay. Published daily summaries contain no ticket IDs."""
from itertools import groupby
from math import log1p
import json

from queue_data import DAY, HERE, build, download

SHA256 = "fd184bbfd62329cfe093e99da2ea7071905f2ead91900b448eb2635870821bef"
RULES = ("oldest", "transfers", "model")
LIMIT = 30


def continuous(days):
    # Longest uninterrupted span, chosen from queue sizes alone, before fitting.
    spans = groupby(enumerate(sorted(days)), lambda p: p[1].toordinal() - p[0])
    return max(([d for _, d in span] for _, span in spans), key=len)


def split(days):
    days = sorted(days)
    first_test = len(days) * 7 // 10
    train, test = days[:first_test], days[first_test:]
    if not train or not test or train[-1] + DAY > test[0]:
        raise ValueError("Check label availability at the split")
    return train, test


def features(x):
    return {**x, "age": x["age"] / 24, "idle": x["idle"] / 24,
            "updates": log1p(x["updates"]), "transfers": log1p(x["transfers"])}


def fit(samples):
    from sklearn.feature_extraction import DictVectorizer
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline

    model = make_pipeline(DictVectorizer(), LogisticRegression(
        C=1, solver="liblinear", max_iter=500, random_state=17))
    model.fit([features(x) for x, _ in samples], [y for _, y in samples])
    return model


def rank(rows, scores):
    """Stable ties use the order of the input. No outcomes are passed in."""
    if len(rows) != len(scores):
        raise ValueError("Each ticket needs a score")
    def key(i, rule):
        age = rows[i]["age"]
        if rule == "model":
            return scores[i], age
        if rule == "transfers":
            return rows[i]["transfers"], age
        return age,
    return {r: sorted(range(len(rows)), key=lambda i: key(i, r), reverse=True) for r in RULES}


def summarize(days, k):
    if not 1 <= k <= LIMIT:
        raise ValueError("Out of range")
    hits = {r: sum(d[r][:k].count("1") for d in days) for r in RULES}
    diffs = [d["model"][:k].count("1") - d["oldest"][:k].count("1") for d in days]
    return dict(days=len(days), constrained_days=sum(d["n"] > k for d in days),
                tickets=sum(d["n"] for d in days), reviewed=sum(min(k, d["n"]) for d in days),
                pending=sum(d["pending"] for d in days), hits=hits,
                vs_oldest=dict(better=sum(z > 0 for z in diffs), tied=diffs.count(0),
                               worse=sum(z < 0 for z in diffs)))


def replay(batches, dates):
    train, test = split(dates)
    samples = [item for cut in train for item in batches[cut]]
    model = fit(samples)
    daily = []
    for cut in test:
        x, y = zip(*batches[cut])
        scores = model.decision_function([features(row) for row in x])
        orders = rank(x, scores)
        row = dict(day=str(cut.date()), n=len(x), pending=sum(y))
        for rule, order in orders.items():
            row[rule] = "".join(str(y[i]) for i in order[:LIMIT])
        daily.append(row)
    report = dict(train_first=str(train[0].date()), train_last=str(train[-1].date()),
                  train_days=len(train), train_n=len(samples), test_first=daily[0]["day"],
                  test_last=daily[-1]["day"], primary=summarize(daily, 10))
    return dict(report=report, daily=daily)


def validate(result):
    for key in ("full", "continuous"):
        section = result[key]
        for d in section["daily"]:
            for name in RULES:
                seq = d[name]
                assert set(seq) <= {"1", "0"} and len(seq) == min(d["n"], LIMIT)
                assert seq.count("1") <= d["pending"] <= d["n"] - seq.count("0")
        assert summarize(section["daily"], 10) == section["report"]["primary"]


def main():
    batches, audit = build(download())
    if audit["sha256"] != SHA256:
        raise ValueError("Source changed. Inspect the new log before rerunning.")
    result = {"source_sha256": SHA256, "full": replay(batches, batches),
              "continuous": replay(batches, continuous(batches))}
    validate(result)
    print("SOURCE", json.dumps(audit, sort_keys=True))
    for label in ("full", "continuous"):
        section = result[label]
        print("REPORT", label, json.dumps(section["report"], sort_keys=True))
        for day in section["daily"]:
            print("DAY", label, json.dumps(day, sort_keys=True))
        for k in (3, 5, 10, 15, 20, 25, 30):
            print("BUDGET", label, k, json.dumps(summarize(section["daily"], k)))
    reference = HERE / "results.json"
    if reference.is_file():
        saved = json.loads(reference.read_text(encoding="utf-8"))
        if result != saved:
            raise ValueError("Fresh replay differs from saved results")
        print("CHECK All daily results match the reference")


if __name__ == "__main__":
    main()
