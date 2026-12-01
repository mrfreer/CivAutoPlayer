"""The bot's "brain": a local language model (through Ollama) that makes the
judgement calls - what each city builds, what to research.

The Python bot stays the eyes and hands: it reads the game, turns it into a
short text report, offers the model ONLY the legal options, checks the
answer, and falls back to its own rules if the model is slow, confused or
picks something illegal. Every decision is logged to logs/decisions.jsonl
(state, options, choice, reason) - that log is the training data for
fine-tuning a Civ-only model later.
"""
import json
import os
import time
import urllib.request
import urllib.error

OLLAMA = "http://localhost:11434/api/chat"
LOG_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs")

SYSTEM = """You are an expert player of Sid Meier's Civilization (1991, DOS).
You make one decision at a time for the Romans. Hard-won rules:
- Never leave a city without a defender; an empty city can be taken by anyone.
- Units cost upkeep (shields, Settlers also food). A small city that cannot
  pay is forced to DISBAND units, so don't build units a city can't support.
- Expansion wins: more cities early = more of everything. Settlers are the
  best early build once a city has its defender and is size 2+.
- Temples before cities grow to size 4+, or they riot.
- Monarchy early; then Currency/Trade/Philosophy; Gunpowder (Musketeers) is
  the big defensive upgrade.
- Wonders only in a well-defended capital once there are 5+ cities.
Answer with JSON only: {"choice": "<exactly one of the options>", "why": "<one short sentence>"}"""


class Brain:
    def __init__(self, model, log=print, timeout=20):
        self.model = model
        self.log = log
        self.timeout = timeout
        self.calls = self.failures = 0
        self.last_result = None
        self.cpu_only = False
        self.status = None
        self.consecutive_failures = 0
        self.retry_after = 0
        os.makedirs(LOG_DIR, exist_ok=True)
        self.path = os.path.join(LOG_DIR, "decisions.jsonl")

    def warmup(self, timeout=120):
        """Allow model loading extra time without extending gameplay decisions."""
        decision_timeout = self.timeout
        self.timeout = max(timeout, decision_timeout)
        try:
            return self.ask('warm-up', 'A size 1 city has no defender.',
                            ['Militia', 'Settlers'], 'Militia')
        finally:
            self.timeout = decision_timeout

    def ask(self, kind, state, options, fallback):
        """Return (choice, why, source). choice is always one of `options`."""
        prompt = (f"{state}\n\nDECISION: {kind}\nOPTIONS: {json.dumps(options)}\n"
                  f"Pick exactly one option.")
        t0 = time.time()
        choice, why, source = fallback, "", "rules"
        raw_choice = None
        try:
            if time.monotonic() < self.retry_after:
                raise RuntimeError("model cooling down after repeated failures; using rules")
            if self.status:
                self.status("thinking")
            self.log(f"  Model thinking (up to {self.timeout:g}s; rules if too slow)...")
            deadline = time.monotonic() + self.timeout
            body = json.dumps({
                "model": self.model, "stream": False, "format": "json",
                "options": {"temperature": 0.2, "num_predict": 80,
                            **({"num_gpu": 0} if self.cpu_only else {})},
                "messages": [{"role": "system", "content": SYSTEM},
                             {"role": "user", "content": prompt}],
            }).encode()
            req = urllib.request.Request(OLLAMA, body, {"Content-Type": "application/json"})
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as r:
                    response = r.read()
            except urllib.error.HTTPError as exc:
                detail = exc.read().decode("utf-8", errors="replace")[:2000]
                if not self.cpu_only and exc.code >= 500 and "cuda" in detail.lower():
                    self.cpu_only = True
                    self.log("  Ollama CUDA failed; retrying on CPU (may be slower).")
                    payload = json.loads(body)
                    payload["options"]["num_gpu"] = 0
                    req = urllib.request.Request(OLLAMA, json.dumps(payload).encode(),
                                                 {"Content-Type": "application/json"})
                    with urllib.request.urlopen(req, timeout=max(.1, deadline - time.monotonic())) as r:
                        response = r.read()
                else:
                    raise RuntimeError(f"Ollama HTTP {exc.code}: {detail}") from exc
            reply = json.loads(json.loads(response)["message"]["content"])
            pick = str(reply.get("choice", "")).strip()
            raw_choice = pick
            match = next((o for o in options if o.lower() == pick.lower()), None)
            if match:
                choice, why, source = match, str(reply.get("why", ""))[:200], "model"
            else:
                why = f"model picked {pick!r}, not an option"
        except Exception as e:                       # slow, offline, bad JSON...
            why = f"model error: {e.__class__.__name__}: {str(e)[:300]}"
        self.calls += 1
        if source != "model":
            self.failures += 1
            self.consecutive_failures += 1
            if self.consecutive_failures >= 2 and time.monotonic() >= self.retry_after:
                self.retry_after = time.monotonic() + 300
                self.log("  Model failed twice; using rules for five minutes before retrying.")
        else:
            self.consecutive_failures = 0
        if self.status:
            self.status("playing")
        secs = time.time() - t0
        self.last_result = {"time": time.strftime("%Y-%m-%d %H:%M:%S"),
                            "model": self.model, "kind": kind, "state": state,
                            "options": list(options), "rules_pick": fallback,
                            "raw_choice": raw_choice, "choice": choice,
                            "why": why, "source": source, "seconds": round(secs, 3)}
        self.last_result["cpu_only"] = self.cpu_only
        with open(self.path, "a") as f:
            f.write(json.dumps(self.last_result) + "\n")
        return choice, why, source


