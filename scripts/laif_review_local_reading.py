"""Read a saved local second opinion alongside its source and optional LAIF dossier."""
from __future__ import annotations

import argparse
import json
import sys
import unicodedata
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts import laif_local_read as reader
from scripts import laif_operative_evidence as operative
from scripts import laif_scope_proof as proof
from scripts import laif_claim_object as object_reader
from scripts import laif_scope_windows as checked_scope

from scripts.laif_governing_context import relative_reference_uses, trace
from scripts.laif_reading_structure import structure
from scripts.laif_reading_review_cues import review_cues
from scripts.laif_research_report import SCHEMA as DOSSIER_SCHEMA
from scripts.laif_section_citations import section_sign_locations


def display(value):
    # Untrusted source and model text must not send control sequences to the terminal.
    return "".join(c if c in "\n\t" or unicodedata.category(c) not in {"Cc", "Cf", "Zl", "Zp"}
                   else ascii(c)[1:-1] for c in str(value))


def verify_operative(record, path, *, span=None):
    """Recreate the request and derive the outcome from the stored answer without a model."""
    method = record["method"]
    bind_evidence = method["reading_protocol"].endswith("-source-bound")
    protocol = method["reading_protocol"].removesuffix("-source-bound")
    split = protocol.endswith("-split")
    original_protocol = protocol.removesuffix("-split")
    proof_method = protocol.removesuffix("-governing") in {"source-scope-proof-v2", "source-scope-proof-v3"}
    object_method = protocol.removesuffix("-governing") == "blind-claim-object-v1"
    if not (proof_method or object_method) and original_protocol not in {operative.PROTOCOL, operative.PROTOCOL + "-governing-context-v2"}:
        raise ValueError("This review command supports the PC operative-evidence protocol.")

    class SavedAnswer:
        def identity(self):
            return method

        def generate(self, system, prompt, schema, limit):
            fields = schema["properties"]
            field = ("object_check" if "kind" in fields else "application" if "criterion" in fields else "scope_proof" if "counterexample" in fields else
                     "clause_answer" if "clauses" in fields else "selection_answer")
            return {"finish": "stop", "text": json.dumps(record[field])}

    inputs = (path, record["component_id"], SavedAnswer(), record["source"]["start_line"], record["source"]["end_line"])
    if object_method:
        original = object_reader.read_with_backend(*inputs, context=protocol.endswith("-governing"), bind_evidence=bind_evidence, span=span)
    elif proof_method:
        original = proof.read_with_backend(*inputs, apply_condition=True, context=protocol.endswith("-governing"),
                                           recover_citation=protocol.startswith("source-scope-proof-v3"), bind_evidence=bind_evidence, span=span)
    else:
        original = operative.read_with_backend(*inputs, context=original_protocol.endswith("-governing-context-v2"), resolve_mixed=split, span=span)
    for field in ("reading_protocol", "request_sha256", "system_prompt_sha256", "component_guide_sha256"):
        if original["method"][field] != method[field]:
            raise ValueError(f"The source or recorded method differs at {field}.")
    for field in ("reading", "governing_context", "referenced_context", "unresolved_internal_references",
                  "unverified_reading", "model_scope_reading", "prior_reading", "scope_proof",
                  "proof_anchors", "application", "application_anchors", "proof_scope_limit", "recovered_application_item",
                  "object_check", "object_anchor"):
        # Object keys representing source line numbers become strings in a JSON file.
        if json.loads(json.dumps(original.get(field))) != json.loads(json.dumps(record.get(field))):
            raise ValueError(f"The source or saved reading differs at {field}.")


