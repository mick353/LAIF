#!/usr/bin/env python3
"""Locate visible headings, list context and references in a local reading source."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.laif_prepare_reading_source import material
from scripts.laif_process_document import BUILTIN_EXTENSIONS, normalize_text

IDENTIFIER = r"(?:\d+[A-Za-z]?(?:\.\d+)*|[IVXLCDM]+|ONE|TWO|THREE|FOUR|FIVE|SIX|SEVEN|EIGHT|NINE|TEN)"
LABEL = rf"(?P<label>part|chapter|section|article|schedule|annex|principle)\s+(?P<number>{IDENTIFIER})"
HEADING = re.compile(rf"{LABEL}(?:\s*[—–:]\s*.+|\s+-\s+.+)?", re.I)
REFERENCE = re.compile(rf"\b{LABEL}(?!\w|\.\d)(?:\([a-z0-9]+\))*", re.I)
LOCAL_REFERENCE = re.compile(r"\b(?:subparagraph|paragraph|subsection|clause|item)\s+(?:\([a-z0-9]+\))+", re.I)
LEVELS = {"part": 1, "schedule": 1, "annex": 1, "chapter": 2, "section": 3, "article": 3, "principle": 3}
MARKDOWN = re.compile(r"(#{1,6})[ \t]+(.+)")
ITEM = re.compile(r"(?:(?:\((\d+|[a-zA-Z]|[ivxlcdm]+)\))|(?:([0-9]+|[a-zA-Z])[.)])|([-*+•]))\s+")
DEFINED = re.compile(r"""(?:“([^”\n]{1,100})”|"([^"\n]{1,100})"|'([^'\n]{1,100})')\s+(?:means|refers to|is defined as)\b""", re.I)
QUALIFIER = re.compile(r"\b(?:unless|except(?:ion|ions)?|subject to|provided that)\b", re.I)
FENCE = re.compile(r"(\x60{3,}|~{3,})(.*)")
INTRO = re.compile(r"[:—–]\s*$")


def key(match):
    return f"{match['label'].casefold()} {match['number'].casefold()}"


def heading(line):
    markdown = MARKDOWN.fullmatch(line)
    title = markdown[2].rstrip("#").strip() if markdown else line
    label = HEADING.fullmatch(title)
    if markdown:
        return len(markdown[1]), key(label) if label else None
    if label:
        return LEVELS[label["label"].casefold()], key(label)
    return None


def source(path, *, include_word_lists=False):
    if path.suffix.lower() in BUILTIN_EXTENSIONS:
        raw = path.read_bytes()
        text = normalize_text(raw.decode("utf-8"))
        if not text:
            raise ValueError("The source contains no readable text.")
        return text, {"backend": "builtin", "source_sha256": hashlib.sha256(raw).hexdigest(),
                      "extracted_text_sha256": hashlib.sha256(text.encode()).hexdigest(),
                      "limitations": [], "units": []}
    text, manifest = material(path, include_outline=True)
    if include_word_lists and path.suffix.lower() == ".docx":
        from scripts.laif_word_list_structure import add_list_coordinates
        add_list_coordinates(path, manifest)
    return text, manifest


def source_lines(text, units):
    """Yield nonempty lines, their offsets, gap information and extraction boundaries."""
    present = iter(unit for unit in units if unit["start"] is not None)
    unit = next(present, None)
    offset = 0
    for number, raw in enumerate(text.split("\n"), 1):
        content = raw.strip()
        start = offset + len(raw) - len(raw.lstrip())
        while unit and unit["end"] <= start:
            unit = next(present, None)
        location = unit["location"] if unit else f"Line {number}"
        expanded = raw.expandtabs(4)
        level = unit.get("outline_level") if unit and offset == unit["start"] else None
        native_list = unit.get("word_numbering") if unit else None
        yield number, start, content, len(expanded) - len(expanded.lstrip()), location, level, native_list
        offset += len(raw) + 1


def boundary(location):
    if location.startswith("Page "):
        return location
    if location.startswith("Table "):
        return location.rpartition(", Paragraph ")[0]
    return ""


