"""Measure paired trade-offs and what forgetting to attach a forward would cost."""
from experiment import replay, summarize


def sensitivity(scored, missed):
    """Expected counts, not a random draw. Assume equal omission probability per forward."""
    if not 0 <= missed <= 1:
        raise ValueError("Expected a probability")
    expected = {"correct": 0.0, "wrong": 0.0, "review": 0.0, "previous": 0.0}
    for r in scored:
        prob = (1 - missed) if r["attach"] else 0
        expected["previous"] += prob
        for mode, weight in (("full", prob), ("latest", 1 - prob)):
            outcome = ("correct" if r[mode] == r["gold"] else
                       "review" if r[mode] == "review" else "wrong")
            expected[outcome] += weight
    return {name: round(total, 4) for name, total in expected.items()}


def contrast(scored, forward):
    group = [r for r in scored if r["attach"] == forward]
    return {
        "helped": [r["id"] for r in group if r["latest"] != r["gold"] == r["full"]],
        "hurt": [r["id"] for r in group if r["full"] != r["gold"] == r["latest"]],
        "changed": [r["id"] for r in group if r["full"] != r["latest"]],
    }


if __name__ == "__main__":
    rows = replay()
    stats = summarize(rows)
    for endpoint, key in [(0, "selected"), (1, "latest")]:
        if sensitivity(rows, endpoint) != stats[key]["all"]:
            raise ValueError("Inconsistent endpoints")
    for p in (0, .05, .1, .25, 1):
        print("OMITTED", p, sensitivity(rows, p))
    for mode in (False, True):
        for kind, ids in contrast(rows, mode).items():
            print("FORWARD" if mode else "DIRECT", kind, len(ids), ids[:8])
