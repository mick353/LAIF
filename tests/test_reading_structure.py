import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from scripts import laif_reading_structure as reader
from scripts import laif_prepare_reading_source as packet
from tests.test_located_reading_source import NS, docx, paragraph


class ReadingStructureTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def test_nested_items_restore_leadin_and_end_at_heading(self):
        text = ("# Scope\nThe office must:\n\n(1)\u00a0notify the person:\n\n(A) of the outcome;\n"
                "(B) of the procedure:\n(i) by email;\n(ii) by post.\n(2) record the date.\n"
                "## Exception\n(1) This does not apply.\n# Scope\n- A separate duty.")
        n = reader.structure(text, [])
        self.assertEqual([node["lead_in"] for node in n], [None, None, n[1]["start"], n[2]["start"],
                         n[2]["start"], n[4]["start"], n[4]["start"], n[1]["start"],
                         None, None, None, None])
        self.assertEqual(n[9]["parent"], n[8]["start"])
        self.assertEqual(n[-1]["parent"], n[-2]["start"])
        self.assertEqual([text[node["start"]:node["end"]] for node in n], [node["text"] for node in n])

    def test_reference_ambiguity_subsections_definitions_and_qualifiers(self):
        text = ('Article 3 — Decisions\n“Applicant” means the filer. Except as stated in Article 4(2), apply Article 7.\n'
                'Article 4\n## Review\nArticle 4: Withdrawal\nSection 7 applies to this request.')
        n = reader.structure(text, [])
        a, b = n[1]["references"]
        self.assertEqual(text[a["start"]:a["end"]], "Article 4(2)")
        self.assertEqual(a["matching_headings"], [n[2]["start"], n[4]["start"]])
        self.assertEqual(b["matching_headings"], [])
        for field, term in (("defined_terms", "Applicant"), ("qualification_cues", "Except")):
            span = n[1][field][0]
            self.assertEqual(text[span["start"]:span["end"]], term)
        self.assertEqual(n[5]["kind"], "paragraph")
        self.assertFalse(reader.REFERENCE.search("Section ivory or Article cover"))

    def test_compound_labels_and_fenced_examples(self):
        text = "# A\n~~~text\n## Sample\n(1) Subject to Section 4\n~~~\n(b)\u00a0(1)\u00a0The office must:\n(A) Keep a record."
        nodes = reader.structure(text, [])
        self.assertEqual([n["kind"] for n in nodes[1:5]], ["literal"] * 4)
        self.assertNotIn("references", nodes[3])
        self.assertEqual([text[m["start"]:m["end"]] for m in nodes[5]["markers"]], ["(b)", "(1)"])
        self.assertEqual(nodes[6]["parent"], nodes[5]["start"])

    def test_pdf_page_and_word_cell_terminate_list_inheritance(self):
        for first, second in [("Page 1", "Page 2"), ("Table 1, row 1, cell 1, Paragraph 1",
                                                     "Table 1, row 1, cell 2, Paragraph 1")]:
            text = "The office must:\n(a) Review."
            units = [dict(start=0, end=16, location=first), dict(start=17, end=len(text), location=second)]
            nodes = reader.structure(text, units)
            self.assertEqual(nodes[1]["location"], second)
            self.assertIsNone(nodes[1]["lead_in"])

    def test_word_style_inheritance_overrides_and_packet_compatibility(self):
        word = self.folder / "styled.docx"
        def styled(text, properties):
            return paragraph(text).replace("<w:p>", "<w:p><w:pPr>" + properties + "</w:pPr>")
        styles = ('<w:style w:type="paragraph" w:styleId="Base"><w:pPr><w:outlineLvl w:val="1"/></w:pPr></w:style>'
                  '<w:style w:type="paragraph" w:styleId="Inherited"><w:basedOn w:val="Base"/></w:style>'
                  '<w:style w:type="paragraph" w:styleId="Cycle"><w:basedOn w:val="Cycle"/></w:style>')
        style = '<w:pStyle w:val="Inherited"/>'
        docx(word, styled("Policy scope", style) + styled("A body line.", style + '<w:outlineLvl w:val="9"/>')
             + styled("Remedies", '<w:outlineLvl w:val="2"/>') + styled("Ordinary.", '<w:pStyle w:val="Cycle"/>'))
        with ZipFile(word, "a") as archive:
            archive.writestr("word/_rels/document.xml.rels",
                             '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                             '<Relationship Id="s" Target="styles/custom.xml" '
                             'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles"/>'
                             '</Relationships>')
            archive.writestr("word/styles/custom.xml", f'<w:styles xmlns:w="{NS}">{styles}</w:styles>')
        text, manifest = packet.material(word)
        result = reader.inspect(word)
        self.assertEqual(result["extracted_text_sha256"], hashlib.sha256(text.encode()).hexdigest())
        self.assertTrue(all("outline_level" not in unit for unit in manifest["units"]))
        self.assertEqual([n.get("level") for n in result["nodes"]], [2, None, 3, None])
        self.assertEqual(result["nodes"][2]["parent"], result["nodes"][0]["start"])

    def test_word_numbering_links_only_declared_levels_and_preserves_source_offsets(self):
        word = self.folder / "numbered.docx"
        def numbered(text, level, instance=7):
            props = f'<w:ilvl w:val="{level}"/><w:numId w:val="{instance}"/>'
            return paragraph(text).replace("<w:p>", f"<w:p><w:pPr><w:numPr>{props}</w:numPr></w:pPr>")

        continuation = 'Keep the receipt.</w:t><w:br/><w:t>Retain its original date.'
        docx(word, paragraph("On request, the registrar must:") + numbered("Send the applicant:", 0)
             + numbered(continuation, 1) + numbered("Close the record.", 0)
             + numbered("Separate list.", 0, 8) + numbered("Cancelled numbering.", 0, 0)
             + numbered("Missing definition.", 2) + paragraph("Possible introduction:")
             + paragraph("") + numbered("After an empty paragraph.", 0))
        reference = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships/numbering'
        numbering = ('<w:abstractNum w:abstractNumId="3">'
                     '<w:lvl w:ilvl="0"><w:numFmt w:val="decimal"/><w:lvlText w:val="%1."/></w:lvl>'
                     '<w:lvl w:ilvl="1"><w:numFmt w:val="lowerLetter"/><w:lvlText w:val="(%2)"/></w:lvl>'
                     '</w:abstractNum>')
        with ZipFile(word, "a") as archive:
            archive.writestr("word/_rels/document.xml.rels",
                             '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                             f'<Relationship Id="n" Target="lists/items.xml" Type="{reference}"/></Relationships>')
            archive.writestr("word/lists/items.xml", f'<w:numbering xmlns:w="{NS}">' + numbering
                             + ''.join(f'<w:num w:numId="{i}"><w:abstractNumId w:val="3"/></w:num>' for i in (7, 8))
                             + '</w:numbering>')
        text, manifest = packet.material(word)
        result = reader.inspect(word)
        nodes = result["nodes"]
        # The document scanner seals the entire outline-bearing manifest in its plan.
        frozen_text, frozen_map = reader.source(word)
        self.assertEqual((frozen_text, frozen_map), packet.material(word, include_outline=True))
        self.assertEqual(result["extracted_text_sha256"], manifest["extracted_text_sha256"])
        self.assertTrue(all("word_numbering" not in unit for unit in manifest["units"]))
        self.assertEqual([text[n["start"]:n["end"]] for n in nodes], [n["text"] for n in nodes])
        self.assertEqual([n["location"] for n in nodes[2:4]], ["Paragraph 3"] * 2)
        self.assertEqual([n["start"] for n in reader.context_at(result, nodes[3]["start"])["ancestors"]],
                         [nodes[i]["start"] for i in (0, 1, 2)])
        self.assertEqual(nodes[4]["lead_in"], nodes[0]["start"])
        self.assertIsNone(nodes[5]["parent"])
        self.assertEqual([n["kind"] for n in nodes[6:8]], ["paragraph", "paragraph"])
        self.assertIsNone(nodes[-1]["parent"])
        self.assertEqual(nodes[2]["word_numbering"], {"instance_id": "7", "abstract_id": "3", "level": 1})
        self.assertNotIn("marker", nodes[2])

    def test_unverifiable_word_numbering_withholds_ancestry_and_keeps_text(self):
        word = self.folder / "unresolved.docx"
        docx(word, paragraph("The registrar must:") + paragraph("Notify the applicant.").replace(
            "<w:p>", '<w:p><w:pPr><w:numPr><w:ilvl w:val="0"/><w:numId w:val="7"/></w:numPr></w:pPr>'))
        with ZipFile(word, "a") as archive:
            archive.writestr("word/_rels/document.xml.rels",
                             '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                             '<Relationship Id="n" Target="missing.xml" '
                             'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/numbering"/>'
                             '</Relationships>')
        result = reader.inspect(word)
        self.assertEqual(result["nodes"][1]["kind"], "paragraph")
        self.assertIsNone(result["nodes"][1]["parent"])
        self.assertTrue(any("could not be verified" in msg for msg in result["limitations"]))

    def test_malformed_and_ambiguous_word_level_targets_are_never_inferred(self):
        from xml.etree import ElementTree
        from scripts.laif_word_list_structure import _word_list_levels
        definitions = ('<w:abstractNum><w:lvl w:ilvl="0"/></w:abstractNum>'
                       '<w:num w:numId="3"><w:abstractNumId/></w:num>'
                       '<w:abstractNum w:abstractNumId="2"><w:lvl w:ilvl="0"/><w:lvl w:ilvl="0"/></w:abstractNum>'
                       '<w:num w:numId="4"><w:abstractNumId w:val="2"/></w:num>')
        root = ElementTree.fromstring(f'<w:numbering xmlns:w="{NS}">{definitions}</w:numbering>')
        self.assertEqual(_word_list_levels(root, "{" + NS + "}"), {})

    def test_cli_text_digest_context_and_bad_offsets(self):
        path = self.folder / "policy.md"
        raw = " # Review 🪶\r\nThe office must:\r\n(a) record the grounds.\r\n".encode()
        path.write_bytes(raw)
        cmd = [sys.executable, reader.__file__, str(path)]
        full = subprocess.check_output(cmd)
        self.assertEqual(full, subprocess.check_output(cmd))
        result = json.loads(full)
        self.assertEqual(result["source_sha256"], hashlib.sha256(raw).hexdigest())
        self.assertNotEqual(result["source_sha256"], result["extracted_text_sha256"])
        arg = ["--at", str(result["nodes"][-1]["start"]), "--expect-text-sha256"]
        context = json.loads(subprocess.check_output(cmd + arg + [result["extracted_text_sha256"]]))
        self.assertEqual([n["text"] for n in context["ancestors"]], ["# Review 🪶", "The office must:"])
        self.assertIsNone(context["next_line"])
        for args in [arg + ["wrong"], ["--at", "-1"], ["--at", str(result["nodes"][0]["end"])]]:
            proc = subprocess.run(cmd + args, capture_output=True)
            self.assertEqual(proc.returncode, 2)
            self.assertFalse(proc.stdout)
