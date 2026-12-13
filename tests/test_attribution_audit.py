import unittest

from scripts import laif_attribution_audit as check


class AttributionTests(unittest.TestCase):
    def setUp(self):
        self.text = "Notice.\r\nSupply reasons to tenants."
        sha = lambda s: check.ev.sha(s.encode())
        self.row = {"id": "S", "component": "A.1.0", "input_sha256": sha(self.text),
                    "labels": [{"label": "EXPLICIT", "evidence": {"support": [[
                        {"start": 9, "end": len(self.text), "sha256": sha(self.text[9:])}]]}}]}
        normalized = self.text.replace("\r\n", "\n")
        self.w = {"direction": "EXPLICIT", "start_offset": 0, "end_offset": len(normalized),
                  "operative_offsets": [8, 22], "exact_quote": normalized}
        self.receipt = {"schema": check.bench.operative.RECEIPT_SCHEMA,
                        "source": {"extracted_text_sha256": sha(normalized)},
                        "method": {}, "reading": {"label": "EXPLICIT", "witnesses": [self.w]}}

    def predict(self):
        return check.bench.to_prediction(self.row, self.text, self.receipt, include_governing_context=True)

    def audit(self):
        return check.audit(self.row, self.text, self.receipt, self.predict())["sides"]["support"]

    def test_context_alone_does_not_prove_attribution(self):
        self.assertEqual(self.audit()["anchors"], [(9, 23)])
        self.assertTrue(self.audit()["covered_with_anchor"])
        self.w["operative_offsets"] = [0, 6]
        self.assertTrue(check.ev.score_row(self.row, self.text, self.predict())["grounded"])
        self.assertFalse(self.audit()["covered_with_anchor"])

    def test_missing_suffix_is_reported_in_original_coordinates(self):
        self.w.update(end_offset=22, exact_quote=self.w["exact_quote"][:22])
        self.assertEqual(self.audit()["alternatives"][0]["missing"], [[23, len(self.text)]])

    def test_drift_and_orphans_are_refused(self):
        with self.assertRaisesRegex(ValueError, "Prediction differs"):
            check.audit(self.row, self.text, self.receipt, dict(self.predict(), label="MIXED"))
        self.receipt["reading"]["supporting_context"] = [dict(self.w, supports_operation=[1, 2])]
        with self.assertRaisesRegex(ValueError, "selected operation"):
            self.audit()

    def test_invalid_offsets_are_refused(self):
        for bad in ([2, 1], [0, 100], [False, 3], [7, 8]):
            self.w["operative_offsets"] = bad
            with self.assertRaisesRegex(ValueError, "Operative words"):
                self.audit()
