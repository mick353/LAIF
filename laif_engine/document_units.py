"""Source locations for native Word body text and physical PDF pages."""
from __future__ import annotations

import hashlib
import posixpath
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import unquote, urlsplit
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


def _word_xml(package, name, *, optional=False):
    entries = [part for part in package.infolist() if part.filename == name]
    if optional and not entries:
        return None
    if len(entries) != 1 or entries[0].file_size > MAX_WORD_XML:
        raise SourceFormatError(f"Expected one {name} part of at most 64 MiB.")
    return ET.fromstring(package.read(entries[0]), parser=ET.XMLParser(target=_WordTree()))


def _word_related(package, kind):
    relationships = _word_xml(package, "word/_rels/document.xml.rels", optional=True)
    if relationships is None:
        return None
    rel_tag = "{http://schemas.openxmlformats.org/package/2006/relationships}Relationship"
    types = {f"http://schemas.openxmlformats.org/officeDocument/2006/relationships/{kind}",
             f"http://purl.oclc.org/ooxml/officeDocument/relationships/{kind}"}
    matches = [rel for rel in relationships.findall(rel_tag) if rel.get("Type") in types]
    if not matches:
        return None
    if len(matches) != 1 or matches[0].get("TargetMode", "Internal") != "Internal":
        raise SourceFormatError(f"Expected one internal Word {kind} relationship.")
    target = urlsplit(matches[0].get("Target", ""))
    path = unquote(target.path)
    if not path or target.scheme or target.netloc or target.query or target.fragment or chr(92) in path:
        raise SourceFormatError(f"Invalid Word {kind} relationship target.")
    name = posixpath.normpath(path[1:] if path.startswith("/") else posixpath.join("word", path))
    if name == ".." or name.startswith("../"):
        raise SourceFormatError(f"Word {kind} relationship target is outside the package.")
    return _word_xml(package, name)


def _word_outline_lookup(styles, prefix):
    """Resolve direct paragraph outline levels and basedOn links in paragraph styles."""
    def value(element, tag):
        child = element.find(tag)
        return child.get(prefix + "val") if child is not None else None

    level_path = prefix + "pPr/" + prefix + "outlineLvl"
    parents, levels = {}, {}
    default = None
    if styles is not None:
        if styles.tag != prefix + "styles":
            raise SourceFormatError("The Word styles part has an unexpected namespace or root.")
        for style in styles.findall(prefix + "style"):
            if style.get(prefix + "type") != "paragraph":
                continue
            name = style.get(prefix + "styleId")
            if name in parents:
                raise SourceFormatError("Duplicate Word paragraph style identifier.")
            if name:
                parents[name] = value(style, prefix + "basedOn")
                levels[name] = value(style, level_path)
                if style.get(prefix + "default") in {"1", "true", "on"}:
                    default = name

    def lookup(paragraph):
        level = value(paragraph, level_path)
        style = value(paragraph, prefix + "pPr/" + prefix + "pStyle") or default
        chain = []
        seen = set()
        while level is None and style in parents and style not in seen:
            seen.add(style)
            chain.append(style)
            level = levels[style]
            style = parents[style]
        for name in chain:
            levels[name] = level
            parents[name] = None
        if level in {"0", "1", "2", "3", "4", "5", "6", "7", "8"}:
            return int(level) + 1
        return None

    return lookup