def attach_item(node, item, indent, items, previous):
    token = item[1] or item[2] or item[3]
    if item[3]:
        style = "bullet"
    elif token.isdigit():
        style = "number"
    else:
        style = "upper" if token.isupper() else "lower"
        if len(token) > 1 or (token.lower() == "i" and previous
                               and (INTRO.search(previous["text"]) or (items and items[-1][1] == "roman"))):
            style = "roman"
    while items and items[-1][0] > indent:
        items.pop()
    while items and items[-1][0] == indent:
        _, prior_style, prior = items[-1]
        if prior_style == style:
            items.pop()
            node.update(parent=prior["parent"], lead_in=prior["lead_in"])
            break
        if prior is previous and INTRO.search(prior["text"]):
            node.update(parent=prior["start"], lead_in=prior["start"])
            break
        items.pop()
    else:
        if items:
            prior = items[-1][2]
            node.update(parent=prior["start"], lead_in=prior["start"] if INTRO.search(prior["text"]) else None)
        elif previous and previous["kind"] == "paragraph" and INTRO.search(previous["text"]):
            node.update(parent=previous["start"], lead_in=previous["start"])
    node.update(kind="item", marker=item[0].strip())
    items.append((indent, style, node))


def structure(text, units):
    nodes, headings, items = [], [], []
    word_items = []
    unit_order = {unit["location"]: index for index, unit in enumerate(units)}
    labels, references = {}, []
    previous = previous_boundary = fence = None
    for number, start, line, indent, location, level_hint, native_list in source_lines(text, units):
        if not line:
            continue
        group = boundary(location)
        if group != previous_boundary:
            items.clear()
            previous = fence = None
            # Table cell headings cannot govern another cell or the document body.
            headings[:] = [entry for entry in headings if not entry[2].startswith("Table ")]
        previous_boundary = group
        if native_list and previous and unit_order[location] - unit_order[previous["location"]] > 1:
            # An intervening empty or hidden paragraph may have its own numbering.
            previous = None
        if not native_list or not previous or (word_items and
                word_items[-1]["word_numbering"]["instance_id"] != native_list["instance_id"]):
            word_items.clear()
        parent = headings[-1][1] if headings else None
        node = dict(start=start, end=start + len(line), text=line, line=number,
                    location=location, kind="paragraph", parent=parent, lead_in=None)
        nodes.append(node)
        marker = FENCE.fullmatch(line)
        if fence or marker:
            node["kind"] = "literal"
            if fence:
                if marker and marker[1][0] == fence[0] and len(marker[1]) >= len(fence) and not marker[2].strip():
                    fence = None
            else:
                fence = marker[1]
            previous = None
            items.clear()
            word_items.clear()
            continue

        title = heading(line.lstrip("\ufeff") if start == 0 else line)
        if level_hint is not None:
            title = level_hint, title[1] if title else None
        item = ITEM.match(line)
        if word_items and word_items[-1]["location"] == location:
            # A hard line break in a Word paragraph does not create another list item.
            node["parent"] = word_items[-1]["start"]
        elif title:
            level, label = title
            # A heading inside a table cell is local even when it has a higher rank.
            while headings and headings[-1][0] >= level and (not group.startswith("Table ") or headings[-1][2] == group):
                headings.pop()
            node.update(kind="heading", level=level, heading_basis="word-outline" if level_hint else "visible-text",
                        parent=headings[-1][1] if headings else None)
            headings.append((level, start, group))
            if label:
                labels.setdefault(label, []).append(start)
            items.clear()
            word_items.clear()
        elif native_list:
            items.clear()
            node.update(kind="word-list-item", word_numbering=native_list)
            sibling = None
            while word_items and word_items[-1]["word_numbering"]["level"] >= native_list["level"]:
                sibling = word_items.pop()
            if sibling and sibling["word_numbering"]["level"] == native_list["level"]:
                node.update(parent=sibling["parent"], lead_in=sibling["lead_in"])
            elif word_items and word_items[-1]["word_numbering"]["level"] == native_list["level"] - 1:
                enclosing = word_items[-1]
                node.update(parent=enclosing["start"],
                            lead_in=enclosing["start"] if INTRO.search(enclosing["text"]) else None)
            elif native_list["level"] == 0 and previous and previous["kind"] == "paragraph" and INTRO.search(previous["text"]):
                node.update(parent=previous["start"], lead_in=previous["start"])
            word_items.append(node)
        elif item:
            # Keep compound, printed labels such as "(b) (1)" at their own
            # offsets without inventing two independent passages.
            markers = [item]
            while following := ITEM.match(line, markers[-1].end()):
                markers.append(following)
            attach_item(node, markers[-1], indent, items, previous)
            if len(markers) > 1:
                node["markers"] = [dict(start=start + part.start(), end=start + part.start() + len(part[0].rstrip()))
                                   for part in markers]
        elif items and previous and previous["line"] == number - 1 and indent > items[-1][0]:
            node["parent"] = items[-1][2]["start"]
        else:
            items.clear()

        if node["kind"] != "heading":
            for match in REFERENCE.finditer(line):
                ref = dict(start=start + match.start(), end=start + match.end(), label=key(match))
                node.setdefault("references", []).append(ref)
                references.append(ref)
            for match in LOCAL_REFERENCE.finditer(line):
                node.setdefault("clause_references", []).append(dict(start=start + match.start(), end=start + match.end()))
        for match in DEFINED.finditer(line):
            term = next(group for group in range(1, 4) if match[group] is not None)
            node.setdefault("defined_terms", []).append(dict(start=start + match.start(term), end=start + match.end(term)))
        for match in QUALIFIER.finditer(line):
            node.setdefault("qualification_cues", []).append(dict(start=start + match.start(), end=start + match.end()))
        previous = node

    for ref in references:
        ref["matching_headings"] = labels.get(ref["label"], [])
    return nodes


