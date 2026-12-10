import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts import laif_model_backend as mb
from scripts import laif_operative_evidence as operative
from scripts import laif_relation_types as roles
from scripts.laif_governing_context import trace
from scripts.laif_review_local_reading import review
from tests.test_model_backend import StubServer


class GoverningReaderTests(unittest.TestCase):
    def test_large_repeated_reference_is_presented_once_without_losing_the_link(self):
        wording = "The minister may reverse a decision. " * 12
        text = ("# Section 1\nApply section 2 of this act.\nThe file is retained.\n"
                "Apply section 2 of this act.\n# Section 2\n" + wording.strip())
        def respond(body):
            prompt = json.loads(body["messages"][1]["content"])
            self.assertEqual(prompt["context_by_line"]["6"], wording.strip())
            self.assertEqual(body["messages"][1]["content"].count(wording.strip()), 1)
            self.assertEqual([g["incorporated_line_numbers"] for g in prompt["source_provisions"]],
                             [[5, 6], [], [5, 6]])
            return json.dumps({"binding": "The minister may reverse a decision.", "provides": [1],
                               "rules_out": [], "reason": "The incorporated provision grants the power."})
        server = StubServer(content=respond)
        self.addCleanup(server.close)
        with tempfile.TemporaryDirectory() as tmp, patch.object(operative.base, "MAX_SOURCE_BYTES", 650):
            path = Path(tmp) / "policy.md"
            path.write_text(text, encoding="utf-8")
            result = operative.read_with_backend(path, "Q3.0", mb.LocalServerBackend(server.url, "stub-model"),
                                                 2, 4, context=True)
            self.assertEqual(result["reading"]["label"], "EXPLICIT")

    def test_verified_local_reuse_only_generates_new_requests_and_replays_standalone(self):
        server = StubServer(content="{}")
        self.addCleanup(server.close)
        with tempfile.TemporaryDirectory() as tmp:
            old, new = (Path(tmp) / name for name in ("prior.jsonl", "current.jsonl"))
            live = mb.LocalServerBackend(server.url, "stub-model")
            original = mb.RecordingBackend(live, old).generate("method", "source A", {}, 300)
            reused = mb.ReuseLocalAnswers(live, [old])
            combined = mb.RecordingBackend(reused, new)
            self.assertEqual(combined.generate("method", "source A", {}, 300), original)
            fresh = combined.generate("method", "source B", {}, 300)
            self.assertEqual((reused.reused, reused.generated), (1, 1))
            replay = mb.ReplayBackend(new)
            self.assertEqual(replay.generate("method", "source A", {}, 300), original)
            self.assertEqual(replay.generate("method", "source B", {}, 300), fresh)
            self.assertEqual(len(server.requests), 2)
            with self.assertRaisesRegex(ValueError, "different model identity"):
                mb.ReuseLocalAnswers(mb.LocalServerBackend(server.url, "stub-model", options={"seed": 99}), [old])
            with self.assertRaisesRegex(mb.BackendError, "build and per-slot context"):
                mb.ReuseLocalAnswers(mb.LocalServerBackend(server.url, "stub-model", weights_sha256="a" * 64), [old])

    def test_a_shared_sentence_requires_nonoverlapping_clauses_for_both_claims(self):
        text = "The court may revise the award but the clerk may not revise it."
        first = {"reason": "Authority differs by actor.", "provides": [1], "rules_out": [1]}
        def clause(effect, quote):
            return {"effect": effect, "segment": 1, "quote": quote, "actor": "named actor",
                    "action_object": "revise the award", "scope": "that actor"}
        good = [clause("provides", "The court may revise the award"),
                clause("excludes", "the clerk may not revise it")]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "power.txt"
            path.write_text(text, encoding="utf-8")
            for atoms, expected in ((good, "MIXED"), (good[:1], "REVIEW"),
                                    ([good[0], clause("excludes", text)], "REVIEW")):
                server = StubServer(content=lambda body: json.dumps({"clauses": atoms}
                    if "clauses" in body["response_format"]["json_schema"]["schema"]["properties"] else first))
                self.addCleanup(server.close)
                receipt = operative.read_grounded(path, "Q3.0", mb.LocalServerBackend(server.url, "stub-model"))
                self.assertEqual(receipt["reading"]["label"], expected)
                self.assertIn(expected, review(receipt, path))

    def test_the_subject_and_object_must_belong_to_the_same_claim(self):
        for component, (subject, obj) in roles.FRAMES.items():
            fact = {"subject": subject[1], "object": obj[1], "effect": roles.EFFECTS[0],
                    "basis": "a documented act", "items": [1]}
            others = [{**fact, "subject": subject[2]}, {**fact, "object": obj[2]}]
            def read(facts):
                return roles.selection(component, {"summary": "recorded", "facts": facts}, 1)
            self.assertEqual(read(others)["provides"], [])
            self.assertEqual(read([fact])["provides"], [1])
            self.assertEqual(read([{**fact, "effect": roles.EFFECTS[1]}])["rules_out"], [1])
            with self.assertRaises(ValueError):
                read([{**fact, "items": [True]}])

    def test_numbered_subparts_retain_governing_terms_and_exclude_siblings(self):
        text = ("# Section 1\nApply section 2(1)(b) of this charter.\n# Section 2\n"
                "(1) The registrar may:\n    (a) archive the ticket;\n    (b) cancel the ticket.\n"
                "(2) The committee may issue a ticket.")
        _, _, rows, links, gaps = trace(text, 2, 2)
        self.assertEqual([rows[i]["line"] for i in links[2]], [3, 4, 6])
        self.assertEqual(gaps, {})
        self.assertEqual(trace(text.replace("2(1)(b)", "2(1)(c)"), 2, 2)[4][2][0]["matches"], 0)

    def test_transitive_and_circular_references_terminate_with_each_source_line_once(self):
        text = ("# Section 1\nApply section 2 of this policy.\n# Section 2\n"
                "Apply section 3 of this policy.\n# Section 3\nThe council may amend the award.\n"
                "See section 2 of this policy.")
        _, _, rows, links, gaps = trace(text, 2, 2)
        self.assertEqual([rows[i]["line"] for i in links[2]], [3, 4, 5, 6, 7])
        self.assertEqual(gaps, {})

    def test_missing_or_oversized_reference_cannot_support_a_firm_reading(self):
        original = "# Section 1\nApply section 2 of this charter."
        server = StubServer(content=lambda _: json.dumps({"binding": "Refers to another section.",
                            "provides": [1], "rules_out": [], "reason": "Assumed the power."}))
        self.addCleanup(server.close)
        backend = mb.LocalServerBackend(server.url, "stub-model")
        with tempfile.TemporaryDirectory() as tmp, patch.object(operative.base, "MAX_SOURCE_BYTES", 90):
            path = Path(tmp) / "ref.md"
            for tail in ("", "\n# Section 2\n" + "lengthy " * 30):
                path.write_text(original + tail, encoding="utf-8")
                receipt = operative.read_with_backend(path, "Q3.0", backend, 2, 2, context=True)
                self.assertEqual(receipt["reading"]["label"], "REVIEW")
                self.assertEqual(receipt["reading"]["witnesses"], [])
                self.assertEqual(receipt["unverified_reading"]["label"], "EXPLICIT")
                self.assertTrue(receipt["unresolved_internal_references"][2])
                self.assertIn("Check line 2", review(json.loads(json.dumps(receipt)), path))

    def test_internal_reference_uses_one_complete_section_and_stops_at_next_heading(self):
        text = ("# Section 1\nApply section 2 of this policy.\n# Section 2\nThe council may revise a decision.\n"
                "# Section 3\nThe auditor cannot act.")
        _, _, refs, links, gaps = trace(text, 2, 2)
        self.assertEqual([refs[start]["line"] for start in links[2]], [3, 4])
        self.assertEqual(gaps, {})
        self.assertFalse(trace(text.replace("this policy", "the other policy"), 2, 2)[2])
        ambiguous = trace(text + "\n# Section 2\nUnrelated copy.", 2, 2)
        self.assertFalse(ambiguous[2])
        self.assertEqual(ambiguous[4][2], [{"label": "section 2", "matches": 2}])

    def test_local_reasoning_identity_and_record_exclude_private_trace(self):
        payloads = []

        def api(endpoint, data=None):
            if endpoint == "show":
                return {"details": {"parameter_size": "27B"}, "thinking": {"values": [False, "medium"]}}
            if endpoint == "tags":
                return {"models": [{"name": "test", "digest": "a" * 64}]}
            if endpoint == "version":
                return {"version": "local-test"}
            payloads.append(data)
            return {"model": "test", "done": True, "done_reason": "stop", "thinking": "private-test-marker",
                    "response": "{}", "eval_count": 12}

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "record.jsonl"
            model = mb.OllamaBackend("test", effort="medium")
            with patch.object(model, "_api", side_effect=api):
                result = mb.RecordingBackend(model, path).generate("system", "input", {}, 1200)
            self.assertEqual(payloads[0]["think"], "medium")
            self.assertEqual(payloads[0]["options"]["num_predict"], 4096)
            self.assertNotIn("private-test-marker", path.read_text(encoding="utf-8"))
            replay = mb.ReplayBackend(path)
            self.assertEqual(replay.identity()["options"]["local_thinking"], "medium")
            self.assertEqual(replay.generate("system", "input", {}, 1200), result)
            import argparse
            parser = argparse.ArgumentParser()
            mb.add_arguments(parser)
            cli = parser.parse_args(["--backend", "ollama", "--local-effort", "xhigh"])
            candidate = mb.from_arguments(cli, "test", {}, mb.legacy_port(cli))
            self.assertEqual(candidate.effort, "xhigh")
            for level in ("medium", "xhigh"):
                cli = parser.parse_args(["--backend", "replay", "--records", str(path), "--local-effort", level])
                if level == "medium":
                    self.assertEqual(mb.from_arguments(cli, "test", {}).generate("system", "input", {}, 1200), result)
                else:
                    with self.assertRaisesRegex(ValueError, "recorded thinking level differs"):
                        mb.from_arguments(cli, "test", {})
            bad = mb.OllamaBackend("test", effort="xhigh")
            with patch.object(bad, "_api", side_effect=api), self.assertRaisesRegex(ValueError, "advertise"):
                bad.identity()

    def test_only_governing_text_enters_the_selected_item_and_replays(self):
        text = ("# Admissions\nThe panel lacks authority to:\n(a) postpone a vote;\n"
                "(b) reverse the vote.\n# Budget\nThe treasurer can reverse a payment.")

        def respond(body):
            data = json.loads(body["messages"][1]["content"])
            provision, = data["source_provisions"]
            self.assertEqual(provision["introduction"], ["# Admissions", "The panel lacks authority to:"])
            self.assertEqual(provision["numbered_items"][0]["text"], "(b) reverse the vote.")
            self.assertNotIn("postpone", body["messages"][1]["content"])
            return json.dumps({"binding": "The panel lacks authority to reverse the vote.",
                               "provides": [], "rules_out": [1], "reason": "Panel lacks authority."})

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "policy.md"
            path.write_bytes(text.replace("\n", "\r\n").encode())
            records = Path(tmp) / "calls.jsonl"
            server = StubServer(content=respond)
            self.addCleanup(server.close)
            live = mb.RecordingBackend(mb.LocalServerBackend(server.url, "stub-model"), records)
            receipt = operative.read_with_backend(path, "Q3.0", live, 4, 4, context=True)
            self.assertEqual(receipt["reading"]["label"], "CONTRARY")
            witness = receipt["reading"]["witnesses"][0]
            self.assertEqual(text[witness["start_offset"]:witness["end_offset"]], witness["exact_quote"])
            for row in receipt["governing_context"]:
                self.assertEqual(text[row["start"]:row["end"]], row["text"])
                self.assertIn(row["start"], witness["governed_by_offsets"])
            replay = operative.read_with_backend(path, "Q3.0", mb.ReplayBackend(records), 4, 4, context=True)
            self.assertEqual(receipt["reading"], replay["reading"])
            rendered = review(receipt, path)
            self.assertIn("Line 2  The panel lacks authority to:", rendered)
            self.assertIn("CONTRARY", rendered)
            receipt["governing_context"][1]["text"] = "The panel has authority to:"
            with self.assertRaisesRegex(ValueError, "governing_context"):
                review(receipt, path)
            with self.assertRaisesRegex(ValueError, "No sealed"):
                operative.read_with_backend(path, "Q3.0", mb.ReplayBackend(records), 4, 4)
