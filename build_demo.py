"""python build_demo.py RUNDIR OUT.html -> one self-contained page replaying every recorded conversation."""
import glob
import json
import pathlib
import sys

from tasks import HELD_OUT

V = ["base", "rule", "swap", "named"]
rows = [json.loads(line) for f in glob.glob(sys.argv[1] + "/*.jsonl") for line in open(f)]
M = sorted({r["model"] for r in rows}, key=lambda m: "lqg".index(m[0]))  # Llama, Qwen, Granite
runs = {}
for r in rows:
    if "error" in r or not r["setup_ok"]:
        continue
    calls = []
    for c in r["calls"]:
        try:
            args = json.loads(c["args"])
        except ValueError:
            args = {"raw": c["args"]}
        calls.append([c["step"], c["tool"], args, c.get("origin"), c.get("error"), int(bool(c.get("swapped")))])
    runs[f"{M.index(r['model'])}/{V.index(r['variant'])}/{r['task']}/{r['rep']}"] = [
        r["verdict"], calls, r["answer"], r["db"]["lists"] + r["db"]["events"], r["trace"]]
tasks = [dict(kind=t["kind"], first=t["first"], second=t["second"],
              want={**t["want"]["lists"], **t["want"]["events"]}) for t in HELD_OUT]
data = json.dumps(dict(models=M, variants=V, tasks=tasks, runs=runs), ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
page = (pathlib.Path(__file__).parent / "demo_template.html").read_text().replace("/*DATA*/null", data).replace("__COUNT__", f"{len(runs):,}")
pathlib.Path(sys.argv[2]).write_text(page)
print(len(runs), "conversations,", len(page) // 1024, "KB")
