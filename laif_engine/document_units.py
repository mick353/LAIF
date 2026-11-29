"""Source locations for native Word body text and physical PDF pages."""
from __future__ import annotations

import hashlib
import xml.etree.ElementTree as ET
from pathlib import Path
from zipfile import BadZipFile, ZipFile

WORD_NAMESPACES = {
    "http://schemas.openxmlformats.org/wordprocessingml/2006/main",
    "http://purl.oclc.org/ooxml/wordprocessingml/main",
}
MAX_WORD_XML = 64 * 1024 * 1024


class SourceFormatError(ValueError):
    pass


class _WordTree(ET.TreeBuilder):
    def doctype(self, name, pubid, system):
        raise SourceFormatError("Unexpected document type declaration in Word XML.")


def word_units(path: Path):
    if path.suffix.lower() != ".docx":
        raise SourceFormatError("The Word body reader requires a .docx file.")
    try:
        with ZipFile(path) as package:
            parts = [p for p in package.infolist() if p.filename == "word/document.xml"]
            if len(parts) != 1 or parts[0].file_size > MAX_WORD_XML:
                raise SourceFormatError("Expected one Word main document part of at most 64 MiB.")
            root = ET.fromstring(package.read(parts[0]), parser=ET.XMLParser(target=_WordTree()))
    except (BadZipFile, ET.ParseError, RuntimeError) as exc:
        raise SourceFormatError(f"Cannot read the Word document body: {exc}") from exc
    namespace, _, local = root.tag.partition("}")
    if namespace.removeprefix("{") not in WORD_NAMESPACES or local != "document":
        raise SourceFormatError("Unrecognised Word document namespace or root.")
    prefix = namespace + "}"
    body = root.find(prefix + "body")
    if body is None:
        raise SourceFormatError("The main Word document has no body.")
    units = []
    limits = ["Body paragraphs and table cells in stored order. Paragraph and cell numbers count stored blocks. Page layout, style inheritance, automatic numbering, headers, footers, notes, drawings and embedded objects are outside this extraction."]
    warnings = set()

    def kind(node):
        return node.tag[len(prefix):] if node.tag.startswith(prefix) else ""

    def children(node):
        for child in node:
            tag = kind(child)
            if tag in {"sdt", "sdtContent", "customXml", "ins", "moveTo"}:
                yield from children(child)
            elif tag in {"del", "moveFrom"}:
                warnings.add("Deleted or moved-from revision text was excluded.")
            else:
                yield child

    def inline(node):
        tag = kind(node)
        if tag == "t":
            return node.text or ""
        if tag in {"br", "cr"}:
            return "\n"
        if tag == "tab":
            return "\t"
        if tag == "noBreakHyphen":
            return "\u2011"
        if tag == "softHyphen":
            return "\u00ad"
        if tag in {"p", "r", "hyperlink", "smartTag", "fldSimple", "dir", "bdo"}:
            if tag == "r":
                properties = node.find(prefix + "rPr")
                if properties is not None and any(
                    kind(item) in {"vanish", "webHidden"} and
                    item.get(prefix + "val", "true") not in {"0", "false", "off"}
                    for item in properties
                ):
                    warnings.add("Explicitly hidden runs were excluded.")
                    return ""
            return "".join(inline(child) for child in children(node))
        return ""

    def blocks(node, parent=""):
        paragraphs = tables = 0
        for child in children(node):
            tag = kind(child)
            if tag == "p":
                paragraphs += 1
                units.append((f"{parent}Paragraph {paragraphs}", inline(child)))
            elif tag == "tbl":
                tables += 1
                rows = (r for r in children(child) if kind(r) == "tr")
                for row_index, row in enumerate(rows, 1):
                    if row.find(f"{prefix}trPr/{prefix}del") is not None:
                        warnings.add("Deleted table rows were excluded.")
                        continue
                    cells = (c for c in children(row) if kind(c) == "tc")
                    for cell_index, cell in enumerate(cells, 1):
                        if cell.find(f"{prefix}tcPr/{prefix}cellDel") is not None:
                            warnings.add("Deleted table cells were excluded.")
                            continue
                        blocks(cell, f"{parent}Table {tables}, row {row_index}, cell {cell_index}, ")
            elif tag == "altChunk" or not tag:
                warnings.add("An embedded or alternate body block was excluded.")
    blocks(body)
    return units, "word-body-v1", limits + sorted(warnings)


def pdf_units(path: Path):
    try:
        import pypdf as pdf
    except ImportError:
        try:
            import PyPDF2 as pdf
        except ImportError as exc:
            raise SourceFormatError("PDF extraction requires pypdf or PyPDF2.") from exc
    units = []
    warnings = ["Locations count physical PDF pages from 1. Text order depends on the PDF. Images, OCR and visual layout are outside this extraction."]
    try:
        with path.open("rb") as stream:
            for index, page in enumerate(pdf.PdfReader(stream).pages, 1):
                # Some libraries raise KeyError for a legal page with no content stream.
                units.append((f"Page {index}", (page.extract_text() or "") if "/Contents" in page else ""))
    except Exception as exc:
        raise SourceFormatError(f"Cannot extract PDF page text: {exc}") from exc
    return units, f"{pdf.__name__} {pdf.__version__}", warnings


def project(path: Path):
    """Map Unicode half-open offsets to original units; separators have no source location."""
    suffix = path.suffix.lower()
    if suffix == ".docx":
        units, backend, limits = word_units(path)
    elif suffix == ".pdf":
        units, backend, limits = pdf_units(path)
    else:
        raise SourceFormatError("Choose a .docx or .pdf original.")
    chunks = []
    locations = []
    cursor = 0
    for label, raw in units:
        text = raw.replace("\r\n", "\n").replace("\r", "\n").strip()
        if text:
            if chunks:
                cursor += 1
            start = cursor
            cursor += len(text)
            chunks.append(text)
            locations.append({"location": label, "start": start, "end": cursor})
        else:
            locations.append({"location": label, "start": None, "end": None})
    text = "\n".join(chunks)
    if not text:
        raise SourceFormatError("No readable text in the selected source units. Inspect the original.")
    return text, {"backend": backend, "limitations": limits, "units": locations,
                  "extracted_text_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest()}
