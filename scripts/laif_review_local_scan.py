"""Verify and read a saved whole-document scan using the original file, entirely offline."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import re
import sys

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts import laif_local_read as reader
from scripts import laif_scan_local_readings as scanner
from scripts.laif_review_local_reading import contextual_facts, display

LABELS = {"EXPLICIT": "affirmative wording", "CONTRARY": "contrary wording",
          "MIXED": "both directions", "UNRESOLVED": "unresolved"}
ATTEMPTED = {"read", "identity_mismatch", "failed"}
GROUNDS = re.compile(r"\b(reason(?:s|ing)?|grounds?|why|explanation|explain\w*|basis|rationale|because|justif\w*)\b", re.I)
NOTICE = re.compile(r"\b(inform\w*|notif\w*|notice|tell|sent|send|advise\w*|communicat\w*)\b", re.I)
REQUEST = re.compile(r"\b(ask\w*|request\w*|recommend\w*|suggest\w*)\b", re.I)
DIRECT_POWER = re.compile(r"\b(can|may|shall|will|must|authorized to|authorised to|power to)\s+"
                          r"(revers\w*|set aside|withdraw\w*|overturn\w*|chang\w*|replac\w*)\b", re.I)
BULLET = re.compile(r"^\s*(?:[-*•]|\d+[.)])\s")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def verify_windows(record, text, planned):
    rows, method = record["windows"], record["method"]
    require(len(rows) == len(planned), "Saved window count differs from the source plan.")
    attempted = 0
    limit = method["max_windows"]
    require(limit is None or type(limit) is int and limit > 0, "Invalid saved window limit.")
    blocked = method["model_digest"] is None
    protocols = set()
    for expected, row in zip(planned, rows):
        wid, state = row["window_id"], row["status"]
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
        scanner.verify_receipt(receipt, row, text, record["source"], method)
        passage = text[row["start_offset"]:row["end_offset"]]
        protocol = receipt["method"].get("reading_protocol", reader.ORIGINAL_PROTOCOL)
        protocols.add(protocol)
        require("reading_protocol" not in method or method["reading_protocol"] == protocol,
                "The saved window and scan specify different reading profiles.")
        payload = reader.make_payload(method["component_id"], passage, method["model"], method["options"], protocol)
        require(receipt["method"]["request_sha256"] == reader.sha(reader.encoded(payload)),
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
    system, schema = reader.protocol_contract(method.get("reading_protocol", reader.ORIGINAL_PROTOCOL), cid)
    require(method["system_prompt_sha256"] == reader.sha(system.encode()) and
            method["answer_schema_sha256"] == reader.sha(reader.encoded(schema)) and method["max_overlap_lines"] == 1,
            "Unsupported prompt, answer schema or window method.")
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
    planned, offsets = scanner.plan_windows(text, method["window_bytes"])
    require(source["extracted_lines"] == len(offsets) - 1 and source["extracted_code_points"] == len(text),
            "Source dimensions differ.")
    attempted = verify_windows(record, text, planned)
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


def review_cue(component, witness, source_lines):
    if witness["direction"] != "EXPLICIT":
        return None
    quote = witness["exact_quote"]
    if component in {"A.1.0", "A.1.2"} and NOTICE.search(quote) and not GROUNDS.search(quote):
        return "Check whether the person receives the reasons for the decision. This quote may only promise notification."
    if component != "Q3.0" or DIRECT_POWER.search(quote):
        return None
    line = witness["extracted_line"] - 1
    context = source_lines[line]
    if BULLET.match(context):
        index = line - 1
        while index >= 0 and (not source_lines[index].strip() or BULLET.match(source_lines[index])):
            index -= 1
        if index >= 0 and source_lines[index].rstrip().endswith(":"):
            context = source_lines[index] + context
    if REQUEST.search(quote) or REQUEST.search(context):
        return "Check who can change the completed decision. A request or recommendation may leave the power with another body."
    return None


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
        lines.append(f"Unread extracted lines: {gap['start_line']}–{gap['end_line']}.")
    show = [rows[window - 1]] if window is not None else rows
    errors = record["integrity_errors"]
    if errors:
        lines.extend(["Scan identity could not be verified. Opinions are withheld.", *errors])
    source_lines = reader.source_lines(text)
    for row in show:
        wid = row["window_id"]
        lines.extend(["", f"Window {wid} | extracted lines {row['start_line']}–{row['end_line']}"])
        if row["status"] != "read":
            lines.append(f"{row['status']}: {row['reason']}")
        elif not errors:
            opinion = row["receipt"]["reading"]
            lines.append("Provisional reading: " + LABELS[opinion["label"]])
            lines.append("Model explanation: " + opinion["reader_reason"])
            for witness in opinion["witnesses"]:
                lines.append(f"{LABELS[witness['direction']]} | line {witness['extracted_line']}")
                lines.extend("  " + line for line in witness["exact_quote"].split("\n"))
                cue = review_cue(record["component_id"], witness, source_lines)
                if cue:
                    lines.append(cue)
            if window is not None:
                passage = "".join(source_lines[row["start_line"] - 1:row["end_line"]])
                lines.extend(contextual_facts(row["receipt"], passage))
        if window is not None:
            lines.append("Complete source context")
            for idx in range(row["start_line"] - 1, row["end_line"]):
                lines.append(f"{idx + 1:>5}  {source_lines[idx].rstrip(chr(10))}")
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
