"""Document structure must preserve source spans and expose uncertainty."""
import json
import unittest
from unittest.mock import patch

from scripts import laif_provision_graph as pg


def links(graph, kind="reference"):
    return [(e["from"], e["to"]) for e in graph["edges"] if e["kind"] == kind]


class ProvisionGraphTests(unittest.TestCase):
    def test_noun_means_does_not_define_an_article(self):
        graph = pg.build_graph("A means of contact is needed.\n(a) the means to proceed.\n"
                               "Technical means and tools.\nA user reports the fault.")
        self.assertFalse(any("term" in n for n in graph["nodes"]))

    def test_line_final_citation_is_not_a_duplicate_heading(self):
        graph = pg.build_graph("Section 1\nThe controller shall act in accordance with\n"
                               "Section 3.\nSection 3\nAn appeal is available.")
        self.assertEqual(sum(n.get("label") == "section 3" for n in graph["nodes"]), 1)
        self.assertTrue(any(e["kind"] == "reference" for e in graph["edges"]))

    def graph(self, text):
        graph = pg.build_graph(text)
        self.assertEqual(graph, json.loads(json.dumps(graph)))
        previous = 0
        for i, node in enumerate(graph["nodes"]):
            self.assertEqual(node["id"], i)
            start, end = node["start"], node["end"]
            self.assertLessEqual(previous, start)
            self.assertTrue(0 <= start < end <= len(text))
            self.assertFalse(text[previous:start].strip())
            self.assertEqual(text[start:end].strip(), text[start:end])
            if node["parent"] is not None:
                self.assertLess(node["parent"], i)
                self.assertIn((i, node["parent"]), links(graph, "parent"))
            previous = end
        if not graph["truncated"]:
            self.assertFalse(text[previous:].strip())
        for gap in graph["gaps"]:
            self.assertTrue(0 <= gap["from"] < len(graph["nodes"]))
        return graph

    def test_wrapped_exact_source_unicode_and_page_boundary(self):
        text = "  ## Port ⚓ \r\n  Guests may request a\r\n   copy of the notice  \fFor enquiries\n\nAsk a clerk."
        graph = self.graph(text)
        self.assertEqual([text[n["start"]:n["end"]] for n in graph["nodes"]], [
            "## Port ⚓", "Guests may request a\r\n   copy of the notice", "For enquiries", "Ask a clerk."])
        self.assertEqual(links(graph, "parent"), [(1, 0), (2, 0), (3, 0)])

    def test_nested_list_stems_and_subpart_reference(self):
        text = ("Chapter III\nArticle 1 — Landing\n1. The pilot must:\n(a) slow down;\n"
                "(b) record:\n(i) time; and\n(ii) position.\n2. Keep the log.\nArticle 2\n"
                "Observe Article 1(1)(b)(ii) of this code.")
        graph = self.graph(text)
        self.assertEqual([n["parent"] for n in graph["nodes"]], [None, 0, 1, 2, 2, 4, 4, 1, 0, 8])
        self.assertEqual(links(graph), [(9, 6)])
        self.assertFalse(graph["gaps"])

    def test_decimal_and_inline_lists_retain_scopes(self):
        graph = self.graph("1. Remedies\n1.1 File a claim.\n1.2 Include: (a) reasons; (b) supporting records."
                           "\n2. Deadlines\nSee clause 1.2(b).")
        self.assertEqual([n["parent"] for n in graph["nodes"]], [None, 0, 0, 2, 2, None, None])
        self.assertEqual(links(graph), [(6, 4)])

    def test_roman_fifth_item_and_inline_conjunction_keep_their_parent(self):
        graph = self.graph("Publish:\n(a) Details:\n(i) Date;\n(ii) Time;\n(iii) Place;\n"
                           "(iv) Owner;\n(v) Limit;\n(vi) Review;\n(b) Terms; and (c) Contact.")
        self.assertEqual([n["parent"] for n in graph["nodes"]], [None, 0, 1, 1, 1, 1, 1, 1, 0, 0])

    def test_bullets_and_markdown_reset(self):
        graph = self.graph("# Duties\nInspectors must:\n- measure:\n  - width;\n  - weight.\n- sign.\n# Notes\n- pending.")
        self.assertEqual([n["parent"] for n in graph["nodes"]], [None, 0, 1, 2, 2, 1, None, 6])

    def test_explicit_forward_and_relative_links(self):
        graph = self.graph("Section 2 Appeals\n(a) Mail it.\n(b) Follow paragraph (a) in this section.\n"
                           "See §3 of this instrument.\nSection 3\nObserve the preceding section.")
        self.assertEqual(links(graph), [(2, 1), (2, 0), (3, 4), (5, 0)])
        self.assertFalse(graph["gaps"])

    def test_duplicate_and_external_targets_cannot_be_silently_matched(self):
        graph = self.graph("Section 1\n(a) Hold.\nSection 1\nWait.\nSection 2\n"
                           "See section 1(a), section 3 and section 1 of another agreement.")
        self.assertFalse(links(graph))
        self.assertEqual([g["reason"] for g in graph["gaps"]],
                         ["ambiguous_reference", "missing_reference", "external_reference"])

    def test_definition_forward_link_duplicate_and_word_boundaries(self):
        graph = self.graph("A Port Warden may sign.\nAn importer may sign.\nA porter may sign.\n"
                           "“Port Warden” means a qualified official.\n'Port' means a harbour.\n"
                           "Port means an interface.\nThe port closes at dusk.")
        self.assertEqual(links(graph, "definition"), [(0, 3)])
        self.assertIn({"from": 6, "reference": "port", "reason": "ambiguous_definition"}, graph["gaps"])

    def test_tab_and_pipe_table_headers_do_not_escape(self):
        graph = self.graph("Section 1\nRole\tPermission\nSkipper\tRead\n\n|Role|Permission|\n"
                           "|---|---|\n|Crew|Write|\nSection 2\nReview.")
        self.assertEqual([n["kind"] for n in graph["nodes"]], [
            "heading", "table_header", "table_row", "table_header", "table_row", "table_row",
            "heading", "paragraph"])
        self.assertEqual([n["parent"] for n in graph["nodes"]], [None, 0, 1, 0, 3, 3, None, 6])

    def test_cycles_flagged_without_losing_unrelated_links(self):
        graph = self.graph("1. Apply clause 2.\n2. Apply clause 1.\n3. See clause 1.\n4. Read clause 4.")
        self.assertEqual(links(graph), [(2, 0)])
        self.assertEqual([g["from"] for g in graph["gaps"] if g["reason"] == "cyclic_reference"], [0, 1, 3])

    def test_wrapped_heading_and_coordinated_paths(self):
        graph = self.graph("Article 5\nFILING DUTIES\n(1) File: (a) evidence; (b) a statement.\n"
                           "(2) Use subsection (1) of this article.\nArticle 6\n"
                           "Apply Article 5(1)(a) or (b).\nSee Article 5(1)(a) or (b) of another code.")
        self.assertEqual(links(graph), [(4, 1), (4, 0), (6, 2), (6, 3)])
        self.assertEqual([g["reason"] for g in graph["gaps"]], ["external_reference"])

    def test_page_break_cannot_carry_list_or_table_context(self):
        graph = self.graph("Section 1\nBring:\f- new page.\nName\tRole\fDog\tGuide")
        self.assertEqual([n["parent"] for n in graph["nodes"]], [None, 0, 0, 0, 0])

    def test_conservative_limits_never_create_invalid_ids(self):
        graph = self.graph("(a)" * 40 + " Inspect.")
        self.assertTrue(graph["truncated"])
        self.assertEqual(graph["gaps"], [{"from": 0, "reason": "nesting_limit"}])
        with patch.object(pg, "MAX_LINKS", 1):
            graph = self.graph("1. See clause 2 and clause 3.\n2. Record.\n3. Stop.")
        self.assertTrue(graph["truncated"])
        self.assertEqual(links(graph), [(0, 1)])

    def test_long_chain_no_recursive_walk(self):
        text = "".join(f"{i}. Apply clause {i+1}.\n" for i in range(1, 1501)) + "1501. Finish."
        graph = pg.build_graph(text)
        self.assertEqual(len(links(graph)), 1500)
        self.assertEqual(graph, pg.build_graph(text))

    def test_truncated_suffix_cannot_make_duplicate_reference_look_unique(self):
        with patch.object(pg, "MAX_NODES", 2):
            graph = self.graph("1. Apply clause 2.\n2. Do so.\n2. Do otherwise.")
        self.assertTrue(graph["truncated"])
        self.assertEqual(graph["gaps"], [{"from": 1, "reason": "node_limit"}])
        self.assertFalse(links(graph))

    def test_gap_budget_and_blank_input(self):
        with patch.object(pg, "MAX_GAPS", 5):
            graph = self.graph("See section 7.\n" * 50)
        self.assertTrue(graph["truncated"])
        self.assertEqual(len(graph["gaps"]), 5)
        self.assertEqual(self.graph("\r\n\t\f "), dict(nodes=[], edges=[], gaps=[], truncated=False))


if __name__ == "__main__":
    unittest.main()
