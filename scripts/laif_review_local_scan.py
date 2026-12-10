"""Verify and read a saved whole-document scan using the original file, entirely offline."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import sys

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts import laif_local_read as reader
from scripts import laif_scan_local_readings as scanner
from scripts.laif_reading_review_cues import review_cues
from scripts.laif_review_local_reading import display

LABELS = {"EXPLICIT": "affirmative wording", "CONTRARY": "contrary wording", "REVIEW": "source review required",
          "MIXED": "both directions", "UNRESOLVED": "unresolved"}
ATTEMPTED = {"read", "identity_mismatch", "failed"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def verify_windows(record, text, planned, path):
    rows, method = record["windows"], record["method"]
    require(len(rows) == len(planned), "Saved window count differs from the source plan.")
    attempted = 0
    limit = method["max_windows"]
    require(limit is None or type(limit) is int and limit > 0, "Invalid saved window limit.")
    # Backend readings record how identity was established; a local server may have no weights digest.
    blocked = method.get("identity_basis") is None if method.get("backend") else method["model_digest"] is None
    protocols = set()
    for expected, row in zip(planned, rows):
        wid, state = row["window_id"], row["status"]
        require(row.get("selection") == expected.get("selection"), f"Window {wid} has a different selection method.")
        for key, value in expected.items():
            if key != "status":
                require(reader.encoded(row[key]) == reader.encoded(value), f"Window {wid} differs from the source plan ({key}).")
        if expected["status"] == "withheld":
            allowed = {"withheld"}
        elif blocked:
            allowed = {"blocked"}
        elif limit is not None and attempted >= limit:
            allowed = {"deferred"}
        else:
            allowed = ATTEMPTED
        require(state in allowed, f"Window {wid} has an inconsistent processing state.")
        if state in ATTEMPTED:
            attempted += 1
        if state == "identity_mismatch":
            require(row.get("reason") in record["integrity_errors"], f"Window {wid} has an unrecorded identity error.")
            blocked = True
        if state != "read":
            require("receipt" not in row and isinstance(row.get("reason"), str) and row["reason"].strip(),
                    f"Window {wid} has an inconsistent unread record.")
            continue
        receipt = row["receipt"]
        scanner.verify_receipt(receipt, row, text, record["source"], method, path=path)
        if method.get("reading_protocol") == scanner.CHECKED:
            continue
        passage = text[row["start_offset"]:row["end_offset"]]
        protocol = receipt["method"].get("reading_protocol", reader.ORIGINAL_PROTOCOL)
        protocols.add(protocol)
        require("reading_protocol" not in method or method["reading_protocol"] == protocol,
                "The saved window and scan specify different reading profiles.")
        require(receipt["method"]["request_sha256"] == reader.expected_request_sha256(method, method["component_id"], passage, protocol),
                f"Window {wid} request differs from its recorded component, passage or model.")
    require(len(protocols) <= 1, "The scan combines different reader protocols.")
    return attempted


def verify(record, path):
    require(record["schema"] == scanner.SCHEMA, "Unknown scan format.")
    source, method, rows = record["source"], record["method"], record["windows"]
    cid = record["component_id"]
    criterion, label = reader.COMPONENTS[cid]
    require(method["component_id"] == cid and record["component"] == method["component"] == label and
            method["broader_question"] == reader.ASSESSMENT_CRITERIA[criterion]["question"],
            "Scan component differs from its recorded method or rubric.")
    require(record["method_id"] == reader.sha(reader.encoded(method)), "Scan method fingerprint differs.")
    protocol = method.get("reading_protocol", reader.ORIGINAL_PROTOCOL)
    require(method["max_overlap_lines"] == 1, "Unsupported window overlap.")
    if protocol == scanner.CHECKED:
        require(method["checked_pipeline"] == scanner.checked_pipeline() and method["location"] == "local" and
                method["script_sha256"] == method["checked_pipeline"][scanner.checked.__name__],
                "Checked reading implementation or model location differs from the recorded method.")
    else:
        require(method["system_prompt_sha256"] == reader.sha(reader.instruction_for(protocol).encode()) and
                method["answer_schema_sha256"] == reader.sha(reader.encoded(reader.SCHEMA)),
                "Unsupported prompt or answer schema.")
    require(source["source_sha256"] == scanner.sha256_file(path) and source["source_bytes"] == path.stat().st_size
            and source["extractor"] == "builtin", "Original source bytes or extraction method differ.")
    require(isinstance(record["integrity_errors"], list) and
            all(isinstance(e, str) and e for e in record["integrity_errors"]), "Invalid integrity status.")
    try:
        text, identity = reader.read_source(path)
    except (ValueError, reader.ExtractionError):
        require(record["status"] == "SOURCE_WITHHELD" and not rows and not record["witness_index"] and
                source["extracted_text_sha256"] is None and not record["integrity_errors"] and
                isinstance(record.get("reason"), str) and record["reason"].strip() and
                record["coverage"] == {"all_windows_read": False, "windows_planned": 0, "unread_source_bytes": source["source_bytes"]},
                "Source cannot reproduce this saved scan.")
        return None
    require(source["source_sha256"] == identity and source["extracted_text_sha256"] == reader.sha(text.encode()),
            "Extracted source identity differs.")
    policy = method.get("long_line_policy")
    require(policy in (None, "character-ranges-v1"), "Unknown long-line scanning method.")
    planned, offsets = scanner.plan_windows(text, method["window_bytes"], split_long_lines=policy is not None)
    for ids in scanner.refinement_steps(method):
        planned = scanner.refine_windows(text, offsets, planned, ids)
    require(source["extracted_lines"] == len(offsets) - 1 and source["extracted_code_points"] == len(text),
            "Source dimensions differ.")
    attempted = verify_windows(record, text, planned, path)
    states = Counter(row["status"] for row in rows)
    labels = Counter(row["receipt"]["reading"]["label"] for row in rows if row["status"] == "read")
    complete = bool(rows) and states["read"] == len(rows) and not record["integrity_errors"]
    coverage = {"windows_planned": len(rows), "model_windows_attempted": attempted,
                "window_status_counts": dict(states), "accepted_window_opinion_counts": dict(labels),
                "all_windows_read": complete, "ranges_without_completed_reading": scanner.unread_ranges(rows, offsets)}
    require(reader.encoded(coverage) == reader.encoded(record["coverage"]), "Saved coverage differs from the windows.")
    status = ("IDENTITY_UNVERIFIED" if record["integrity_errors"] else
              "PROVISIONAL_REVIEW_REQUIRED" if complete else "INCOMPLETE_REVIEW_REQUIRED")
    require(record["status"] == status, "Scan status differs from the verified coverage.")
    expected_witnesses = [] if record["integrity_errors"] else scanner.witness_index(rows)
    require(reader.encoded(record["witness_index"]) == reader.encoded(expected_witnesses),
            "Saved quotation index differs from the window evidence.")
    return text


def review(record, path, window=None):
    path = Path(path)
    text = verify(record, path)
    rows = record["windows"]
    if window is not None:
        require(1 <= window <= len(rows), "Select an existing window number from this scan.")
    lines = [f"{record['component_id']} | {record['component']}", f"Source: {path.name}",
             f"Original SHA-256: {record['source']['source_sha256']}"]
    if text is None:
        return display("\n".join(lines + ["Source withheld; no windows read.", record["reason"]]))
    read_count = record["coverage"]["window_status_counts"].get("read", 0)
    lines.append(f"Coverage: {read_count} of {len(rows)} windows returned readings.")
    for gap in record["coverage"]["ranges_without_completed_reading"]:
        lines.append(f"Unread extracted lines: {gap['start_line']}–{gap['end_line']}. "
                     f"Characters {gap['start_offset']}–{gap['end_offset']} (end exclusive).")
    show = [rows[window - 1]] if window is not None else rows
    errors = record["integrity_errors"]
    if errors:
        lines.extend(["Scan identity could not be verified. Opinions are withheld.", *errors])
    source_lines = reader.source_lines(text)
    for row in show:
        wid = row["window_id"]
        lines.extend(["", f"Window {wid} | extracted lines {row['start_line']}–{row['end_line']}"])
        if row.get("selection") == "character-range":
            lines.append(f"Characters {row['start_offset']}–{row['end_offset']} in the extraction (end exclusive). "
                         "Check adjacent pieces for qualifications or exceptions.")
        if row["status"] != "read":
            lines.append(f"{row['status']}: {row['reason']}")
        elif not errors:
            opinion = row["receipt"]["reading"]
            lines.append("Provisional reading: " + LABELS[opinion["label"]])
            if opinion["label"] == "REVIEW":
                lines.append("Source check needed: " + opinion["review_cause"])
            else:
                lines.append("Model explanation: " + opinion["reader_reason"])
            for witness in opinion["witnesses"]:
                lines.append(f"{LABELS[witness['direction']]} | line {witness['extracted_line']}")
                lines.extend("  " + line for line in witness["exact_quote"].split("\n"))
                lines.extend(review_cues(record["component_id"], witness, source_lines))
        if window is not None:
            lines.append("Complete source context")
            shown = text[row["start_offset"]:row["end_offset"]]
            for number, content in enumerate(reader.source_lines(shown), row["start_line"]):
                if content:
                    lines.append(f"{number:>5}  {content.rstrip(chr(10))}")
    if window is None:
        lines.extend(["", "Use --window NUMBER to read the complete source context for any window."])
    lines.append("Each reading applies to the indicated passage. Unread or unresolved passages leave the question open.")
    return display("\n".join(lines))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scan", type=Path, help="Saved local scan JSON")
    parser.add_argument("source", type=Path, help="Original UTF-8 text or Markdown")
    parser.add_argument("--window", type=int, help="Show one window and all of its extracted source text")
    args = parser.parse_args(argv)
    try:
        result = review(json.loads(args.scan.read_bytes()), args.source, args.window)
        sys.stdout.buffer.write((result + "\n").encode("utf-8"))
    except (IndexError, *scanner.READ_ERRORS) as exc:
        parser.exit(2, f"Cannot verify local scan: {display(exc)}\n")


if __name__ == "__main__":
    main()
