import unittest
from hashlib import sha256

from scripts.laif_printed_scope import complete


class PrintedScopeTests(unittest.TestCase):
    source = {"start_offset": 47, "start_line": 3}

    def assemble(self, text, *claims):
        reading = {"witnesses": [], "supporting_context": []}
        for side, phrase, *context in claims:
            for index, words in enumerate([phrase, *context]):
                a = 47 + text.index(words)
                w = dict(start_offset=a, end_offset=a + len(words), exact_quote=words, direction=side)
                if index:
                    reading["supporting_context"].append(dict(w, supports_operation=anchor))
                else:
                    anchor = [a, a + len(words)]
                    reading["witnesses"].append(w)
        result = complete(reading, text, self.source)
        self.assertEqual(result["witnesses"], reading["witnesses"])
        quotes = []
        for w in result["supporting_context"]:
            if w.get("relation") == "printed_scope":
                quote = text[w["start_offset"] - 47:w["end_offset"] - 47]
                self.assertEqual(w["exact_quote"], quote)
                self.assertEqual(w["quote_sha256"], sha256(quote.encode()).hexdigest())
                quotes.append(quote)
        return quotes

    def test_unmarked_run_ends_at_new_section(self):
        run = "Items excluded—\nred;\nblue;\ngreen;\nyellow;\nbrown;"
        self.assertIn(run, self.assemble(run + "\n(3) Other business;", ("CONTRARY", "Items excluded—", "red;", "blue;")))

    def test_numbering_reset_and_unconfirmed_children(self):
        run = "Covered:\n(a) Milk\n(b) Tea\n(c) Coffee"
        text = run + "\n(2) Next rule"
        self.assertIn(run, self.assemble(text, ("EXPLICIT", "Covered:", "(a) Milk", "(b) Tea")))
        self.assertNotIn(run, self.assemble(text, ("EXPLICIT", "Covered:", "(a) Milk")))
        self.assertNotIn(run, self.assemble(text, ("EXPLICIT", "Covered:", "(a) Milk", "(b) Tea"),
                                           ("CONTRARY", "Coffee")))

    def test_same_head_and_condition_needed_to_link_siblings(self):
        text = "We must—\n(i) file, and\n(ii) sign\nif called."
        first = ("EXPLICIT", "(i) file, and", "We must—", "if called.")
        second = ("EXPLICIT", "(ii) sign", "We must—", "if called.")
        self.assertIn(text, self.assemble(text, first, second))
        self.assertNotIn(text, self.assemble(text, first, second[:-1]))

    def test_qualifier_and_layout(self):
        text = "Prior matter.\nProvided that, payment arrives."
        self.assertEqual(self.assemble(text, ("EXPLICIT", "payment arrives.")), [text.splitlines()[1]])
        for gap in ("\n\n", "\nOther rule.\n"):
            self.assertFalse(self.assemble("A" + gap + "B", ("EXPLICIT", "B", "A")))

    def test_wrong_coordinates_rejected(self):
        with self.assertRaises(ValueError):
            complete({"witnesses": [dict(start_offset=47, end_offset=48, direction="EXPLICIT",
                                         exact_quote="X")]}, "Y", self.source)
