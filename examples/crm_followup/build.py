"""Convert the published Qwen run into auditable counts and a portable viewer."""
import argparse
import json
from pathlib import Path
import re

from crm import policy
from dialogs import dialogs, CASES
from run import HERE, validate

MODES = ("agent","full","agreement")


def parse(lines, source):
    picks = {}
    meta = {}
    for line in lines:
        if m := re.search(r"\bENGINE ([\d.]+) ([a-f0-9]{64}) ([a-f0-9]{64})\s*$",line):
            meta.update(ollama=m[1],digest=m[2],fingerprint=m[3])
        if m := re.search(r"\bPRED (\S+) (open|none) (open|none)\s*$",line):
            if m[1] in picks:
                raise ValueError("Repeated row")
            picks[m[1]] = dict(full=m[2],agent=m[3])
        if m := re.search(r"CRM_SUMMARY calls (\d+)\s*$",line):
            meta["calls"] = int(m[1])
    record = dict(**meta,source=source,predictions=picks)
    validate(list(dialogs()),record)
    return record


def enrich(rows, predictions):
    result = []
    for r in rows:
        pair = predictions[r["id"]]
        decisions = {k:"draft" if v=="open" else "skip" for k,v in pair.items()}
        decisions["agreement"] = policy(**pair)
        result.append(dict(**r,decisions=decisions))
    return result


def score(rows, mode):
    matrix = {g:dict(draft=0,skip=0,review=0) for g in ("open","none")}
    for row in rows:
        matrix[row["label"]][row["decisions"][mode]] += 1
    grouped = {r["id"]:r["decisions"][mode] for r in rows}
    pairs = [k.split("-")[0] for k in grouped if k.endswith("-accepted")]
    def count_pair(opposite):
        return sum(grouped[k+"-accepted"]=="draft" and grouped[k+"-"+opposite]=="skip"
                   for k in pairs)
    return dict(correct=matrix["open"]["draft"]+matrix["none"]["skip"],
                missed=matrix["open"]["skip"], extra=matrix["none"]["draft"],
                review=matrix["open"]["review"]+matrix["none"]["review"],
                cancelled=sum(grouped[k+"-cancelled"]=="draft" for k in pairs),
                solved_cancel_pairs=count_pair("cancelled"),
                solved_speaker_pairs=count_pair("customer"),
                matrix=matrix,
                drafts_by_case={c:sum(r["decisions"][mode]=="draft" for r in rows
                                     if r["case"]==c) for c in CASES})


def report(record):
    rows = list(dialogs())
    predictions = validate(rows, record)
    records = enrich(rows, predictions)
    metrics = {}
    for lang in ("all","es","en"):
        subset = [r for r in records if lang=="all" or r["lang"]==lang]
        metrics[lang] = {m:score(subset,m) for m in MODES}
    return dict(calls=record["calls"],source=record["source"],metrics=metrics),records


def html(summary, rows):
    template = (HERE / "view.html.in").read_text(encoding="utf-8")
    if template.count("@@DATA@@") != 1:
        raise ValueError("Check template")
    # Keep one copy of each text and just the decision labels in the browser bundle.
    cases = [[r["id"], r["turns"][0]["speaker"], *(t["text"] for t in r["turns"]),
              r["label"], *(r["decisions"][mode] for mode in MODES)] for r in rows]
    data = json.dumps(dict(rows=cases, **summary),ensure_ascii=False,separators=(",",":"))
    return template.replace("@@DATA@@",data.replace("<","\\u003c"))


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--check", action="store_true")
    cli.add_argument("--parse",type=Path)
    args = cli.parse_args()
    if args.parse:
        sample = parse(args.parse.read_text(encoding="utf-8").splitlines(), "local")
        print(json.dumps(sample,ensure_ascii=False,indent=2))
    else:
        summary, rows = report(json.loads((HERE / "record.json").read_text(encoding="utf-8")))
        for mode, counts in summary["metrics"]["all"].items():
            print("CRM_SUMMARY",mode,{k:v for k,v in counts.items() if isinstance(v,int)})
        for name, result in (("results.json",json.dumps(summary,ensure_ascii=False,indent=2)+"\n"),
                            ("index.html",html(summary,rows))):
            path = HERE / name
            if args.check:
                if path.read_text(encoding="utf-8") != result:
                    raise SystemExit("Stale file: "+name)
            else:
                path.write_text(result,encoding="utf-8",newline="\n")
