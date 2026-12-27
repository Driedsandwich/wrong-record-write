"""Household Clerk: a small local model, four tools, and a loop that runs tool calls in parallel."""
import json
import time
import urllib.request
import uuid
from concurrent.futures import ThreadPoolExecutor

import sentry_sdk

import tracing

URL = "http://localhost:11434/api/chat"
NUM_CTX = 4096   # set explicitly: the default can load a 3B model with a 131,072-token window
S = {"type": "string"}


def _tool(name, desc, /, **props):
    return {"type": "function", "function": {"name": name, "description": desc, "parameters": {
        "type": "object", "properties": props, "required": list(props)}}}


TOOLS = [
    _tool("create_list", "Create a list. Returns its server-generated list_id.", name=S),
    _tool("add_item", "Add an item to a list.", list_id=S, text=S),
    _tool("create_event", "Create an event. Returns its server-generated event_id.", title=S, date=S),
    _tool("invite", "Invite a person to an event.", event_id=S, person=S),
]
MANY = {"type": "array", "items": S}
ONE_CALL_TOOLS = [
    _tool("create_list", "Create a list with its items. Returns its server-generated list_id.", name=S, items=MANY),
    TOOLS[1],
    _tool("create_event", "Create an event with its guests. Returns its server-generated event_id.", title=S, date=S, guests=MANY),
    TOOLS[3],
]
NEEDS = {"add_item": ("list_id", "create_list"), "invite": ("event_id", "create_event")}
SYSTEM = "You are a household assistant. Use the tools to do what the user asks."
RULE = (" Never call add_item or invite in the same reply as the create call they depend on."
        " Wait for the returned ID first.")
MAX_STEPS = 8


def chat(model, messages, seed, tools=TOOLS):
    """One request to Ollama, returned in the OpenAI shape the rest of the code reads."""
    native = [{**m, "tool_calls": [{"function": {"name": c["function"]["name"], "arguments": json.loads(c["function"]["arguments"])}}
                                   for c in m["tool_calls"]]} if m.get("tool_calls") else m for m in messages]
    body = {"model": model, "messages": native, "tools": tools, "stream": False, "keep_alive": "2m",
            "options": {"temperature": 0.7, "seed": seed, "num_predict": 700, "num_ctx": NUM_CTX}}
    req = urllib.request.Request(URL, json.dumps(body).encode(), {"Content-Type": "application/json"})
    r = json.load(urllib.request.urlopen(req, timeout=120))
    m = r["message"]
    calls = [{"id": f"call_{uuid.uuid4().hex[:8]}", "type": "function",
              "function": {"name": c["function"]["name"], "arguments": json.dumps(c["function"]["arguments"])}}
             for c in m.get("tool_calls") or []]
    message = {"role": "assistant", "content": m.get("content") or ""}
    if calls:
        message["tool_calls"] = calls
    return {"id": f"local-{uuid.uuid4().hex[:12]}", "model": r["model"],
            "choices": [{"message": message, "finish_reason": r.get("done_reason", "stop")}],
            "usage": {"prompt_tokens": r.get("prompt_eval_count", 0), "completion_tokens": r.get("eval_count", 0)}}


