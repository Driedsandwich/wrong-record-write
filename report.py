"""python report.py RUNDIR -> tables from the raw rows. No number is typed by hand."""
import collections
import glob
import json
import sys

V = ["base", "rule", "swap", "named"]
rows = [json.loads(l) for f in glob.glob(sys.argv[1] + "/*.jsonl") for l in open(f)]
M = sorted({r["model"] for r in rows}, key=lambda m: "lqg".index(m[0]))  # Llama, Qwen, Granite
print("rows", len(rows), "errors", sum("error" in r for r in rows), "setup failed", sum("error" not in r and not r["setup_ok"] for r in rows))
ok = [r for r in rows if "error" not in r and r["setup_ok"]]
for kind in ("dep", "ind", "mix", "pron"):
    print(f"\n## {kind}   correct / misfiled / incomplete / extra  (n) | seconds, tokens in/out, model calls per request")
    for m in M:
        for v in V:
            q = [r for r in ok if (r["kind"], r["model"], r["variant"]) == (kind, m, v)]
            c = collections.Counter(r["verdict"] for r in q)
            n = len(q) or 1
            print(f"{m:15}{v:6}{c['correct']:4}{c['misfiled']:4}{c['incomplete']:4}{c['extra']:4}  ({len(q)}) | "
                  f"{sum(r['seconds'] for r in q)/n:.2f}s {sum(r['tokens'][0] for r in q)/n:.0f}/{sum(r['tokens'][1] for r in q)/n:.0f} {sum(r['model_calls'] for r in q)/n:.1f}")
print("\n## where the ID came from (dep, base, writes sharing a reply with their create call)")
for m in M:
    c = collections.Counter(x["origin"] for r in ok if (r["kind"], r["model"], r["variant"]) == ("dep", m, "base") for x in r["calls"] if x.get("with_create") and "origin" in x)
    conv = sum(any(x.get("with_create") for x in r["calls"]) for r in ok if (r["kind"], r["model"], r["variant"]) == ("dep", m, "base"))
    print(m, dict(c), "conversations", conv)
mis = [r for r in ok if r["kind"] == "dep" and r["variant"] == "base" and r["verdict"] == "misfiled"]
print("\nmisfiled base dep:", len(mis), "with no failed tool call:", sum(not any(x.get("error") for x in r["calls"]) for r in mis))

print("\n## what each signal would have flagged (all unpatched conversations; flagged conversations by kind and verdict)")
base = [r for r in ok if r["variant"] == "base"]
wrong = [r for r in base if r["verdict"] == "misfiled"]
print("conversations", len(base), "misfiled", len(wrong), dict(collections.Counter(r["kind"] for r in wrong)))
SIGNALS = {
    "a tool call failed": lambda x: bool(x.get("error")),
    "origin=returned": lambda x: x.get("origin") == "returned",
    "origin=returned and with_create": lambda x: x.get("origin") == "returned" and x.get("with_create"),
}
for name, test in SIGNALS.items():
    hit = [r for r in base if any(test(x) for x in r["calls"])]
    print(f"{name:34} flagged {len(hit):3}  misfiled among them {sum(r['verdict'] == 'misfiled' for r in hit):2}/{len(wrong)}  correct among them {sum(r['verdict'] == 'correct' for r in hit)}")
    print("   ", dict(collections.Counter(f"{r['kind']}/{r['verdict']}" for r in hit)))
print("\n## wrong-place writes per variant and kind, all models (n)")
for kind in ("dep", "mix", "pron"):
    print(kind, {v: f"{sum(r['verdict'] == 'misfiled' for r in ok if (r['kind'], r['variant']) == (kind, v))}/{sum((r['kind'], r['variant']) == (kind, v) for r in ok)}" for v in V})
print("\norigins over every run:", dict(collections.Counter(x["origin"] for r in ok for x in r["calls"] if "origin" in x)))