def outside_passage(text, first, last, span=None):
    nodes = structure(text, [])
    parents, _, references, _, gaps = trace(text, first, last, span=span, nodes=nodes)
    lines = []
    for title, rows in (("Headings and introductions", parents), ("Referenced provisions", references)):
        if not rows:
            continue
        lines.append(title)
        ordered = sorted(rows.values(), key=lambda r: r["start"])
        if sum(len(r["text"].encode()) for r in ordered) > reader.MAX_SOURCE_BYTES:
            lines.append(f"  Open the original at lines {ordered[0]['line']}–{ordered[-1]['line']} "
                         "to inspect the full source context.")
        else:
            lines.extend(f"  Line {r['line']}  {r['text']}" for r in ordered)
    for number, problems in sorted(gaps.items()):
        for problem in problems:
            lines.append(f"  Check the reference to {problem['label']} on line {number} "
                         f"({problem['matches']} matching provisions).")
    displayed = set()
    for citation, line, start, end, matches in section_sign_locations(nodes, first, last, span):
        location = f"  Line {line}, characters [{start}, {end}): {citation}."
        if not matches:
            lines.append(f"{location} No matching section heading identified in this file. "
                         "Check the cited instrument and edition for the target text.")
        elif len(matches) > 1:
            sample = ", ".join(str(n) for n in matches[:5])
            lines.append(f"{location} {len(matches)} headings share that number (lines {sample}"
                         f"{', …' if len(matches) > 5 else ''}). Check which instrument and provision are cited.")
        else:
            lines.append(f"{location} A heading with that section number is on line {matches[0]}. "
                         "Check the instrument, edition and any cited subsection there.")
    for use in relative_reference_uses(text, first, last, span=span, nodes=nodes):
        label = f"  Line {use['line']} refers to “{use['text']}”."
        if "reason" in use:
            lines.append(f"{label} {use['reason']} Open the original to check the reference.")
            continue
        section = use["section"]
        begin, end = section["first_line"], section["last_line"]
        lines.append(f"{label} In the source outline, {section['heading']} covers extracted lines {begin}–{end}.")
        if section["start"] in displayed:
            continue
        displayed.add(section["start"])
        if len(text[section["start"]:section["end"]].encode()) > reader.MAX_SOURCE_BYTES:
            lines.append(f"  Open lines {begin}–{end} in the original to read the full section.")
        else:
            selected_start, selected_end = span or (0, len(text))
            for row in nodes:
                if not begin <= row["line"] <= end or row["start"] in parents or row["start"] in references:
                    continue
                if first <= row["line"] <= last and selected_start <= row["start"] and row["end"] <= selected_end:
                    continue
                lines.append(f"  Line {row['line']}  {row['text']}")
    if lines:
        return ["", "Source context for your review", "The saved model reading used the selected passage.", *lines]
    return []


def governing_lines(opinion):
    """Show the longest linked wording per operation, with its source coordinates."""
    grouped = {}
    for clause in opinion.get("supporting_context", []):
        links = [clause["supports_operation"], *clause.get("linked_operations", [])]
        for operation in set(map(tuple, links)):
            grouped.setdefault((clause["direction"], operation), []).append(clause)
    # Collapse only exact repeats with the same effect and location. Keep
    # every contributing operation visible even for merged display runs.
    visible = {}
    for (side, operation), parts in grouped.items():
        end = -1
        for part in sorted(parts, key=lambda p: (p["start_offset"], -p["end_offset"])):
            if part["end_offset"] <= end:
                continue
            end = part["end_offset"]
            key = part["start_offset"], end, side, part["extracted_line"], part["exact_quote"]
            visible.setdefault(key, set()).add(operation)
    lines = []
    previous = None
    for (_, _, side, line, quote), operations in sorted(visible.items()):
        if (side, operations) != previous:
            ranges = ", ".join(f"[{a}, {b})" for a, b in sorted(operations))
            lines.append(f"  Conditions and scope for {side} at characters {ranges}")
            previous = side, operations
        lines.append(f"    Line {line}  {quote}")
    return lines


