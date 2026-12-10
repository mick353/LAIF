"""Opt-in cloud backend (decision D2) against a loopback stub of the Anthropic Messages API. No network."""
import hashlib
import io
import json
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from scripts import laif_cloud_backend as cloud
from scripts import laif_decomposed_read as dr
from scripts import laif_model_backend as mb
from scripts import laif_reader_benchmark as bench
from tests.test_decomposed_read import stub_answer
from tests.test_reader_eval import TEXTS, packet

ROOT = Path(__file__).resolve().parents[1]
ENV = {"ANTHROPIC_API_KEY": "test-key-not-real"}


class MessagesStub:
    """Loopback stand-in for POST /v1/messages; records every request it receives."""

    def __init__(self, answer, stop="end_turn", model=None, fail_first=0):
        state = self
        self.requests, self.fail_first = [], fail_first

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                state.requests.append((self.path, dict(self.headers), body))
                if state.fail_first:
                    state.fail_first -= 1
                    raw = b'{"type":"error","error":{"type":"overloaded_error","message":"busy"}}'
                    self.send_response(529)
                    self.send_header("retry-after", "0")
                else:
                    text = answer(body)
                    raw = json.dumps({"id": "msg_1", "type": "message", "role": "assistant", "model": model or body["model"],
                                      "content": [{"type": "thinking", "thinking": "", "signature": "x"},
                                                  {"type": "text", "text": text}],
                                      "stop_reason": stop, "usage": {"input_tokens": 900, "output_tokens": 120}}).encode()
                    self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

        self.httpd = HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
        self.endpoint = ("http", "127.0.0.1", self.httpd.server_port)

    def close(self):
        self.httpd.shutdown()
        self.httpd.server_close()


def decomposed_answer(body):
    # The stub server in test_decomposed_read expects chat-completions bodies; adapt.
    return stub_answer({"messages": [{"content": body["system"]}, {"content": body["messages"][0]["content"]}]})


