"""Offline parity check for every day, period and budget. Requires Node.js 18+."""
from pathlib import Path
import json
import subprocess
from evaluate import summarize, validate

BASE = Path(__file__).parent


def check():
    page = (BASE / "index.html").read_text(encoding="utf-8")
    evidence = json.loads(page.split('id="evidence">')[1].split('</script>')[0])
    reference = json.loads((BASE / "results.json").read_text(encoding="utf-8"))
    validate(reference)
    if evidence != reference:
        raise ValueError("The dashboard and published results differ")
    script = page.split("<script>")[1].split("const byId=")[0]
    script += """
const evidence=JSON.parse(require('node:fs').readFileSync(0,'utf8'));
const out=[];
for(const name of ['full','continuous']){
 const days=evidence[name].daily;
 for(let k=1;k<=30;k++){
  out.push(summarize(days,k));
  for (const day of days) out.push(summarize([day],k));
 }
}
console.log(JSON.stringify(out));
"""
    result = subprocess.run(["node", "-e", script], input=json.dumps(evidence),
                            text=True, capture_output=True, check=True)
    actual = json.loads(result.stdout)
    expected = []
    for name in ("full", "continuous"):
        days = reference[name]["daily"]
        for k in range(1, 31):
            expected.append(summarize(days, k))
            expected.extend(summarize([day], k) for day in days)
    if actual != expected:
        raise ValueError("Browser vs Python metric mismatch")
    print("CHECK", len(expected), "browser/Python summaries match")


if __name__ == "__main__":
    check()
