"""Model backend selection, local-server reading, sealed records and replay (no real model)."""
import json
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from scripts import laif_local_read as reader
from scripts import laif_model_backend as mb

ANSWER = {"label": "MIXED", "reason": "A narrower exception applies.", "evidence": [
    {"direction": "EXPLICIT", "quote": "We give reasons."},
    {"direction": "CONTRARY", "quote": "Sealed cases receive no reasons."}]}


class StubServer:
    """Minimal chat-completions server on loopback."""

    def __init__(self, finish="stop", content=None, models=("stub-model",)):
        state = self
        self.requests = []

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def _send(self, body):
                raw = json.dumps(body).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def do_GET(self):
                self._send({"data": [{"id": m} for m in models]})

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                state.requests.append((self.path, body, self.headers.get("Authorization")))
                text = json.dumps(ANSWER) if content is None else content(body) if callable(content) else content
                self._send({"choices": [{"message": {"content": text}, "finish_reason": finish}],
                            "usage": {"prompt_tokens": 100, "completion_tokens": 40}})

        self.httpd = HTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.httpd.server_port}/v1"
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def close(self):
        self.httpd.shutdown()
        self.httpd.server_close()


class ModelBackendTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.dir = Path(scratch.name)
        self.path = self.dir / "notice.txt"
        self.path.write_bytes("Intro\nWe give reasons.\nSealed cases receive no reasons.\n".encode())

    def server(self, **kw):
        server = StubServer(**kw)
        self.addCleanup(server.close)
        return server

    def test_local_server_reading_is_grounded(self):
        server = self.server()
        backend = mb.LocalServerBackend(server.url, "stub-model", options={"seed": 42, "temperature": 0})
        result = reader.assess_with_backend(self.path, "A.1.2", backend, 2, 3)
        self.assertEqual(result["reading"]["label"], "MIXED")
        self.assertEqual(result["method"]["location"], "local")
        self.assertIn("not pinned", result["method"]["identity_basis"])
        path, body, auth = server.requests[0]
        self.assertEqual(path, "/v1/chat/completions")
        self.assertEqual(body["response_format"]["json_schema"]["schema"], reader.SCHEMA)
        self.assertEqual((body["seed"], body["temperature"], auth), (42, 0, None))
        self.assertEqual(result["method"]["backend"], "local-server")

    def test_only_servers_on_this_machine_are_accepted(self):
        for url in ("http://models.example.com/v1", "https://127.0.0.1:8080/v1", "http://10.0.0.5:8080/v1"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                mb.LocalServerBackend(url, "m")
        for url in ("http://localhost:8080/v1", "http://[::1]:8080/v1", "http://127.0.0.1:8080/v1"):
            self.assertEqual(mb.LocalServerBackend(url, "m").prefix, "/v1")
        with self.assertRaisesRegex(ValueError, "weights_sha256"):
            mb.LocalServerBackend("http://127.0.0.1:1/v1", "m", weights_sha256="xyz")

    def test_incomplete_unlisted_or_ungrounded_answers_fail(self):
        backend = mb.LocalServerBackend(self.server(finish="length").url, "stub-model")
        with self.assertRaises(mb.BackendError):
            reader.assess_with_backend(self.path, "A.1.2", backend, 2, 3)
        with self.assertRaisesRegex(mb.BackendError, "does not list"):
            mb.LocalServerBackend(self.server().url, "other-model").identity()
        invented = json.dumps({"label": "EXPLICIT", "reason": "r", "evidence": [{"direction": "EXPLICIT", "quote": "We always explain."}]})
        backend = mb.LocalServerBackend(self.server(content=invented).url, "stub-model")
        with self.assertRaises(ValueError):
            reader.assess_with_backend(self.path, "A.1.2", backend, 2, 3)

    def test_recorded_reading_replays_byte_identically_without_a_model(self):
        records = self.dir / "records.jsonl"
        server = self.server()
        live = mb.RecordingBackend(mb.LocalServerBackend(server.url, "stub-model", options={"seed": 1}), records)
        original = reader.assess_with_backend(self.path, "A.1.2", live, 2, 3)
        server.close()
        first = reader.assess_with_backend(self.path, "A.1.2", mb.ReplayBackend(records), 2, 3)
        second = reader.assess_with_backend(self.path, "A.1.2", mb.ReplayBackend(records), 2, 3)
        self.assertEqual(json.dumps(first, sort_keys=True), json.dumps(second, sort_keys=True))
        self.assertEqual(first["reading"], original["reading"])
        self.assertTrue(first["method"]["replayed"])
        with self.assertRaisesRegex(mb.BackendError, "No sealed reading record"):
            reader.assess_with_backend(self.path, "A.1.0", mb.ReplayBackend(records), 2, 3)

    def test_tampered_records_are_rejected(self):
        records = self.dir / "records.jsonl"
        live = mb.RecordingBackend(mb.LocalServerBackend(self.server().url, "stub-model"), records)
        reader.assess_with_backend(self.path, "A.1.2", live, 2, 3)
        rec = json.loads(records.read_text())
        rec["response"]["text"] = rec["response"]["text"].replace("MIXED", "EXPLICIT")
        records.write_text(json.dumps(rec) + "\n")
        with self.assertRaisesRegex(mb.BackendError, "seal"):
            mb.ReplayBackend(records)

    def test_command_line_replay(self):
        import subprocess
        import sys
        records = self.dir / "records.jsonl"
        live = mb.RecordingBackend(mb.LocalServerBackend(self.server().url, "stub-model",
                                                              options={"seed": 42, "temperature": 0, "num_ctx": 8192}), records)
        reader.assess_with_backend(self.path, "A.1.2", live, 2, 3)
        root = Path(__file__).resolve().parents[1]
        done = subprocess.run([sys.executable, "-B", str(root / "scripts/laif_local_read.py"), str(self.path),
                               "--component", "A.1.2", "--model", "stub-model", "--start-line", "2", "--end-line", "3",
                               "--backend", "replay", "--records", str(records)], capture_output=True, cwd=root)
        self.assertEqual(done.returncode, 0, done.stderr.decode())
        self.assertEqual(json.loads(done.stdout)["reading"]["label"], "MIXED")


if __name__ == "__main__":
    unittest.main()


class BackendScanTests(unittest.TestCase):
    """Whole-document scans through the backend layer: live, recorded, replayed and reviewed offline."""

    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.dir = Path(scratch.name)
        self.path = self.dir / "policy.txt"
        self.path.write_text("We give reasons.\nThe board meets monthly.\nWe give reasons.\n", encoding="utf-8")
        def answer(body):
            if "We give reasons." in body["messages"][1]["content"]:
                return json.dumps({"label": "EXPLICIT", "reason": "Reasons are given.",
                                   "evidence": [{"direction": "EXPLICIT", "quote": "We give reasons."}]})
            return json.dumps({"label": "UNRESOLVED", "reason": "Not about reasons.", "evidence": []})
        self.server = StubServer(content=answer)
        self.addCleanup(self.server.close)

    def scan(self, backend):
        from scripts import laif_scan_local_readings as scanner
        return scanner.scan(self.path, "A.1.2", "unused", window_bytes=26, backend=backend)

    def test_scan_records_replays_and_verifies_offline(self):
        from scripts import laif_review_local_scan as review
        records = self.dir / "records.jsonl"
        live = mb.RecordingBackend(mb.LocalServerBackend(self.server.url, "stub-model", options={"seed": 42}), records)
        first = self.scan(live)
        self.assertEqual(first["coverage"]["windows_planned"], 3)
        self.assertEqual(first["status"], "PROVISIONAL_REVIEW_REQUIRED")
        self.assertEqual(first["method"]["backend"], "local-server")
        self.assertEqual(first["coverage"]["accepted_window_opinion_counts"], {"EXPLICIT": 2, "UNRESOLVED": 1})
        review.verify(first, self.path)
        self.server.close()
        replay_a = self.scan(mb.ReplayBackend(records))
        replay_b = self.scan(mb.ReplayBackend(records))
        self.assertEqual(json.dumps(replay_a, sort_keys=True), json.dumps(replay_b, sort_keys=True))
        self.assertEqual(replay_a["status"], "PROVISIONAL_REVIEW_REQUIRED")
        self.assertEqual([w["receipt"]["reading"] for w in replay_a["windows"] if w["status"] == "read"],
                         [w["receipt"]["reading"] for w in first["windows"] if w["status"] == "read"])
        review.verify(replay_a, self.path)

    def test_edited_backend_receipt_fails_offline_review(self):
        from scripts import laif_review_local_scan as review
        report = self.scan(mb.LocalServerBackend(self.server.url, "stub-model"))
        report["windows"][0]["receipt"]["method"]["request_sha256"] = "0" * 64
        with self.assertRaises(Exception):
            review.verify(report, self.path)


class BackendSessionTests(unittest.TestCase):
    """Whole-document consultation sessions (#182) through a local chat-completions server."""

    def setUp(self):
        from scripts import laif_llm_session as session
        self.session = session
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.folder = Path(scratch.name) / "session"
        self.manifest = {"source_sha256": "2" * 64, "extracted_text_sha256": "3" * 64,
                         "backend": "builtin", "units": [], "limitations": []}
        self.server = StubServer(content='{"answer":"yes"}')
        self.addCleanup(self.server.close)

    def payload(self, s):
        return {"model": s.model, "options": s.options, "system": "Read the source.",
                "prompt": "The panel may withdraw a decision.", "format": {"type": "object"}}

    def test_session_reads_through_local_server_and_replays_offline(self):
        backend = mb.LocalServerBackend(self.server.url, "stub-model")
        live = self.session.Session(self.folder, self.manifest, "ignored", None, None, ["Q3.0"], backend=backend)
        self.assertEqual(live.plan["model"], "stub-model")
        self.assertEqual(live.plan["backend"]["backend"], "local-server")
        self.assertIsNone(live.plan["model_digest"])
        self.assertEqual(live.ask("q1", self.payload(live), lambda v: v), {"answer": "yes"})
        sent = self.server.requests[-1][1]
        self.assertEqual(sent["max_tokens"], live.options["num_predict"])
        self.server.close()
        offline = self.session.Session(self.folder, self.manifest, None, None, None, None, offline=True, passage_bytes=None)
        self.assertEqual(offline.ask("q1", self.payload(offline), lambda v: v), {"answer": "yes"})
        with self.assertRaises(self.session.ReadingFailure):
            offline.ask("q2", self.payload(offline), lambda v: v)

    def test_unfinished_server_answer_is_rejected_and_recorded(self):
        self.server.close()
        server = StubServer(content='{"answer":"yes"}', finish="length")
        self.addCleanup(server.close)
        live = self.session.Session(self.folder, self.manifest, "x", None, None, ["Q3.0"],
                                    backend=mb.LocalServerBackend(server.url, "stub-model"))
        with self.assertRaises(self.session.ReadingFailure):
            live.ask("q1", self.payload(live), lambda v: v)
        self.assertTrue(any((self.folder / "session-rejections" / "q1").glob("*.sha256")))


class DirectedProfileTests(unittest.TestCase):
    def test_directed_profile_sends_its_own_instruction_and_earlier_profiles_are_unchanged(self):
        self.assertIs(reader.instruction_for(reader.ORIGINAL_PROTOCOL), reader.INSTRUCTION)
        self.assertIs(reader.instruction_for(reader.PROTOCOL), reader.INSTRUCTION)
        self.assertEqual(reader.READING_PROFILES["directed"], reader.DIRECTED_PROTOCOL)
        server = StubServer()
        self.addCleanup(server.close)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "notice.txt"
            path.write_bytes("Intro\nWe give reasons.\nSealed cases receive no reasons.\n".encode())
            backend = mb.LocalServerBackend(server.url, "stub-model")
            result = reader.assess_with_backend(path, "A.1.2", backend, 2, 3, reader.DIRECTED_PROTOCOL)
        sent = server.requests[-1][1]["messages"]
        self.assertEqual(sent[0]["content"], reader.DIRECTED_INSTRUCTION)
        self.assertIn("component_scope", json.loads(sent[1]["content"]))
        self.assertEqual(result["method"]["system_prompt_sha256"], reader.sha(reader.DIRECTED_INSTRUCTION.encode()))
        self.assertEqual(result["method"]["reading_protocol"], reader.DIRECTED_PROTOCOL)
