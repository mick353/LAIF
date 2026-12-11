"""Whole-document recovery tests, including a real CLI process killed during a model call."""
import contextlib
from collections import Counter
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import io
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

from scripts import laif_local_read as reader
from scripts import laif_review_local_scan as viewer
from scripts import laif_scan_local_readings as scanner
from scripts.laif_scan_checkpoint import open_checkpoint
from tests.test_scan_local_readings import DENIAL, GRANT, TAIL, LocalTransport, MODEL


class ScanRecoveryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.source = self.dir / "article.txt"
        self.source.write_bytes("\n".join((GRANT, DENIAL, TAIL)).encode())
        self.checkpoint = self.dir / "reading.sqlite"
        self.model = LocalTransport()

    def scan(self, **kwargs):
        with open_checkpoint(self.checkpoint) as journal, patch.object(reader, "request", side_effect=self.model):
            return scanner.scan(self.source, "Q3.0", MODEL, 11434, window_bytes=36, checkpoint=journal, **kwargs)

    def test_failed_and_deferred_windows_retry_without_repeating_valid_work(self):
        def malformed(passage):
            if DENIAL in passage:
                return {"label": "EXPLICIT", "reason": "fixture", "evidence": []}
            return self.model.document_answer(passage)

        self.model.answer = malformed
        partial = self.scan(max_windows=2)
        self.assertEqual([r["status"] for r in partial["windows"]], ["read", "failed", "deferred"])
        self.model.answer = self.model.document_answer
        resumed = self.scan()
        self.assertEqual(resumed["processing_history"]["checkpoint_windows"], [1])
        self.assertEqual(resumed["processing_history"]["new_model_windows"], [2, 3])
        self.assertEqual([w["window_id"] for w in resumed["windows"]], [1, 2, 3])
        self.assertEqual(resumed["windows"][0]["receipt"], partial["windows"][0]["receipt"])
        self.assertEqual(Counter(s.strip() for s in self.model.passages), Counter({GRANT: 1, DENIAL: 2, TAIL: 1}))
        self.assertTrue(resumed["coverage"]["all_windows_read"])
        self.assertEqual(viewer.verify(resumed, self.source), self.source.read_text(encoding="utf-8"))
        self.model.passages.clear()
        capped = self.scan(max_windows=1)
        self.assertEqual([r["status"] for r in capped["windows"]], ["read", "deferred", "deferred"])
        self.assertEqual(self.model.passages, [])

    def test_valid_previous_report_can_seed_without_changing_the_old_file(self):
        with patch.object(reader, "request", side_effect=self.model):
            previous = scanner.scan(self.source, "Q3.0", MODEL, 11434, window_bytes=36, max_windows=1)
        previous["method"]["scanner_sha256"] = "8b27ca8e3f05f9ba46794d34dd75955a5f240c7c052333d04d03b22260dad4f2"
        previous["method_id"] = reader.sha(reader.encoded(previous["method"]))
        old = self.dir / "first.json"
        data = reader.encoded(previous)
        old.write_bytes(data)
        result = self.scan(resume_from=old)
        self.assertEqual(result["processing_history"]["previous_scan_windows"], [1])
        self.assertEqual(result["processing_history"]["previous_scan_sha256"], reader.sha(data))
        self.assertEqual(result["processing_history"]["new_model_windows"], [2, 3])
        self.assertEqual(old.read_bytes(), data)
        self.assertEqual(self.scan()["processing_history"]["checkpoint_windows"], [1, 2, 3])

    def test_corrupt_body_and_changed_request_repaired_with_preserved_evidence(self):
        original = self.scan()
        body = original["windows"][1]["receipt"]
        body["method"]["request_sha256"] = "0" * 64
        forged = reader.encoded(body)
        with contextlib.closing(sqlite3.connect(self.checkpoint)) as db, db:
            db.execute("UPDATE receipts SET body = ? WHERE window_id = 1", (b"damaged JSON",))
            db.execute("UPDATE receipts SET body = ?, sha256 = ? WHERE window_id = 2", (forged, reader.sha(forged)))
        self.model.passages.clear()
        recovered = self.scan()
        self.assertEqual(recovered["processing_history"]["damaged_checkpoint_windows"], [1, 2])
        self.assertEqual(recovered["processing_history"]["new_model_windows"], [1, 2])
        self.assertEqual(recovered["processing_history"]["checkpoint_windows"], [3])
        self.assertEqual([s.strip() for s in self.model.passages], [GRANT, DENIAL])
        with contextlib.closing(sqlite3.connect(self.checkpoint)) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM receipts").fetchone(), (3,))
            self.assertEqual(db.execute("SELECT body FROM damaged ORDER BY window_id").fetchall(),
                             [(b"damaged JSON",), (forged,)])
        self.assertIsNotNone(viewer.verify(recovered, self.source))

    def test_mismatched_bytes_model_runtime_and_options_are_rejected_before_generation(self):
        self.scan(max_windows=1)
        original = self.source.read_bytes()
        before = list(self.model.passages)
        self.source.write_bytes(original + b"\r\n")
        with self.assertRaisesRegex(ValueError, "Checkpoint source"):
            self.scan()
        self.source.write_bytes(original)
        for field, change in (("digest", "2" * 64), ("version", "new-version")):
            with self.subTest(field=field), patch.object(self.model, field, change):
                with self.assertRaisesRegex(ValueError, "Checkpoint source"):
                    self.scan()
        for kwargs in ({"gpu_layers": 17}, {"protocol": reader.PROTOCOL}):
            with self.subTest(kwargs=kwargs), self.assertRaisesRegex(ValueError, "Checkpoint source"):
                self.scan(**kwargs)
        self.assertEqual(self.model.passages, before)
        self.assertEqual(self.scan()["processing_history"]["checkpoint_windows"], [1])

    def test_corrupt_report_and_foreign_sqlite_file_fail_without_model_generation(self):
        previous = self.scan(max_windows=1)
        previous["coverage"]["all_windows_read"] = True
        path = self.dir / "tampered.json"
        path.write_bytes(reader.encoded(previous))
        calls = list(self.model.passages)
        with self.assertRaisesRegex(ValueError, "coverage"):
            self.scan(resume_from=path)
        self.assertEqual(self.model.passages, calls)
        foreign = self.dir / "different.sqlite"
        with contextlib.closing(sqlite3.connect(foreign)) as db, db:
            db.execute("CREATE TABLE unrelated(v TEXT)")
            db.execute("INSERT INTO unrelated VALUES ('retain')")
        original = foreign.read_bytes()
        with self.assertRaisesRegex(ValueError, "not a supported LAIF"), open_checkpoint(foreign):
            self.fail("An unrelated database must remain unmodified.")
        self.assertEqual(foreign.read_bytes(), original)

    def test_journal_and_evidence_paths_cannot_alias(self):
        args = [str(self.source), "--component", "Q3.0", "--model", MODEL, "--checkpoint", str(self.checkpoint)]
        for dest in (self.checkpoint, Path(str(self.checkpoint) + "-journal")):
            with self.subTest(dest=dest), self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
                scanner.main(args + ["--output", str(dest)])
            self.assertFalse(self.checkpoint.exists())
        original = self.source.read_bytes()
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
            scanner.main(args[:5] + ["--checkpoint", str(self.source), "--output", str(self.dir / "o.json")])
        self.assertEqual(self.source.read_bytes(), original)

    def test_missing_model_returns_blocked_then_recovers_prior_windows_when_service_returns(self):
        self.scan(max_windows=1)
        with open_checkpoint(self.checkpoint) as journal, patch.object(reader, "request", side_effect=ConnectionError("offline")):
            offline = scanner.scan(self.source, "Q3.0", MODEL, 11434, window_bytes=36, checkpoint=journal)
        self.assertTrue(all(w["status"] == "blocked" for w in offline["windows"]))
        self.assertEqual(offline["witness_index"], [])
        self.assertEqual(self.scan()["processing_history"]["checkpoint_windows"], [1])

    def test_two_processes_and_a_killed_model_request(self):
        # Exercise the normal Python CLI, its real loopback transport, disk transactions and OS locking.
        suspended, release = threading.Event(), threading.Event()
        visits = Counter()
        fixture = self.model

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                self.respond(None)

            def do_POST(self):
                size = int(self.headers["Content-Length"])
                self.respond(json.loads(self.rfile.read(size)))

            def respond(self, body):
                endpoint = self.path.removeprefix("/api/")
                if endpoint == "generate":
                    passage = json.loads(body["prompt"])["passage"].strip()
                    visits[passage] += 1
                    if passage == DENIAL and visits[passage] == 1:
                        suspended.set()
                        release.wait(timeout=25)
                result = reader.encoded(fixture(0, endpoint, body))
                with contextlib.suppress(ConnectionError):
                    self.send_response(200)
                    self.send_header("Content-Length", str(len(result)))
                    self.end_headers()
                    self.wfile.write(result)

            def log_message(self, fmt, *args):
                pass

        with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            output = self.dir / "final.json"
            args = [sys.executable, "-X", "utf8", scanner.__file__, str(self.source), "--component", "Q3.0",
                    "--backend", "ollama", "--model", MODEL, "--port", str(server.server_port), "--window-bytes", "36",
                    "--checkpoint", str(self.checkpoint), "--output", str(output)]
            proc = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            try:
                self.assertTrue(suspended.wait(timeout=12), "First CLI did not reach its second window.")
                other = subprocess.run(args[:-1] + [str(self.dir / "racing.json")], capture_output=True, timeout=12)
                self.assertEqual(other.returncode, 2, other.stderr)
                self.assertIn(b"Another process", other.stderr)
                self.assertFalse((self.dir / "racing.json").exists())
                proc.kill()
                proc.communicate(timeout=8)
                self.assertFalse(output.exists())
                release.set()
                resumed = subprocess.run(args, capture_output=True, timeout=15)
                self.assertEqual(resumed.returncode, 0, resumed.stderr)
                self.assertIn(b"reused verified reading", resumed.stderr)
                after = json.loads(output.read_bytes())
                self.assertEqual(after["processing_history"]["checkpoint_windows"], [1])
                self.assertEqual(after["processing_history"]["new_model_windows"], [2, 3, 4, 5])
                self.assertEqual(after["method"]["long_line_policy"], scanner.BOUNDARY_CONTEXT)
                boundaries = after["windows"][3:]
                self.assertTrue(all(w["boundary_context"] for w in boundaries))
                text, _ = reader.read_source(self.source)
                expected = Counter({GRANT: 1, DENIAL: 2, TAIL: 1})
                expected.update(text[w["start_offset"]:w["end_offset"]].strip() for w in boundaries)
                self.assertEqual(visits, expected)
                self.assertEqual([w["window_ids"] for w in after["witness_index"]], [[1], [2]])
                self.assertIsNotNone(viewer.verify(after, self.source))
            finally:
                release.set()
                if proc.poll() is None:
                    proc.kill()
                proc.communicate()
                server.shutdown()
                thread.join(timeout=3)


if __name__ == "__main__":
    unittest.main()
