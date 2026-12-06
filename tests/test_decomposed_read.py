"""Reader v2 decomposed profile: label derived from verified quotes (no real model)."""
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from scripts import laif_decomposed_read as dr
from scripts import laif_local_read as reader
from scripts import laif_model_backend as mb
from scripts import laif_reader_benchmark as bench
from tests.test_model_backend import StubServer
from tests.test_reader_eval import TEXTS, packet

PASSAGE = "Applicants receive written reasons. Sealed cases receive no reasons. Requests must arrive within 30 days."
SOURCE = {"start_offset": 0, "start_line": 1}


def item(quote, concerns="this_function", force="operative"):
    return {"quote": quote, "who_acts": "the office", "who_benefits": "applicants", "concerns": concerns, "force": force}


def answer(provides=(), rules_out=()):
    return {"function_here": "The office explains decisions to applicants.", "provides": list(provides),
            "rules_out": list(rules_out), "reason": "Read for the component."}


class DeriveTests(unittest.TestCase):
    def label(self, **kw):
        return dr.derive(answer(**kw), PASSAGE, SOURCE)

    def test_both_directions_give_mixed_with_exact_witnesses(self):
        r = self.label(provides=[item("receive written reasons")], rules_out=[item("Sealed cases receive no reasons")])
        self.assertEqual(r["label"], "MIXED")
        for w in r["witnesses"]:
            self.assertEqual(PASSAGE[w["start_offset"]:w["end_offset"]], w["exact_quote"])
        self.assertEqual({w["direction"] for w in r["witnesses"]}, {"EXPLICIT", "CONTRARY"})

    def test_single_directions_and_nothing(self):
        self.assertEqual(self.label(provides=[item("receive written reasons")])["label"], "EXPLICIT")
        self.assertEqual(self.label(rules_out=[item("Sealed cases receive no reasons")])["label"], "CONTRARY")
        self.assertEqual(self.label()["label"], "UNRESOLVED")

    def test_conditions_neighbours_and_mentions_never_count(self):
        r = self.label(provides=[item("receive written reasons")],
                       rules_out=[item("Requests must arrive within 30 days", force="condition_on_grant")])
        self.assertEqual(r["label"], "EXPLICIT")
        self.assertEqual(self.label(provides=[item("receive written reasons", concerns="neighbouring_object")])["label"],
                         "UNRESOLVED")
        self.assertEqual(self.label(rules_out=[item("Sealed cases", concerns="mention_only")])["label"], "UNRESOLVED")
        self.assertEqual(self.label(provides=[item("receive written reasons", force="not_operative")])["label"],
                         "UNRESOLVED")

    def test_unverifiable_evidence_is_held_for_review_not_guessed(self):
        invented = self.label(provides=[item("receive oral reasons")])
        self.assertEqual((invented["label"], invented["witnesses"]), ("REVIEW", []))
        repeated = self.label(provides=[item("receive")])  # occurs twice
        self.assertEqual(repeated["label"], "REVIEW")
        # One verified quote is enough for its direction; the unverified one is recorded, not used.
        partly = self.label(provides=[item("receive oral reasons"), item("receive written reasons")])
        self.assertEqual(partly["label"], "EXPLICIT")
        self.assertEqual([c["outcome"] for c in partly["checks"]], ["quote_not_verified", "counted"])

    def test_overlapping_opposite_quotes_are_held_for_review(self):
        r = self.label(provides=[item("Sealed cases receive")], rules_out=[item("cases receive no reasons")])
        self.assertEqual(r["label"], "REVIEW")

    def test_malformed_answers_are_rejected(self):
        with self.assertRaises(ValueError):
            dr.derive({"label": "EXPLICIT"}, PASSAGE, SOURCE)
        bad = answer(provides=[dict(item("receive written reasons"), concerns="maybe")])
        with self.assertRaises(ValueError):
            dr.derive(bad, PASSAGE, SOURCE)


