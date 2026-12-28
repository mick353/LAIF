"""No GPU, file writes or ongoing model process needed for the evidence view."""
from copy import deepcopy
import unittest

from scripts import laif_reading_context as c


class ReadingContext(unittest.TestCase):
    def setUp(self):
        self.text = "Before.\nThey must provide reasons,\nunless sealed.\n<script>alert(1)</script>\nAfter."
        self.lo = self.text.index("They")
        self.hi = self.text.index("\nAfter.")
        self.a = self.text.index("must")
        self.b = self.text.index("\n<script>")
        self.cut = self.text.index(",")
        self.record = dict(source=dict(start_offset=self.lo, end_offset=self.hi,
                                       extracted_text_sha256=c.digest(self.text),
                                       passage_sha256=c.digest(self.text[self.lo:self.hi])),
                           component_id="A.1.0", reading=dict(
                               witnesses=[self.quote(self.lo, self.cut, operative_offsets=[self.a, self.b])],
                               supporting_context=[self.quote(self.b+1, self.hi, supports_operation=[self.a, self.b])]))

    def quote(self, a, b, **kw):
        q = self.text[a:b]
        return dict(direction="EXPLICIT", exact_quote=q, start_offset=a, end_offset=b,
                    extracted_line=self.text.count("\n", 0, a)+1, quote_sha256=c.digest(q), **kw)

    def test_never_shorten_and_escape(self):
        saved = deepcopy(self.record)
        data = c.build(self.text, self.record)
        self.assertEqual(self.record, saved)
        self.assertTrue(data["cards"][0]["restored"])
        self.assertEqual(data["cards"][0]["envelope"], (self.lo, self.b))
        page = c.render(self.text, self.record, data)
        self.assertIn("<mark>must provide reasons,\nunless sealed.</mark>", page)
        self.assertNotIn("<script>", page)
        self.assertIn("Linked context", page)
        self.assertNotIn("Before.", page)
        self.assertNotIn("After.", page)

    def test_keep_unresolved_link_separate(self):
        self.record["reading"]["supporting_context"][0]["direction"] = "CONTRARY"
        result = c.build(self.text, self.record)
        self.assertFalse(result["cards"][0]["linked"])
        self.assertEqual(len(result["unattached"]), 1)

    def test_repeated_operation_keeps_one_highlight_and_context(self):
        cards = self.record["reading"]["witnesses"]
        cards.append(self.quote(self.a, self.b))
        result = c.build(self.text, self.record)
        self.assertEqual(len(result["cards"]), 1)
        self.assertEqual(result["cards"][0]["linked"], [(self.b+1, self.hi)])
        self.assertFalse(result["unattached"])

    def test_surrounding_qualification_is_separate_and_in_window(self):
        receipt = deepcopy(self.record)
        receipt["reading"]["witnesses"] = [self.quote(self.a, self.cut)]
        receipt["reading"]["supporting_context"] = []
        page = c.render(self.text, receipt, c.build(self.text, receipt))
        self.assertIn("<mark>must provide reasons</mark>", page)
        self.assertIn("Read the surrounding wording", page)
        self.assertIn("<blockquote>They must provide reasons,\nunless sealed.</blockquote>", page)
        self.assertNotIn("Before.", page)
        self.assertNotIn("After.", page)

    def test_archive_required_for_combined_readings(self):
        with self.assertRaisesRegex(ValueError, "archive"):
            c.verified_parts(None, {"individual_readings": [self.record]}, None)

    def test_malformed_receipt(self):
        for key, value in [("start_offset", True), ("extracted_line", 9), ("quote_sha256", "x"),
                           ("operative_offsets", [self.b, self.hi]), ("operative_offsets", [0, self.b]),
                           ("exact_quote", "They may")]:
            rec = deepcopy(self.record)
            rec["reading"]["witnesses"][0][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                c.build(self.text, rec)
        with self.assertRaises(ValueError):
            c.build(" "+self.text, self.record)