def inspect(path):
    text, manifest = source(path, include_word_lists=True)
    nodes = structure(text, manifest["units"])
    return dict(schema="laif.reading-structure.v1", source_sha256=manifest["source_sha256"],
                extracted_text_sha256=manifest["extracted_text_sha256"], backend=manifest["backend"],
                offsets="Unicode code points in normalized reading text, start inclusive and end exclusive",
                source_units=manifest["units"], limitations=manifest["limitations"] + [
                    "Structure follows visible line markers, Word outline levels and explicit Word list definitions. "
                    "Automatic list labels have no reading-text offsets. Style-only lists, unmarked captions, "
                    "wrapped lines and visual PDF hierarchy may be missed.",
                    "Matching headings share a printed reference label. Check the instrument, subsection and scope. "
                    "Qualification cues locate wording for review; their scope requires reading the passage.",
                ], nodes=nodes)


def context_at(result, offset):
    nodes = result["nodes"]
    by_offset = {node["start"]: node for node in nodes}
    for index, node in enumerate(nodes):
        if node["start"] <= offset < node["end"]:
            ancestors = []
            parent = node["parent"]
            while parent is not None:
                ancestor = by_offset[parent]
                ancestors.append(ancestor)
                parent = ancestor["parent"]
            return {key: value for key, value in result.items() if key not in {"nodes", "source_units"}} | {
                "schema": "laif.reading-context.v1", "offset": offset, "ancestors": ancestors[::-1], "selected": node,
                "previous_line": nodes[index - 1] if index else None,
                "next_line": nodes[index + 1] if index + 1 < len(nodes) else None,
            }
    raise ValueError("This offset falls outside the visible lines of the reading text.")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="Local TXT, Markdown, DOCX or text-bearing PDF")
    parser.add_argument("--at", type=int, help="Show the line at this reading-text offset, its ancestors and nearby lines")
    parser.add_argument("--expect-text-sha256", help="Require this reading-text digest before using a saved offset")
    parser.add_argument("--assessment", type=Path, help="Saved PC .laif.json whose component quotations should be reopened")
    parser.add_argument("--component", help="Component in the saved assessment, for example A.1.0 or Q3.0")
    parser.add_argument("--json", action="store_true", help="Print component passages as JSON (default for other lookups)")
    args = parser.parse_args(argv)
    if bool(args.assessment) != bool(args.component):
        parser.error("Supply --assessment and --component together.")
    if args.assessment and args.at is not None:
        parser.error("Choose a component or a single text offset.")
    try:
        if args.assessment:
            from scripts.laif_component_passages import readable, review_component
            result = review_component(args.input, args.assessment, args.component)
        else:
            result = inspect(args.input)
        if args.expect_text_sha256 is not None and args.expect_text_sha256.lower() != result["extracted_text_sha256"]:
            raise ValueError("The extracted text differs from the supplied SHA-256. Check the source and extractor.")
        if args.at is not None:
            result = context_at(result, args.at)
    except (OSError, ValueError, RuntimeError, KeyError, TypeError, AttributeError) as exc:
        print(f"Could not read document structure: {exc}", file=sys.stderr)
        return 2
    output = readable(result) if args.assessment and not args.json else json.dumps(result, ensure_ascii=False, indent=2)
    sys.stdout.buffer.write((output + "\n").encode("utf-8"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