def model_identity(model):
    """Best-effort installed model digest; never pulls or loads a model."""
    try:
        with urllib.request.urlopen("http://localhost:11434/api/tags", timeout=3) as response:
            models = json.load(response).get("models", [])
        aliases = {model, model + ":latest"}
        found = next((m for m in models if m.get("name") in aliases), None)
        if found:
            return {"name": found["name"], "digest": found.get("digest"),
                    "size": found.get("size"), "details": found.get("details", {})}
        return {"name": model, "digest": "unknown", "error": "not_in_local_model_list"}
    except Exception as exc:
        return {"name": model, "digest": "unknown", "error": type(exc).__name__}


def _post(model, system, prompt, timeout):
    body = json.dumps({
        "model": model, "stream": False, "format": "json",
        "options": {"temperature": 0.2},
        "messages": [{"role": "system", "content": system},
                     {"role": "user", "content": prompt}],
    }).encode()
    req = urllib.request.Request(OLLAMA, body, {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(json.loads(r.read())["message"]["content"])


def _ask_json(self, question, state):
    """Free-form JSON answer (used for the game plan). None on failure.
    Logged like every other decision."""
    t0 = time.time()
    try:
        reply = _post(self.model, SYSTEM.rsplit("Answer with JSON", 1)[0] +
                      "Answer with JSON only.", f"{state}\n\n{question}", self.timeout)
    except Exception as e:
        reply = None
        self.log(f"  brain: game plan request failed ({e.__class__.__name__})")
    with open(self.path, "a") as f:
        f.write(json.dumps({"time": time.strftime("%Y-%m-%d %H:%M:%S"),
                            "model": self.model, "kind": "game plan",
                            "state": state, "question": question, "answer": reply,
                            "seconds": round(time.time() - t0, 1)}) + "\n")
    return reply if isinstance(reply, dict) else None


Brain.ask_json = _ask_json


def describe_empire(s, me, focus_city=None, extra=None):
    """A compact plain-text report of our civilization for the model."""
    lines = [f"Year {-s.year} BC" if s.year < 0 else f"Year {s.year} AD",
             f"Government {s.government(me)}, gold {s.gold(me)}, "
             f"tax {s.tax_rate(me)}% science {s.science_rate(me)}%"]
    ours = s.cities(me)
    units = s.units(me)
    lines.append(f"We have {len(ours)} cities and {len(units)} units.")
    for c in ours:
        here = [u for u in units if (u["x"], u["y"]) == (c["x"], c["y"])]
        garrison = ", ".join(sorted(u["type"] for u in here if u["type"] != "Settlers")) or "NONE"
        supported = sum(u["home"] == c["id"] for u in units)
        mark = "  <== THIS CITY" if focus_city and c["name"] == focus_city else ""
        lines.append(f"- {c['name']}: size {c['size']}, garrison [{garrison}], "
                     f"pays upkeep for {supported} units{mark}")
    enemies = []
    for u in s.units():
        if u["civ"] == me or u["attack"] == 0:
            continue
        d = min((max(min(abs(u['x'] - c['x']) % 80, 80 - abs(u['x'] - c['x']) % 80),
                     abs(u['y'] - c['y'])) for c in ours), default=99)
        if d <= 5:
            enemies.append(f"{s.civ_name(u['civ'])} {u['type']} ({d} squares from our nearest city)")
    lines.append("Hostile/foreign military near us: " + ("; ".join(enemies) if enemies else "none seen"))
    for k, v in (extra or {}).items():
        lines.append(f"{k}: {v}")
    return "\n".join(lines)
