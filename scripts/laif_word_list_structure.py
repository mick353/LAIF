"""Read directly declared Word list coordinates for offline navigation of a verified extraction."""
from collections import Counter
import posixpath
from urllib.parse import unquote, urlsplit
import xml.etree.ElementTree as ET
from zipfile import BadZipFile, ZipFile

from laif_engine.document_units import SourceFormatError, _word_xml
from scripts.laif_process_document import sha256_file


def numbering_part(package):
    relationships = _word_xml(package, "word/_rels/document.xml.rels", optional=True)
    if relationships is None:
        return None
    rel_tag = "{http://schemas.openxmlformats.org/package/2006/relationships}Relationship"
    types = {"http://schemas.openxmlformats.org/officeDocument/2006/relationships/numbering",
             "http://purl.oclc.org/ooxml/officeDocument/relationships/numbering"}
    matches = [rel for rel in relationships.findall(rel_tag) if rel.get("Type") in types]
    if not matches:
        return None
    if len(matches) != 1 or matches[0].get("TargetMode", "Internal") != "Internal":
        raise SourceFormatError("Expected one internal Word numbering relationship.")
    target = urlsplit(matches[0].get("Target", ""))
    path = unquote(target.path)
    if not path or target.scheme or target.netloc or target.query or target.fragment or chr(92) in path:
        raise SourceFormatError("Invalid Word numbering relationship target.")
    name = posixpath.normpath(path[1:] if path.startswith("/") else posixpath.join("word", path))
    if name == ".." or name.startswith("../"):
        raise SourceFormatError("Word numbering relationship target is outside the package.")
    return _word_xml(package, name)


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


def paragraph_locations(body, prefix):
    """Mirror stored body coordinates, excluding deleted content and alternate objects."""
    def children(node):
        for child in node:
            if child.tag in transparent:
                yield from children(child)
            elif child.tag not in removed:
                yield child

    transparent = {prefix + name for name in ("sdt", "sdtContent", "customXml", "ins", "moveTo")}
    removed = {prefix + name for name in ("del", "moveFrom")}

    def blocks(container, path):
        counts = Counter()
        for child in children(container):
            counts[child.tag] += 1
            if child.tag == prefix + "p":
                yield f"{path}Paragraph {counts[child.tag]}", child
            elif child.tag == prefix + "tbl":
                table = f"{path}Table {counts[child.tag]}"
                rows = (n for n in children(child) if n.tag == prefix + "tr")
                for i, row in enumerate(rows, 1):
                    if row.find(f"{prefix}trPr/{prefix}del") is not None:
                        continue
                    cells = (n for n in children(row) if n.tag == prefix + "tc")
                    for j, cell in enumerate(cells, 1):
                        if cell.find(f"{prefix}tcPr/{prefix}cellDel") is None:
                            yield from blocks(cell, f"{table}, row {i}, cell {j}, ")
    yield from blocks(body, "")


def add_list_coordinates(path, manifest):
    """Annotate only trace metadata. Require the same original and complete unit ordering."""
    indexed = {}
    try:
        with ZipFile(path) as package:
            root = _word_xml(package, "word/document.xml")
            if root.find(".//{*}numPr") is not None:
                prefix = root.tag.partition("}")[0] + "}"
                levels = _word_list_levels(numbering_part(package), prefix)
                locations = []
                body = root.find(prefix + "body")
                if body is None:
                    raise SourceFormatError("The Word document has no main body.")
                for name, paragraph in paragraph_locations(body, prefix):
                    locations.append(name)
                    props = paragraph.find(f"{prefix}pPr/{prefix}numPr")
                    if props is None:
                        continue
                    ids, depths = props.findall(prefix + "numId"), props.findall(prefix + "ilvl")
                    if len(ids) == len(depths) == 1:
                        key = (ids[0].get(prefix + "val"), depths[0].get(prefix + "val"))
                        if key in levels:
                            indexed[name] = levels[key]
                if locations != [unit["location"] for unit in manifest["units"]]:
                    raise SourceFormatError("The extracted and stored paragraph locations differ.")
    except (SourceFormatError, ET.ParseError, BadZipFile, RuntimeError):
        manifest["limitations"].append("The Word numbering part could not be verified. Native list ancestry was withheld.")
        indexed.clear()
    if sha256_file(path) != manifest["source_sha256"]:
        raise ValueError("The original changed while its Word list coordinates were being read.")
    for unit in manifest["units"]:
        if unit["start"] is not None and unit["location"] in indexed:
            unit["word_numbering"] = indexed[unit["location"]]
