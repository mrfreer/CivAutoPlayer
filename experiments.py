"""Append-only experiment records. No Windows, model, or training dependencies."""
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys
import time
import uuid
import outcomes
import reliability

SCHEMA = 1
OBSERVATION_MODE = "diagnostic_memory_not_fog_of_war_safe"


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def write_json(path, value):
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(value, indent=2, allow_nan=False), encoding="utf-8")
    temporary.replace(path)


def code_fingerprint(root):
    if getattr(sys, "frozen", False):
        paths = [Path(sys.executable)]
    else:
        paths = sorted(Path(root).glob("*.py"))
    hashes = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
    return {"id": hashlib.sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest(),
            "files": hashes}


def observe_empire(snapshot, me):
    """Own empire for metrics; the running policy still uses hidden memory."""
    if snapshot is None or me is None:
        return None
    cities = [dict(c) for c in snapshot.cities(me)]
    units = [dict(u) for u in snapshot.units(me)]
    techs = sorted(snapshot.techs(me))
    observation = {
        "year": snapshot.year, "civ": me,
        "native_turn":getattr(snapshot,'native_turn',None),
        "government": snapshot.government(me), "gold": snapshot.gold(me),
        "tax": snapshot.tax_rate(me), "science": snapshot.science_rate(me),
        "cities": cities, "units": units, "techs": techs,
        "metrics": {"cities": len(cities), "population": sum(c["size"] for c in cities),
                    "techs": len(techs), "units": len(units),
                    "gold": snapshot.gold(me),
                    "disorder_cities": sum(bool(c["disorder"]) for c in cities)},
        "quality": {"unit_counts": "memory_decoder_with_hidden_unit_cache",
                    "observation_mode": OBSERVATION_MODE},
    }
    observation['city_danger'] = danger_telemetry(snapshot, me, cities)
    return observation


def danger_telemetry(snapshot, me, own_cities):
    """Diagnostic ownership and nearby-hostile features, never a control input."""
    def distance(unit, city):
        dx = abs(unit['x'] - city['x']) % 80
        return max(min(dx, 80-dx), abs(unit['y'] - city['y']))
    try:
        hostile = {c for c in range(8) if c != me and
                   (c == 0 or not snapshot.diplomacy(me, c)['peace'])}
        fields = ('civ', 'type', 'x', 'y', 'attack', 'defence')
        enemies = [{k: u[k] for k in fields} for u in snapshot.units()
                   if u['civ'] in hostile and u['attack'] > 0 and
                   any(distance(u, c) <= 6 for c in own_cities)]
        world = [{k: c[k] for k in ('id','x','y','owner')} for c in snapshot.cities()]
        return {'version': 1, 'available': True, 'radius': 6,
                'hostile_units': enemies, 'world_cities': world,
                'visibility': 'diagnostic_memory_includes_hidden_information'}
    except (OSError, AttributeError, TypeError, KeyError) as exc:
        return {'version': 1, 'available': False, 'error': type(exc).__name__}


def deltas(before, after):
    """Descriptive changes, NOT a causal reward or an optimized objective."""
    return {key: after["metrics"][key] - before["metrics"][key]
            for key in before["metrics"]}


def verify_production(snapshot, me, city, selected):
    """Verify a selected unit, building or wonder against the city project byte."""
    import production_codes
    if snapshot is None or me is None:
        return "unverified", {"method": "memory_unavailable"}
    record = next((c for c in snapshot.cities(me) if c["name"] == city), None)
    if record is None:
        return "unverified", {"method": "city_unavailable"}
    code = record["production"]
    evidence = {"method": "unit_production_memory", "production_code": code}
    if type(code) is int and 0 <= code < 28:
        actual = snapshot.unit_type(code)["name"]
        evidence["observed_action"] = actual
        if actual == selected:
            return "verified", evidence
        return "mismatch", evidence
    actual = production_codes.decode(code)
    if actual is None:
        return "unverified", {"method": "production_code_unknown", "production_code": code}
    evidence.update(method='non_unit_production_memory', observed_action=actual,
                    decoder='dos_civ_production_v1')
    return ('verified' if actual == production_codes.canonical(selected) else 'mismatch'), evidence


