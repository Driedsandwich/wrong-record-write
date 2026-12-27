"""python bench.py MODEL VARIANT REPEATS OUT.jsonl  -> one row per conversation, scored from the database."""
import json
import subprocess
import sys
import time

import sentry_sdk

import tracing
from agent import NUM_CTX, Session
from store import Store
from tasks import DEP, HELD_OUT, IND, MIX


def norm(s):
    return " ".join(str(s).lower().strip(" .\"'").split())


def score(want, got):
    """correct / misfiled (an item sits in a list the user did not name) / incomplete / extra."""
    misfiled = missing = extra = 0
    for table in ("lists", "events"):
        w = {norm(k): sorted(map(norm, v)) for k, v in want[table].items()}
        seen = {}
        for name, _id, children in got[table]:
            seen.setdefault(norm(name), []).append(sorted(map(norm, children)))
        wanted_somewhere = {c: k for k, v in w.items() for c in v}
        for name, copies in seen.items():
            if name not in w or len(copies) > 1:
                extra += 1
            for c in (c for copy in copies for c in copy):
                if c in wanted_somewhere and wanted_somewhere[c] != name:
                    misfiled += 1
        for name, children in w.items():
            have = [c for copy in seen.get(name, []) for c in copy]
            missing += (name not in seen) + sum(c not in have for c in children)
            extra += sum(have.count(c) > 1 for c in set(have)) + sum(c not in children and c not in wanted_somewhere for c in have)
    verdict = "misfiled" if misfiled else "incomplete" if missing else "extra" if extra else "correct"
    return {"verdict": verdict, "misfiled": misfiled, "missing": missing, "extra": extra}


def main(model, variant, repeats, out, kinds="dep,ind,mix"):
    tracing.init(release=f"household-clerk@{variant}", environment="bench", file=out.replace(".jsonl", ".envelopes"))
    tasks = HELD_OUT if kinds == "held_out" else [t for t in DEP + IND + MIX if t["kind"] in kinds.split(",")]
    rows = []
    with open(out, "w") as f:
        for r in range(repeats):
            for k, t in enumerate(tasks):
                store = Store()
                conv = f"{variant}-{model.replace(':', '-')}-{t['kind']}{k}-r{r}"
                s = Session(store, model, variant, conv, seed=1000 * r + 10 * k)
                row = {"model": model, "variant": variant, "kind": t["kind"], "task": k, "rep": r, "num_ctx": NUM_CTX, "conversation": conv}
                try:
                    s.turn(t["first"])
                    n1 = len(s.calls)
                    row["setup_ok"] = score({"lists": {n: [] for n in list(t["want"]["lists"])[:1]},
                                             "events": {n: [] for n in list(t["want"]["events"])[:1]}}, store.snapshot())["verdict"] == "correct"
                    before = s.model_calls, list(s.tokens)
                    row["answer"], row["seconds"], row["trace"] = s.turn(t["second"])
                    row.update(score(t["want"], store.snapshot()), calls=s.calls[n1:], model_calls=s.model_calls - before[0],
                               tokens=[a - b for a, b in zip(s.tokens, before[1])], db=store.snapshot())
                except Exception as e:
                    row["error"] = repr(e)[:200]
                rows.append(row)
                f.write(json.dumps(row) + "\n"); f.flush()
    sentry_sdk.flush(timeout=20)
    subprocess.run(["ollama", "stop", model], capture_output=True)   # never keep two models loaded
    return rows


if __name__ == "__main__":
    t0 = time.time()
    rows = main(sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4], *sys.argv[5:6])
    for kind in ("dep", "ind", "mix", "pron"):
        q = [r for r in rows if r["kind"] == kind]
        if not q:
            continue
        ok = [r for r in q if "error" not in r and r["setup_ok"]]
        v = {x: sum(r["verdict"] == x for r in ok) for x in ("correct", "misfiled", "incomplete", "extra")}
        first = [[c for c in r["calls"] if c["step"] == 0 and c.get("with_create")] for r in ok]
        print(sys.argv[1], sys.argv[2], kind, f"n={len(ok)}/{len(q)}", v, "early-ID conversations", sum(map(bool, first)),
              "origins", {o: sum(c.get("origin") == o for f in first for c in f) for o in ("returned", "never_issued", "not_yet_issued")},
              "sec", round(sum(r["seconds"] for r in ok) / max(1, len(ok)), 1))
    print(round(time.time() - t0), "s")
