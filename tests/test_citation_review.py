"""Offline citation review does not infer a decision or change the record."""
import copy
import json
from pathlib import Path
import tempfile
import unittest

from scripts import laif_citation_review as c


def selection(index, wording, side="EXPLICIT"):
    start = index.text.index(wording)
    return dict(index.span(start, start+len(wording)), direction=side)


class CitationReview(unittest.TestCase):
    def test_citation_omits_subject_and_exception(self):
        idx = c.chain.Index("The committee must notify members except for staff, officers or contractors.")
        span = selection(idx, "must notify members")
        role = {v["role"]: v["quote"] for v in c.audit(idx, [span])["sides"][0]["outside"]}
        self.assertEqual(role["subject"], "The committee")
        self.assertEqual(role["exception"], "except for staff, officers or contractors")
        self.assertNotIn("action", role)

    def test_two_actors_are_not_interchanged(self):
        idx = c.chain.Index("A reviewer may inspect activities, but the office must publish reports.")
        w = selection(idx, "must publish reports")
        found = c.audit(idx, [w])["sides"][0]["outside"]
        self.assertEqual([r["quote"] for r in found if r["role"] == "subject"], ["the office"])

    def test_inherited_and_window_limits(self):
        idx = c.chain.Index("The panel must:\n(a) record minutes;\n(b) notify residents.")
        w = selection(idx, "notify residents")
        out = c.audit(idx, [w])
        self.assertIn("The panel", {r["quote"] for r in out["sides"][0]["outside"]})
        side = out["sides"][0]
        self.assertEqual([r["quote"] for r in side["related"]], ["The panel must:", "(a) record minutes;"])
        self.assertEqual(side["cited"], [[w["start"], w["end"]]])
        narrow = c.audit(idx, [w], (w["start"], w["end"]))
        self.assertFalse(narrow["sides"][0]["related"])
        self.assertIn("role crosses the reading window", narrow["gaps"])
        self.assertFalse(narrow["sides"][0]["outside"])
        self.assertEqual(narrow["sides"][0]["display"], [[w["start"], w["end"]]])

    def test_sides_cannot_supply_each_others_missing_words(self):
        idx = c.chain.Index("The council must publish reasons unless sealed.")
        w = selection(idx, "must publish reasons")
        other = selection(idx, "reasons unless sealed", "CONTRARY")
        out = c.audit(idx, [other, w])
        self.assertTrue(all(r["shared"] for r in out["sides"]))
        self.assertIn("exception", {r["role"] for r in out["sides"][1]["outside"]})
        self.assertEqual(c.merge([(0, 3), (4, 8)], idx.text), [[0, 8]])
        self.assertEqual(c.merge([(0, 3), (5, 8)], idx.text), [[0, 3], [5, 8]])

    def test_tamper_and_stale_source(self):
        idx = c.chain.Index("The council must act.")
        w = selection(idx, "must")
        for fields in (dict(quote="might"), dict(end=500), dict(direction="unclear"), dict(start=True)):
            with self.assertRaises(ValueError):
                c.audit(idx, [dict(w, **fields)])
        with self.assertRaises(ValueError):
            c.render("Changed", idx.trace([1]))

    def test_html_is_safe_and_inputs_unchanged(self):
        text = "🧾 <script>bad()</script> must disclose terms."
        idx = c.chain.Index(text)
        w = selection(idx, "must disclose")
        review = dict(text_sha256=idx.packet["text_sha256"],
                      windows=[dict(window=[0, len(text)], selected=[w], earlier_only=[w])])
        old = copy.deepcopy(review)
        page = c.render(text, review)
        self.assertEqual(review, old)
        self.assertNotIn("<script>", page)
        self.assertIn("&lt;script&gt;", page)
        self.assertIn("Check earlier proposals", page)
        self.assertIn("<mark>must disclose</mark>", page)
        self.assertIn("Not yet judged", page)

    def test_rebuild_both_versions_and_refuse_overwrite(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/"test.txt"
            path.write_text("A club must disclose its rules.", encoding="utf8")
            for schema in (c.chain.LEGACY, c.chain.SCHEMA):
                blob = c.inspect.build(path, [1], component="G.1.2", schema=schema)
                receipt = Path(directory)/(schema+".json")
                html = Path(directory)/(schema+".html")
                args = [str(path), "--selection", str(receipt), "--html", str(html)]
                receipt.write_text(json.dumps(blob))
                c.main(args)
                self.assertIn("G.1.2", html.read_text(encoding="utf8"))
                with self.assertRaises(FileExistsError):
                    c.main(args)
                blob["question"]["function"] = "Counterfeit"
                receipt.write_text(json.dumps(blob))
                with self.assertRaisesRegex(ValueError, "differs"):
                    c.main(args)

    def test_unselected_spacing_and_gaps_are_not_highlighted(self):
        text = "Members may inspect. Unless sealed. Records are open."
        idx = c.chain.Index(text)
        words = ["Members", "may inspect.", "Records are open."]
        review = dict(text_sha256=idx.packet["text_sha256"],
                      windows=[dict(window=[0, len(text)], selected=[selection(idx, w) for w in words])])
        page = c.render(text, review)
        self.assertIn("<mark>Members</mark> <mark>may inspect.</mark>", page)
        self.assertIn("Between selections", page)
        self.assertNotIn("<mark>Unless sealed.", page)

    def test_selected_item_precedes_detached_context(self):
        text = "The panel must:\n(a) record minutes;\n(b) notify residents."
        idx = c.chain.Index(text)
        w = selection(idx, "notify residents")
        review = dict(text_sha256=idx.packet["text_sha256"],
                      windows=[dict(window=[0, len(text)], selected=[w])])
        page = c.render(text, review)
        self.assertLess(page.index("<mark>notify residents"), page.index("Wording outside this selection"))
        self.assertIn("Who or what is the subject", page)
        self.assertNotIn("Who is named", page)