def verify_unit_production(snapshot, me, city, selected):
    """Compatibility entry point; now verifies non-unit projects as well."""
    return verify_production(snapshot, me, city, selected)


class EpisodeRecorder:
    def __init__(self, root, metadata):
        self.started = time.monotonic()
        self.run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S") + "_" + uuid.uuid4().hex[:8]
        self.directory = Path(root) / self.run_id
        self.directory.mkdir(parents=True, exist_ok=False)
        self.metadata = {**metadata, "schema_version": SCHEMA, "run_id": self.run_id,
                         "started_at": utc_now(), "observation_mode": OBSERVATION_MODE,
                         "start_verified": False, "reward_version": "metrics_only_v1"}
        write_json(self.directory / "metadata.json", self.metadata)
        self.stream = (self.directory / "events.jsonl").open("a", encoding="utf-8", buffering=1)
        self.counts = Counter()
        self.first = self.last = None
        self.last_turn = 0
        self.completed_turns = 0
        self.last_clock=None
        self.max_cities = 0
        self.had_cities = False
        self.lost_all_cities = False
        self.confirmed_defeat = False
        self.elimination_observations = 0
        self.observations = {}
        self.decisions = {}
        self.pending = []
        self.sequence = 0
        self.reliability = reliability.Trace()
        self.closed = False
        self.event("run_started")

    def event(self, event_type, **payload):
        if self.closed:
            return
        row = {"schema_version": SCHEMA, "run_id": self.run_id,
               "sequence": self.sequence, "time": utc_now(), "type": event_type, **payload}
        row["diagnostic"] = self.reliability.observe(row)
        if event_type=='game_clock':
            self.last_clock={k:payload[k] for k in ('version','origin_native_turn','native_turn','elapsed_turns',
                'turn_number','observed_native_turns','skipped_native_turns','native_year')}
            self.completed_turns=max(self.completed_turns,self.last_clock['elapsed_turns'])
        self.sequence += 1
        self.counts[event_type] += 1
        self.stream.write(json.dumps(row, allow_nan=False) + "\n")

    def observe(self, observation, turn, periodic=True):
        if periodic:
            self.completed_turns = max(self.completed_turns, turn - 1)
        if observation is None:
            self.event("observation_missing", turn=turn)
            return None
        obs_id = "o" + str(len(self.observations) + 1)
        self.observations[obs_id] = observation
        self.event("observation", observation_id=obs_id, turn=turn, observation=observation,
                   periodic=periodic)
        if periodic:
            self.completed_turns = max(self.completed_turns, turn - 1)
            self.first = self.first or observation
            if self.last is not None:
                old_cities = {(c["id"], c["name"]) for c in self.last["cities"]}
                new_cities = {(c["id"], c["name"]) for c in observation["cities"]}
                self.counts["observed_city_losses"] += len(old_cities - new_cities)
                self.counts["observed_city_gains"] += len(new_cities - old_cities)
            previous_turn = self.last_turn
            self.last, self.last_turn = observation, turn
            self.max_cities = max(self.max_cities, observation["metrics"]["cities"])
            if self.had_cities and not observation["cities"]:
                self.lost_all_cities = True
            eliminated = self.had_cities and not observation['cities'] and not observation['units']
            if turn > previous_turn:
                self.elimination_observations = self.elimination_observations + 1 if eliminated else 0
            self.confirmed_defeat = self.elimination_observations >= 2
            self.had_cities |= bool(observation["cities"])
            remaining = []
            for decision_id in self.pending:
                decision = self.decisions[decision_id]
                if turn <= decision["turn"]:
                    remaining.append(decision_id)
                    continue
                before = self.observations[decision["observation_id"]]
                self.event("transition", decision_id=decision_id,
                           observation_id=decision["observation_id"], next_observation_id=obs_id,
                           elapsed_turns=turn - decision["turn"],
                           metric_deltas=deltas(before, observation), reward=None,
                           terminated=self.confirmed_defeat, truncated=False,
                           attribution="shared_world_change_not_isolated_action_effect")
            self.pending = remaining
        return obs_id

    def decision(self, *, observation, turn, city, options, selected_action, trace):
        if selected_action not in options:
            raise ValueError("Selected action is not a legal option")
        obs_id = self.observe(observation, turn, periodic=False)
        decision_id = "d" + str(len(self.decisions) + 1)
        row = {"decision_id": decision_id, "kind": "production", "turn": turn,
               "city": city, "observation_id": obs_id, "options": list(options),
               "selected_action": selected_action, "trace": trace}
        self.decisions[decision_id] = row
        self.event("decision", **row)
        return decision_id

    def action_result(self, decision_id, status, evidence=None):
        if status not in {"verified", "unverified", "mismatch", "input_not_confirmed", "interrupted"}:
            raise ValueError("Unknown action status")
        decision = self.decisions[decision_id]
        if "status" in decision:
            raise ValueError("Decision already resolved")
        decision["status"] = status
        self.counts["action_" + status] += 1
        self.event("action_result", decision_id=decision_id, status=status,
                   executed_action=decision["selected_action"] if status == "verified" else None,
                   evidence=evidence or {})
        if status == "verified" and decision["observation_id"]:
            self.pending.append(decision_id)

    def finish(self, reason, terminated=False):
        if self.closed:
            return
        terminated = reason == 'defeat' and self.confirmed_defeat
        for decision_id, decision in list(self.decisions.items()):
            if "status" not in decision:
                self.action_result(decision_id, "interrupted", {"reason": reason})
        for decision_id in self.pending:
            self.event("transition", decision_id=decision_id,
                       observation_id=self.decisions[decision_id]["observation_id"],
                       next_observation_id=None, elapsed_turns=None, metric_deltas=None,
                       reward=None, terminated=terminated, truncated=not terminated)
        traces = [d["trace"] for d in self.decisions.values()]
        model_traces = [t for t in traces if t.get("model_requested")]
        summary = {
            "schema_version": SCHEMA, "run_id": self.run_id, "finished_at": utc_now(),
            "reason": reason, "terminated": terminated, "truncated": not terminated,
            "wall_seconds": round(time.monotonic() - self.started, 3),
            "completed_turns": self.completed_turns,
            "turn_accounting":self.metadata.get('turn_accounting','legacy_screen_year_observations'),
            "game_clock":self.last_clock or (self.last.get('clock') if self.last else None),
            "initial": self.first["metrics"] if self.first else None,
            "final": self.last["metrics"] if self.last else None,
            "metric_deltas": deltas(self.first, self.last) if self.first and self.last else None,
            "max_cities": self.max_cities, "counts": dict(self.counts),
            "production_decisions": len(self.decisions),
            "model_requests": len(model_traces),
            "model_fallbacks": sum(t.get("source") != "model" for t in model_traces),
            "safety_overrides": sum(bool(t.get("override")) for t in traces),
            "model_seconds": round(sum(t.get("seconds", 0) for t in model_traces), 3),
        }
        summary["reliability"] = self.reliability.summary()
        summary['defeat_evidence'] = getattr(self, 'visual_defeat_evidence', None) or ({'kind': 'repeated_memory_elimination',
            'observations': self.elimination_observations, 'cities': 0, 'units': 0}
            if self.confirmed_defeat else None)
        summary['horizon_exact']=(summary['game_clock']['elapsed_turns']==self.metadata.get('turn_limit')
            if summary['game_clock'] and reason=='turn_limit' else None)
        summary['final_observation_at_boundary']=bool(self.last and summary['game_clock'] and
            self.last.get('clock',{}).get('native_turn')==summary['game_clock']['native_turn'])
        summary['outcome'] = outcomes.classify(self.metadata, summary)
        self.event("run_finished", reason=reason, terminated=terminated, truncated=not terminated)
        self.stream.close()
        write_json(self.directory / "summary.json", summary)
        self.closed = True
