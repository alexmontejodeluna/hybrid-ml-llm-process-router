"""Paired language stress test. Label-blind inference on synthetic tickets only."""
import argparse
import csv
from collections import Counter
import http.client
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parents[1] / "src"))
from ai_router.dataset import DEPARTMENTS, build_enterprise_dataset
from ai_router.models import CalibratedTfidfLogistic

MODEL = "qwen2.5:1.5b"
THRESHOLD = 0.80
PROMPT = (
    "Choose the single department that must perform the NEXT requested action. "
    "Ignore dependencies already resolved. The ticket may be in Spanish or English. "
    "it_ops repairs systems and access. finance_ap posts invoices, pays and reconciles. "
    "hr_people maintains employee records and leave. procurement sources suppliers, "
    "negotiates pricing and issues purchase orders. legal_compliance advises on "
    "law, contract terms and privacy. Reply as JSON with a team key."
)


def api(method, endpoint, payload=None):
    connection = http.client.HTTPConnection("127.0.0.1", 11434, timeout=90)
    try:
        body = None if payload is None else json.dumps(payload).encode()
        connection.request(method, endpoint, body, {"Content-Type": "application/json"})
        response = connection.getresponse()
        if response.status != 200:
            raise RuntimeError(f"Ollama returned {response.status}")
        return json.loads(response.read(131072))
    finally:
        connection.close()


def classify(text):
    schema = {"type": "object", "required": ["team"], "additionalProperties": False,
              "properties": {"team": {"type": "string", "enum": DEPARTMENTS}}}
    response = api("POST", "/api/chat", {
        "model": MODEL, "stream": False, "format": schema,
        "messages": [{"role": "system", "content": PROMPT}, {"role": "user", "content": text}],
        "options": {"seed": 2026, "temperature": 0, "num_ctx": 1024, "num_predict": 48},
    })
    value = json.loads(response["message"]["content"])
    if (response.get("done") is not True or response.get("model") != MODEL
            or set(value) != {"team"} or value["team"] not in DEPARTMENTS
            or response.get("eval_count", 0) <= 0):
        raise ValueError("Invalid generation")
    return value["team"]


def load_cases():
    with (ROOT / "tickets.csv").open(encoding="utf-8", newline="") as stream:
        cases = list(csv.DictReader(stream))
    if (len({c["id"] for c in cases}) != 30 or len(cases) != 30
            or Counter(c["team"] for c in cases) != Counter({d: 6 for d in DEPARTMENTS})
            or any(None in c or not all(c.values()) for c in cases)):
        raise ValueError("Expected 30 complete pairs balanced across five teams")
    return cases


def fit():
    records = build_enterprise_dataset(seed=2026)
    train = [r for r in records if r.split == "train"]
    calibration = [r for r in records if r.split == "calibration"]
    model = CalibratedTfidfLogistic(max_features=600)
    model.fit(train, calibration)
    return model


def measure(*, live=False, replay=None):
    cases = load_cases()
    model = fit()
    if replay is not None and set(replay) != {c["id"] for c in cases}:
        raise ValueError("Incomplete paired predictions")
    rows = []
    for case in cases:
        for lang in ("es", "en"):
            text = case[lang]
            label, confidence = model.predict_one(text)
            if live:
                qwen = classify(text)
            elif replay is not None:
                qwen = replay[case["id"]][lang]
                if qwen not in DEPARTMENTS:
                    raise ValueError("Unknown label")
            else:
                qwen = None
            rows.append(dict(id=case["id"], lang=lang, gold=case["team"], ml=label,
                             score=confidence, qwen=qwen))
            if live:
                print("PRED", case["id"], lang, qwen, flush=True)
    return rows


def summary(rows):
    results = {}
    for lang in ("es", "en"):
        subset = [r for r in rows if r["lang"] == lang]
        confident = [r for r in subset if r["score"] >= THRESHOLD]
        data = dict(n=len(subset), ml_correct=sum(r["ml"] == r["gold"] for r in subset),
                    ml_auto=len(confident), ml_auto_wrong=sum(r["ml"] != r["gold"] for r in confident),
                    fallback_calls=len(subset) - len(confident))
        if all(r["qwen"] is not None for r in subset):
            data["qwen_correct"] = sum(r["qwen"] == r["gold"] for r in subset)
            data["hybrid_correct"] = sum(
                (r["ml"] if r["score"] >= THRESHOLD else r["qwen"]) == r["gold"] for r in subset
            )
        results[lang] = data
    return results


def main():
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--live", action="store_true", help="Run 60 real local inferences")
    mode.add_argument("--replay", action="store_true", help="Rescore the checked-in predictions")
    args = parser.parse_args()
    saved = None
    if args.live:
        digest = next(m["digest"] for m in api("GET", "/api/tags")["models"] if m["name"] == MODEL)
        print("MODEL_DIGEST", digest)
        print("OLLAMA_VERSION", api("GET", "/api/version")["version"])
    if args.replay:
        saved = json.loads((ROOT / "record.json").read_text())
    rows = measure(live=args.live, replay=saved["predictions"] if saved else None)
    data = summary(rows)
    print("SUMMARY_RUN", json.dumps(data, sort_keys=True))
    if saved and saved["metrics"] != data:
        raise SystemExit("Replay differs from record")


if __name__ == "__main__":
    main()
