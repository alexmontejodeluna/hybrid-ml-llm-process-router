"""Build the offline viewer from verified pairs. No browser-side inference."""
import argparse
import json

from experiment import HERE, OPTIONS, cases, replay, summarize


def build():
    rows = replay()
    source = cases()
    texts = list(dict.fromkeys(t for r in source for t in (r["latest"], r["previous"])))
    compact = [[r["id"], texts.index(c["latest"]), texts.index(c["previous"]),
                OPTIONS.index(r["gold"]), OPTIONS.index(r["full"]), OPTIONS.index(r["latest"])]
               for c, r in zip(source, rows, strict=True)]
    data = {"texts": texts, "pairs": compact, "teams": list(OPTIONS), "totals": summarize(rows)}
    raw = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    template = (HERE / "view.html.in").read_text(encoding="utf-8")
    if template.count("__REPORT__") != 1:
        raise ValueError("Invalid template")
    return template.replace("__REPORT__", raw)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--check", action="store_true")
    args = cli.parse_args()
    path = HERE / "index.html"
    page = build()
    if args.check:
        if path.read_text(encoding="utf-8") != page:
            raise ValueError("Viewer and saved predictions differ")
    else:
        path.write_text(page, encoding="utf-8")
