"""Paired email-context experiment. Only synthetic requests, never a mailbox."""
import argparse
from collections import Counter
import csv
from hashlib import sha256
import http.client
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
MODEL = "qwen2.5:1.5b"
DIGEST = "65ec06548149b04c096a120e4a6da9d4017ea809c91734ea5631e89f96ddc57b"
TEAMS = ("finance_ap", "procurement", "hr_people", "legal_compliance", "it_ops")
OPTIONS = TEAMS + ("review",)
MODES = ("full", "latest")
REFERENCES = {
    "es": ("Tramitad la solicitud del correo anterior, por favor.",
           "Sigue pendiente lo de abajo. ¿Podéis gestionarlo?",
           "Os reenvío la petición anterior para que la atendáis.",
           "Por favor, encargaos de lo que se pide en el mensaje previo.",
           "Necesito que resolváis la solicitud que figura debajo.",
           "Retomo el correo anterior. Haced lo que se solicita allí."),
    "en": ("Please process the request in the previous email.",
           "The item below is still outstanding. Can you handle it?",
           "I am forwarding the earlier request for you to take care of.",
           "Please take action on the request in the preceding message.",
           "I need you to resolve the request below.",
           "Following up on the previous email. Please do what it asks."),
}
PROMPT = (
    "Route the next action requested in the latest email, in Spanish or English. "
    "Use the previous email only if the latest message asks you to act on it. "
    "If the necessary message is missing or the next action is unclear, choose review. "
    "it_ops fixes systems and access. finance_ap posts invoices, pays and reconciles. "
    "hr_people handles employee records and leave. procurement selects suppliers, "
    "negotiates pricing and issues purchase orders. legal_compliance advises on "
    "law, contract terms and privacy. Reply with a JSON team key only."
)
PARAMS = {"temperature": 0, "seed": 2026, "num_ctx": 1024, "num_predict": 40}


def cases():
    with (HERE.parent / "bilingual_eval" / "tickets.csv").open(
            encoding="utf-8-sig", newline="") as src:
        rows = list(csv.DictReader(src))
    if [r["id"] for r in rows] != [f"{i:02}" for i in range(1, 31)]:
        raise ValueError("Unexpected ticket IDs")
    pairs = []
    for i, current in enumerate(rows):
        block = i // 5
        previous = rows[block * 5 + (i + 1) % 5]
        if current["team"] == previous["team"]:
            raise ValueError("Expected distinct responsible teams")
        for lang in ("es", "en"):
            for attach in (False, True):
                pairs.append({
                    "id": current["id"] + lang + ("F" if attach else "D"),
                    "lang": lang, "attach": attach, "previous": previous[lang],
                    "latest": REFERENCES[lang][block] if attach else current[lang],
                    "gold": previous["team"] if attach else current["team"],
                })
    if Counter(c["gold"] for c in pairs) != Counter({t: 24 for t in TEAMS}):
        raise ValueError("Unbalanced cases")
    return pairs


def payload(latest, previous, attach):
    """The application has separate fields. Missing scope never implies consent."""
    if type(attach) is not bool or not isinstance(latest, str) or not latest.strip():
        raise ValueError("Check message and scope before dispatch")
    message = {"latest": latest}
    if attach:
        if not isinstance(previous, str) or not previous.strip():
            raise ValueError("Requested message unavailable")
        message["previous"] = previous
    return json.dumps(message, ensure_ascii=False, separators=(",", ":"))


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
    schema = {"type": "object", "required": ["team"], "additionalProperties": False,
              "properties": {"team": {"type": "string", "enum": OPTIONS}}}
    response = api("POST", "/api/chat", {
        "model": MODEL, "format": schema, "stream": False, "options": PARAMS,
        "messages": [{"role": "system", "content": PROMPT}, {"role": "user", "content": text}],
    })
    value = json.loads(response["message"]["content"])
    if (response.get("done") is not True or response.get("model") != MODEL
            or response.get("eval_count", 0) <= 0 or not isinstance(value, dict)
            or set(value) != {"team"} or value["team"] not in OPTIONS):
        raise ValueError("Invalid response, abort evaluation")
    return value["team"]


def fingerprint(rows):
    config = [rows, MODEL, DIGEST, PROMPT, PARAMS, OPTIONS, [
        payload(r["latest"], r["previous"], flag) for r in rows for flag in (True, False)]]
    return sha256(json.dumps(config, sort_keys=True).encode()).hexdigest()


def infer(rows):
    tags = api("GET", "/api/tags")["models"]
    digest = next(t["digest"] for t in tags if t["name"] == MODEL)
    if digest != DIGEST:
        raise ValueError("Unexpected model digest")
    version = api("GET", "/api/version")["version"]
    print("ENGINE", version, digest, fingerprint(rows), flush=True)
    predictions = {}
    for i, row in enumerate(rows):
        # Alternate order within each language and scenario across source IDs.
        modes = MODES if (i // 4 + i % 2) % 2 == 0 else MODES[::-1]
        pair = {}
        for mode in modes:
            pair[mode] = classify(payload(row["latest"], row["previous"], mode == "full"))
        predictions[row["id"]] = pair
        print("PAIR", row["id"], pair["full"], pair["latest"], flush=True)
    return predictions


def score(rows, predictions):
    if set(predictions) != {r["id"] for r in rows} or len(predictions) != len(rows):
        raise ValueError("Incomplete or duplicate cases")
    result = []
    for row in rows:
        p = predictions[row["id"]]
        if set(p) != set(MODES) or any(t not in OPTIONS for t in p.values()):
            raise ValueError("Missing or invalid prediction")
        # Keep the scorer free of message text. Here 'latest' is a prediction.
        public = {k: row[k] for k in ("id", "lang", "attach", "gold")}
        result.append({**public, **p, "selected": p["full" if row["attach"] else "latest"]})
    return result


def summarize(scored):
    stats = {}
    for policy in (*MODES, "selected"):
        stats[policy] = {}
        for name, group in (("all", scored),
                            ("direct", [r for r in scored if not r["attach"]]),
                            ("forward", [r for r in scored if r["attach"]]),
                            ("es", [r for r in scored if r["lang"] == "es"]),
                            ("en", [r for r in scored if r["lang"] == "en"])):
            ok = sum(r[policy] == r["gold"] for r in group)
            review = sum(r[policy] == "review" for r in group)
            sent = sum(policy == "full" or (policy == "selected" and r["attach"]) for r in group)
            stats[policy][name] = dict(correct=ok, wrong=len(group)-ok-review,
                                       review=review, previous=sent)
    return stats


def replay():
    rows = cases()
    record = json.loads((HERE / "record.json").read_text(encoding="utf-8"))
    if record["digest"] != DIGEST or record["fingerprint"] != fingerprint(rows):
        raise ValueError("Mismatched inputs or model")
    scored = score(rows, record["predictions"])
    if summarize(scored) != record["metrics"]:
        raise ValueError("Published metrics differ")
    return scored


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    if args.live:
        workload = cases()
        output = score(workload, infer(workload))
    else:
        output = replay()
    print("MAIL_SUMMARY", json.dumps(summarize(output), sort_keys=True))
