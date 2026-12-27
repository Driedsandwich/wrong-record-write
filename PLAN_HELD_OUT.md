# Held-out run: conditions written before the results (2026-12-24 12:47)
- Models: llama3.2:3b, qwen2.5:3b, granite4:micro. Ollama, num_ctx 4096, temperature 0.7, seeds set by the script.
- Variants: base / rule (prompt sentence) / swap (always use the new ID) / named (the fix, frozen).
- Tasks: HELD_OUT in tasks.py. 20 dep, 4 ind (control), 8 mix (old ID is right), 4 pron (old thing meant but not named). 3 repeats = 108 conversations per cell.
- Score: final database against the expected one, code only. Reported per kind, never pooled. Runs whose first message failed are reported and left out of the denominator.
- Main numbers: misfiled and correct on dep; correct on mix. Expected: named beats base on dep, does not lose to base on mix, and loses to base on pron.
- If named loses to base on mix, or misfiles on dep, the post says so. No tuning after this run.
- Tool names, tasks and code stay as they are. The run is repeated once with Sentry switched on. The post reports the Sentry run and says that this one exists.

## Added 2026-12-25 10:45, before the run with Sentry
- Tracing only: a write span now also carries clerk.target_id and clerk.target_name, the record the write landed in. The loop, prompts, tools, tasks and scoring are unchanged. A 36-conversation check with the old and the new file showed the same spread as two runs of the old file (IDs are random, so runs are never identical).
- Which run counts: the run with Sentry fills every table. The run of 2026-12-24 without Sentry is mentioned with its main numbers, whatever the difference.
- report.py now also counts which signal would have flagged a wrong write. This analysis was thought of after seeing the first run, so the post must not present it as planned.

## Added 2026-12-25 10:53, before qwen2.5:1.5b was run on any task: one model changes
- Why: qwen2.5:3b is under the Qwen Research License (research or evaluation, non-commercial). It does not say how a contest with a prize counts. qwen2.5:1.5b is listed under Apache 2.0. The reason is the license, not a result.
- Only the model name changes. The loop, prompts, tools, tasks, scoring, seeds and the named fix stay frozen.
- Check on the development requests first (base, 3 repeats, dep). The question is whether at least one write succeeds with a returned ID and lands in the wrong place. Refused writes with made-up IDs do not count as that failure.
- Whatever the held-out numbers are, qwen2.5:1.5b is reported in every table. If it cannot call the tools at all, that is reported too.
- The post says that a first run used qwen2.5:3b and why it was replaced.
- Going back to qwen2.5:3b is not decided by the result. It would need the author's decision about the license, and the post would tell that story.