def review(record, path, dossier=None, *, records_path=None):
    if record.get("schema") not in {"laif.local-documentary-reading.v1", operative.RECEIPT_SCHEMA}:
        raise ValueError("Unknown reading format.")
    if record.get("status") != "PROVISIONAL_REVIEW_REQUIRED":
        raise ValueError("Only a provisional local reading can be opened.")
    cid = record["component_id"]
    criterion, label = reader.COMPONENTS[cid]
    if record["component"] != label:
        raise ValueError("The recorded component does not match the rubric.")
    saved = record["source"]
    if ("selection" in saved or "end_offset" in saved) and (
            saved.get("selection") != "character-range" or "end_offset" not in saved):
        raise ValueError("Incomplete or unknown source selection.")
    span = (saved["start_offset"], saved["end_offset"]) if saved.get("selection") == "character-range" else None
    text, passage, current = reader.read_passage(path, saved["start_line"], saved["end_line"], span=span)
    for key in ("source_sha256", "extracted_text_sha256", "passage_sha256", "start_offset", "offset_unit"):
        if current[key] != saved[key]:
            raise ValueError(f"The source no longer matches the saved {key}.")
    method = record["method"]
    if "source_selection_sha256" in method and (span is None or
            method["source_selection_sha256"] != reader.selection_digest(current)):
        raise ValueError("The saved character selection does not match this source and range.")
    opinion = record["reading"]
    if method.get("reading_protocol") in checked_scope.READERS:
        checked_scope.verify(record, path, saved, {**method, "component_id": cid}, records_path=records_path)
    elif record["schema"] == operative.RECEIPT_SCHEMA:
        verify_operative(record, path, span=span)
    else:
        protocol = method.get("reading_protocol", reader.ORIGINAL_PROTOCOL)
        if (method.get("system_prompt_sha256") != reader.sha(reader.instruction_for(protocol).encode()) or
                method.get("request_sha256") != reader.expected_request_sha256(method, cid, passage, protocol)):
            raise ValueError("The recorded request does not match this source, component, model and prompt.")
        answer = {"label": opinion["label"], "reason": opinion["reader_reason"],
                  "evidence": [{"quote": w["exact_quote"], "direction": w["direction"]} for w in opinion["witnesses"]]}
        if reader.ground(answer, passage, current) != opinion:
            raise ValueError("The saved quotation, line, offsets or hash no longer match the source.")
    descriptions = {"EXPLICIT": "The reader found wording that supplies this protection or power.",
                    "CONTRARY": "The reader found wording that expressly withholds this protection or power.",
                    "MIXED": "The reader found wording in both directions. Check where each applies.",
                    "UNRESOLVED": "The reader could not settle this question from the selected passage.",
                    "REVIEW": "The evidence needs a source check before a conclusion can be drawn."}
    lines = [f"{cid} | {label}", f"{path.name}, extracted lines {saved['start_line']}–{saved['end_line']}",
             f"Original source SHA-256 {current['source_sha256']}"]
    if span:
        lines.append(f"Selected characters {span[0]}–{span[1]} (end exclusive)")
    if dossier is not None:
        if dossier.get("schema") != DOSSIER_SCHEMA or any(dossier["source"].get(key) != current[key]
                for key in ("source_sha256", "extracted_text_sha256")):
            raise ValueError("The dossier and this local reading must use identical source bytes and extraction.")
        auto = dossier.get("automatic_criteria") or {}
        if dossier.get("primary_quote_grade") is not True or auto.get("evidence_eligible") is not True:
            lines.extend(["", "The dossier withholds automatic findings for this source.",
                          "Verify the source and its extraction before using a local opinion."])
            return display("\n".join(lines))
        if auto.get("extracted_text_sha256") != current["extracted_text_sha256"]:
            raise ValueError("The dossier's automatic judgements belong to another extraction.")
        row = next((r for r in auto.get("criteria", []) if r["criterion_id"] == criterion), None)
        if row is None or sum(r.get("criterion_id") == criterion for r in auto["criteria"]) != 1:
            raise ValueError("The corresponding criterion is missing or ambiguous in the dossier.")
        if [entry["component"] for entry in row["components"]] != [item[0] for item in reader.RULES[criterion]]:
            raise ValueError("The dossier has a different set of components for this criterion.")
        lines.append(f"Dossier result for the entire {criterion} criterion: {row['determination']}")
    lines.extend(["", f"Provisional local reading — {opinion['label']}", descriptions[opinion["label"]]])
    audit = record if record["schema"] == operative.RECEIPT_SCHEMA else {}
    if opinion["label"] == "REVIEW":
        lines.append(opinion["review_cause"])
    else:
        lines.append("Model explanation: " + opinion["reader_reason"])
        scope = audit.get("model_scope_reading")
        if scope and scope.strip() != opinion["reader_reason"].strip():
            lines.append("Model's account of the parties and action: " + scope)
    discovery = audit.get("effect_discovery", {})
    for gap in discovery.get("unresolved_references", []):
        lines.append(f"  Source line {gap['line']} refers to “{gap['text']}”. {gap['reason']}")
    if discovery.get("source_context"):
        lines.extend(["", "Verified governing words used to read the selected passage",
                      *(f"  Characters {row['start']}–{row['end']}  {row['text']}" for row in discovery["source_context"])])
    locations = {}
    if "scope_proof" in audit:
        lines.extend(["", "Source check for this finding",
                      f"Initial reading {audit['prior_reading']['label']} | after checking {opinion['label']}"])
        parts = ({"first": "Comparable cases", "second": "Rule governing their treatment"} if cid == "Q2.1"
                 else {"first": "Proposed departure", "second": "Proposed grounds for the departure"})
        for row in audit.get("proof_anchors", []):
            a, b = row["start_offset"], row["end_offset"]
            lines.append(f"  {parts[row['part']]} (line {text.count(chr(10), 0, a) + 1})  {text[a:b]}")
        if isinstance(audit["scope_proof"], dict):
            reason = audit["scope_proof"].get("reason")
            if reason and reason != opinion["reader_reason"]:
                lines.append("Source check: " + str(reason))
        if isinstance(audit.get("application"), dict):
            difference = audit["application"].get("difference")
            if difference and difference != opinion["reader_reason"]:
                lines.append("How the reader applied the condition: " + str(difference))
        if "object_anchor" in audit:
            anchor = audit["object_anchor"]
            a, b = anchor["start_offset"], anchor["end_offset"]
            lines.append(f"  Wording used to identify what the rule governs (line {text.count(chr(10), 0, a) + 1})  {text[a:b]}")
    for field, title in (("governing_context", "Governing words from the document"),
                         ("referenced_context", "Referenced provisions from the document")):
        if audit.get(field):
            lines.extend(["", title, *(f"  Line {row['line']}  {row['text']}" for row in audit[field])])
            locations.update((row["start"], row["line"]) for row in audit[field])
    for number, gaps in audit.get("unresolved_internal_references", {}).items():
        for gap in gaps:
            detail = gap["reason"] if "reason" in gap else f"{gap['matches']} matching provisions"
            lines.append(f"  Check line {number} — {gap.get('label', gap.get('context', 'reference'))} ({detail})")
    source_lines = reader.source_lines(text)
    for item in opinion["witnesses"]:
        lines.extend(["", f"{item['direction']} | extracted line {item['extracted_line']}",
                      *["  " + s for s in item["exact_quote"].splitlines()]])
        linked = sorted({locations[n] for key in ("governed_by_offsets", "references_offsets")
                         for n in item.get(key, [])})
        if linked:
            lines.append("  Read this quotation with source lines " + ", ".join(map(str, linked)) + ".")
        lines.extend(review_cues(cid, item, source_lines))
    lines.extend(governing_lines(opinion))
    if record["schema"] != operative.RECEIPT_SCHEMA:
        lines.extend(outside_passage(text, saved["start_line"], saved["end_line"], span))
    lines.extend(["", "Selected source context", *["  " + line for line in passage.splitlines()],
                  "", "Check who must act, who benefits and which exceptions apply in the surrounding text.",
                  f"Recorded local model: {record['method']['model']} ({record['method']['model_digest']})"])
    return display("\n".join(lines))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reading", nargs="?", type=Path, help="Saved local reading JSON")
    parser.add_argument("source", nargs="?", type=Path, help="Original UTF-8 text or Markdown")
    parser.add_argument("--dossier", type=Path, help="Source-bound research_data.json from the evidence workflow")
    parser.add_argument("--records", type=Path, help="Sealed model calls for an older checked passage receipt")
    parser.add_argument("--list-components", action="store_true", help="List questions with their component identifiers")
    args = parser.parse_args()
    if args.list_components:
        print("\n".join(f"{cid}  {label}" for cid, (_, label) in reader.COMPONENTS.items()))
        return
    if args.reading is None or args.source is None:
        parser.error("Supply the saved reading and its original source.")
    try:
        record = json.loads(args.reading.read_bytes())
        dossier = json.loads(args.dossier.read_bytes()) if args.dossier else None
        result = review(record, args.source, dossier, records_path=args.records)
        sys.stdout.buffer.write((display(result) + "\n").encode("utf-8"))
    except (OSError, ValueError, KeyError, IndexError, AttributeError, TypeError, reader.ExtractionError) as exc:
        parser.exit(2, f"Cannot verify local reading: {display(exc)}\n")


if __name__ == "__main__":
    main()
