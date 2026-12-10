import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from scripts import laif_local_read as reader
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
        kwargs.setdefault("port", 11434)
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

    def test_partial_single_line_scans_keep_exact_unicode_ranges_and_resume(self):
        text = f"Résumé 🪶. {GRANT} {DENIAL} {TAIL}"
        self.source.write_bytes(("\r\n" + text + "\r\n").encode())
        partial = self.scan(window_bytes=37, split_long_lines=True, max_windows=1)
        first = partial["windows"][0]
        end = first["end_offset"]
        self.assertEqual(partial["coverage"]["ranges_without_completed_reading"], [
            {"start_line": 1, "end_line": 1, "start_offset": end, "end_offset": len(text)}])
        self.assertNotIn(TAIL, viewer.review(partial, self.source, 1))
        saved = self.source.with_suffix(".json")
        saved.write_text(json.dumps(partial), encoding="utf-8")
        complete = self.scan(window_bytes=37, split_long_lines=True, resume_from=saved)
        self.assertTrue(complete["coverage"]["all_windows_read"])
        self.assertEqual(viewer.verify(complete, self.source), text)
        self.assertEqual([w["exact_quote"] for w in complete["witness_index"]], [GRANT, DENIAL])
        for w in complete["witness_index"]:
            self.assertEqual(text[w["start_offset"]:w["end_offset"]], w["exact_quote"])
        changed = copy.deepcopy(complete)
        changed["windows"][1]["receipt"]["source"]["end_offset"] += 1
        with self.assertRaises(ValueError):
            viewer.verify(changed, self.source)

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
            witness = {"exact_quote": quote, "direction": direction, "extracted_line": line}
            return next(iter(viewer.review_cues(component, witness, lines)), None)
        info = "We will notify you of any decision."
        self.assertIn("reasons", cue("A.1.0", info, [info]))
        self.assertIsNone(cue("A.1.2", info + " We will provide our reasoning.", [info]))
        self.assertIsNone(cue("A.1.0", info, [info], direction="CONTRARY"))
        bullet = "the agency to change the decision"
        self.assertIn("who can change", cue("Q3.0", bullet, ["We may ask:\n", "\n", "* the following:\n", "* " + bullet], 4))
        direct = "On request, the officer may change the decision."
        self.assertIsNone(cue("Q3.0", direct, [direct]))
        motion = "A party may file a motion to reverse the panel's decision."
        self.assertIn("who can change", cue("Q3.0", motion, [motion]))
        requested = "The party requests that the panel may change the earlier decision."
        self.assertIn("who can change", cue("Q3.0", requested, [requested]))
        two = "The party may request review and the panel may vacate the decision."
        self.assertIsNone(cue("Q3.0", two, [two]))
        separate = "A party may file a motion to vacate. The court is empowered to overturn the ruling."
        self.assertIsNone(cue("Q3.0", separate, [separate]))
        referral = "A caseworker may forward a recommendation to revoke an earlier decision."
        self.assertIn("who can change", cue("Q3.0", referral, [referral]))
        qualified = "For sealed cases, the notice must not disclose the applicant's address."
        self.assertIn("what the exception limits", cue("A.1.0", qualified, [qualified], direction="CONTRARY"))
        denial = "For sealed cases, the notice must not disclose the reasons or applicant's name."
        self.assertIsNone(cue("A.1.0", denial, [denial], direction="CONTRARY"))
        keep = "The secretary must keep the names of independent panel members confidential."
        self.assertIn("what the exception limits", cue("A.1.2", keep, [keep], direction="CONTRARY"))
        protected = "The office shall not release source code to parties."
        self.assertIn("what the exception limits", cue("A.1.2", protected, [protected], direction="CONTRARY"))
        container = "The court shall redact home addresses from the written reasons provided to the public."
        self.assertIn("what the exception limits", cue("A.1.2", container, [container], direction="CONTRARY"))
        genuinely_denied = "The office must omit names and the factual basis from the written reasons."
        self.assertIsNone(cue("A.1.2", genuinely_denied, [genuinely_denied], direction="CONTRARY"))
        barred = "An officer is prohibited from disclosing personal information."
        self.assertIn("what the exception limits", cue("A.1.0", barred, [barred], direction="CONTRARY"))
        petition = "A party may lodge a petition to annul the final suspension."
        self.assertIn("who can change", cue("Q3.0", petition, [petition]))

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
