"""Model-routed llama.cpp identity checks and request controls, without a live model."""
import hashlib
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from scripts import laif_model_backend as mb


class LlamaServerTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.weights = Path(folder.name) / "reader.gguf"
        self.data = b"GGUF synthetic weights"
        self.weights.write_bytes(self.data)
        self.digest = hashlib.sha256(self.data).hexdigest()
        self.model = "folder/reader:Q8"
        self.props = {"build_info": "b123-abc", "default_generation_settings": {"n_ctx": 8192},
                      "model_path": str(self.weights), "chat_template": "example",
                      "chat_template_caps": {"reasoning_effort_levels": ["low", "high"]}}
        self.answer = {"model": self.model, "usage": {"prompt_tokens": 65, "completion_tokens": 15},
                       "choices": [{"finish_reason": "stop", "message": {"content": '{"ok":true}'}}]}
        self.calls = []
        self.after_generation = None
        self.worker_metadata = {}
        self.rem = patch.object(mb, "_http_json", side_effect=self.serve)
        self.rem.start()
        self.addCleanup(self.rem.stop)

    def serve(self, host, port, method, path, body=None):
        self.assertEqual((host, port), ("127.0.0.1", 8080))
        self.calls.append((method, path, body))
        if path == "/v1/models":
            return {"data": [{"id": self.model, "owned_by": "llamacpp", **self.worker_metadata}]}
        if path == "/props?model=folder%2Freader%3AQ8":
            return self.props
        self.assertEqual((method, path), ("POST", "/v1/chat/completions"))
        if self.after_generation:
            self.after_generation()
        return self.answer

    def backend(self, effort=None):
        return mb.LocalServerBackend("http://127.0.0.1:8080/v1", self.model, weights_sha256=self.digest,
                                     options={"seed": 42, "temperature": 0, "num_ctx": 8192}, effort=effort)

    def generate(self, backend):
        return backend.generate("instruction", "passage", {"type": "object"}, 256)

    def test_routed_preset_changes_invalidate_resumable_requests_and_inflight_answers(self):
        args = ["--alias", self.model, "--spec-type", "draft-mtp", "--spec-draft-n-max", "2", "--port", "43000"]
        self.worker_metadata = {"status": {"args": args}}
        live = self.backend()
        before = live.identity()
        args[-1] = "43001"
        self.assertEqual(before, live.identity())
        self.after_generation = lambda: args.__setitem__(3, "none")
        with self.assertRaisesRegex(mb.BackendError, "changed"):
            self.generate(live)
        after = self.backend().identity()
        self.assertNotEqual(before["worker_flags_sha256"], after["worker_flags_sha256"])
        self.assertNotEqual(mb._request(before, "s", "p", {}, 100), mb._request(after, "s", "p", {}, 100))

    def test_weight_pin_and_model_routed_properties_surround_chat(self):
        backend = self.backend()
        result = self.generate(backend)
        self.assertEqual(json.loads(result["text"]), {"ok": True})
        first, before, post, again, after = self.calls
        self.assertEqual(first, again)
        self.assertEqual(before, after)
        body = post[2]
        self.assertEqual(body["chat_template_kwargs"], {"enable_thinking": False})
        self.assertEqual((body["reasoning_effort"], body["seed"], body["temperature"], body["max_tokens"]),
                         ("none", 42, 0, 256))
        self.assertEqual(body["response_format"]["json_schema"],
                         {"name": "laif_reading", "strict": True, "schema": {"type": "object"}})
        ident = backend.identity()
        self.assertEqual(ident["runtime"], "llama.cpp")
        self.assertEqual((ident["version"], ident["context_length"], ident["model_digest"]),
                         ("b123-abc", 8192, self.digest))
        self.assertIn("verified", ident["identity_basis"])

    def test_verified_qwen4_low_effort_can_answer_directly(self):
        model = "qwen4-35b-a3b-laif-isolated"
        self.model = self.answer["model"] = model
        with (patch.dict(mb.PINNED_WEIGHTS, {model: self.digest}),
              patch.object(mb.LocalServerBackend, "_props", return_value=self.props)):
            backend = self.backend(effort="low")
            self.assertTrue(backend.identity()["options"]["direct_answer_allowed"])
            direct = self.generate(backend)
            self.assertFalse(direct["usage"]["reasoning_observed"])
            self.answer["choices"][0]["message"]["reasoning_content"] = "A separate reasoning block"
            reasoned = self.generate(backend)
            self.assertTrue(reasoned["usage"]["reasoning_observed"])
            self.assertNotIn("reasoning_content", reasoned)

    def test_record_explicit_cache_controls_without_changing_older_identities(self):
        args = ["--alias", self.model]
        before = mb.router_worker_settings(args, self.model)
        updated = mb.router_worker_settings(
            args + ["--no-cache-prompt", "--cache-ram", "0", "--swa-checkpoints", "0"], self.model,
        )
        self.assertNotIn("cache-prompt", before["worker_flags"])
        self.assertFalse(updated["worker_flags"]["cache-prompt"])
        self.assertEqual(updated["worker_flags"]["cache-ram"], "0")
        self.assertEqual(updated["worker_flags"]["swa-checkpoints"], "0")
        self.assertNotEqual(before["worker_flags_sha256"], updated["worker_flags_sha256"])

    def test_workstation_presets_require_the_same_weights(self):
        for model in ("qwen3.8-27b-q8_0", "qwen3.8-27b-q8_0-plain"):
            with self.subTest(model=model):
                backend = mb.LocalServerBackend("http://localhost:8080/v1", model)
                self.assertEqual(backend.weights_sha256, mb.WORKSTATION_GGUF_SHA256)
                with self.assertRaisesRegex(ValueError, "conflicts"):
                    mb.LocalServerBackend("http://localhost:8080/v1", model, weights_sha256="f" * 64)

    def test_unavailable_or_wrong_weights_never_send_passage(self):
        for raw in (None, "reader.gguf", "//network/share/model.gguf",
                    str(self.weights.with_name("part-00001-of-00002.gguf")), str(self.weights.with_name("missing.gguf"))):
            self.props["model_path"] = raw
            with self.subTest(path=raw), self.assertRaises(mb.BackendError):
                self.generate(self.backend())
        self.props["model_path"] = str(self.weights)
        self.weights.write_bytes(b"GGUF wrong model")
        with self.assertRaisesRegex(mb.BackendError, "pinned SHA-256"):
            self.generate(self.backend())
        self.assertTrue(all(method == "GET" for method, _, _ in self.calls))

    def test_handle_ctime_may_differ_from_path_but_a_swapped_file_is_refused(self):
        real = mb.os.fstat

        def shifted(change):
            def stat(fd):
                i = real(fd)
                return SimpleNamespace(st_dev=i.st_dev, st_ino=i.st_ino + change, st_size=i.st_size,
                                       st_mtime_ns=i.st_mtime_ns, st_ctime_ns=i.st_ctime_ns + 100, st_mode=i.st_mode)
            return stat
        with patch.object(mb.os, "fstat", shifted(0)):
            self.backend()._verify_file(str(self.weights))
        with patch.object(mb.os, "fstat", shifted(1)), self.assertRaisesRegex(mb.BackendError, "before verification"):
            self.backend()._verify_file(str(self.weights))

    def test_insufficient_context_or_missing_version_never_sends_passage(self):
        self.props["default_generation_settings"]["n_ctx"] = 4096
        with self.assertRaisesRegex(mb.BackendError, "smaller than requested"):
            self.generate(self.backend())
        self.props.pop("build_info")
        with self.assertRaisesRegex(mb.BackendError, "build and per-slot"):
            self.generate(self.backend())
        self.assertTrue(all(method == "GET" for method, _, _ in self.calls))

    def test_reported_counts_enforce_requested_window_even_in_larger_slot(self):
        self.props["default_generation_settings"]["n_ctx"] = 32768
        self.answer["usage"]["prompt_tokens"] = 8180
        with self.assertRaisesRegex(mb.BackendError, "do not fit"):
            self.generate(self.backend())
        self.answer.pop("usage")
        with self.assertRaisesRegex(mb.BackendError, "do not fit"):
            self.generate(self.backend())

    def test_unreported_or_substituted_model_in_response_rejected(self):
        for tag in (None, "another"):
            self.answer["model"] = tag
            with self.subTest(tag=tag), self.assertRaisesRegex(mb.BackendError, "model id that answered"):
                self.generate(self.backend())

    def test_rechecks_weights_and_build_after_generation(self):
        self.after_generation = lambda: self.weights.write_bytes(b"GGUF other longer weights")
        with self.assertRaisesRegex(mb.BackendError, "pinned SHA-256"):
            self.generate(self.backend())
        self.weights.write_bytes(self.data)
        self.after_generation = lambda: self.props.update(build_info="b124-def")
        with self.assertRaisesRegex(mb.BackendError, "changed"):
            self.generate(self.backend())

    def test_on_and_advertised_levels_require_evidence_but_do_not_return_reasoning(self):
        message = self.answer["choices"][0]["message"]
        with self.assertRaisesRegex(mb.BackendError, "no indication"):
            self.generate(self.backend("high"))
        message["reasoning_content"] = "runtime indication"
        for setting in ("on", "high"):
            result = self.generate(self.backend(setting))
            body = next(body for method, path, body in reversed(self.calls) if method == "POST")
            self.assertEqual(body["chat_template_kwargs"], {"enable_thinking": True})
            self.assertEqual(body["max_tokens"], 4096)
            self.assertEqual(body.get("reasoning_effort"), "high" if setting == "high" else None)
            self.assertNotIn("runtime indication", str(result))
        with self.assertRaisesRegex(mb.BackendError, "does not advertise"):
            self.generate(self.backend("medium"))
        with self.assertRaisesRegex(mb.BackendError, "disable"):
            self.generate(self.backend("off"))
