import json
from pathlib import Path
from types import SimpleNamespace
import shutil
import unittest
import uuid

import evaluate
from experiments import EpisodeRecorder, code_fingerprint, verify_unit_production


def observation(cities=1, population=2, techs=3):
    return {"year": -4000, "cities": [{"id": i, "name": "City" + str(i)} for i in range(cities)],
            "units": [], "techs": list(range(techs)),
            "metrics": {"cities": cities, "population": population, "techs": techs,
                        "units": 0, "gold": 10, "disorder_cities": 0}}


class RecorderFixture(unittest.TestCase):
    def setUp(self):
        self.temp_root = (Path(__file__).parent / "build" / "test-temp").resolve()
        self.temp_root.mkdir(parents=True, exist_ok=True)
        self.root = self.temp_root / ("episode_" + uuid.uuid4().hex)
        self.root.mkdir()
        self.recorders = []

    def tearDown(self):
        for recorder in self.recorders:
            recorder.finish("test_cleanup")
        if not self.root.resolve().is_relative_to(self.temp_root):
            raise AssertionError("Test cleanup escaped its workspace directory")
        shutil.rmtree(self.root)

    def recorder(self, **metadata):
        meta = {"turn_limit": 2, "split": "train", "model": None, "brain_scope": "rules",
                "difficulty": "prince", "code": {"id": "version_a"}, **metadata}
        recorder = EpisodeRecorder(self.root, meta)
        self.recorders.append(recorder)
        return recorder

    def decision(self, recorder, status="verified"):
        decision = recorder.decision(
            observation=observation(), turn=1, city="City0",
            options=["Settlers", "Phalanx", "Library"], selected_action="Phalanx",
            trace={"model_requested": True, "source": "model", "raw_model_choice": "Settlers",
                   "proposed_action": "Settlers", "rules_pick": "Phalanx", "seconds": 1.5,
                   "override": "empty_city_needs_defender"})
        recorder.action_result(decision, status, {"production_code": 2})
        return decision

    def completed_run(self, **metadata):
        recorder = self.recorder(**metadata)
        recorder.observe(observation(), 1)
        self.decision(recorder)
        recorder.observe(observation(2, 4, 4), 2)
        recorder.observe(observation(2, 5, 4), 3)
        recorder.finish("turn_limit")
        return recorder

    def events(self, recorder):
        return [json.loads(line) for line in (recorder.directory / "events.jsonl").read_text().splitlines()]