def _word_list_levels(numbering, prefix):
    """Accept only unambiguous direct references to a defined list level."""
    if numbering is None or numbering.tag != prefix + "numbering":
        return {}

    def unique_elements(root, tag, attribute):
        entries = {}
        for element in root.findall(prefix + tag):
            key = element.get(prefix + attribute)
            entries[key] = None if key in entries else element
        return entries

    abstracts = unique_elements(numbering, "abstractNum", "abstractNumId")
    levels = {}
    for instance_id, instance in unique_elements(numbering, "num", "numId").items():
        if (instance is None or not instance_id or not instance_id.isascii()
                or not instance_id.isdigit() or not instance_id.strip("0")):
            continue
        links = instance.findall(prefix + "abstractNumId")
        if len(links) != 1:
            continue
        abstract_id = links[0].get(prefix + "val")
        if not abstract_id or not abstract_id.isascii() or not abstract_id.isdigit():
            continue
        definition = abstracts.get(abstract_id)
        if definition is None or definition.find(prefix + "numStyleLink") is not None:
            continue
        defined = unique_elements(definition, "lvl", "ilvl")
        overrides = unique_elements(instance, "lvlOverride", "ilvl")
        for index in map(str, range(9)):
            if index in overrides:
                override = overrides[index]
                if override is None:
                    continue
                replaced = override.findall(prefix + "lvl")
                if replaced:
                    if len(replaced) != 1 or replaced[0].get(prefix + "ilvl") != index:
                        continue
                    defined[index] = replaced[0]
            if defined.get(index) is not None:
                levels[instance_id, index] = dict(instance_id=instance_id, abstract_id=abstract_id, level=int(index))
    return levels


def word_units(path: Path, *, outline=None, numbering=None):
    if path.suffix.lower() != ".docx":
        raise SourceFormatError("The Word body reader requires a .docx file.")
    numbering_warning = None
    try:
        with ZipFile(path) as package:
            root = _word_xml(package, "word/document.xml")
            styles = _word_related(package, "styles") if outline is not None else None
            numbering_part = None
            if numbering is not None and root.find(".//{*}numPr") is not None:
                try:
                    numbering_part = _word_related(package, "numbering")
                except (SourceFormatError, ET.ParseError, BadZipFile, RuntimeError):
                    numbering_warning = "The Word numbering part could not be verified. Native list ancestry was withheld."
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
    outline_level = _word_outline_lookup(styles, prefix) if outline is not None else None
    list_levels = _word_list_levels(numbering_part, prefix)
    if outline is not None:
        limits[0] = ("Body paragraphs and table cells in stored order. Outline levels use direct paragraph settings "
                     "and linked paragraph styles. Direct list membership follows explicit numbering instances and levels. "
                     "Rendered list labels, style-inherited numbering, page layout, headers, footers, notes, "
                     "drawings and embedded objects are outside this extraction.")
    warnings = set()
    if numbering_warning:
        warnings.add(numbering_warning)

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
                label = f"{parent}Paragraph {paragraphs}"
                units.append((label, inline(child)))
                if outline_level is not None:
                    level = outline_level(child)
                    if level is not None:
                        outline[label] = level
                if numbering is not None:
                    props = child.find(prefix + "pPr/" + prefix + "numPr")
                    if props is not None:
                        ids, levels = props.findall(prefix + "numId"), props.findall(prefix + "ilvl")
                        if len(ids) == len(levels) == 1:
                            key = (ids[0].get(prefix + "val"), levels[0].get(prefix + "val"))
                            if key in list_levels:
                                numbering[label] = list_levels[key]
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


def project(path: Path, *, include_outline=False):
    """Map Unicode half-open offsets to original units; separators have no source location."""
    suffix = path.suffix.lower()
    outline, numbering = {}, {}
    if suffix == ".docx":
        units, backend, limits = word_units(path, outline=outline if include_outline else None,
                                           numbering=numbering if include_outline else None)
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
            location = {"location": label, "start": start, "end": cursor}
            if label in outline:
                location["outline_level"] = outline[label]
            if label in numbering:
                location["word_numbering"] = numbering[label]
            locations.append(location)
        else:
            locations.append({"location": label, "start": None, "end": None})
    text = "\n".join(chunks)
    if not text:
        raise SourceFormatError("No readable text in the selected source units. Inspect the original.")
    return text, {"backend": backend, "limitations": limits, "units": locations,
                  "extracted_text_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest()}
