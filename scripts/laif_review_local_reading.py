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
from scripts import laif_claim_object as object_reader
from scripts.laif_governing_context import relative_reference_uses, trace
from scripts.laif_reading_structure import structure
from scripts.laif_reading_review_cues import review_cues
from scripts.laif_research_report import SCHEMA as DOSSIER_SCHEMA


def display(value):
    # Untrusted source and model text must not send control sequences to the terminal.
    return "".join(c if c in "\n\t" or unicodedata.category(c) not in {"Cc", "Cf", "Zl", "Zp"}
                   else ascii(c)[1:-1] for c in str(value))


def verify_checked(record, path, records=None, *, span=None):
    """Recreate the request and derive the outcome from the stored answer without a model."""
    method = record["method"]
    if span is not None and "source_selection_sha256" not in method:
        raise ValueError("The checked-evidence receipt lacks its character-selection digest.")
    if method["reading_protocol"] != "blind-claim-object-v1-governing-source-bound":
        raise ValueError("Unknown checked-evidence protocol.")

    class SavedAnswer:
        def identity(self):
            return method

        def generate(self, system, prompt, schema, limit):
            fields = schema["properties"]
            answer_types = {"kind": "object_check", "criterion": "application",
                            "counterexample": "scope_proof", "clauses": "clause_answer", "provides": "selection_answer"}
            matches = [field for key, field in answer_types.items() if key in fields]
            if len(matches) != 1:
                raise ValueError("Unrecognised checked-evidence request.")
            field = matches[0]
            return {"finish": "stop", "text": json.dumps(record[field])}

    backend = SavedAnswer()
    if records is not None:
        from scripts.laif_model_backend import ReplayBackend
        backend = ReplayBackend(records)
        for key, value in backend.identity().items():
            if key != "replayed_by" and method.get(key) != value:
                raise ValueError(f"The sealed model identity differs at {key}.")
    original = object_reader.read_with_backend(path, record["component_id"], backend,
                                             record["source"]["start_line"], record["source"]["end_line"], span=span)
    for field in ("reading_protocol", "request_sha256", "system_prompt_sha256", "component_guide_sha256"):
        if original["method"][field] != method[field]:
            raise ValueError(f"The source or recorded method differs at {field}.")
    for field in ("reading", "selection_answer", "clause_answer", "governing_context", "referenced_context", "unresolved_internal_references",
                  "unverified_reading", "model_scope_reading", "prior_reading", "scope_proof",
                  "proof_anchors", "application", "application_anchors", "proof_scope_limit", "recovered_application_item",
                  "object_check", "object_anchor"):
        # Object keys representing source line numbers become strings in a JSON file.
        if json.loads(json.dumps(original.get(field))) != json.loads(json.dumps(record.get(field))):
            raise ValueError(f"The source or saved reading differs at {field}.")


def relative_context(text, first, last, span, nodes, parents, references):
    lines = []
    displayed = set()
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
    return lines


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
    lines.extend(relative_context(text, first, last, span, nodes, parents, references))
    if lines:
        return ["", "Source context for your review", "The saved model reading used the selected passage.", *lines]
    return []


def review(record, path, dossier=None, *, records=None):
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
    if record["schema"] == operative.RECEIPT_SCHEMA:
        verify_checked(record, path, records, span=span)
    else:
        if records is not None:
            raise ValueError("For an earlier reading profile, replay its records with laif_local_read.py.")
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
    if record["schema"] == operative.RECEIPT_SCHEMA:
        relative = relative_context(text, saved["start_line"], saved["end_line"], span, structure(text, []),
                                    {row["start"] for row in audit.get("governing_context", [])},
                                    {row["start"] for row in audit.get("referenced_context", [])})
        if relative:
            lines.extend(["", "Additional section references located during offline review", *relative])
    else:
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
    parser.add_argument("--records", type=Path, help="Also verify the checked-evidence reading against its sealed local model calls")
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
        result = review(record, args.source, dossier, records=args.records)
        sys.stdout.buffer.write((display(result) + "\n").encode("utf-8"))
    except (OSError, ValueError, KeyError, IndexError, AttributeError, TypeError, reader.ExtractionError) as exc:
        parser.exit(2, f"Cannot verify local reading: {display(exc)}\n")


if __name__ == "__main__":
    main()