class ExperimentTests(RecorderFixture):
    def test_override_and_executed_action_stay_distinct_in_export(self):
        recorder = self.completed_run()
        runs, warnings = evaluate.load_runs(self.root)
        path = self.root / "training.jsonl"
        self.assertEqual(evaluate.export_training(runs, path), 1)
        row = json.loads(path.read_text())
        self.assertEqual(row["action"], "Phalanx")
        self.assertEqual(row["trace"]["proposed_action"], "Settlers")
        self.assertEqual(row["metric_deltas"]["cities"], 1)
        self.assertIsNone(row["reward"])
        self.assertEqual(row["elapsed_turns"], 1)
        self.assertEqual(row["provenance"]["split"], "train")
        self.assertEqual(row["provenance"]["code_id"], "version_a")
        self.assertEqual(warnings, [])
        summary = runs[0]["summary"]
        self.assertEqual(summary["completed_turns"], 2)
        self.assertTrue(summary["truncated"])
        self.assertFalse(summary["terminated"])
        self.assertEqual(summary["safety_overrides"], 1)

    def test_eval_runs_never_enter_training_export(self):
        self.completed_run(split="eval")
        runs, _ = evaluate.load_runs(self.root)
        self.assertEqual(evaluate.export_training(runs, self.root / "train.jsonl"), 0)

    def test_unverified_and_failed_choices_are_excluded(self):
        for status in ("unverified", "input_not_confirmed", "mismatch", "interrupted"):
            recorder = self.recorder()
            recorder.observe(observation(), 1)
            self.decision(recorder, status)
            recorder.observe(observation(2), 3)
            recorder.finish("turn_limit")
        runs, _ = evaluate.load_runs(self.root)
        self.assertEqual(evaluate.export_training(runs, self.root / "train.jsonl"), 0)

    def test_unresolved_action_is_interrupted_and_close_is_idempotent(self):
        recorder = self.recorder()
        recorder.decision(observation=observation(), turn=1, city="Rome", options=["Militia"],
                          selected_action="Militia", trace={})
        recorder.finish("production_stalled")
        recorder.finish("defeat", terminated=True)
        events = self.events(recorder)
        result = next(e for e in events if e["type"] == "action_result")
        self.assertEqual(result["status"], "interrupted")
        self.assertIsNone(result["executed_action"])
        self.assertEqual(len([e for e in events if e["type"] == "run_finished"]), 1)

    def test_last_action_without_next_turn_is_not_exported(self):
        recorder = self.recorder()
        recorder.observe(observation(), 1)
        recorder.observe(observation(), 3)
        self.decision(recorder)
        recorder.finish("turn_limit")
        transitions = [e for e in self.events(recorder) if e["type"] == "transition"]
        self.assertTrue(transitions[0]["truncated"])
        runs, _ = evaluate.load_runs(self.root)
        self.assertEqual(evaluate.export_training(runs, self.root / "train.jsonl"), 0)

    def test_defeat_is_terminal_but_starting_settlers_are_not_a_defeat(self):
        recorder = self.recorder()
        recorder.observe(observation(0), 1)
        self.assertFalse(recorder.lost_all_cities)
        recorder.observe(observation(), 2)
        recorder.observe(observation(0), 3)
        self.assertTrue(recorder.lost_all_cities)
        self.assertFalse(recorder.confirmed_defeat)
        recorder.observe(observation(0), 4)
        self.assertTrue(recorder.confirmed_defeat)
        recorder.finish("defeat", terminated=True)
        runs, _ = evaluate.load_runs(self.root)
        self.assertTrue(evaluate.eligible(runs[0]))
        self.assertEqual(runs[0]["summary"]["counts"]["observed_city_losses"], 1)

    def test_technical_failures_are_not_gameplay_results(self):
        recorder = self.recorder()
        recorder.observe(observation(), 1)
        recorder.event("control_error", error="capture failed")
        recorder.observe(observation(), 3)
        recorder.finish("turn_limit")
        runs, _ = evaluate.load_runs(self.root)
        group = evaluate.aggregate(runs)[0]
        self.assertEqual(group["usable_runs"], 0)
        self.assertEqual(group["defeats"], 0)
        self.assertIsNone(group["mean_city_change"])

    def test_different_code_or_model_digests_are_separate_groups(self):
        self.completed_run(model="gemma3:12b", model_identity={"digest": "a"})
        self.completed_run(model="gemma3:12b", model_identity={"digest": "b"})
        self.completed_run(model="gemma3:12b", model_identity={"digest": "a"}, code={"id": "version_b"})
        runs, _ = evaluate.load_runs(self.root)
        self.assertEqual(len(evaluate.aggregate(runs)), 3)

    def test_incomplete_runs_are_reported_without_inventing_an_outcome(self):
        directory = self.root / "interrupted_process"
        directory.mkdir()
        (directory / "metadata.json").write_text('{}')
        runs, warnings = evaluate.load_runs(self.root)
        self.assertEqual(runs, [])
        self.assertIn("unfinished", warnings[0])

    def test_unknown_building_codes_are_not_claimed_as_verified(self):
        state = SimpleNamespace(cities=lambda me: [{"name": "Rome", "production": 128}],
                                unit_type=lambda code: {"name": "Militia"})
        self.assertEqual(verify_unit_production(state, 1, "Rome", "Temple")[0], "unverified")
        state.cities = lambda me: [{"name": "Rome", "production": 1}]
        self.assertEqual(verify_unit_production(state, 1, "Rome", "Militia")[0], "verified")
        self.assertEqual(verify_unit_production(state, 1, "Rome", "Phalanx")[0], "mismatch")

    def test_source_fingerprint_changes_when_code_changes(self):
        source = self.root / "policy.py"
        source.write_text('choice = "Militia"')
        before = code_fingerprint(self.root)
        source.write_text('choice = "Settlers"')
        self.assertNotEqual(before["id"], code_fingerprint(self.root)["id"])


if __name__ == "__main__":
    unittest.main()
