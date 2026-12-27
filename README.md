# wrong-record-write

A small AI agent is asked to create an event and invite a guest. It invites the guest to a different event, no tool call fails, and it reports success. This repository reproduces that, records where each ID came from with Sentry Agent Tracing, and measures three fixes. One of the fixes makes the same mistake on other requests.

**[Replay the recorded conversations](https://driedsandwich.github.io/wrong-record-write/)** · Nothing to install. · [Read the write-up](https://dev.to/driedsandwich/the-write-succeeded-on-the-wrong-record-then-my-fix-did-it-too-4l4m)

![The replay page. The agent says Lena has been invited to Brunch. The database shows her under Car service.](docs/replay.png)

## Run it
You need Python 3.11 or later and [Ollama](https://ollama.com) with three small models.

    pip install -r requirements.txt
    ollama pull llama3.2:3b && ollama pull qwen2.5:1.5b && ollama pull granite4:micro
    python bench.py qwen2.5:1.5b base 1 out.jsonl held_out     # about one minute on an Apple silicon Mac
    ./run_all.sh runs/mine && python report.py runs/mine     # everything, about 45 minutes

Set `SENTRY_DSN` to send the traces to your own Sentry project. Without it, nothing leaves your computer.

## What is on a write span
| Attribute | Meaning |
|---|---|
| `clerk.id` | the ID the model wrote |
| `clerk.id_origin` | `never_issued` (made up), `returned` (a tool returned it before) or `not_yet_issued` |
| `clerk.with_create` | the same reply also creates something |
| `clerk.swapped` | the fix replaced the ID |
| `clerk.target_name` | the record the write landed in |

`origin()` in `agent.py` is the part to copy. It needs a table of the IDs your tools have returned and when.

## Files
- `agent.py` the loop and the fixes: `base` (none), `rule` (an instruction in the prompt), `swap` (always the new ID), `named` (the new ID unless the old thing is named)
- `store.py` SQLite store that refuses unknown IDs; `tasks.py` development and held-out requests
- `bench.py` runs one model and one version, and scores the final database; `report.py` prints the tables
- `PLAN_HELD_OUT.md` the conditions, written before the results
- `build_demo.py` builds the replay page

## For agents and scripts
Each line of `runs/*/VERSION_MODEL.jsonl` is one conversation: `model, variant, kind, task, rep, verdict, calls[], answer, db, trace`. `calls[].origin` is the attribute above. `verdict` is `correct`, `misfiled`, `incomplete` or `extra`.

## Limits
Three small models, short requests, one author for the requests and the fixes. The `named` fix breaks requests such as "add it to that list". On requests that make something and fill it, Granite without a fix got more conversations right than the other two models with one.

## Licenses
The code is MIT. No model weights are included. The answers in `runs/` and on the replay page were written by the models, not by people: Llama 3.2 3B ([Llama 3.2 Community License](https://www.llama.com/llama3_2/license/)), Qwen2.5 1.5B (Apache 2.0) and Granite 4 Micro (Apache 2.0).

Made with AI assistance (Claude).