class GuideAndProfileTests(unittest.TestCase):
    def test_guide_covers_every_component(self):
        self.assertEqual(set(dr.COMPONENT_GUIDE), set(reader.COMPONENTS))
        for entry in dr.COMPONENT_GUIDE.values():
            self.assertEqual(len(entry), 4)
            self.assertTrue(all(isinstance(part, str) and part for part in entry))

    def test_earlier_profiles_keep_their_frozen_instructions(self):
        # Instruction hashes frozen for held-out round 1 (docs/research/heldout-round-1-freeze/FREEZE.json).
        digest = lambda text: hashlib.sha256(text.encode()).hexdigest()
        self.assertEqual(digest(reader.INSTRUCTION), "05b7af9b29e2bc6bf340326462338bf94bee7992f0a881609c4445990f5e91fe")
        self.assertEqual(digest(reader.DIRECTED_INSTRUCTION), "a70107068360f7ffdb321321574b8f68336a170dedc03cdf87529bb12702d8b2")
        self.assertNotIn(dr.PROFILE, reader.READING_PROFILES)


def stub_answer(body):
    prompt = json.loads(body["messages"][1]["content"])
    self_check = {"R1": answer(provides=[item("shall give written reasons for every refusal")]),
                  "R2": answer(rules_out=[item("No appeal lies against a decision of the registrar")]),
                  "R3": answer(provides=[item("may download the form", concerns="neighbouring_object")]),
                  "R4": answer(provides=[item("must explain the decision")],
                               rules_out=[item("except where disclosure would harm an investigation")])}
    for rid, text in TEXTS.items():
        if prompt["passage"] == text:
            assert "component_guide" in prompt
            return json.dumps(self_check[rid])
    raise AssertionError("unknown passage")


class DecomposedBenchmarkTests(unittest.TestCase):
    def test_benchmark_scores_and_replays_byte_identically(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d / "packet.json").write_bytes(json.dumps(packet()).encode())
            digest = hashlib.sha256((d / "packet.json").read_bytes()).hexdigest()
            (d / "texts.jsonl").write_text("".join(json.dumps({"id": k, "text": v}) + "\n" for k, v in TEXTS.items()))
            server = StubServer(content=stub_answer)
            self.addCleanup(server.close)
            common = [str(d / "packet.json"), str(d / "texts.jsonl"), "--expect-packet-sha256", digest,
                      "--model", "stub-model", "--reading-profile", "decomposed", "--records", str(d / "rec.jsonl")]
            self.assertEqual(bench.main(common + ["--backend", "server", "--base-url", server.url,
                                                  "--predictions", str(d / "live.jsonl"), "--result", str(d / "live.json")]), 0)
            sent = server.requests[0][1]["messages"]
            self.assertEqual(sent[0]["content"], dr.INSTRUCTION)
            result = json.loads((d / "live.json").read_text())
            self.assertEqual(result["summary"]["exact_match_rate"]["k"], 4)
            self.assertEqual(result["summary"]["exact_quote_rate"]["value"], 1.0)
            server.close()
            self.assertEqual(bench.main(common + ["--backend", "replay", "--predictions", str(d / "replay.jsonl"),
                                                  "--no-score"]), 0)
            self.assertEqual((d / "live.jsonl").read_bytes(), (d / "replay.jsonl").read_bytes())

    def test_receipt_records_protocol_guide_and_request(self):
        server = StubServer(content=stub_answer)
        self.addCleanup(server.close)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "r4.txt"
            path.write_bytes(TEXTS["R4"].encode())
            receipt = dr.read_with_backend(path, "A.1.0", mb.LocalServerBackend(server.url, "stub-model"))
        self.assertEqual(receipt["reading"]["label"], "MIXED")
        self.assertEqual(receipt["method"]["reading_protocol"], dr.PROTOCOL)
        self.assertEqual(receipt["method"]["request_sha256"], dr.request_sha256("A.1.0", TEXTS["R4"]))


if __name__ == "__main__":
    unittest.main()
