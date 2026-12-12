"""Paired error audit on the recorded run. No model server required."""
import json
from evaluate import ROOT, THRESHOLD, measure, summary


def report():
    record = json.loads((ROOT / "record.json").read_text())
    rows = measure(replay=record["predictions"])
    if summary(rows) != record["metrics"]:
        raise ValueError("Replayed metrics changed")
    print("| Ticket | Language | Expected | Qwen | Hybrid | ML score |")
    print("| --- | --- | --- | --- | --- | ---: |")
    for row in rows:
        hybrid = row["ml"] if row["score"] >= THRESHOLD else row["qwen"]
        if row["gold"] == row["qwen"] == hybrid:
            continue
        print(f"| {row['id']} | {row['lang']} | {row['gold']} | {row['qwen']} | "
              f"{hybrid} | {row['score']:.4f} |")
    print("\n| ML cutoff | ES model calls | EN model calls | Correct out of 60 |")
    print("| ---: | ---: | ---: | ---: |")
    for cutoff in (0.50, 0.65, 0.75, THRESHOLD, 0.85, 0.90, 0.95):
        calls = {lang: sum(r["score"] < cutoff and r["lang"] == lang for r in rows)
                 for lang in ("es", "en")}
        score = sum((r["ml"] if r["score"] >= cutoff else r["qwen"]) == r["gold"] for r in rows)
        print(f"| {cutoff:.2f} | {calls['es']} | {calls['en']} | {score} |")


if __name__ == "__main__":
    report()
