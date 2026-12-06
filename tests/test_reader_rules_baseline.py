"""Keyword-rules baseline adapter: predictions in the common scorer format (synthetic material only)."""
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from scripts import laif_auto_criteria as rules
from scripts import laif_reader_eval as ev
from scripts import laif_reader_rules_baseline as rb
from tests.test_reader_eval import TEXTS, packet

EXTRA = {
    "R5": "The officer must explain the decision.\nThe officer need not explain the decision to third parties.",
    "R6": "The officer need not explain the decision.",
}


def sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def full_packet():
    data = packet()
    for rid, text in EXTRA.items():
        data["rows"].append({"id": rid, "component": "A.1.0", "input_sha256": sha(text),
                             "labels": [{"annotator": "a", "label": "MIXED" if rid == "R5" else "CONTRARY"}]})
    return data


class RulesBaselineTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.dir = Path(scratch.name)
        self.packet = self.dir / "packet.json"
        self.packet.write_bytes(json.dumps(full_packet()).encode())
        self.digest = hashlib.sha256(self.packet.read_bytes()).hexdigest()
        self.texts = self.dir / "texts.jsonl"
        self.texts.write_text("".join(json.dumps({"id": k, "text": v}) + "\n"
                                      for k, v in {**TEXTS, **EXTRA}.items()))

    def run_baseline(self, name):
        out = self.dir / name
        self.assertEqual(rb.main([str(self.packet), str(self.texts), "--expect-packet-sha256", self.digest,
                                  "--predictions", str(out)]), 0)
        return out

    def test_labels_follow_the_rule_judgment_and_witnesses_are_exact(self):
        out = self.run_baseline("rules.jsonl")
        preds = {p["id"]: p for p in ev.read_jsonl(out)}
        self.assertEqual({k: p["label"] for k, p in preds.items()},
                         {"R1": "UNRESOLVED", "R2": "UNRESOLVED", "R3": "UNRESOLVED", "R4": "EXPLICIT",
                          "R5": "MIXED", "R6": "CONTRARY"})
        self.assertEqual(sorted(w["polarity"] for w in preds["R5"]["witnesses"]), ["contrary", "support"])
        texts = {**TEXTS, **EXTRA}
        for p in preds.values():
            self.assertEqual(p["method"]["rules_sha256"],
                             hashlib.sha256(Path(rules.__file__).read_bytes()).hexdigest())
            for w in p["witnesses"]:
                self.assertEqual(texts[p["id"]][w["start"]:w["end"]], w["quote"])
        result = ev.evaluate(self.packet, self.texts, out, self.digest)
        self.assertEqual(result["summary"]["unavailable_rate"]["k"], 0)
        self.assertEqual(result["summary"]["exact_quote_rate"]["value"], 1.0)

    def test_output_is_deterministic(self):
        self.assertEqual(self.run_baseline("a.jsonl").read_bytes(), self.run_baseline("b.jsonl").read_bytes())

    def test_wrong_seal_and_existing_output_are_refused(self):
        with self.assertRaises(SystemExit):
            rb.main([str(self.packet), str(self.texts), "--expect-packet-sha256", "0" * 64,
                     "--predictions", str(self.dir / "x.jsonl")])
        (self.dir / "taken.jsonl").write_text("")
        with self.assertRaises(SystemExit):
            rb.main([str(self.packet), str(self.texts), "--expect-packet-sha256", self.digest,
                     "--predictions", str(self.dir / "taken.jsonl")])


if __name__ == "__main__":
    unittest.main()
