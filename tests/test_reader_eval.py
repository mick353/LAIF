"""Regressions for the common reader-evaluation scorer (synthetic material only)."""
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import laif_reader_eval as ev
from scripts import laif_reader_eval_import as imp


def sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


TEXTS = {
    "R1": "The panel shall give written reasons for every refusal.",
    "R2": "No appeal lies against a decision of the registrar.",
    "R3": "Applicants may download the form from the website.",
    "R4": "The officer must explain the decision, except where disclosure would harm an investigation.",
}


def span(rid, phrase):
    start = TEXTS[rid].index(phrase)
    return {"start": start, "end": start + len(phrase), "sha256": sha(phrase)}


def packet(**extra):
    rows = [
        {"id": "R1", "component": "A.1.0", "input_sha256": sha(TEXTS["R1"]), "strata": {"domain": "public"},
         "labels": [{"annotator": "a", "label": "EXPLICIT", "evidence": {"support": [[span("R1", "shall give written reasons")]]}},
                    {"annotator": "b", "label": "EXPLICIT"}]},
        {"id": "R2", "component": "Q1.2", "input_sha256": sha(TEXTS["R2"]), "strata": {"domain": "public"},
         "labels": [{"annotator": "a", "label": "CONTRARY", "evidence": {"contrary": [[span("R2", "No appeal lies")]]}},
                    {"annotator": "b", "label": "CONTRARY"}]},
        {"id": "R3", "component": "Q3.0", "input_sha256": sha(TEXTS["R3"]), "strata": {"domain": "finance"},
         "labels": [{"annotator": "a", "label": "UNRESOLVED"}, {"annotator": "b", "label": "UNRESOLVED"}]},
        {"id": "R4", "component": "A.1.0", "input_sha256": sha(TEXTS["R4"]), "strata": {"domain": "finance"},
         "labels": [{"annotator": "a", "label": "MIXED"}, {"annotator": "b", "label": "EXPLICIT"}],
         "adjudicated": "MIXED"},
    ]
    data = {"schema": ev.SCHEMA, "rows": rows,
            "pass_marks": {"decisive_recall": 0.9, "wrong_firm_rate": 0.02, "exact_quote_rate": 1.0}}
    data.update(extra)
    return data


def pred(rid, label, witnesses=()):
    out = []
    for polarity, phrase in witnesses:
        start = TEXTS[rid].index(phrase)
        out.append({"polarity": polarity, "start": start, "end": start + len(phrase), "quote": phrase})
    return {"id": rid, "component": {"R1": "A.1.0", "R2": "Q1.2", "R3": "Q3.0", "R4": "A.1.0"}[rid],
            "input_sha256": sha(TEXTS[rid]), "label": label, "witnesses": out}


