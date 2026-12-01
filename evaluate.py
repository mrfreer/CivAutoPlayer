"""Report recorded runs and export verified training transitions; no game launch."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import statistics
import outcomes


def load_runs(root):
    runs, warnings = [], []
    for path in sorted(Path(root).rglob("metadata.json")):
        summary = path.parent / "summary.json"
        if not summary.exists():
            warnings.append(f"{path.parent.name}: unfinished run (no summary)")
            continue
        try:
            meta = json.loads(path.read_text(encoding="utf-8"))
            result = json.loads(summary.read_text(encoding="utf-8"))
            if meta.get("schema_version") != 1 or result.get("schema_version") != 1:
                raise ValueError("unsupported schema")
            if meta["run_id"] != result["run_id"]:
                raise ValueError("run IDs disagree")
            annotation_path = path.parent / 'outcome.json'
            annotation = json.loads(annotation_path.read_text(encoding='utf-8')) if annotation_path.exists() else None
            if annotation and annotation.get('run_id') != meta['run_id']:
                raise ValueError('outcome annotation run ID disagrees')
            runs.append({"metadata": meta, "summary": result, "directory": str(path.parent),
                         'outcome': outcomes.classify(meta, result, annotation)})
        except (OSError, ValueError, KeyError) as exc:
            warnings.append(f"{path.parent.name}: {exc}")
    return runs, warnings


def eligible(run):
    """Technical failures and interrupted runs must not count as game losses."""
    summary = run["summary"]
    label = run.get('outcome', outcomes.classify(run['metadata'], summary))['outcome']
    unreliable = any(summary["counts"].get(key, 0) for key in
                     ("control_error", "fatal_error", "state_decode_error", "observation_missing", "action_mismatch"))
    return (summary.get("initial") is not None and summary.get("final") is not None
            and not unreliable
            and label in ('survived_horizon', 'confirmed_defeat', 'confirmed_victory'))


def aggregate(runs):
    groups = defaultdict(list)
    for run in runs:
        m = run["metadata"]
        key = (m.get("model") or "rules", m.get("brain_scope", "all"),
               m.get("code", {}).get("id", "unknown"), m.get("difficulty", "unknown"),
               m.get("turn_limit"), m.get("split", "train"), m.get("observation_mode"),
               m.get("model_identity", {}).get("digest", "unknown"),
               m.get('production_memory', {}).get('sha256', 'disabled'))
        groups[key].append(run)
    output = []
    for key, items in groups.items():
        good = [r for r in items if eligible(r)]
        output.append({"policy": key[0], "brain_scope": key[1], "code_id": key[2],
                       "difficulty": key[3], "turn_limit": key[4], "split": key[5],
                       "observation_mode": key[6], "model_digest": key[7],
                       'memory_digest': key[8],
                       "runs": len(items), "usable_runs": len(good),
                       "technical_or_incomplete": len(items) - len(good),
                       "defeats": sum(r.get('outcome', {}).get('outcome') == 'confirmed_defeat' for r in good),
                       'survived_horizon': sum(r.get('outcome', {}).get('outcome') == 'survived_horizon' for r in good),
                       "mean_city_change": statistics.mean(r["summary"]["metric_deltas"]["cities"]
                                                           for r in good) if good else None,
                       "mean_tech_change": statistics.mean(r["summary"]["metric_deltas"]["techs"]
                                                           for r in good) if good else None})
    return output


def export_training(runs, destination):
    """Vetted-by-execution data only. This is not a claim that actions were good."""
    count = 0
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("w", encoding="utf-8") as stream:
        for run in runs:
            if run["metadata"].get("split") != "train" or not eligible(run):
                continue
            observations, decisions, results = {}, {}, {}
            events = Path(run["directory"]) / "events.jsonl"
            with events.open(encoding="utf-8") as source:
                for line in source:
                    event = json.loads(line)
                    kind = event["type"]
                    if kind == "observation":
                        observations[event["observation_id"]] = event["observation"]
                    elif kind == "decision":
                        decisions[event["decision_id"]] = event
                    elif kind == "action_result":
                        results[event["decision_id"]] = event
                    elif kind == "transition":
                        decision = decisions.get(event["decision_id"])
                        result = results.get(event["decision_id"], {})
                        if (not decision or result.get("status") != "verified" or event["truncated"]
                                or event["next_observation_id"] not in observations
                                or event["observation_id"] not in observations):
                            continue
                        row = {"schema_version": 1, "run_id": run["metadata"]["run_id"],
                               'decision_id': decision['decision_id'], 'outcome': run.get('outcome'),
                               "observation_mode": run["metadata"]["observation_mode"],
                               "provenance": {
                                   "split": run["metadata"]["split"],
                                   "code_id": run["metadata"].get("code", {}).get("id"),
                                   "model": run["metadata"].get("model"),
                                   "model_digest": run["metadata"].get("model_identity", {}).get("digest"),
                                   "brain_scope": run["metadata"].get("brain_scope"),
                                   'difficulty': run['metadata'].get('difficulty', 'unknown'),
                                   'memory_digest': run['metadata'].get('production_memory', {}).get('sha256', 'disabled'),
                                   "start_id": run["metadata"].get("start_id"),
                                   "start_verified": run["metadata"].get("start_verified", False)},
                               "observation": observations[event["observation_id"]],
                               "options": decision["options"], "city": decision["city"],
                               "action": result["executed_action"], "trace": decision["trace"],
                               "next_observation": observations[event["next_observation_id"]],
                               "elapsed_turns": event["elapsed_turns"],
                               "metric_deltas": event["metric_deltas"], "reward": None,
                               "terminated": event["terminated"],
                               "attribution": event["attribution"]}
                        stream.write(json.dumps(row, allow_nan=False) + "\n")
                        count += 1
    return count


def cell(value):
    return str(value if value is not None else "—").replace("|", "/").replace("\n", " ")


def markdown_report(runs, groups, warnings):
    lines = ["# Civilization experiment report", "",
             "These runs are descriptive evidence, not proof of learning. Starting positions are",
             "user-declared and not verified by an automated save/load system. Comparisons are",
             "unpaired. Current policies use diagnostic memory, including hidden information.", "",
             "Control failures, missing observations, and interruptions are excluded from gameplay",
             "aggregates. Defeats remain game outcomes. A turn limit is truncation, not a victory.", "",
             "## Runs", "",
             "| Run | Label | Policy | Split | Start (unverified) | Turns | Cities Δ | Techs Δ | Verified builds | Stop | Outcome |",
             "|---|---|---|---|---|---:|---:|---:|---:|---|---|"]
    for run in runs:
        m, s = run["metadata"], run["summary"]
        delta = s.get("metric_deltas") or {}
        row = [m["run_id"], m.get("label", ""), m.get("model") or "rules", m.get("split"),
               m.get("start_id", "unknown"), s["completed_turns"], delta.get("cities"),
               delta.get("techs"), s["counts"].get("action_verified", 0), s["reason"],
               run.get('outcome', {}).get('outcome', 'unknown')]
        lines.append("| " + " | ".join(map(cell, row)) + " |")
    lines += ["", "## Policy groups", "",
              "Groups separate code versions, model digests, difficulty, horizon, split, and policy scope.",
              "Unknown difficulty/model identity weakens comparability; no statistical winner is declared.", "",
              "| Policy | Scope | Code | Memory | Difficulty | Limit | Split | Usable / total | Defeats | Mean cities Δ | Mean techs Δ |",
              "|---|---|---|---|---|---:|---|---:|---:|---:|---:|"]
    for g in groups:
        row = [g["policy"], g["brain_scope"], g["code_id"][:12], g['memory_digest'][:12], g["difficulty"],
               g["turn_limit"], g["split"], f"{g['usable_runs']} / {g['runs']}",
               g["defeats"], g["mean_city_change"], g["mean_tech_change"]]
        lines.append("| " + " | ".join(map(cell, row)) + " |")
    lines += ["", "## Reliability and cost", "",
              "| Run | Production attempts | Verified | Unverified | Mismatches | Model fallbacks / requests | Overrides | Production model seconds | Observed city losses | Suspected upkeep losses | Control errors |",
              "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for run in runs:
        s = run["summary"]
        c = s["counts"]
        row = [s["run_id"], s["production_decisions"], c.get("action_verified", 0),
               c.get("action_unverified", 0), c.get("action_mismatch", 0),
               f"{s['model_fallbacks']} / {s['model_requests']}", s["safety_overrides"],
               s["model_seconds"], c.get("observed_city_losses", 0),
               c.get("suspected_upkeep_loss", 0), c.get("control_error", 0)]
        lines.append("| " + " | ".join(map(cell, row)) + " |")
    lines += ["", "## Data quality", "",
              "Only unit builds verified against live production memory enter training exports.",
              "Building selections and unconfirmed inputs are retained in raw logs but excluded.",
              "Metric changes include other decisions and rival turns; they are not causal action rewards.", ""]
    lines += ["- " + warning for warning in warnings]
    if not runs:
        lines.append("No finished recorded runs found.")
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs-dir", type=Path, default=Path("experiments"))
    parser.add_argument("--output", type=Path, help="write a Markdown report")
    parser.add_argument("--json", type=Path, dest="json_output", help="write machine-readable results")
    parser.add_argument("--export-training", type=Path, help="export verified train-split transitions")
    args = parser.parse_args()
    if not args.runs_dir.is_dir():
        parser.error(f"run directory does not exist: {args.runs_dir}")
    runs, warnings = load_runs(args.runs_dir)
    groups = aggregate(runs)
    report = markdown_report(runs, groups, warnings)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(report, encoding="utf-8")
        print(f"Report: {args.output}")
    else:
        print(report)
    if args.json_output:
        args.json_output.parent.mkdir(parents=True, exist_ok=True)
        args.json_output.write_text(json.dumps({"runs": runs, "groups": groups, "warnings": warnings},
                                              indent=2, allow_nan=False), encoding="utf-8")
    if args.export_training:
        count = export_training(runs, args.export_training)
        print(f"Exported {count} verified transitions to {args.export_training}")


if __name__ == "__main__":
    main()
