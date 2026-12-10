"""Reopen the exact quotations for one component of a saved PC assessment."""
from __future__ import annotations

from bisect import bisect_right
import hashlib
import re

from scripts.laif_check_workspace_export import _read_json
from scripts.laif_local_read import COMPONENTS
from scripts.laif_process_document import prepare_document
from scripts.laif_reading_structure import source, structure
from scripts.laif_review_local_reading import display


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def component_row(automatic, component_id):
    if component_id not in COMPONENTS:
        raise ValueError("Unknown component. Choose one of " + ", ".join(COMPONENTS) + ".")
    criterion_id, name = COMPONENTS[component_id]
    rows = [row for row in automatic["criteria"] if row["criterion_id"] == criterion_id]
    if len(rows) != 1:
        raise ValueError("The assessment must contain exactly one record for the selected criterion.")
    parts = [part for part in rows[0]["components"] if part["component"] == name]
    if len(parts) != 1 or not isinstance(parts[0]["witnesses"], list):
        raise ValueError("The selected component or its quotation list is missing or ambiguous.")
    return rows[0], parts[0]


def readable(result):
    lines = [f"{result['component_id']} | {result['component']}", result["guidance"],
             f"Locations: {result['location_basis']}", f"Saved quotations: {result['passage_count']}"]
    if not result["passages"]:
        lines.append(result["coverage"])

    def show_line(prefix, node):
        if node:
            lines.append(f"  {prefix} [{node['location']}, character {node['start']}]: {node['text']}")

    for index, p in enumerate(result["passages"], 1):
        lines.extend(["", f"Quotation {index} | {p['first_location']} | characters {p['start']}–{p['end']}"])
        for node in p["enclosing"]:
            show_line("Enclosing text", node)
        if p["previous_line"] and p["previous_line"] not in p["enclosing"]:
            show_line("Previous line", p["previous_line"])
        lines.append("  Saved quotation: " + p["quote"])
        if p.get("ending_enclosing", p["enclosing"]) != p["enclosing"]:
            for node in p["ending_enclosing"]:
                show_line("Enclosing text at end", node)
        show_line("Following line", p["next_line"])
    lines.extend(["", "Original SHA-256: " + result["source_sha256"],
                  "Assessment file SHA-256: " + result["assessment_file_sha256"]])
    return display("\n".join(lines))


def assessed_pdf_pages(located_text, units, assessed_text):
    """Carry page locations across whitespace-only differences at physical page breaks."""
    cursor = 0
    mapped = []
    for unit in units:
        if unit["start"] is None:
            mapped.append(unit)
            continue
        body = located_text[unit["start"]:unit["end"]]
        gap_start = cursor
        while cursor < len(assessed_text) and assessed_text[cursor].isspace():
            cursor += 1
        if gap_start and "\n" not in assessed_text[gap_start:cursor]:
            return []
        if not assessed_text.startswith(body, cursor):
            return []
        mapped.append(dict(location=unit["location"], start=cursor, end=cursor + len(body)))
        cursor += len(body)
    return mapped if not assessed_text[cursor:].strip() else []


