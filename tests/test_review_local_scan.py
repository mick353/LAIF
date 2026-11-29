import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from scripts import laif_local_read as reader
from scripts import laif_review_local_reading as reading_viewer
from scripts import laif_review_local_scan as viewer
from scripts import laif_scan_local_readings as scanner
from tests.test_scan_local_readings import DENIAL, GRANT, INTRO, TAIL, LocalTransport, MODEL


class ReviewLocalScanTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.source = Path(scratch.name, "policy.md")
        self.source.write_bytes("\r\n".join([INTRO, GRANT, DENIAL, TAIL]).encode())

    def scan(self, transport=None, **kwargs):
        with patch.object(reader, "request", side_effect=transport or LocalTransport()):
            return scanner.scan(self.source, "A.1.0", MODEL, **kwargs)

    def test_complete_source_context_read_offline_and_cues(self):
        record = self.scan()
        with patch.object(reader, "request", side_effect=AssertionError("Unexpected online request")):
            text = viewer.review(record, self.source, 1)
        self.assertIn("Coverage: 1 of 1 windows", text)
        self.assertIn("Provisional reading: both directions", text)
        self.assertIn("Complete source context", text)
        self.assertIn(TAIL, text)
        self.assertNotIn("only promise notification", text)
        with self.assertRaisesRegex(ValueError, "existing window"):
            viewer.review(record, self.source, 2)

    def test_fact_profile_round_trips_context_and_positive_basis_without_model(self):
        def transport(port, endpoint, data=None):
            if endpoint != "generate":
                return LocalTransport()(port, endpoint, data)
            request = json.loads(data["prompt"])
            self.assertEqual(request["propositions"][1]["text"], GRANT)
            granted, _, contextual, *_ = reader.FACT_TYPES["A.1.0"]
            facts = [{"kind": contextual, "units": [1]}, {"kind": granted, "units": [2]}]
            answer = {"facts": facts, "reason": "The second line promises reasons."}
            return {"model": MODEL, "done": True, "done_reason": "stop", "response": json.dumps(answer)}

        scan = self.scan(transport, protocol=reader.EVIDENCE_PROTOCOL)
        receipt = scan["windows"][0]["receipt"]
        previous = self.source.parent / "previous.json"
        previous.write_bytes(reader.encoded(scan))
        def reuse_transport(port, endpoint, data=None):
            self.assertNotEqual(endpoint, "generate")
            return transport(port, endpoint, data)
        resumed = self.scan(reuse_transport, protocol=reader.EVIDENCE_PROTOCOL, resume_from=previous)
        self.assertEqual(resumed["processing_history"]["previous_scan_windows"], [1])
        self.assertEqual(resumed["witness_index"], scan["witness_index"])
        with patch.object(reader, "request", side_effect=AssertionError("Unexpected model call")):
            for text in (viewer.review(scan, self.source, 1), reading_viewer.review(receipt, self.source)):
                self.assertIn("Other wording the model considered", text)
                self.assertIn("outcome or general information only | extracted line 1", text)
                self.assertIn(GRANT, text)
                self.assertIn(INTRO, text)
            self.assertEqual(len(scan["witness_index"]), 1)
            receipt["proposition_selection"]["facts"][1]["units"] = [4]
            with self.assertRaises(ValueError):
                viewer.review(scan, self.source, 1)
            with self.assertRaises(ValueError):
                reading_viewer.review(receipt, self.source)

    def test_generic_generation_is_blocked_but_saved_fact_readings_open(self):
        def transport(port, endpoint, data=None):
            if endpoint != "generate":
                return LocalTransport()(port, endpoint, data)
            answer = {"facts": [{"kind": "related_activity_only", "units": [1]}],
                      "reason": "This source leaves the selected component open."}
            return {"model": MODEL, "done": True, "done_reason": "stop", "response": json.dumps(answer)}

        with patch.object(reader, "request", side_effect=AssertionError("Unexpected model call")):
            with self.assertRaisesRegex(ValueError, "--reading-profile standard"):
                scanner.scan(self.source, "Q2.2", MODEL, protocol=reader.EVIDENCE_PROTOCOL)
        # Build a generic receipt in the original frozen format, then use today's ordinary offline reviewers.
        with (patch.object(reader, "check_generation_support"), patch.object(reader, "request", side_effect=transport)):
            old = scanner.scan(self.source, "Q2.2", MODEL, protocol=reader.EVIDENCE_PROTOCOL)
        with patch.object(reader, "request", side_effect=AssertionError("Unexpected model call")):
            self.assertIn("related activity only", reading_viewer.review(old["windows"][0]["receipt"], self.source))
            self.assertIn("related activity only", viewer.review(old, self.source, 1))

    def test_verify_historical_protocol(self):
        record = self.scan()
        receipt = record["windows"][0]["receipt"]
        method = receipt["method"]
        method.pop("reading_protocol")
        body = reader.read_source(self.source)[0]
        method["request_sha256"] = reader.sha(reader.encoded(reader.make_payload(
            "A.1.0", body, MODEL, method["options"], reader.ORIGINAL_PROTOCOL)))
        self.assertIn("1 of 1 windows", viewer.review(record, self.source))

    def test_mismatched_source_and_inconsistent_receipts_fail(self):
        record = self.scan()
        for path, value in [(("method_id",), "bad"), (("method", "component"), "other"),
                            (("source", "extracted_text_sha256"), "bad"), (("windows", 0, "start_line"), 3),
                            (("windows", 0, "receipt", "method", "request_sha256"), "bad"),
                            (("windows", 0, "receipt", "reading", "witnesses", 0, "quote_sha256"), "bad"),
                            (("coverage", "windows_planned"), 9), (("witness_index",), []),
                            (("status",), "IDENTITY_UNVERIFIED")]:
            with self.subTest(path=path):
                altered = copy.deepcopy(record)
                parent = altered
                for key in path[:-1]:
                    parent = parent[key]
                parent[path[-1]] = value
                with self.assertRaises(ValueError):
                    viewer.review(altered, self.source)
        self.source.write_bytes(b"A different document entirely, after the original scan.")
        with self.assertRaisesRegex(ValueError, "source bytes"):
            viewer.review(record, self.source)

    def test_unread_ranges_caps_and_overlong_line(self):
        self.source.write_text(GRANT + "\n" + "x" * 70 + "\n" + TAIL, encoding="utf-8")
        record = self.scan(window_bytes=45, max_windows=1)
        text = viewer.review(record, self.source)
        self.assertIn("1 of 3 windows", text)
        self.assertIn("Unread extracted lines: 2–3", text)
        self.assertIn("withheld:", text)
        self.assertIn("deferred:", text)
        record["windows"][2]["status"] = "failed"
        with self.assertRaisesRegex(ValueError, "processing state"):
            viewer.review(record, self.source)

    def test_identity_failure_withholds_opinions_even_with_valid_quotes(self):
        record = self.scan()
        record["status"] = "IDENTITY_UNVERIFIED"
        record["integrity_errors"] = ["The local model changed."]
        record["coverage"]["all_windows_read"] = False
        record["witness_index"] = []
        text = viewer.review(record, self.source)
        self.assertIn("Opinions are withheld", text)
        self.assertNotIn("Model explanation", text)
        self.assertNotIn(GRANT, text)

    def test_whole_source_withheld_and_offline_record(self):
        self.source.write_bytes(b"short")
        record = self.scan()
        self.assertIn("no windows read", viewer.review(record, self.source))
        self.source.write_bytes((GRANT + DENIAL).encode())
        record = self.scan(transport=ConnectionRefusedError("offline"))
        self.assertIn("blocked:", viewer.review(record, self.source))

    def test_review_cues_distinguish_evidence_of_grounds_and_powers(self):
        def cue(component, quote, lines, line=1, direction="EXPLICIT"):
            return viewer.review_cue(component, {"exact_quote": quote, "direction": direction, "extracted_line": line}, lines)
        info = "We will notify you of any decision."
        self.assertIn("reasons", cue("A.1.0", info, [info]))
        self.assertIsNone(cue("A.1.2", info + " We will provide our reasoning.", [info]))
        self.assertIsNone(cue("A.1.0", info, [info], direction="CONTRARY"))
        bullet = "the agency to change the decision"
        self.assertIn("who can change", cue("Q3.0", bullet, ["We may ask:\n", "\n", "* the following:\n", "* " + bullet], 4))
        direct = "On request, the officer may change the decision."
        self.assertIsNone(cue("Q3.0", direct, [direct]))

    def test_normal_cli_prints_verified_report_and_rejects_invalid_window(self):
        saved = self.source.with_suffix(".json")
        saved.write_text(json.dumps(self.scan()), encoding="utf-8")
        cmd = [sys.executable, "-X", "utf8", viewer.__file__, str(saved), str(self.source), "--window"]
        good = subprocess.run(cmd + ["1"], capture_output=True)
        self.assertEqual(good.returncode, 0, good.stderr)
        self.assertIn("Complete source context", good.stdout.decode("utf-8"))
        bad = subprocess.run(cmd + ["0"], capture_output=True)
        self.assertEqual(bad.returncode, 2)
        self.assertIn("Cannot verify", bad.stderr.decode("utf-8"))
