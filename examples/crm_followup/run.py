"""Live inference over synthetic CRM dialogs, or exact replay of predictions."""
from hashlib import sha256
import http.client
import json
from pathlib import Path
import sys

from dialogs import dialogs

HERE = Path(__file__).resolve().parent
MODEL = "qwen2.5:1.5b"
DIGEST = "65ec06548149b04c096a120e4a6da9d4017ea809c91734ea5631e89f96ddc57b"
OPTIONS = ("open", "none")
PARAMS = {"temperature": 0, "seed": 2026, "num_ctx": 1024, "num_predict": 40}
PROMPT = (
    "You prepare internal CRM follow-up drafts. Read the Spanish or English turns in order. "
    "Return open only for a definite future action explicitly promised by the agent "
    "that is still wanted at the end of the visible conversation. "
    "Return none if the customer cancels, only the customer promises something, "
    "the agent merely acknowledges, or the action depends on an unmet condition. "
    "An explicit promise by the agent is sufficient unless later withdrawn. "
    "Use the speaker metadata. Reply with a JSON decision only."
)


def payload(turns, mode):
    if mode not in ("full", "agent") or not turns:
        raise ValueError("Invalid input scope")
    visible = []
    for turn in turns:
        speaker, text = turn["speaker"], turn["text"]
        if speaker not in ("agent", "customer") or not isinstance(text, str) or not text.strip():
            raise ValueError("Invalid turn")
        if mode == "full" or speaker == "agent":
            visible.append(dict(speaker=speaker, text=text))
    if not visible:
        raise ValueError("No visible dialogue")
    return json.dumps(visible, ensure_ascii=False, separators=(",",":"))


def api(method, path, body=None):
    connection = http.client.HTTPConnection("127.0.0.1", 11434, timeout=100)
    try:
        raw = json.dumps(body).encode() if body is not None else None
        connection.request(method, path, raw, {"Content-Type": "application/json"})
        response = connection.getresponse()
        if response.status != 200:
            raise RuntimeError(f"Ollama returned {response.status}")
        return json.loads(response.read(131072))
    finally:
        connection.close()


def classify(text):
    schema = {"type": "object", "required": ["decision"], "additionalProperties": False,
              "properties": {"decision": {"type": "string", "enum": OPTIONS}}}
    response = api("POST", "/api/chat", {
        "model": MODEL, "format": schema, "stream": False, "options": PARAMS,
        "messages": [{"role": "system", "content": PROMPT}, {"role": "user", "content": text}],
    })
    value = json.loads(response["message"]["content"])
    if (response.get("done") is not True or response.get("model") != MODEL
            or response.get("eval_count", 0) <= 0 or not isinstance(value, dict)
            or set(value) != {"decision"} or value["decision"] not in OPTIONS):
        raise ValueError("Invalid response, abort evaluation")
    return value["decision"]


def fingerprint(rows):
    config = [rows, MODEL, DIGEST, PROMPT, PARAMS, OPTIONS,
              [[payload(r["turns"], m) for m in ("full","agent")] for r in rows]]
    return sha256(json.dumps(config, sort_keys=True).encode()).hexdigest()


def infer(rows):
    tags = api("GET", "/api/tags")["models"]
    digest = next(t["digest"] for t in tags if t["name"] == MODEL)
    if digest != DIGEST:
        raise ValueError("Unexpected model digest")
    version = api("GET","/api/version")["version"]
    print("ENGINE", version, digest, fingerprint(rows), flush=True)
    predictions, cache = {}, {}
    for i, row in enumerate(rows):
        modes = ("full", "agent") if i%2 == 0 else ("agent","full")
        pair = {}
        for mode in modes:
            text = payload(row["turns"], mode)
            if text not in cache:
                cache[text] = classify(text)
            pair[mode] = cache[text]
        predictions[row["id"]] = pair
        print("PRED", row["id"], pair["full"], pair["agent"], flush=True)
    print("CRM_SUMMARY calls", len(cache), flush=True)
    return predictions


def validate(rows, record):
    if (record["digest"] != DIGEST or record["fingerprint"] != fingerprint(rows)
            or set(record["predictions"]) != {r["id"] for r in rows}):
        raise ValueError("Check fixture, model, configuration and keys")
    seen = {}
    for row in rows:
        result = record["predictions"][row["id"]]
        if set(result) != {"full","agent"}:
            raise ValueError("Missing or unexpected scope")
        for mode,pick in result.items():
            text = payload(row["turns"],mode)
            if pick not in OPTIONS or seen.setdefault(text,pick) != pick:
                raise ValueError("Invalid or inconsistent recorded decision")
    if len(seen) != record["calls"]:
        raise ValueError("Wrong number of unique inputs")
    return record["predictions"]


if __name__ == "__main__":
    rows = list(dialogs())
    if sys.argv[1:] == ["--live"]:
        infer(rows)
    elif not sys.argv[1:]:
        data = json.loads((HERE / "record.json").read_text(encoding="utf-8"))
        validate(rows, data)
        print("VERIFIED", len(rows), "paired predictions")
    else:
        sys.exit("Use no argument to replay or --live to run Ollama")