class ReaderEvalTests(unittest.TestCase):
    def run_eval(self, pk, preds, digest=None):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            (tmp / "p.json").write_bytes(json.dumps(pk).encode())
            (tmp / "t.jsonl").write_text("".join(json.dumps({"id": k, "text": v}) + "\n" for k, v in TEXTS.items()))
            (tmp / "x.jsonl").write_text("".join(json.dumps(p) + "\n" for p in preds))
            digest = digest or hashlib.sha256((tmp / "p.json").read_bytes()).hexdigest()
            return ev.evaluate(tmp / "p.json", tmp / "t.jsonl", tmp / "x.jsonl", digest)

    def test_perfect_reader_passes_and_is_grounded(self):
        preds = [pred("R1", "EXPLICIT", [("support", "shall give written reasons")]),
                 pred("R2", "CONTRARY", [("contrary", "No appeal lies")]),
                 pred("R3", "UNRESOLVED"),
                 pred("R4", "MIXED", [("support", "must explain the decision"), ("contrary", "except where disclosure")])]
        result = self.run_eval(packet(), preds)
        s = result["summary"]
        self.assertEqual(s["exact_match_rate"]["k"], 4)
        self.assertEqual(s["decisive_recall"]["value"], 1.0)
        self.assertEqual(s["grounded_decisive_rate"]["k"], 3)
        self.assertEqual(s["wrong_firm_rate"]["value"], 0.0)
        self.assertTrue(result["pass_marks"]["all_pass"])
        self.assertEqual(result["by_stratum"]["domain=finance"]["n"], 2)

    def test_wrong_firm_answers_review_and_bad_quotes_are_counted(self):
        bad = pred("R1", "EXPLICIT", [("support", "shall give written reasons")])
        bad["witnesses"][0]["quote"] = "shall give oral reasons"
        preds = [bad, pred("R2", "EXPLICIT", [("support", "No appeal lies")]), pred("R3", "REVIEW"), pred("R4", "UNRESOLVED")]
        s = self.run_eval(packet(), preds)["summary"]
        self.assertEqual(s["exact_match_rate"]["k"], 1)
        self.assertEqual(s["grounded_decisive_rate"]["k"], 0)
        self.assertEqual((s["wrong_firm_rate"]["k"], s["wrong_firm_rate"]["n"]), (1, 2))
        self.assertEqual(s["review_rate"]["k"], 1)
        self.assertEqual((s["not_stated_precision"]["k"], s["not_stated_precision"]["n"]), (0, 1))
        self.assertEqual(s["exact_quote_rate"]["k"], 1)

    def test_missing_duplicate_and_mismatched_predictions_are_unavailable(self):
        wrong_hash = pred("R2", "CONTRARY")
        wrong_hash["input_sha256"] = "0" * 64
        result = self.run_eval(packet(), [pred("R1", "EXPLICIT"), pred("R1", "EXPLICIT"), wrong_hash, pred("R3", "UNRESOLVED")])
        self.assertEqual(result["summary"]["unavailable_rate"]["k"], 3)
        self.assertFalse(result["pass_marks"]["all_pass"])

    def test_sealed_digest_and_text_hashes_are_enforced(self):
        with self.assertRaisesRegex(ValueError, "sealed digest"):
            self.run_eval(packet(), [], digest="f" * 64)
        broken = packet()
        broken["rows"][0]["input_sha256"] = sha("different text")
        with self.assertRaisesRegex(ValueError, "hash mismatch"):
            self.run_eval(broken, [])

    def test_unadjudicated_disagreement_and_invalid_marks_are_rejected(self):
        pk = packet()
        del pk["rows"][3]["adjudicated"]
        with self.assertRaisesRegex(ValueError, "disagree"):
            self.run_eval(pk, [])
        with self.assertRaisesRegex(ValueError, "pass mark"):
            self.run_eval(packet(pass_marks={"accuracy": 0.9}), [])

    def test_annotator_agreement_is_reported_before_adjudication(self):
        agreement = self.run_eval(packet(), [])["annotator_agreement"]
        self.assertEqual(agreement["n"], 4)
        self.assertEqual(agreement["raw_agreement"], 0.75)
        self.assertIsNotNone(agreement["cohen_kappa"])

    def test_wilson_interval(self):
        self.assertIsNone(ev.wilson(0, 0))
        low, high = ev.wilson(9, 10)
        self.assertTrue(0.5 < low < 0.9 < high <= 1.0)

    def test_replay_import_maps_routes_and_checks_quote_hashes(self):
        phrase = "shall give written reasons"
        start = TEXTS["R1"].index(phrase)
        result = {"rows": [{"id": "R1", "input_sha256": sha(TEXTS["R1"]), "judgments": [
            {"component": "A.1.0",
             "document": {"label": "gated", "witnesses": []},
             "eligible_text": {"label": "explicit", "witnesses": [
                 {"polarity": "EXPLICIT_REQUIREMENT", "start_char": start, "end_char": start + len(phrase), "sha256": sha(phrase)},
                 {"polarity": "EXPLICIT_REQUIREMENT", "start_char": 0, "end_char": 3, "sha256": "0" * 64}]}}]}]}
        doc = imp.convert_replay(result, TEXTS, "document")[0]
        self.assertEqual(doc["label"], "REVIEW")
        eligible = imp.convert_replay(result, TEXTS, "eligible_text")[0]
        self.assertEqual(eligible["label"], "EXPLICIT")
        self.assertEqual([w["quote"] for w in eligible["witnesses"]], [phrase])
        result["rows"][0]["judgments"][0]["document"] = {"label": "unavailable", "error": "source unavailable"}
        self.assertEqual(imp.convert_replay(result, TEXTS, "document")[0]["error"], "source unavailable")


if __name__ == "__main__":
    unittest.main()
