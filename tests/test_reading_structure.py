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
