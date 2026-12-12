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

    def test_final_unmarked_alternative(self):
        text = "Applies to:\nred;\nblue; or\ngreen."
        self.assertIn(text, self.assemble(text, ("EXPLICIT", "Applies to:", "red;", "blue; or")))

    def test_long_source_retains_only_surviving_context(self):
        from unittest.mock import patch
        from scripts import laif_frozen_pair as pair

        text = "One.\n" * 1200
        profile = pair.bench.rule_branches.PROFILE

        def read(path, question, backend, span):
            a, b = span
            item = dict(start_offset=a, end_offset=a + 3, direction="EXPLICIT")
            link = dict(start_offset=a, end_offset=b, direction="EXPLICIT", supports_operation=[a, a + 3])
            return {"reading": {"label": "EXPLICIT", "witnesses": [item],
                                "supporting_context": [link, link, dict(link, direction="CONTRARY")]}}

        with patch.object(pair.reader, "read_source", return_value=(text, "")), patch.dict(
                pair.bench.PROFILES, {profile: read}):
            result = pair.make_reading("doc", "G.1.0", None, profile)
        self.assertGreater(len(result["windows"]), 1)
        links = result["reading"]["supporting_context"]
        self.assertEqual(len(links), len(result["windows"]))
        self.assertTrue(all(link["direction"] == "EXPLICIT" for link in links))

    def test_separate_children_share_list_heading(self):
        text = "Required:\n(1) First;\n(2) Next; and\n(3) Last.\nNext heading"
        claims = [("EXPLICIT", child, "Required:") for child in ("(1) First;", "(2) Next; and")]
        self.assertIn(text.split("\nNext heading")[0], self.assemble(text, *claims))

    def test_back_reference_requires_both_local_links(self):
        lead = "(4) Permit granted."
        condition = "(5) For subsection (4), only on request."
        last = "(6) For subsection (4), apply online."
        claims = [("EXPLICIT", lead), ("EXPLICIT", last)]
        text = "\n".join((lead, condition, last))
        self.assertIn(lead + "\n" + condition, self.assemble(text, *claims))
        for alt in ("(5) Unrelated.", "(5) See subsection (4) of another Act.", "(5) See subsection (7)."):
            self.assertFalse(self.assemble(text.replace(condition, alt), *claims))

    def test_roman_markers_and_wrapped_markers(self):
        for marks in [("(i)", "(ii)", "(iii)", "(iv)"), ("(I)", "(II)", "(III)", "(IV)"),
                      ("(f)", "(g)", "(h)", "(i)"), ("1.", "2.", "3.", "4.")]:
            for sep in [" ", "\n"]:
                parts = [mark + sep + item for mark, item in zip(marks, ["Red;", "Blue;", "White;", "Green."])]
                run = "Included:\n" + "\n".join(parts)
                self.assertIn(run, self.assemble(run + "\nNext topic", ("EXPLICIT", "Included:", *parts[:2])))

    def test_marker_alone_is_not_a_cited_child(self):
        text = "Required:\n(a)\nFirst;\n(b)\nNext;\n(c)\nLast."
        quotes = self.assemble(text, ("EXPLICIT", "Required:", "(a)", "(b)"))
        self.assertNotIn(text, quotes)

    def test_repeated_marker_and_indentation_reset_stop_expansion(self):
        for line in ("(ii) Repeated;", "  (iii) Nested;", "(iv) Skipped;"):
            run = "Except:\n(i) First;\n(ii) Second;"
            text = run + "\n" + line
            quotes = self.assemble(text, ("CONTRARY", "Except:", "(i) First;", "(ii) Second;"))
            self.assertNotIn(text, quotes)

    def test_ordinary_parentheses_do_not_form_a_list(self):
        text = "Topic:\n(Note) One\n(Note) Two\n(Note) Unrelated"
        self.assertNotIn(text, self.assemble(text, ("EXPLICIT", "Topic:", "(Note) One", "(Note) Two")))

    def test_inline_connector_keeps_list_without_preceding_opposite_operation(self):
        text = "A refund is due unless:\n(i) returned; or\n(ii) lost; or\n(iii) damaged."
        claims = [("CONTRARY", child, "unless:") for child in ("(i) returned; or", "(ii) lost; or")]
        quotes = self.assemble(text, ("EXPLICIT", "A refund is due"), *claims)
        self.assertIn(text[text.index("unless:"):], quotes)
        self.assertNotIn(text, quotes)