class Session:
    def __init__(self, store, model, variant, conversation, seed, provider="ollama"):
        self.store, self.model, self.variant = store, model, variant
        self.conversation, self.seed, self.provider = conversation, seed, provider
        self.system = SYSTEM + (RULE if variant == "rule" else "")
        self.tools = ONE_CALL_TOOLS if variant in ("whole", "ask", "named_whole") else TOOLS
        self.messages = [{"role": "system", "content": self.system}]
        self.calls = []      # one record per tool call
        self.tokens = [0, 0]
        self.model_calls = 0

    def origin(self, value, written_at):
        """Where did this ID come from, judged at the moment the model finished writing it?"""
        born = self.store.minted.get(value)
        if born is None:
            return "never_issued"
        return "returned" if born < written_at else "not_yet_issued"

    def _asked_for(self, value):
        """Is the thing behind this ID named in the message we are answering?"""
        name = self.store.name_of(value)
        return bool(name) and name.lower() in self.request.lower()

    def turn(self, text):
        self.request = text
        self.messages.append({"role": "user", "content": text})
        sentry_sdk.traces.new_trace()
        base = {"gen_ai.conversation.id": self.conversation, "gen_ai.request.model": self.model,
                "gen_ai.provider.name": self.provider, "clerk.variant": self.variant}
        root = tracing.start("invoke_agent", tracing.AGENT, parent=None,
                             **base, **{"gen_ai.input.messages": [_msg("user", text)]})
        answer, t0, reminders, self.open_calls, self.made = "", time.time(), 0, [], {}
        for step in range(MAX_STEPS):
            m, written_at = self._ask(root, base, step)
            self.messages.append({k: v for k, v in m.items() if k in ("role", "content", "tool_calls")})
            if not m.get("tool_calls"):
                if self.variant in ("ask", "named", "named_whole") and self.open_calls and reminders < 2:
                    # The model is about to report success while a write never happened.
                    reminders += 1
                    self.messages.append({"role": "user", "content": "[system] Not done yet. These calls did not run: "
                                          + "; ".join(self.open_calls) + ". Send them again with the right ID."})
                    self.open_calls = []
                    continue
                answer = m.get("content") or ""
                break
            self._run_tools(root, base, step, m["tool_calls"], written_at)
        else:
            tracing.put(root, **{"clerk.stop": "step_limit"})
        tracing.put(root, **{"gen_ai.output.messages": [_msg("assistant", answer)]})
        root.end()
        return answer, time.time() - t0, root.trace_id

    def _ask(self, root, base, step):
        span = tracing.start("chat", self.model, parent=root, **base, **{
            "gen_ai.system_instructions": self.system, "gen_ai.tool.definitions": self.tools,
            "gen_ai.input.messages": [_convert(x) for x in self.messages[1:]], "clerk.step": step})
        try:
            r = chat(self.model, self.messages, self.seed + step, self.tools)
        except Exception as e:
            span.status = "error"
            tracing.put(span, **{"error.type": type(e).__name__})
            span.end(); root.end()
            raise
        m, u = r["choices"][0]["message"], r["usage"]
        names = [c["function"]["name"] for c in m.get("tool_calls") or []]
        tracing.put(span, **{
            "gen_ai.response.model": r["model"], "gen_ai.response.id": r["id"],
            "gen_ai.response.finish_reasons": [r["choices"][0]["finish_reason"]],
            "gen_ai.usage.input_tokens": u["prompt_tokens"], "gen_ai.usage.output_tokens": u["completion_tokens"],
            "gen_ai.output.messages": [_convert(m)], "clerk.calls_in_reply": len(names)})
        span.end()
        self.model_calls += 1
        self.tokens[0] += u["prompt_tokens"]; self.tokens[1] += u["completion_tokens"]
        return m, time.time()

    def _run_tools(self, root, base, step, tool_calls, written_at):
        creates = {c["function"]["name"] for c in tool_calls} & {"create_list", "create_event"}

        made = self.made   # the ID each create call returned, in this reply or earlier in this turn

        def one(pair):
            n, c = pair
            name, raw = c["function"]["name"], c["function"]["arguments"]
            rec = {"step": step, "n": n, "tool": name, "args": raw}
            span = tracing.start("execute_tool", name, parent=root, **base, **{
                "gen_ai.tool.name": name, "gen_ai.tool.call.id": c["id"],
                "gen_ai.tool.call.arguments": raw, "clerk.step": step})
            try:
                args = json.loads(raw) if isinstance(raw, str) else raw
                if name in NEEDS:
                    key, maker = NEEDS[name]
                    rec["origin"] = self.origin(str(args.get(key)), written_at)
                    rec["with_create"] = maker in creates
                    tracing.put(span, **{"clerk.id": str(args.get(key)), "clerk.id_origin": rec["origin"],
                                         "clerk.with_create": rec["with_create"]})
                if self.variant == "one" and n > 0:
                    out = {"not_run": "Only the first tool call of a reply is run. Send this one again on its own."}
                    rec["held"] = True
                elif self.variant == "ask" and rec.get("with_create") and rec["origin"] == "returned":
                    # A real ID next to a create call: the old thing or the new one? Only the model can say.
                    old, new = str(args[key]), made.get(maker)
                    out = {"not_run": f"{old} is \"{self.store.name_of(old)}\". You also just created "
                                      f"\"{self.store.name_of(new)}\", which is {new}. "
                                      f"Send {name} again with the {key} you mean."}
                    rec["held"] = True
                elif self.variant == "hold" and rec.get("with_create"):
                    out = {"not_run": f"{NEEDS[name][1]} is in the same reply, so its ID did not exist when you wrote this. "
                                      "Read the returned ID, then send this call again."}
                    rec["held"] = True
                else:
                    if name in NEEDS and maker in made and (
                            self.variant in ("swap", "ask") and rec["with_create"]
                            or self.variant.startswith("named") and args[key] != made[maker]
                            and not self._asked_for(str(args[key]))):
                        args[key] = made.get(maker, args[key])
                        rec["swapped"] = True
                    out = getattr(self.store, name)(**args)
                    if name in NEEDS:   # trace only: where the write really landed (clerk.id is what the model wrote)
                        tracing.put(span, **{"clerk.target_id": str(args[key]), "clerk.target_name": self.store.name_of(args[key])})
                    if name in ("create_list", "create_event"):
                        made[name] = next(iter(out.values()))
            except Exception as e:   # a refused call is an error on the span and a message to the model
                out = {"error": str(e)}
                rec["error"] = type(e).__name__
                span.status = "error"
                tracing.put(span, **{"error.type": type(e).__name__})
            tracing.put(span, **{"clerk.held": bool(rec.get("held")), "clerk.swapped": bool(rec.get("swapped")), "gen_ai.tool.call.result": out})
            span.end()
            return rec, {"role": "tool", "tool_call_id": c["id"], "name": name, "content": json.dumps(out)}

        pairs = list(enumerate(tool_calls))
        if self.variant in ("swap", "ask", "named", "named_whole"):   # creates first, so that their IDs are there to swap in
            waves = [[p for p in pairs if p[1]["function"]["name"] not in NEEDS],
                     [p for p in pairs if p[1]["function"]["name"] in NEEDS]]
        else:
            waves = [pairs]
        done = {}
        with ThreadPoolExecutor(8) as pool:
            for wave in waves:
                for (n, _), result in zip(wave, pool.map(one, wave)):
                    done[n] = result
        self.open_calls = [f"{r['tool']} {r['args']}" for r, _ in (done[n] for n in sorted(done))
                           if r.get("held") or r.get("error")]
        for n in sorted(done):
            self.calls.append(done[n][0])
            self.messages.append(done[n][1])


def _msg(role, text):
    return {"role": role, "parts": [{"type": "text", "content": text}]}


def _convert(m):
    if m["role"] == "tool":
        return {"role": "tool", "parts": [{"type": "tool_call_response", "id": m["tool_call_id"], "result": m["content"]}]}
    parts = [{"type": "text", "content": m["content"]}] if m.get("content") else []
    parts += [{"type": "tool_call", "id": c["id"], "name": c["function"]["name"], "arguments": c["function"]["arguments"]}
              for c in m.get("tool_calls") or []]
    return {"role": m["role"], "parts": parts}