class CloudBackendTests(unittest.TestCase):
    def stub(self, **kw):
        server = MessagesStub(kw.pop("answer", decomposed_answer), **kw)
        self.addCleanup(server.close)
        return server

    def backend(self, server, **kw):
        kw.setdefault("stream", io.StringIO())
        return cloud.CloudBackend(endpoint=server.endpoint, acknowledged=True, environ=ENV, **kw)

    def test_refuses_without_explicit_opt_in_or_key(self):
        with self.assertRaises(ValueError):
            cloud.CloudBackend(environ=ENV, stream=io.StringIO())
        with self.assertRaises(ValueError):
            cloud.CloudBackend(acknowledged=True, environ={}, stream=io.StringIO())
        with self.assertRaises(ValueError):
            cloud.CloudBackend(acknowledged=True, environ=ENV, effort="extreme", stream=io.StringIO())

    def test_every_run_prints_the_notice(self):
        out = io.StringIO()
        cloud.CloudBackend(acknowledged=True, environ=ENV, stream=out)
        self.assertIn("leaves this", out.getvalue())
        self.assertIn(cloud.HOST, out.getvalue())

    def test_request_shape_and_key_never_reach_records(self):
        server = self.stub()
        with tempfile.TemporaryDirectory() as tmp:
            records = Path(tmp) / "rec.jsonl"
            live = mb.RecordingBackend(self.backend(server), records)
            path = Path(tmp) / "r4.txt"
            path.write_bytes(TEXTS["R4"].encode())
            receipt = dr.read_with_backend(path, "A.1.0", live)
            stored = records.read_text()
        route, headers, body = server.requests[0]
        self.assertEqual(route, "/v1/messages")
        self.assertEqual(headers["x-api-key"], ENV["ANTHROPIC_API_KEY"])
        self.assertEqual(headers["anthropic-version"], cloud.API_VERSION)
        self.assertEqual(body["model"], cloud.DEFAULT_MODEL)
        self.assertEqual(body["output_config"]["format"], {"type": "json_schema", "schema": dr.SCHEMA})
        self.assertEqual(body["output_config"]["effort"], "high")
        self.assertNotIn("temperature", body)
        self.assertEqual(body["max_tokens"], cloud.DEFAULT_MAX_OUTPUT_TOKENS)
        self.assertEqual(receipt["reading"]["label"], "MIXED")
        self.assertEqual(receipt["method"]["backend"], "cloud")
        self.assertEqual(receipt["method"]["location"], f"external: {cloud.HOST}")
        self.assertNotIn(ENV["ANTHROPIC_API_KEY"], stored)
        self.assertNotIn(ENV["ANTHROPIC_API_KEY"], json.dumps(receipt))

    def test_refusal_truncation_and_wrong_model_are_not_answers(self):
        for kw in ({"stop": "refusal"}, {"stop": "max_tokens"}):
            server = self.stub(answer=lambda body: "{}", **kw)
            answer = self.backend(server).generate("s", "p", {"type": "object"}, 100)
            self.assertNotEqual(answer["finish"], "stop")
            self.assertIsNone(answer["text"])
        with self.assertRaises(cloud.CloudError):
            self.backend(self.stub(answer=lambda body: "{}", model="another-model")).generate("s", "p", {"type": "object"}, 100)

    def test_overloaded_answers_are_retried(self):
        server = self.stub(answer=lambda body: "{}", fail_first=2)
        answer = self.backend(server).generate("s", "p", {"type": "object"}, 100)
        self.assertEqual((answer["finish"], len(server.requests)), ("stop", 3))

    def test_benchmark_run_replays_offline_byte_identically(self):
        server = self.stub()
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d / "packet.json").write_bytes(json.dumps(packet()).encode())
            digest = hashlib.sha256((d / "packet.json").read_bytes()).hexdigest()
            (d / "texts.jsonl").write_text("".join(json.dumps({"id": k, "text": v}) + "\n" for k, v in TEXTS.items()))
            records = d / "rec.jsonl"
            live = mb.RecordingBackend(self.backend(server), records)
            texts = {k: v for k, v in TEXTS.items()}
            predictions = bench.run(packet(), texts, lambda path, component: dr.read_with_backend(path, component, live))
            # Bytes, as the benchmark writes them: write_text would emit CRLF on Windows.
            (d / "live.jsonl").write_bytes("".join(json.dumps(p, sort_keys=True) + "\n" for p in predictions).encode("utf-8"))
            server.close()
            args = [str(d / "packet.json"), str(d / "texts.jsonl"), "--expect-packet-sha256", digest,
                    "--model", cloud.DEFAULT_MODEL, "--reading-profile", "decomposed", "--backend", "replay",
                    "--records", str(records), "--predictions", str(d / "replay.jsonl"), "--no-score"]
            self.assertEqual(bench.main(args), 0)
            self.assertEqual((d / "live.jsonl").read_bytes(), (d / "replay.jsonl").read_bytes())
            self.assertEqual([p["label"] for p in predictions], ["EXPLICIT", "CONTRARY", "UNRESOLVED", "MIXED"])

    def test_off_by_default_and_outside_the_gate(self):
        parser = __import__("argparse").ArgumentParser()
        mb.add_arguments(parser)
        self.assertEqual(parser.parse_args([]).backend, "server")
        with self.assertRaises(ValueError):  # chosen but not confirmed
            mb.from_arguments(parser.parse_args(["--backend", "cloud"]), cloud.DEFAULT_MODEL, {})
        for gate_file in ("scripts/laif_verify.py", "test_real_world.py"):
            self.assertNotIn("laif_cloud_backend", (ROOT / gate_file).read_text(encoding="utf-8"))
        importers = [p.relative_to(ROOT).as_posix() for root in ("scripts", "laif_engine") for p in (ROOT / root).rglob("*.py")
                     if "laif_cloud_backend" in p.read_text(encoding="utf-8") and p.name != "laif_cloud_backend.py"]
        self.assertEqual(importers, ["scripts/laif_model_backend.py"])


if __name__ == "__main__":
    unittest.main()
