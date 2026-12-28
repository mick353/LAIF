import unittest
import hashlib
from scripts.laif_functional_evidence import analyse, MAX_ITEMS


class FunctionalEvidenceTest(unittest.TestCase):
    def read(self, text):
        result = analyse(text, eligible=True)
        self.assertEqual(result["extracted_text_sha256"], hashlib.sha256(text.encode()).hexdigest())
        for row in result["items"]:
            for p in (row, row.get("context", row)):
                exact = text[p["start_char"]:p["end_char"]]
                self.assertEqual(p["exact_quote"], exact)
                self.assertEqual(p["quote_sha256"], hashlib.sha256(exact.encode()).hexdigest())
            for route in row["routes"]:
                self.assertTrue(row["exact_quote"][route["focus_start"]:route["focus_end"]].strip())
        return result

    def test_labelled_rows_and_scope(self):
        text = ("☁️ All facilities must meet these conditions:\r\n\r\n"
                "W7\r\n\r\nControl\r\n\r\nA technician can disable the system or reverse a decision.\r\n\r\n"
                "W8\r\n\r\nFeedback\r\n\r\nThe panel should explain decisions to users.")
        result = self.read(text)
        p = result["items"][1]
        self.assertEqual([r["criterion"] for r in p["routes"]], ["A.3", "Q3"])
        self.assertEqual(p["extracted_line"], 3)
        self.assertEqual(p["statements"][0]["label"], "Capability or permission")
        self.assertEqual(p["context"]["extracted_line"], 1)
        self.assertNotIn("W8", p["exact_quote"])
        self.assertEqual(result["items"][-1]["statements"][0]["label"], "Advice")

    def test_prohibition_release_exception_and_multiple_directions(self):
        for phrase, label in [("must not", "Prohibition wording"), ("need not", "No duty stated here"),
                              ("may not", "Ambiguous negative"), ("can", "Capability or permission")]:
            item = self.read("Inspectors "+phrase+" stop the service.")["items"][0]
            self.assertEqual(item["statements"][0]["label"], label)
        item = self.read("Inspectors must halt the system unless an operator can intervene.")["items"][0]
        self.assertEqual(item["statements"][0]["label"], "Check scope and direction")
        self.assertIn("Exception or qualification", item["cues"])
        self.assertTrue(item["statements"][0]["qualified"])

    def test_quoted_language_never_promoted(self):
        for text in ['The proposal says "developers must disable the system".',
                     'Previously operators must stop the service.',
                     'Must a person stop the system?']:
            item = self.read(text)["items"][0]
            self.assertTrue(all(s["label"] == "Check scope and direction" for s in item["statements"]))
            self.assertNotIn("supported", item)

    def test_closed_gate_exposes_locations_only(self):
        from scripts.laif_research_report import provision_review
        closed = provision_review("Staff must halt the system.", eligible=False)
        self.assertFalse(closed["eligible"])
        self.assertEqual(closed["items"], [])
        self.assertEqual(set(closed["inspection_locations"][0]),
                         {"start_char", "end_char", "extracted_line", "quote_sha256"})

    def test_measurement_only_and_administrative_deadline(self):
        self.assertFalse(self.read("At right angles the sensor reports accuracy. Calibration corrects errors.")["items"])
        self.assertTrue(self.read("We respond to public requests within five days.")["items"])

    def test_adjacent_conditions_not_inferred_from_unrelated_text(self):
        t = "The company must carry out a review for high risk.\n\nThis includes decisions that restrict access to data."
        item = self.read(t)["items"][-1]
        self.assertEqual(item["context"]["exact_quote"], t.split("\n")[0])
        self.assertNotIn("Duty wording", item["cues"])
        self.assertFalse(self.read("Energy is responsible for this trend. The model explains these effects in the human body.")["items"])

    def test_do_not_stitch(self):
        for text in ["The train will stop. The model is green.", "The train will stop.\n\nA system.",
                     "Water may be present in the atmosphere."]:
            self.assertFalse(self.read(text)["items"])
        # Independent audit is a review lead. It cannot identify scrutiny of the governing actors.
        self.assertEqual(self.read("An independent audit.")["topics"], {"Review": 1})
        self.assertNotIn("A.3", self.read("System details:\n1. Stop here.\n2. Exit.")["topics"])

    def test_gate_limits_and_both_ends(self):
        self.assertEqual(analyse("Staff must stop operations.", eligible=False)["items"], [])
        text = "\n\n".join(f"Officers must stop the system at point {n}." for n in range(MAX_ITEMS+5))
        result = self.read(text)
        self.assertEqual(result["omitted"], 5)
        from scripts.laif_research_report import provision_review
        from hashlib import sha256
        locations = sorted(result["items"] + result["additional_locations"], key=lambda q: q["start_char"])
        self.assertEqual(len(locations), MAX_ITEMS+5)
        for n, location in enumerate(locations):
            quote = text[location["start_char"]:location["end_char"]]
            self.assertEqual(quote, f"Officers must stop the system at point {n}.")
            self.assertEqual(sha256(quote.encode()).hexdigest(), location["quote_sha256"])
        gated = provision_review(text, eligible=False)
        self.assertFalse(gated["items"])
        self.assertEqual(gated["locations_omitted"], 0)
        self.assertEqual([v["start_char"] for v in gated["inspection_locations"]],
                         [v["start_char"] for v in locations])
        self.assertNotIn("Officers", str(gated))
        self.assertEqual(len(self.read(text.split("point 201.")[0])["items"]), 202)
        self.assertEqual(result["items"][0]["start_char"], 0)
        self.assertEqual(result["items"][-1]["end_char"], len(text))
        self.assertTrue(self.read("The system must stop. "+"a"*3000)["items"][0]["cut"])

    def test_separate_pages_and_following_exception(self):
        text = "A pilot shall stop the system.\n\nExcept when grounded.\n<!-- PDF page 2 -->\nA passenger may sit."
        self.assertEqual(self.read(text)["items"][0]["exact_quote"], text.split("\n<!--")[0])

    def test_repeated_label_does_not_anchor_to_wrong_page(self):
        text = "An operator can pause operations.\n<!-- PDF page 2 -->\nD2\n\nAn operator can pause operations."
        result = self.read(text)
        self.assertEqual(len(result["items"]), 2)
        self.assertNotIn("context", result["items"][1])
