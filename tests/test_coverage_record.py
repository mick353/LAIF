"""Per-component coverage records built from verified scans (stub model server only)."""
import json
import tempfile
import unittest
from pathlib import Path

from scripts import laif_coverage_record as cov
from scripts import laif_model_backend as mb
from scripts import laif_scan_local_readings as scanner
from tests.test_model_backend import StubServer

TEXT = "We give reasons.\nThe board meets monthly.\nNo reasons are given for sealed cases.\n"


def answers(rules):
    def answer(body):
        prompt = body["messages"][1]["content"]
        for phrase, label, direction in rules:
            if phrase in prompt:
                return json.dumps({"label": label, "reason": f"Read as {label}.",
                                   "evidence": [{"direction": direction, "quote": phrase}]})
        return json.dumps({"label": "UNRESOLVED", "reason": "Not about reasons.", "evidence": []})
    return answer


class CoverageRecordTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.dir = Path(scratch.name)
        self.source = self.dir / "policy.txt"
        self.source.write_text(TEXT, encoding="utf-8")

    def record(self, rules, **scan_args):
        server = StubServer(content=answers(rules))
        self.addCleanup(server.close)
        report = scanner.scan(self.source, "A.1.2", "unused", window_bytes=40,
                              backend=mb.LocalServerBackend(server.url, "stub-model"), **scan_args)
        path = self.dir / f"scan-{len(list(self.dir.glob('scan-*')))}.json"
        path.write_text(json.dumps(report), encoding="utf-8")
        return cov.build(path, self.source), path

    def test_full_reading_with_no_finding_is_not_stated_with_reasons(self):
        record, _ = self.record([])
        self.assertEqual(record["outcome"], "NOT_STATED_IN_DOCUMENT")
        self.assertEqual(record["examined"]["fraction_read"], 1.0)
        self.assertEqual(record["examined"]["ranges_not_read"], [])
        self.assertTrue(all(w["status"] == "read" and w["reader_reason"] for w in record["windows"]))
        self.assertEqual(len(record["windows"]), 3)
        self.assertIn("does not establish that a protection is absent in practice", record["boundary"])

    def test_stated_withheld_and_qualified(self):
        stated, _ = self.record([("We give reasons.", "EXPLICIT", "EXPLICIT")])
        self.assertEqual(stated["outcome"], "STATED")
        self.assertEqual(stated["evidence"][0]["exact_quote"], "We give reasons.")
        withheld, _ = self.record([("No reasons are given for sealed cases.", "CONTRARY", "CONTRARY")])
        self.assertEqual(withheld["outcome"], "EXPRESSLY_WITHHELD")
        both, _ = self.record([("We give reasons.", "EXPLICIT", "EXPLICIT"),
                               ("No reasons are given for sealed cases.", "CONTRARY", "CONTRARY")])
        self.assertEqual(both["outcome"], "QUALIFIED_NEEDS_REVIEW")

    def test_partial_reading_cannot_be_not_stated(self):
        record, _ = self.record([], max_windows=1)
        self.assertEqual(record["outcome"], "INCOMPLETE")
        self.assertLess(record["examined"]["fraction_read"], 1.0)
        self.assertTrue(record["examined"]["ranges_not_read"])

    def test_edited_scan_is_refused(self):
        _, path = self.record([])
        scan = json.loads(path.read_text())
        scan["windows"][0]["receipt"]["reading"]["label"] = "EXPLICIT"
        path.write_text(json.dumps(scan))
        with self.assertRaises(ValueError):
            cov.build(path, self.source)

    def test_markdown_summary_lists_each_window(self):
        record, _ = self.record([])
        text = cov.render(record)
        self.assertIn("NOT_STATED_IN_DOCUMENT", text)
        self.assertEqual(text.count("- Lines "), len(record["windows"]))


if __name__ == "__main__":
    unittest.main()


class CoverageSummaryTests(CoverageRecordTests):
    def test_summary_lists_all_components_and_marks_unscanned(self):
        from scripts import laif_coverage_summary as summary
        _, explicit_scan = self.record([("We give reasons.", "EXPLICIT", "EXPLICIT")])
        result = summary.summarize(self.source, [explicit_scan])
        self.assertEqual(len(result["components"]), 24)
        by_id = {r["component_id"]: r for r in result["components"]}
        self.assertEqual(by_id["A.1.2"]["outcome"], "STATED")
        self.assertEqual(result["outcome_counts"], {"NOT_SCANNED": 23, "STATED": 1})
        self.assertIn("| A.1.2 |", summary.render(result))
        with self.assertRaisesRegex(ValueError, "More than one scan"):
            summary.summarize(self.source, [explicit_scan, explicit_scan])
