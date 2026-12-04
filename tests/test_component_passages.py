import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from scripts import laif_component_passages as passages
from scripts import laif_reading_structure as reader


class ComponentPassages(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.src = self.root / "policy.md"
        self.saved = self.root / "policy.laif.json"
        self.text = ("# Policy 🪶\nThe reviewer shall:\n(a) explain why the decision was made.\n"
                     "Except where the permit is temporary.\n# Other duties\nStaff shall keep records.")
        self.src.write_bytes(self.text.replace("\n", "\r\n").encode())
        self.source_hash = hashlib.sha256(self.src.read_bytes()).hexdigest()
        quote = "(a) explain why the decision was made."
        start = self.text.index(quote)
        witness = dict(start_char=start, end_char=start + len(quote), exact_quote=quote, extracted_line=3,
                       quote_sha256=hashlib.sha256(quote.encode()).hexdigest())
        self.part = dict(component="explanations of decisions or outputs", witnesses=[witness])
        self.result = dict(schema="laif.automatic-criteria.v2", evidence_eligible=True, method_sha256="1"*64,
                           extracted_text_sha256=hashlib.sha256(self.text.encode()).hexdigest(),
                           criteria=[dict(criterion_id="A.1", determination="PARTIAL_SUPPORT", components=[self.part])])
        self.data = dict(processing_metadata=dict(source_sha256=self.source_hash),
                         extraction_metadata=dict(source_sha256=self.source_hash, extractor_used="builtin"),
                         assessment_result=dict(source_sha256=self.source_hash,
                                                assessed_text_sha256=self.result["extracted_text_sha256"],
                                                automatic_criteria=self.result))

    def save(self):
        self.saved.write_text(json.dumps(self.data), encoding="utf-8")

    def run_cli(self, *args):
        self.save()
        return subprocess.run([sys.executable, reader.__file__, str(self.src), "--assessment", str(self.saved),
                               "--component", "A.1.0", *args], capture_output=True)

    def test_review_locations_leadin_and_adjacent_exception(self):
        run = self.run_cli("--json")
        self.assertEqual(run.returncode, 0, run.stderr)
        result = json.loads(run.stdout)
        p, = result["passages"]
        self.assertEqual([n["text"] for n in p["enclosing"]], ["# Policy 🪶", "The reviewer shall:"])
        self.assertTrue(p["next_line"]["text"].startswith("Except"))
        self.assertEqual(self.text[p["start"]:p["end"]], p["quote"])
        self.assertEqual(result["assessment_file_sha256"], hashlib.sha256(self.saved.read_bytes()).hexdigest())
        rendered = self.run_cli().stdout.decode()
        for label in ("Enclosing text", "Saved quotation", "Following line"):
            self.assertIn(label, rendered)

    def test_v1_closed_record_shows_only_source_review_even_with_historical_true_flag(self):
        self.result.update(schema="laif.automatic-criteria.v1", evidence_eligible=False)
        self.part["supported"] = True
        self.assertTrue(json.loads(self.run_cli("--json").stdout)["source_review_required"])
        self.assertIn("Check the original", self.run_cli().stdout.decode())

    def test_empty_selection_preserves_missing_evidence(self):
        self.part["witnesses"] = []
        self.assertIn("An empty list means the assessment saved none", self.run_cli().stdout.decode())

    def test_exact_checks_reject_changes_before_any_output(self):
        witness, = self.part["witnesses"]
        for record, key, invalid in [(self.data["processing_metadata"], "source_sha256", "0"*64),
                                     (self.data["assessment_result"], "assessed_text_sha256", "0"*64),
                                     (witness, "exact_quote", "Another quote"), (witness, "start_char", True),
                                     (witness, "end_char", witness["end_char"] - 1),
                                     (witness, "extracted_line", 1), (witness, "quote_sha256", "0"*64)]:
            with self.subTest(key=key), patch.dict(record, {key: invalid}):
                run = self.run_cli("--json")
                self.assertEqual(run.returncode, 2)
                self.assertFalse(run.stdout)

    def test_duplicate_component_and_json_keys_fail(self):
        self.result["criteria"][0]["components"].append(self.part)
        self.assertEqual(self.run_cli().returncode, 2)
        self.saved.write_bytes(b'{"x":1,"x":2}')
        with self.assertRaisesRegex(ValueError, "duplicate"):
            passages.review_component(self.src, self.saved, "A.1.0")

    def test_multiple_line_quote_uses_context_after_last_line(self):
        p = self.part["witnesses"][0]
        start = self.text.index("The reviewer")
        end = self.text.index("\nExcept")
        quote = self.text[start:end]
        p.update(start_char=start, end_char=end, exact_quote=quote, quote_sha256=hashlib.sha256(quote.encode()).hexdigest(),
                 extracted_line=2)
        opened, = json.loads(self.run_cli("--json").stdout)["passages"]
        self.assertEqual(opened["last_location"], "Line 3")
        self.assertEqual(opened["next_line"]["location"], "Line 4")
        self.assertEqual(opened["ending_enclosing"][-1]["text"], "The reviewer shall:")

    def test_pdf_alignment_requires_every_page_body_in_order_and_real_breaks(self):
        text = "duplicate\nUnicode 🪶\nduplicate"
        units = [dict(location="Page 1", start=0, end=9), dict(location="Page 2", start=None, end=None),
                 dict(location="Page 3", start=10, end=19), dict(location="Page 4", start=20, end=29)]
        assessed = text.replace("\n", "\n   \n\n")
        mapped = passages.assessed_pdf_pages(text, units, assessed)
        self.assertEqual([u["location"] for u in mapped], [u["location"] for u in units])
        self.assertEqual([assessed[u["start"]:u["end"]] for u in mapped if u["start"] is not None],
                         ["duplicate", "Unicode 🪶", "duplicate"])
        for invalid in (assessed + "extra", assessed.replace("🪶", "x"), text.replace("\n", " ")):
            self.assertEqual(passages.assessed_pdf_pages(text, units, invalid), [])

    def test_fallback_uses_assessed_text_only_and_preserves_source_gate(self):
        self.save()
        different = dict(extracted_text_sha256="0"*64, source_sha256=self.source_hash, backend="other", units=[])
        with patch.object(passages, "source", return_value=("Different", different)):
            result = passages.review_component(self.src, self.saved, "A.1.0")
            self.assertEqual(result["location_basis"], "Extracted lines only (builtin)")
            self.data["extraction_metadata"]["extractor_used"] = "unknown"
            self.save()
            with self.assertRaisesRegex(ValueError, "cannot be replayed"):
                passages.review_component(self.src, self.saved, "A.1.0")