def review_component(path, assessment_path, component_id):
    raw = assessment_path.read_bytes()
    data = _read_json(raw, "PC assessment")
    assessment = data["assessment_result"]
    automatic = assessment["automatic_criteria"]
    if automatic["schema"] not in {"laif.automatic-criteria.v1", "laif.automatic-criteria.v2"}:
        raise ValueError("Unrecognised automatic criteria schema in the saved assessment.")
    row, part = component_row(automatic, component_id)
    text, manifest = source(path, include_word_lists=True)
    for record in (data["processing_metadata"], data["extraction_metadata"], assessment):
        if record["source_sha256"] != manifest["source_sha256"]:
            raise ValueError("The original file bytes do not match the saved assessment.")
    assessed_digest = automatic["extracted_text_sha256"]
    if assessment["assessed_text_sha256"] != assessed_digest:
        raise ValueError("The saved assessment has inconsistent reading-text digests.")
    units = manifest["units"]
    location_basis = manifest["backend"]
    if manifest["extracted_text_sha256"] != assessed_digest:
        # The PDF runner and some Word readers use different separators or
        # order. Rebuild offsets only after reproducing the complete assessment text.
        backend = data["extraction_metadata"]["extractor_used"]
        if backend not in {"pypdf", "PyPDF2", "python-docx", "word-body", "builtin"}:
            raise ValueError("The located text differs from the assessment. Its recorded extractor cannot be replayed here.")
        prepared = prepare_document(path, "pypdf" if backend == "PyPDF2" else backend)
        assessed_text = prepared.extraction.text
        if prepared.source_sha256 != manifest["source_sha256"] or digest(assessed_text.encode()) != assessed_digest:
            raise ValueError("The recorded extraction could not reproduce the assessed text exactly.")
        units = assessed_pdf_pages(text, units, assessed_text) if path.suffix.lower() == ".pdf" else []
        location_basis = "Physical PDF pages verified against " + backend if units else "Extracted lines only (" + backend + ")"
        text = assessed_text
    nodes = structure(text, units)
    starts = [node["start"] for node in nodes]
    by_start = {node["start"]: node for node in nodes}

    def line_at(offset):
        index = bisect_right(starts, offset) - 1
        if index < 0 or offset >= nodes[index]["end"]:
            raise ValueError("The quotation boundary falls outside visible source text.")
        return index

    def ancestors(index):
        parents = []
        parent = nodes[index]["parent"]
        while parent is not None:
            parents.append(by_start[parent])
            parent = by_start[parent]["parent"]
        return parents[::-1]

    eligible = automatic.get("evidence_eligible") is True and row["determination"] != "REVIEW_REQUIRED"
    passages = []
    for witness in part["witnesses"]:
        start, end, quote = witness["start_char"], witness["end_char"], witness["exact_quote"]
        if (type(start) is not int or type(end) is not int or not 0 <= start < end <= len(text)
                or not isinstance(quote, str) or not quote.strip() or text[start:end] != quote
                or digest(quote.encode()) != witness["quote_sha256"]):
            raise ValueError("A saved quotation, offset or quotation digest differs from the source.")
        first = line_at(start + len(quote) - len(quote.lstrip()))
        last = line_at(start + len(quote.rstrip()) - 1)
        if type(witness["extracted_line"]) is not int or witness["extracted_line"] != nodes[first]["line"]:
            raise ValueError("The saved quotation line differs from the source.")
        passage = dict(start=start, end=end, quote=quote, quote_sha256=witness["quote_sha256"],
                       first_location=nodes[first]["location"], last_location=nodes[last]["location"],
                       enclosing=ancestors(first), previous_line=nodes[first-1] if first else None,
                       next_line=nodes[last+1] if last+1 < len(nodes) else None)
        if first != last:
            passage["ending_enclosing"] = ancestors(last)
        passages.append(passage)

    method = automatic["method_sha256"]
    if not isinstance(method, str) or not re.fullmatch(r"[0-9a-f]{64}", method):
        raise ValueError("Missing or invalid recorded method digest.")
    return dict(schema="laif.component-passages.v1", source_sha256=manifest["source_sha256"],
                extracted_text_sha256=assessed_digest, assessment_file_sha256=digest(raw),
                recorded_method_sha256=method, component_id=component_id, component=part["component"],
                source_review_required=not eligible, location_basis=location_basis,
                passage_count=len(passages), passages=passages,
                guidance=("Check the original before recording a finding. These passages are leads for source review."
                          if not eligible else "Read the quoted text with its surrounding provisions. "
                          "The lookup checks where the words occur. Their meaning requires review."),
                coverage="Only quotations saved for this component are shown. An empty list means the assessment saved none.")
