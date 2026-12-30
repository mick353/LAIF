"""Synthetic tests only. No model or development evidence required."""
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
import json
import tempfile
import unittest
from unittest.mock import patch

import inspect_scope as ui
import trial
from trial import frames, roles


class ScopeTests(unittest.TestCase):
    text = "A panel holds hearings. Auditors examine its conduct. Temporary panels are exempt."
    component = "G.1.0"

    def setUp(self):
        self.packet = roles.source(self.text)
        _, self.schema = frames.request(self.packet, self.component)
        self.case = dict(a_party="panel", b_power="decides_cases", c_operation="independent_examination",
                         d_effect="available", e_basis=[1], f_rule=[2], g_scope=[])

    def resolve(self, *items):
        return frames.resolve(self.text, self.component, self.packet, {"cases": list(items)}, self.schema)

    def test_distinct_target_or_action(self):
        for change in (dict(b_power="ordinary_activity"), dict(b_power="not_shown"),
                       dict(c_operation="decision_challenge"), dict(c_operation="governing_disclosure"),
                       dict(d_effect="neither")):
            self.assertEqual(self.resolve(dict(self.case, **change))["label"], "UNRESOLVED")
        self.assertEqual(self.resolve(self.case)["label"], "EXPLICIT")

    def test_shared_source_and_direction(self):
        no = dict(self.case, d_effect="expressly_barred", f_rule=[3])
        self.assertEqual(self.resolve(no)["label"], "CONTRARY")
        result = self.resolve(no, self.case)
        self.assertEqual(result["label"], "MIXED")
        self.assertEqual([w["polarity"] for w in result["witnesses"]], ["support", "contrary", "contrary"])
        for w in result["witnesses"]:
            self.assertEqual(self.text[w["start"]:w["end"]], w["quote"])

    def test_unproven_and_invalid(self):
        for key in ("e_basis", "f_rule", "a_party"):
            bad = dict(self.case, **{key: "" if key == "a_party" else []})
            self.assertEqual(self.resolve(bad)["label"], "REVIEW")
        for change in (dict(b_power="minister"), dict(f_rule=[False]), dict(e_basis=[0]), dict(g_scope=[4])):
            with self.assertRaises(ValueError):
                self.resolve(dict(self.case, **change))
        with self.assertRaises(ValueError):
            self.resolve(*([self.case]*9))

    def test_choices_change_prompt_only(self):
        raw = json.dumps(dict(cases=[self.case]))
        class Backend:
            def generate(self, task, prompt, schema, budget):
                self.args = task, prompt, deepcopy(schema), budget
                return dict(finish="stop", text=raw)
        a, b = Backend(), Backend()
        x = frames.read(self.text, self.component, a)
        y = trial.choices.read(self.text, self.component, b)
        self.assertEqual(a.args[1:], b.args[1:])
        self.assertNotEqual(a.args[0], b.args[0])
        self.assertEqual(x["witnesses"], y["witnesses"])
        self.assertNotEqual(x["prompt_sha256"], y["prompt_sha256"])
        trial.choices.read(self.text, self.component, b, reverse=True)
        self.assertEqual(frames.POWERS[0], "sets_rules")
        self.assertNotEqual(a.args[2], b.args[2])

    def test_coverage_is_a_partition_not_a_vote(self):
        answers = {k: self.resolve(self.case) for k in ui.METHODS}
        answers["roles"] = self.resolve(dict(self.case, d_effect="expressly_barred", f_rule=[3]))
        parts = ui.compare(self.text, self.component, answers)
        self.assertEqual("".join(self.text[v["start"]:v["end"]] for v in parts), self.text)
        self.assertTrue(all(parts[0]["selection"].values()))
        self.assertEqual(parts[-1]["selection"]["contrary"], ["roles"])
        full = "<script>fail()</script>"+self.text
        page = ui.render(full, len(full)-len(self.text), len(full), self.component, answers)
        self.assertNotIn("<script>", page)
        self.assertIn("Readers differ", page)
        self.assertIn("Cited on both sides", page)
        self.assertIn("Only the selected passage", page)
        answers["named"]["witnesses"][0]["quote"] = "changed"
        with self.assertRaises(ValueError):
            ui.compare(self.text, self.component, answers)

    def test_binding_prevents_source_and_range_substitution(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"new.txt"
            path.write_text(self.text, encoding="utf8")
            args = SimpleNamespace(source=path, folder=Path(tmp)/"saved", component=self.component,
                                   live=True, range=None, html=Path(tmp)/"replay.html")
            answers = {k: self.resolve(self.case) for k in ui.METHODS}
            with patch.object(ui.swift, "SwiftBackend") as worker, patch.object(ui, "process", return_value=answers):
                ui.main(args)
                worker.return_value.close.assert_called_once()
                args.live = False
                ui.main(args)
                self.assertEqual(args.html.read_bytes(), (args.folder/"review.html").read_bytes())
                with self.assertRaises(FileExistsError):
                    ui.main(args)
                args.range = (1, 24)
                with self.assertRaises(ValueError):
                    ui.main(args)
                args.range = None
                path.write_text("Different context. "+self.text, encoding="utf8")
                with self.assertRaises(ValueError):
                    ui.main(args)
                self.assertEqual(worker.call_count, 1)

    def test_one_method_cannot_supply_multiple_votes(self):
        from directions import combine
        answers = {k: self.resolve() for k in ui.METHODS}
        decision = self.resolve(self.case)
        decision["witnesses"] *= 4
        answers["default"] = decision
        self.assertEqual(combine(self.text, self.component, answers)["label"], "UNRESOLVED")
        answers["decision"] = self.resolve(self.case)
        answers["roles"] = self.resolve(self.case)
        result = combine(self.text, self.component, answers)
        self.assertEqual(result["label"], "EXPLICIT")
        self.assertEqual(len(result["witnesses"]), 1)
        answers["frames"] = dict(self.resolve(), label="REVIEW")
        self.assertEqual(combine(self.text, self.component, answers)["label"], "REVIEW")
        answers["frames"] = dict(self.resolve(), label="UNAVAILABLE")
        self.assertEqual(combine(self.text, self.component, answers)["label"], "UNAVAILABLE")

    def test_separate_sides_and_exclusions(self):
        from directions import combine
        no = dict(self.case, d_effect="expressly_barred", f_rule=[3])
        answers = dict(default=self.resolve(self.case), decision=self.resolve(no),
                       roles=self.resolve(self.case), frames=self.resolve(no), named=self.resolve(no, self.case))
        result = combine(self.text, self.component, answers)
        self.assertEqual(result["label"], "MIXED")
        for w in result["witnesses"]:
            self.assertEqual(w["quote"], self.text[w["start"]:w["end"]])
        for key, n in zip(("default", "roles", "named"), (1, 2, 3)):
            answers[key] = self.resolve(dict(self.case, e_basis=[n], f_rule=[n]))
        self.assertEqual(combine(self.text, self.component, answers)["label"], "REVIEW")
        self.assertEqual(combine(self.text, self.component, answers, overlap=1)["label"], "EXPLICIT")

    def test_nearby_budget_cannot_borrow_from_another_side(self):
        from coverage import match
        base = self.resolve(self.case)
        excluded = self.resolve(dict(self.case, d_effect="expressly_barred", f_rule=[3]))
        extended, control = match(self.text, base, excluded)
        self.assertEqual(extended, base)
        self.assertEqual(control, base)
