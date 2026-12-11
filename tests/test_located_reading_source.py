import contextlib
import hashlib
import importlib.util
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

from laif_engine import document_units as units
from scripts import laif_local_read as reader
from scripts import laif_prepare_reading_source as packet
from scripts import laif_process_document as processor
from scripts import laif_research_report as research
from scripts import laif_review_session as session
from scripts import laif_scan_local_readings as scanner
from tests.test_scan_local_readings import GRANT, DENIAL, MODEL, LocalTransport

NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"


def paragraph(text):
    return f"<w:p><w:r><w:t>{text}</w:t></w:r></w:p>"


def docx(path, body, namespace=NS, declaration=""):
    with ZipFile(path, "w") as archive:
        archive.writestr("word/document.xml", (declaration + f'<w:document xmlns:w="{namespace}"><w:body>'
                                               + body + '</w:body></w:document>').encode())


def pdf(path, *, unread_second_page=False):
    stream = b"BT /F1 12 Tf 50 700 Td (The reviewer must explain the decision to the applicant.) Tj ET"
    objects = [b"<< /Type /Catalog /Pages 2 0 R >>",
               b"<< /Type /Pages /Kids [3 0 R 4 0 R] /Count 2 >>",
               b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 5 0 R >> >> /Contents 6 0 R >>",
               b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << >> >>",
               b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
               b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream"]
    if unread_second_page:
        objects[3] = objects[3][:-2] + b"/Contents 7 0 R >>"
        drawing = b"50 50 200 75 re f"
        objects.append(b"<< /Length %d >>\nstream\n" % len(drawing) + drawing + b"\nendstream")
    data = bytearray(b"%PDF-1.4\n")
    positions = []
    for index, obj in enumerate(objects, 1):
        positions.append(len(data))
        data.extend(f"{index} 0 obj\n".encode() + obj + b"\nendobj\n")
    xref = len(data)
    data.extend(f"xref\n0 {len(objects)+1}\n0000000000 65535 f \n".encode())
    for pos in positions:
        data.extend(f"{pos:010} 00000 n \n".encode())
    data.extend(f"trailer\n<< /Size {len(objects)+1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode())
    path.write_bytes(data)


class LocatedSources(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.word = self.root / "policy.docx"
        self.folder = self.root / "packet"
        table = "<w:tbl><w:tr><w:tc>" + paragraph(GRANT) + "</w:tc><w:tc>" + paragraph(DENIAL) + "</w:tc></w:tr></w:tbl>"
        docx(self.word, paragraph("Opening 🪶 text.") + paragraph("") + table + paragraph("Closing paragraph."))

    def test_order_offsets_and_stable_locations_across_unicode_and_empty_blocks(self):
        text, manifest = units.project(self.word)
        self.assertEqual(text, f"Opening 🪶 text.\n{GRANT}\n{DENIAL}\nClosing paragraph.")
        self.assertEqual(manifest["units"][1], {"location": "Paragraph 2", "start": None, "end": None})
        middle = manifest["units"][2:4]
        self.assertEqual([text[x["start"]:x["end"]] for x in middle], [GRANT, DENIAL])
        self.assertEqual(packet.locations(manifest, middle[0]["start"], middle[1]["end"]),
                         ["Table 1, row 1, cell 1, Paragraph 1", "Table 1, row 1, cell 2, Paragraph 1"])
        self.assertEqual(manifest["units"][-1]["location"], "Paragraph 3")

    def test_inline_visible_text_and_strict_documents(self):
        docx(self.word, "<w:sdt><w:sdtContent><w:p><w:r><w:t>Before </w:t></w:r><w:hyperlink><w:r><w:t>link</w:t></w:r></w:hyperlink>"
             "<w:del><w:r><w:t>gone</w:t></w:r></w:del><w:r><w:rPr><w:vanish/></w:rPr><w:t>hidden</w:t></w:r>"
             "<w:r><w:instrText>field instructions</w:instrText><w:br/><w:t>after</w:t></w:r></w:p></w:sdtContent></w:sdt>",
             "http://purl.oclc.org/ooxml/wordprocessingml/main")
        self.assertEqual(units.project(self.word)[0], "Before link\nafter")

    def test_reject_invalid_or_empty_body_and_unknown_method(self):
        for decl, body in [("<!DOCTYPE document>", paragraph("reject this declaration")), ("", paragraph(""))]:
            docx(self.word, body, declaration=decl)
            with self.assertRaises(ValueError):
                packet.prepare(self.word, self.folder)
            self.assertFalse(self.folder.exists())
        self.word.write_bytes(b"\xffinvalid archive")
        with self.assertRaises(processor.ExtractionError):
            processor.prepare_document(self.word, "word-body")
        with self.assertRaisesRegex(processor.ExtractionError, "Unknown extraction method"):
            processor.prepare_document(self.word, "typo")

    def test_existing_partial_and_mutated_sources(self):
        packet.prepare(self.word, self.folder)
        packet.verify(self.word, self.folder)
        with self.assertRaises(FileExistsError):
            packet.prepare(self.word, self.folder)
        (self.folder / "source.txt").write_bytes(b"tampered")
        with self.assertRaisesRegex(ValueError, "reading text"):
            packet.verify(self.word, self.folder)
        (self.folder / "locations.json").unlink()
        with self.assertRaises(OSError):
            packet.verify(self.word, self.folder)
        second = self.root / "second"
        packet.prepare(self.word, second)
        # Change only container bytes. A reproduction of the text alone cannot accept it.
        with ZipFile(self.word, "a") as archive:
            archive.writestr("word/unused", "new bytes")
        with self.assertRaisesRegex(ValueError, "Original"):
            packet.verify(self.word, second)

    def test_real_review_code_links_each_verified_quotation_and_rejects_forged_scan(self):
        packet.prepare(self.word, self.folder)
        text = self.folder / "source.txt"
        with patch.object(reader, "request", side_effect=LocalTransport()):
            result = scanner.scan(text, "A.1.0", MODEL, 11434)
        scan = self.root / "scan.json"
        scan.write_text(json.dumps(result))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            packet.review(self.word, self.folder, scan, 1)
        self.assertIn("Locations in the supplied original", out.getvalue())
        self.assertIn("Table 1, row 1, cell 2", out.getvalue())
        result["witness_index"][0]["end_offset"] += 1
        scan.write_text(json.dumps(result))
        with self.assertRaises(ValueError):
            packet.review(self.word, self.folder, scan, None)

    def test_word_is_available_in_default_and_research_workflows(self):
        with patch.object(processor, "extract_docling", side_effect=ImportError), patch.object(processor, "extract_markitdown", side_effect=ImportError), patch.object(processor, "extract_python_docx", side_effect=ImportError):
            self.assertEqual(processor.prepare_document(self.word).extraction.extractor_used, "word-body")
        dossier = research.build_dossier(self.word, extractor="word-body")
        saved = self.root / "dossier.json"
        saved.write_text(json.dumps(dossier))
        session.load_context(saved, self.word)

    @unittest.skipUnless(importlib.util.find_spec("pypdf") or importlib.util.find_spec("PyPDF2"), "PDF backend unavailable")
    def test_pdf_text_real_empty_page_and_reopening_dossier(self):
        original = self.root / "pages.pdf"
        pdf(original)
        text, manifest = units.project(original)
        self.assertIn("explain the decision", text)
        self.assertEqual(manifest["units"][1], {"location": "Page 2", "start": None, "end": None})
        extracted = processor.prepare_document(original, "pypdf").extraction
        self.assertIn("Page 2", extracted.warnings[0])
        dossier = research.build_dossier(original)
        saved = self.root / "dossier.json"
        saved.write_text(json.dumps(dossier))
        session.load_context(saved, original)
        self.assertEqual(dossier["source"]["extracted_text_sha256"], hashlib.sha256(extracted.text.encode()).hexdigest())
