"""Session integrity, generation boundaries and offline replay without a model."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import laif_llm_session as session
from scripts import laif_local_read as reader


class LocalRuntime:
    def __init__(self):
        self.model = "test:local"
        self.digest = "1" * 64
        self.version = "test-version"
        self.response = {"model": self.model, "response": '{"answer":"yes"}', "done": True,
                         "done_reason": "stop", "eval_count": 7, "prompt_eval_count": 32}
        self.context = 16384
        self.info = {"details": {"parameter_size": "1 B"}}
        self.calls = []

    def __call__(self, port, endpoint, payload=None):
        self.calls.append(endpoint)
        if endpoint == "tags":
            return {"models": [{"name": self.model, "digest": self.digest}]}
        if endpoint == "version":
            return {"version": self.version}
        if endpoint == "show":
            return self.info
        if endpoint == "ps":
            return {"models": [{"name": self.model, "digest": self.digest, "context_length": self.context}]}
        if endpoint == "generate":
            return self.response
        raise AssertionError(endpoint)


class SessionTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name) / "session"
        self.manifest = {"source_sha256": "2" * 64, "extracted_text_sha256": "3" * 64,
                         "backend": "builtin", "units": [], "limitations": []}
        self.runtime = LocalRuntime()
        self.network = patch.object(reader, "request", side_effect=self.runtime).start()
        self.addCleanup(patch.stopall)

    def live(self, **changes):
        inputs = dict(model=self.runtime.model, port=11434, gpu_layers=0, components=["Q3.0"])
        return session.Session(self.folder, self.manifest, **{**inputs, **changes})

    def offline(self):
        return session.Session(self.folder, self.manifest, None, None, None, None, offline=True, passage_bytes=None)

    @staticmethod
    def payload(s):
        return {"model": s.model, "options": s.options, "system": "Read the source.",
                "prompt": "The panel may withdraw a decision.", "format": {"type": "object"}}

    @staticmethod
    def validate(data):
        if data["answer"] != "yes":
            raise ValueError("Unrecognised reading")
        return ["accepted", data["answer"]]

    def ask(self, s, **changes):
        return s.ask("Q3.0-read", {**self.payload(s), **changes}, self.validate)

    def object_path(self, pointer):
        digest = (self.folder / pointer).read_text().strip()
        return self.folder / "session-objects" / (digest + ".json")

    def test_online_resume_and_offline_replay(self):
        live = self.live(passage_bytes=7901)
        self.assertEqual(self.ask(live), ["accepted", "yes"])
        self.assertEqual(self.ask(self.live(passage_bytes=7901)), ["accepted", "yes"])
        self.assertEqual(self.runtime.calls.count("generate"), 1)
        self.network.side_effect = AssertionError("Network used during replay")
        saved = self.offline()
        self.assertEqual(saved.plan["components"], ["Q3.0"])
        self.assertEqual(saved.plan["passage_bytes"], 7901)
        self.assertEqual(saved.options, {"num_ctx": 16384, "num_predict": 900, "temperature": 0,
                                        "seed": 42, "num_gpu": 0})
        self.assertEqual(self.ask(saved), ["accepted", "yes"])
        with self.assertRaises(session.ReadingFailure):
            saved.ask("Q3.0-review", self.payload(saved), self.validate)
        with self.assertRaisesRegex(ValueError, "identity"):
            self.ask(saved, prompt="A different source passage")
        self.manifest["limitations"].append("Changed source mapping")
        with self.assertRaisesRegex(ValueError, "manifest"):
            self.offline()

    def test_immutable_receipt_rejects_changed_output_or_plan_bytes(self):
        live = self.live()
        self.ask(live)
        path = self.object_path("session-calls/Q3.0-read.sha256")
        data = json.loads(path.read_bytes())
        data["response"]["response"] = '{"answer":"wrong"}'
        path.write_text(json.dumps(data), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "digest"):
            self.ask(self.offline())
        plan = self.object_path("session-plan.sha256")
        plan.write_bytes(plan.read_bytes() + b" ")
        with self.assertRaisesRegex(ValueError, "digest"):
            self.offline()

    def test_missing_object_and_invalid_cached_answer_are_integrity_errors(self):
        live = self.live()
        self.ask(live)
        def invalid(_):
            raise ValueError("No longer accepted")
        with self.assertRaisesRegex(ValueError, "no longer validates"):
            self.offline().ask("Q3.0-read", self.payload(live), invalid)
        self.object_path("session-calls/Q3.0-read.sha256").unlink()
        with self.assertRaisesRegex(ValueError, "could not be verified"):
            self.ask(self.offline())

    def test_model_reply_must_be_complete_valid_and_grounded_before_caching(self):
        live = self.live()
        original = self.runtime.response.copy()
        for change in ({"model": "other"}, {"done": False}, {"done_reason": "length"},
                       {"eval_count": True}, {"prompt_eval_count": None}, {"eval_count": 900},
                       {"prompt_eval_count": 16000}, {"response": "broken"},
                       {"response": '{"answer":"no"}'}, {"response": "{}"},
                       {"response": '{"answer":"no","answer":"yes"}'}, {"response": '{"answer":"yes","n":NaN}'}):
            with self.subTest(change=change):
                self.runtime.response = {**original, **change}
                with self.assertRaises(session.ReadingFailure):
                    self.ask(live)
                self.assertFalse((self.folder / "session-calls/Q3.0-read.sha256").exists())
        self.runtime.response = original
        self.assertEqual(self.ask(live), ["accepted", "yes"])

    def test_rejections_bind_request_and_response_and_remain_after_retry(self):
        live = self.live()
        self.runtime.response["response"] = '{"answer":"no"}'
        with self.assertRaisesRegex(session.ReadingFailure, "Unrecognised reading"):
            self.ask(live)
        directory = self.folder / "session-rejections" / "Q3.0-read"
        pointer, = directory.glob("*.sha256")
        path = self.object_path(pointer)
        record = json.loads(path.read_bytes())
        self.assertEqual(record["schema"], session.REJECTION_SCHEMA)
        self.assertEqual(record["response"], self.runtime.response)
        self.assertEqual(record["request"]["prompt"], self.payload(live)["prompt"])
        self.assertEqual(pointer.stem, reader.sha(path.read_bytes()))
        with self.assertRaisesRegex(session.ReadingFailure, "Recorded rejections:.*Unrecognised reading"):
            self.ask(self.offline())
        with self.assertRaisesRegex(ValueError, "identity"):
            self.ask(live, prompt="changed prompt")
        self.runtime.response["response"] = '{"answer":"yes"}'
        self.assertEqual(self.ask(live), ["accepted", "yes"])
        self.assertEqual(self.ask(self.offline()), ["accepted", "yes"])
        self.assertEqual(json.loads(path.read_bytes()), record)

    def test_context_budget_counts_utf8_and_actual_loaded_capacity(self):
        live = self.live()
        with self.assertRaises(session.ReadingFailure):
            self.ask(live, prompt="😀" * 4000)
        with self.assertRaises(session.ReadingFailure):
            self.ask(live, format={"description": "a" * 66000})
        self.assertNotIn("generate", self.runtime.calls)
        for capacity in (1024, None):
            with self.subTest(capacity=capacity):
                self.runtime.context = capacity
                with self.assertRaises(session.ReadingFailure):
                    self.ask(live)
        self.assertFalse((self.folder / "session-calls").exists())

    def test_retargeted_model_changed_runtime_and_remote_weights_are_rejected(self):
        for value in (-1, True, 1000):
            with self.assertRaises(ValueError):
                self.live(gpu_layers=value)
        with self.assertRaises(ValueError):
            self.live(model="test:cloud")
        self.runtime.info["remote_host"] = "remote-host"
        with self.assertRaisesRegex(ValueError, "local weights"):
            self.live()
        del self.runtime.info["remote_host"]
        live = self.live()
        self.runtime.digest = "4" * 64
        with self.assertRaisesRegex(ValueError, "changed"):
            self.ask(live)
        self.runtime.digest = live.plan["model_digest"]
        self.runtime.version = "replaced"
        with self.assertRaisesRegex(ValueError, "changed"):
            self.ask(live)
        self.assertNotIn("generate", self.runtime.calls)

    def test_session_identity_checked_after_generation(self):
        live = self.live()
        def change_runtime(port, endpoint, payload=None):
            result = self.runtime(port, endpoint, payload)
            if endpoint == "generate":
                self.runtime.version = "updated"
            return result
        self.network.side_effect = change_runtime
        with self.assertRaisesRegex(ValueError, "changed"):
            self.ask(live)
        self.assertFalse((self.folder / "session-calls").exists())


if __name__ == "__main__":
    unittest.main()
