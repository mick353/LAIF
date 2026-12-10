import unittest

from scripts import laif_clause_scope as scope
from scripts import laif_reader_benchmark as bench
from scripts import laif_reader_eval as ev


class ClauseScopeTests(unittest.TestCase):
    source = {"start_offset": 12, "start_line": 3}

    def test_packet_coordinates_survive_trimming_unicode_and_windows_newlines(self):
        text = "\tDeny 🐟.\r\nDeny 🐟.\rFinal.  "
        extracted = "Deny 🐟.\nDeny 🐟.\nFinal."
        quote = "Deny 🐟.\nFinal."
        start = extracted.index(quote)
        receipt = {"schema": scope.RECEIPT_SCHEMA, "source": {"extracted_text_sha256": ev.sha(extracted.encode())},
                   "reading": {"label": "CONTRARY", "witnesses": [{"direction": "CONTRARY", "exact_quote": quote,
                               "start_offset": start, "end_offset": start + len(quote)}]}, "method": {}}
        row = {"id": "T", "component": "Q3.0", "input_sha256": ev.sha(text.encode())}
        witness = bench.to_prediction(row, text, receipt)["witnesses"][0]
        self.assertEqual(witness["start"], text.rindex("Deny"))
        self.assertEqual(witness["quote"], "Deny 🐟.\rFinal.")
        self.assertEqual(text[witness["start"]:witness["end"]], witness["quote"])
        with self.assertRaisesRegex(ValueError, "extraction"):
            bench.to_prediction(row, text.replace("Final", "Other"), receipt)

    def clause(self, quote, effect, segment=1):
        return {"segment": segment, "quote": quote, "actor": "the panel", "scope": "ordinary cases",
                "action_object": "decide", "effect": effect}

    def test_disjoint_directions_in_one_sentence(self):
        text = "Members can vote but guests cannot vote."
        rows = [self.clause("Members can vote", "provides"), self.clause("guests cannot vote", "excludes")]
        reading = scope.derive({"clauses": rows}, text, self.source)
        self.assertEqual(reading["label"], "MIXED")
        for w in reading["witnesses"]:
            self.assertEqual(text[w["start_offset"] - 12:w["end_offset"] - 12], w["exact_quote"])
        self.assertIn(scope.PROFILE, bench.PROFILES)

    def test_invalid_scope_and_ambiguous_evidence_stay_visible(self):
        for marker in (0, True, 2):
            with self.subTest(marker=marker), self.assertRaises(ValueError):
                scope.derive({"clauses": [self.clause("act", "provides", marker)]}, "act", self.source)
        for rows in ([self.clause("act", "provides")], [self.clause("invented", "provides")],
                     [self.clause("act or act", "excludes"), self.clause("or act", "provides")]):
            reading = scope.derive({"clauses": rows}, "act or act", self.source)
            self.assertEqual((reading["label"], reading["witnesses"]), ("REVIEW", []))
        self.assertEqual(scope.derive({"clauses": [self.clause("act", "other")]}, "act", self.source)["label"],
                         "UNRESOLVED")
