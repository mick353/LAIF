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
from scripts.laif_governing_context import relative_reference_uses, trace
from scripts.laif_reading_structure import structure
from scripts.laif_reading_review_cues import review_cues
from scripts.laif_research_report import SCHEMA as DOSSIER_SCHEMA
from scripts.laif_section_citations import section_sign_locations


def display(value):
    # Untrusted source and model text must not send control sequences to the terminal.
    return "".join(c if c in "\n\t" or unicodedata.category(c) not in {"Cc", "Cf", "Zl", "Zp"}
                   else ascii(c)[1:-1] for c in str(value))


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


def review(record, path, dossier=None):
    if record.get("schema") != "laif.local-documentary-reading.v1":
        raise ValueError("Unknown reading format.")
    if record.get("status") != "PROVISIONAL_REVIEW_REQUIRED":
        raise ValueError("Only a provisional local reading can be opened.")
    cid = record["component_id"]
    criterion, label = reader.COMPONENTS[cid]
    if record["component"] != label:
        raise ValueError("The recorded component does not match the rubric.")
    saved = record["source"]
    span = (saved["start_offset"], saved["end_offset"]) if saved.get("selection") == "character-range" else None
    text, passage, current = reader.read_passage(path, saved["start_line"], saved["end_line"], span=span)
    for key in ("source_sha256", "extracted_text_sha256", "passage_sha256", "start_offset", "offset_unit"):
        if current[key] != saved[key]:
            raise ValueError(f"The source no longer matches the saved {key}.")
    method = record["method"]
    protocol = method.get("reading_protocol", reader.ORIGINAL_PROTOCOL)
    if (method.get("system_prompt_sha256") != reader.sha(reader.instruction_for(protocol).encode()) or
            method.get("request_sha256") != reader.expected_request_sha256(method, cid, passage, protocol)):
        raise ValueError("The recorded request does not match this source, component, model and prompt.")
    opinion = record["reading"]
    answer = {"label": opinion["label"], "reason": opinion["reader_reason"],
              "evidence": [{"quote": w["exact_quote"], "direction": w["direction"]} for w in opinion["witnesses"]]}
    if reader.ground(answer, passage, current) != opinion:
        raise ValueError("The saved quotation, line, offsets or hash no longer match the source.")
    descriptions = {"EXPLICIT": "The reader found wording that supplies this protection or power.",
                    "CONTRARY": "The reader found wording that expressly withholds this protection or power.",
                    "MIXED": "The reader found wording in both directions. Check where each applies.",
                    "UNRESOLVED": "The reader could not settle this question from the selected passage."}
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
    lines.extend(["", f"Provisional local reading — {opinion['label']}", descriptions[opinion["label"]],
                  "Model explanation: " + opinion["reader_reason"]])
    source_lines = reader.source_lines(text)
    for item in opinion["witnesses"]:
        lines.extend(["", f"{item['direction']} | extracted line {item['extracted_line']}",
                      *["  " + s for s in item["exact_quote"].splitlines()]])
        lines.extend(review_cues(cid, item, source_lines))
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
        result = review(record, args.source, dossier)
        sys.stdout.buffer.write((display(result) + "\n").encode("utf-8"))
    except (OSError, ValueError, KeyError, IndexError, AttributeError, TypeError, reader.ExtractionError) as exc:
        parser.exit(2, f"Cannot verify local reading: {display(exc)}\n")


if __name__ == "__main__":
    main()
