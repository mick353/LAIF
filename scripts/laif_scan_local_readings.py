"""Read one LAIF component across an entire UTF-8 document with a model on this machine."""
from __future__ import annotations

import argparse
from collections import Counter
from itertools import accumulate
from bisect import bisect_left, bisect_right
import http.client
import json
import os
from pathlib import Path
import sys
from unicodedata import category

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts import laif_local_read as reader
from scripts import laif_scope_windows as scope
from scripts.laif_llm_passages import blocks, evidence_context
from scripts.laif_scan_checkpoint import open_checkpoint
from scripts.laif_process_document import BUILTIN_EXTENSIONS, sha256_file

SCHEMA = "laif.local-documentary-scan.v1"
CHARACTER_RANGES = "character-ranges-v1"
BOUNDARY_CONTEXT = "boundary-context-v1"
LONG_LINE_POLICIES = (None, CHARACTER_RANGES, BOUNDARY_CONTEXT)
READING_PROFILES = {**reader.READING_PROFILES, **scope.PROFILES}


def default_long_line_policy(protocol):
    return BOUNDARY_CONTEXT if protocol in scope.READERS else CHARACTER_RANGES
READ_ERRORS = (OSError, http.client.HTTPException, ValueError, KeyError, TypeError,
               AttributeError, reader.ExtractionError)
LIMITS = [
    "Each opinion applies to one passage and one component. Read its conditions, introductions and exceptions in context.",
    "An unresolved opinion, unread window or empty witness index cannot establish that a protection is absent.",
    "A verified quotation establishes its location. Its interpretation requires review. No document-wide determination is made.",
]


class IdentityError(ValueError):
    """A window or endpoint did not match the source and method fixed for this scan."""


def line_issue(line):
    if "\ufffd" in line or any(ord(c) < 32 and c not in "\t\n" for c in line):
        return "Line contains a replacement or non-text control character."
    return None


def word_character(char):
    return char.isalnum() or category(char).startswith("M") or char in "’'_‑-"


def boundary_windows(text, offsets, primary, budget):
    """Keep every primary reading and supply joint context across narrow cuts."""
    windows = [row for row in primary if row["start_offset"] < row["end_offset"]]
    for left, right in zip(primary, primary[1:]):
        if left["status"] != "pending" or right["status"] != "pending":
            continue
        start, end = left["start_offset"], right["end_offset"]
        cut_lo, cut_hi = right["start_offset"], left["end_offset"]
        # Require nonempty material from both exclusive sides of the cut.
        if not start < cut_lo <= cut_hi < end:
            continue
        overlap = len(text[cut_lo:cut_hi].encode())
        if overlap >= budget // 3:
            continue
        anchor = (cut_lo - 1 - start, cut_hi + 1 - start)
        source = text[start:end]
        if len(source[anchor[0]:anchor[1]].encode()) > budget:
            continue
        (lo, hi), = evidence_context(source, [anchor], budget)
        while 0 < lo < anchor[0] + 1 and word_character(source[lo - 1]) and word_character(source[lo]):
            lo += 1
        while anchor[1] - 1 < hi < len(source) and word_character(source[hi - 1]) and word_character(source[hi]):
            hi -= 1
        if not source[lo:anchor[0] + 1].strip() or not source[anchor[1] - 1:hi].strip():
            continue
        raw = source[lo:hi].encode()
        lo, hi = start + lo, start + hi
        windows.append({"start_line": bisect_right(offsets, lo), "end_line": bisect_left(offsets, hi),
                        "start_offset": lo, "end_offset": hi, "utf8_bytes": len(raw),
                        "passage_sha256": reader.sha(raw), "overlap_lines": 0, "boundary_context": True,
                        "selection": "character-range", "status": "pending"})
    for number, row in enumerate(windows, 1):
        row["window_id"] = number
    return windows


def plan_windows(text, budget, *, split_long_lines=False, long_line_policy=None):
    """Plan exact source ranges. Older plans retain their historical boundaries."""
    if not 1 <= budget <= reader.MAX_SOURCE_BYTES:
        raise ValueError(f"Window size must be 1 to {reader.MAX_SOURCE_BYTES} UTF-8 bytes.")
    if long_line_policy not in LONG_LINE_POLICIES:
        raise ValueError("Unknown long-line scanning method.")
    split_long_lines = split_long_lines or long_line_policy is not None
    lines = reader.source_lines(text)
    offsets = [0]
    for line in lines:
        offsets.append(offsets[-1] + len(line))
    sizes, withheld = [], []
    for line in lines:
        size = len(line.encode("utf-8"))
        sizes.append(size)
        reason = line_issue(line)
        if size > budget and (not split_long_lines or reason is None):
            reason = "Line exceeds the window byte limit and was left intact."
        withheld.append(reason)

    windows = []
    next_line = 0
    overlap_line = None
    while next_line < len(lines):
        first = next_line
        reason = withheld[first]
        if split_long_lines and reason == "Line exceeds the window byte limit and was left intact.":
            for lo, hi in blocks(lines[first], budget, whole_tokens=True):
                piece = lines[first][lo:hi]
                raw = piece.encode("utf-8")
                issue = ("An uninterrupted source span exceeds the window byte budget." if len(raw) > budget else
                         "Window contains whitespace only." if not piece.strip() else None)
                row = {"window_id": len(windows) + 1, "start_line": first + 1, "end_line": first + 1,
                       "start_offset": offsets[first] + lo, "end_offset": offsets[first] + hi,
                       "utf8_bytes": len(raw), "passage_sha256": reader.sha(raw), "overlap_lines": 0,
                       "selection": "character-range", "status": "withheld" if issue else "pending"}
                if issue:
                    row["reason"] = issue
                windows.append(row)
            next_line += 1
            overlap_line = None
            continue
        if reason:
            end = first + 1
        else:
            if overlap_line is not None and sizes[overlap_line] + sizes[first] <= budget:
                first = overlap_line
            end = next_line + 1
            size = sum(sizes[first:end])
            while end < len(lines) and withheld[end] is None and size + sizes[end] <= budget:
                size += sizes[end]
                end += 1
            if not text[offsets[first]:offsets[end]].strip():
                reason = "Window contains whitespace only."
        passage = text[offsets[first]:offsets[end]].encode("utf-8")
        row = {"window_id": len(windows) + 1, "start_line": first + 1, "end_line": end,
               "start_offset": offsets[first], "end_offset": offsets[end],
               "utf8_bytes": len(passage), "passage_sha256": reader.sha(passage),
               "overlap_lines": next_line - first, "status": "withheld" if reason else "pending"}
        if reason:
            row["reason"] = reason
        windows.append(row)
        overlap_line = None if reason else end - 1
        next_line = end
    if long_line_policy == BOUNDARY_CONTEXT:
        windows = boundary_windows(text, offsets, windows, budget)
    return windows, offsets


def runtime_identity(port, model):
    digest = reader.installed_digest(port, model)
    version = reader.request(port, "version").get("version")
    if not isinstance(version, str) or not version:
        raise ValueError("Ollama did not report its version.")
    return {"model_digest": digest, "version": version}


EVIDENCE_FAILURES = {
    "ValueError: The judgement lacks the required direction of quoted evidence.",
    "ValueError: An evidence quotation is missing or ambiguous in the selected passage.",
    "ValueError: Opposite directions need distinct, non-overlapping evidence.",
    "ValueError: A quotation was reused as another witness.",
}


def refinement_steps(method):
    if "refined_windows" not in method:
        if "earlier_refinements" in method:
            raise ValueError("Incomplete source refinement history.")
        return []
    earlier = method.get("earlier_refinements", [])
    if not isinstance(earlier, list) or len(earlier) > 1:
        raise ValueError("Source refinement is limited to two levels.")
    return [*earlier, method["refined_windows"]]


def refinement_ids(record):
    if record.get("integrity_errors") or len(refinement_steps(record["method"])) >= 2:
        return []
    return [r["window_id"] for r in record["windows"] if r["status"] == "failed"
            and not r.get("boundary_context") and r.get("reason") in EVIDENCE_FAILURES and r["utf8_bytes"] > 1]


def refine_windows(text, offsets, windows, ids):
    if not isinstance(ids, list) or any(type(i) is not int or not 1 <= i <= len(windows) for i in ids) or ids != sorted(set(ids)):
        raise ValueError("Invalid original windows requested for source refinement.")
    selected = set(ids)
    result = []
    for row in windows:
        if row["window_id"] not in selected:
            result.append(dict(row))
            continue
        if row["status"] != "pending":
            raise ValueError("Source refinement requires an eligible original window.")
        lo, hi = row["start_offset"], row["end_offset"]
        budget = max(1, row["utf8_bytes"] // 2)
        for first, last in blocks(text[lo:hi], budget, whole_tokens=True):
            start, end = lo + first, lo + last
            piece = text[start:end]
            size = len(piece.encode())
            reason = ("Source cannot be subdivided without splitting an oversized token." if size > budget else
                      "Window contains whitespace only." if not piece.strip() else None)
            item = {"start_line": bisect_right(offsets, start), "end_line": bisect_left(offsets, end),
                    "start_offset": start, "end_offset": end, "utf8_bytes": size,
                    "passage_sha256": reader.sha(piece.encode()), "overlap_lines": 0,
                    "selection": "character-range", "original_window": row["window_id"],
                    "status": "withheld" if reason else "pending"}
            if reason:
                item["reason"] = reason
            result.append(item)
    for number, row in enumerate(result, 1):
        row["window_id"] = number
    return result


def _backend_method(backend):
    """Scan method fields for a reading through laif_model_backend (local server, recorded Ollama or replay)."""
    ident = backend.identity()
    return {"runtime": ident["runtime"], "model": ident["model"], "backend": ident["backend"],
            "identity_basis": ident["identity_basis"], "location": ident["location"],
            "options": ident.get("options", {}), **reader.runtime_settings(ident)}


def _pinned(backend):
    ident = backend.identity()
    return {"model_digest": ident.get("model_digest"), "version": ident.get("version"), **reader.runtime_settings(ident)}


def verify_receipt(receipt, row, text, source, method):
    if (receipt["schema"] != "laif.local-documentary-reading.v1"
            or receipt["status"] != "PROVISIONAL_REVIEW_REQUIRED"
            or receipt["component_id"] != method["component_id"]
            or receipt["component"] != method["component"]):
        raise IdentityError("Window reader or component differs from the planned reading.")
    for key in ("runtime", "version", "model", "model_digest", "options", "script_sha256", "system_prompt_sha256"):
        if receipt["method"][key] != method[key]:
            raise IdentityError(f"Window method differs from the planned {key}.")
    if reader.runtime_settings(receipt["method"]) != reader.runtime_settings(method):
        raise IdentityError("Window runtime settings differ from the planned reading.")
    expected = {key: row[key] for key in ("start_line", "end_line", "start_offset", "passage_sha256")}
    expected.update({key: source[key] for key in ("source_sha256", "extracted_text_sha256", "source_file")})
    if row.get("selection") == "character-range":
        expected.update(selection=row["selection"], end_offset=row["end_offset"])
    if any(receipt["source"][key] != value for key, value in expected.items()):
        raise IdentityError("Window does not match the planned source, extraction or passage.")
    opinion = receipt["reading"]
    answer = {"label": opinion["label"], "reason": opinion["reader_reason"], "evidence": [
        {"quote": w["exact_quote"], "direction": w["direction"]} for w in opinion["witnesses"]]}
    if reader.ground(answer, text[row["start_offset"]:row["end_offset"]], receipt["source"]) != opinion:
        raise ValueError("Window witness could not be verified against the planned extraction.")


def branch_witness_index(windows):
    """Keep each distinct operative anchor even when its printed context is shared."""
    indexed = {}
    for row in windows:
        if row["status"] != "read":
            continue
        for witness in row["receipt"]["reading"]["witnesses"]:
            start, end = witness["start_offset"], witness["end_offset"]
            a, b = witness.get("operative_offsets", (start, end))
            if type(a) is not int or type(b) is not int or not start <= a < b <= end:
                raise ValueError("An operative anchor falls outside its source quotation.")
            key = start, end, witness["direction"], a, b
            item = indexed.setdefault(key, {**witness, "window_ids": []})
            if row["window_id"] not in item["window_ids"]:
                item["window_ids"].append(row["window_id"])
    # For a half-open interval [a,b), compare all opposing anchors starting before b.
    for direction in ("EXPLICIT", "CONTRARY"):
        other = sorted((a, b) for _, _, side, a, b in indexed if side != direction)
        starts = [a for a, _ in other]
        ends = list(accumulate((b for _, b in other), max))
        for (_, _, side, a, b), item in indexed.items():
            if side == direction:
                pos = bisect_left(starts, b)
                item["opposing_operation_overlap"] = bool(pos and ends[pos - 1] > a)
    return [indexed[key] for key in sorted(indexed)]


def witness_index(windows):
    if any(row.get("receipt", {}).get("method", {}).get("reading_protocol") == scope.branches.PROTOCOL
           for row in windows if row["status"] == "read"):
        return branch_witness_index(windows)
    indexed = {}
    directions = {}
    context_ids = {row["window_id"] for row in windows if row.get("boundary_context")}
    for row in windows:
        if row["status"] != "read":
            continue
        for witness in row["receipt"]["reading"]["witnesses"]:
            position = (witness["start_offset"], witness["end_offset"])
            direction = witness["direction"]
            key = (*position, direction)
            if key not in indexed:
                indexed[key] = {**witness, "window_ids": []}
            indexed[key]["window_ids"].append(row["window_id"])
            directions.setdefault(position, set()).add(direction)
    for (start, end, _), entry in indexed.items():
        entry["opposing_reading_at_same_span"] = len(directions[(start, end)]) > 1
    # The full reading stays in its receipt. A shorter quotation from a context
    # window adds no separate witness when a primary window already quotes it.
    furthest_primary_end = {}
    kept = []
    for key in sorted(indexed, key=lambda k: (k[0], -k[1], k[2])):
        _, end, direction = key
        entry = indexed[key]
        previous_end = furthest_primary_end.get(direction, -1)
        if not context_ids.issuperset(entry["window_ids"]):
            furthest_primary_end[direction] = max(previous_end, end)
        elif end <= previous_end and not entry["opposing_reading_at_same_span"]:
            continue
        kept.append(key)
    return [indexed[key] for key in sorted(kept)]


def unread_ranges(windows, offsets):
    """Unique extracted ranges outside every completed reading, accounting for overlap."""
    result = []
    end_read = 0
    for row in sorted(windows, key=lambda r: r["start_offset"]):
        if row["status"] != "read":
            continue
        if row["start_offset"] > end_read:
            result.append((end_read, row["start_offset"]))
        end_read = max(end_read, row["end_offset"])
    if end_read < offsets[-1]:
        result.append((end_read, offsets[-1]))
    return [{"start_line": bisect_right(offsets, start), "end_line": bisect_left(offsets, end),
             "start_offset": start, "end_offset": end} for start, end in result]


def verify_request(receipt, row, text, source, method, *, path=None):
    if method.get("reading_protocol") in scope.READERS:
        scope.verify(receipt, path, row, method)
        return
    verify_receipt(receipt, row, text, source, method)
    protocol = receipt["method"].get("reading_protocol", reader.ORIGINAL_PROTOCOL)
    if protocol != method["reading_protocol"]:
        raise IdentityError("Window reading profile differs from this scan.")
    passage = text[row["start_offset"]:row["end_offset"]]
    if receipt["method"]["request_sha256"] != reader.expected_request_sha256(method, method["component_id"], passage, protocol):
        raise IdentityError("Window request differs from this passage, component or model.")


def previous_readings(path, original, source, method):
    # The offline review command validates the previous coverage, plan, method identity and every receipt.
    from scripts.laif_review_local_scan import verify

    raw = path.read_bytes()
    previous = json.loads(raw)
    verify(previous, original)
    if previous["integrity_errors"] or previous["source"] != source:
        raise ValueError("The previous scan has an unverified or different source.")
    old_method = previous["method"]
    if method.get("long_line_policy") != old_method.get("long_line_policy"):
        raise ValueError("Previous scan used a different long-line method. Use the same reading settings.")
    # A previous scanner wrapper may differ. Its actual windows and individual
    # model requests must still match this reader, its pinned weights and rubric.
    for key, expected in method.items():
        if key in {"max_windows", "scanner_sha256"}:
            continue
        actual = (old_method.get(key, reader.ORIGINAL_PROTOCOL) if key == "reading_protocol" else old_method.get(key))
        if actual != expected:
            raise ValueError(f"Previous scan has a different {key}. Use the same reading settings.")
    return ({w["window_id"]: w["receipt"] for w in previous["windows"] if w["status"] == "read"},
            reader.sha(raw))


def scan(path, component, model, port=None, window_bytes=reader.MAX_SOURCE_BYTES,
         max_windows=None, gpu_layers=None, protocol=reader.ORIGINAL_PROTOCOL, *,
         checkpoint=None, resume_from=None, progress=None, backend=None, split_long_lines=False, refine_from=None,
         long_line_policy=None):
    path = Path(path).expanduser().resolve()
    if path.suffix.lower() not in BUILTIN_EXTENSIONS:
        raise ValueError("Supply a UTF-8 .txt, .md or .markdown file.")
    if protocol not in READING_PROFILES.values():
        raise ValueError("Unknown reading profile.")
    if component not in reader.COMPONENTS:
        raise ValueError("Unknown LAIF component.")
    if backend is None and port is None:
        from scripts.laif_model_backend import DEFAULT_BASE_URL, LocalServerBackend
        if gpu_layers is not None:
            raise ValueError("Configure GPU layers on llama-server when using the default local backend.")
        options = {k: v for k, v in reader.OPTIONS.items() if k != "num_predict"}
        backend = LocalServerBackend(DEFAULT_BASE_URL, model, options=options)
    if protocol in scope.READERS and (backend is None or backend.kind != "local-server"):
        raise ValueError("Checked scope requires a local llama-server backend.")
    if backend is not None:
        identity = backend.identity()
        if protocol in scope.READERS:
            scope.validate_identity(identity)
        model = identity["model"]
    if not model.strip() or model.lower().endswith(("-cloud", ":cloud")):
        raise ValueError("An exact installed local model tag is required.")
    if (port is not None and not 1 <= port <= 65535) or gpu_layers is not None and not 0 <= gpu_layers <= 999:
        raise ValueError("Port must be 1–65535 and GPU layers must be 0–999.")
    if not 1 <= window_bytes <= reader.MAX_SOURCE_BYTES or max_windows is not None and max_windows < 1:
        raise ValueError(f"Use 1–{reader.MAX_SOURCE_BYTES} window bytes and a positive optional window count.")

    options = dict(reader.OPTIONS)
    if gpu_layers is not None:
        options["num_gpu"] = gpu_layers
    method = {"runtime": "Ollama", "model": model, "model_digest": None, "version": None,
              "component_id": component, "component": reader.COMPONENTS[component][1], "options": options,
              "broader_question": reader.ASSESSMENT_CRITERIA[reader.COMPONENTS[component][0]]["question"],
              "reading_protocol": protocol, "window_bytes": window_bytes, "max_windows": max_windows, "max_overlap_lines": 1,
              "script_sha256": sha256_file(Path(reader.__file__)),
              "scanner_sha256": sha256_file(Path(__file__))}
    if protocol in scope.READERS:
        method["scope_profile_sha256"] = scope.fingerprint(protocol)
    else:
        method.update(system_prompt_sha256=reader.sha(reader.instruction_for(protocol).encode()),
                      answer_schema_sha256=reader.sha(reader.encoded(reader.SCHEMA)))
    if backend is not None:
        method.update(_backend_method(backend))
    long_line_policy = long_line_policy or (CHARACTER_RANGES if split_long_lines else None)
    if long_line_policy:
        method["long_line_policy"] = long_line_policy
    if long_line_policy == BOUNDARY_CONTEXT:
        del method["max_overlap_lines"]
    source = {"source_file": path.name, "source_sha256": sha256_file(path), "source_bytes": path.stat().st_size,
              "extracted_text_sha256": None, "extractor": "builtin",
              "coordinates": "One-based inclusive extracted lines, zero-based Unicode code points, exclusive end offset."}
    report = {"schema": SCHEMA, "component_id": component, "component": method["component"],
              "source": source, "method": method, "windows": [], "witness_index": [], "limits": LIMITS,
              "integrity_errors": []}
    try:
        text, source_hash = reader.read_source(path)
    except READ_ERRORS as exc:
        report.update(status="SOURCE_WITHHELD", reason=str(exc),
                      coverage={"all_windows_read": False, "windows_planned": 0,
                                "unread_source_bytes": source["source_bytes"]})
        report["method_id"] = reader.sha(reader.encoded(method))
        return report
    if source_hash != source["source_sha256"]:
        raise IdentityError("Source bytes changed before window planning. Retry with a stable file.")
    windows, offsets = plan_windows(text, window_bytes, long_line_policy=long_line_policy)
    source.update(extracted_text_sha256=reader.sha(text.encode()), extracted_lines=len(offsets) - 1,
                  extracted_code_points=len(text))
    if refine_from is not None:
        from scripts.laif_review_local_scan import verify
        parent_bytes = Path(refine_from).read_bytes()
        parent = json.loads(parent_bytes)
        verify(parent, path)
        ids = refinement_ids(parent)
        if (not ids or parent["source"] != source or parent["method"]["window_bytes"] != window_bytes
                or parent["method"].get("long_line_policy") != method.get("long_line_policy")):
            raise ValueError("No matching evidence failures can be refined from the supplied scan.")
        method["refined_windows"] = ids
        method["refinement_parent_sha256"] = reader.sha(parent_bytes)
        earlier = refinement_steps(parent["method"])
        if earlier:
            method["earlier_refinements"] = earlier
        for step in [*earlier, ids]:
            windows = refine_windows(text, offsets, windows, step)
    report["windows"] = windows
    attempted = 0
    blocked = None
    pinned = None
    if any(row["status"] == "pending" for row in windows):
        try:
            pinned = _pinned(backend) if backend is not None else runtime_identity(port, model)
            method.update(pinned)
        except READ_ERRORS as exc:
            blocked = f"Could not identify the requested local model and runtime: {exc}"
    previous = {}
    recovery = {"checkpoint_windows": [], "previous_scan_windows": [], "new_model_windows": []}
    if pinned is not None:
        if refine_from is not None:
            for field in ("model", "model_digest", "version", "runtime", "options", "reading_protocol",
                          "component_id", "system_prompt_sha256", "answer_schema_sha256", "script_sha256", "scope_profile_sha256",
                          "context_length", "chat_template_sha256", "worker_flags_sha256"):
                if parent["method"].get(field) != method.get(field):
                    raise IdentityError(f"Refinement differs from the original {field}.")
            kept = {(r["start_offset"], r["end_offset"]): r["receipt"] for r in parent["windows"] if r["status"] == "read"}
            previous = {r["window_id"]: kept[(r["start_offset"], r["end_offset"])] for r in windows
                        if (r["start_offset"], r["end_offset"]) in kept}
            recovery["previous_scan_sha256"] = method["refinement_parent_sha256"]
        if resume_from is not None:
            previous, recovery["previous_scan_sha256"] = previous_readings(Path(resume_from), path, source, method)
        if checkpoint is not None:
            checkpoint.bind(source, method)
    recovering = checkpoint is not None or resume_from is not None or refine_from is not None
    for row in windows:
        if row["status"] == "withheld":
            continue
        if blocked is not None:
            row.update(status="blocked", reason=blocked)
            continue
        if max_windows is not None and attempted >= max_windows:
            row.update(status="deferred", reason="The requested maximum number of model windows was reached.")
            continue
        attempted += 1
        number = row["window_id"]
        def check(candidate):
            verify_request(candidate, row, text, source, method, path=path)

        receipt = checkpoint.get(number, check) if checkpoint is not None else None
        if receipt is not None:
            recovery["checkpoint_windows"].append(number)
        elif number in previous:
            receipt = previous[number]
            check(receipt)
            if checkpoint is not None:
                checkpoint.put(number, receipt)
            recovery["previous_scan_windows"].append(number)
        if receipt is not None:
            row.update(status="read", receipt=receipt)
            if progress:
                progress(row, len(windows), "reused verified reading")
            continue
        if recovering:
            recovery["new_model_windows"].append(number)
        if progress:
            progress(row, len(windows), "reading")
        try:
            extra = {"span": (row["start_offset"], row["end_offset"])} if row.get("selection") else {}
            if protocol in scope.READERS:
                receipt = scope.read(path, component, row, backend, protocol)
            elif backend is not None:
                receipt = reader.assess_with_backend(path, component, backend, row["start_line"], row["end_line"], protocol, **extra)
            else:
                receipt = reader.assess(path, component, model, port, row["start_line"], row["end_line"], gpu_layers, protocol, **extra)
            check(receipt)
            row.update(status="read", receipt=receipt)
        except IdentityError as exc:
            blocked = str(exc)
            report["integrity_errors"].append(blocked)
            row.update(status="identity_mismatch", reason=blocked)
        except READ_ERRORS as exc:
            row.update(status="failed", reason=f"{type(exc).__name__}: {exc}")
        if row["status"] == "read" and checkpoint is not None:
            checkpoint.put(number, receipt)
        if progress:
            progress(row, len(windows), row["status"])

    if recovering:
        recovery["damaged_checkpoint_windows"] = list(checkpoint.repairs) if checkpoint is not None else []
        report["processing_history"] = recovery
    try:
        if sha256_file(path) != source_hash:
            raise IdentityError("Original source bytes changed during the scan.")
        if sha256_file(Path(reader.__file__)) != method["script_sha256"] or sha256_file(Path(__file__)) != method["scanner_sha256"]:
            raise IdentityError("Reader or scanner code changed during the scan.")
        if protocol in scope.READERS and scope.fingerprint(protocol) != method["scope_profile_sha256"]:
            raise IdentityError("The checked-scope reader changed during the scan.")
        if pinned is not None and (_pinned(backend) if backend is not None else runtime_identity(port, model)) != pinned:
            raise IdentityError("Installed model digest or runtime version changed during the scan.")
    except READ_ERRORS as exc:
        report["integrity_errors"].append(str(exc))

    counts = Counter(row["status"] for row in windows)
    labels = Counter(row["receipt"]["reading"]["label"] for row in windows if row["status"] == "read")
    complete = bool(windows) and counts["read"] == len(windows) and not report["integrity_errors"]
    report["coverage"] = {"windows_planned": len(windows), "model_windows_attempted": attempted,
                          "window_status_counts": dict(counts), "accepted_window_opinion_counts": dict(labels),
                          "all_windows_read": complete,
                          "ranges_without_completed_reading": unread_ranges(windows, offsets)}
    if report["integrity_errors"]:
        report["status"] = "IDENTITY_UNVERIFIED"
    else:
        report["status"] = "PROVISIONAL_REVIEW_REQUIRED" if complete else "INCOMPLETE_REVIEW_REQUIRED"
        report["witness_index"] = witness_index(windows)
    report["method_id"] = reader.sha(reader.encoded(method))
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Original UTF-8 .txt, .md or .markdown file")
    parser.add_argument("--component", choices=sorted(reader.COMPONENTS), required=True)
    parser.add_argument("--output", type=Path, required=True, help="New JSON file in an existing directory")
    parser.add_argument("--window-bytes", type=int, default=reader.MAX_SOURCE_BYTES,
                        help=f"Maximum UTF-8 bytes per window, default {reader.MAX_SOURCE_BYTES}")
    parser.add_argument("--max-windows", type=int, help="Optional cap on attempted model windows; all deferred ranges are listed")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--split-long-lines", dest="split_long_lines", action="store_true",
                      help="Read overlapping exact source ranges (default for a new scan)")
    mode.add_argument("--whole-lines", dest="split_long_lines", action="store_false",
                      help="Use the original complete-line window plan")
    parser.set_defaults(split_long_lines=None)
    parser.add_argument("--checkpoint", type=Path,
                        help="Save and reuse completed windows in this local SQLite file")
    parser.add_argument("--resume-from", type=Path,
                        help="Reuse verified completed windows from an earlier JSON scan of this source")
    parser.add_argument("--progress", action="store_true", help="Print window progress on standard error")
    parser.add_argument("--reading-profile", choices=READING_PROFILES, default="standard",
                        help="Select the documentary reading used across all windows")
    parser.add_argument("--gpu-layers", type=int)
    from scripts import laif_model_backend
    laif_model_backend.add_arguments(parser)
    args = parser.parse_args(argv)
    try:
        laif_model_backend.resolve_backend_arguments(args)
        protocol = READING_PROFILES[args.reading_profile]
        if protocol in scope.READERS and (args.backend != "server" or args.records is not None):
            raise ValueError("Checked scope uses llama-server and stores sealed responses in each scan window. Omit --records.")
        if os.path.lexists(args.output):
            raise FileExistsError("Output already exists. Choose a new evidence filename.")
        if not args.output.parent.is_dir():
            raise ValueError("The output directory must already exist.")
        if args.resume_from is not None and not args.resume_from.is_file():
            raise ValueError("The previous scan must be an existing JSON file.")
        if args.checkpoint is not None:
            reserved = [Path(str(args.checkpoint) + ext).resolve() for ext in ("", "-journal", "-wal", "-shm")]
            for other in (args.source, args.output, args.resume_from):
                if other is not None and any(p == other.resolve() or
                        (p.exists() and other.exists() and p.samefile(other)) for p in reserved):
                    raise ValueError("The checkpoint and its SQLite sidecars must be distinct from "
                                     "the source, output and previous scan.")

        def show(row, total, message):
            print(f"Window {row['window_id']}/{total}, lines {row['start_line']}-{row['end_line']} | {message}",
                  file=sys.stderr, flush=True)

        progress = show if args.progress or args.checkpoint or sys.stderr.isatty() else None
        backend = None
        if args.backend != "ollama" or args.records or args.local_effort:
            options = laif_model_backend.generation_options(reader.OPTIONS, args.gpu_layers)
            backend = laif_model_backend.from_arguments(args, args.model, options, args.port)
        with open_checkpoint(args.checkpoint) as checkpoint:
            policy = default_long_line_policy(protocol)
            if args.split_long_lines is False:
                policy = None
            elif args.split_long_lines is None and args.resume_from:
                policy = json.loads(args.resume_from.read_bytes())["method"].get("long_line_policy")
            elif args.split_long_lines is None and checkpoint:
                policy = checkpoint.saved_long_line_policy(default=policy)
            report = scan(args.source, args.component, args.model, args.port, args.window_bytes,
                          args.max_windows, args.gpu_layers, protocol,
                          checkpoint=checkpoint, resume_from=args.resume_from, progress=progress, backend=backend,
                          long_line_policy=policy)
            reader.write_new(args.output, json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n")
        print(f"{report['status']} | {report['coverage']['windows_planned']} planned windows | {args.output}")
        if "processing_history" in report:
            history = report["processing_history"]
            reused = len(history["checkpoint_windows"]) + len(history["previous_scan_windows"])
            print(f"Reused {reused} verified windows; requested {len(history['new_model_windows'])} model readings "
                  f"this run. Damaged checkpoint entries retained for inspection: {len(history['damaged_checkpoint_windows'])}.",
                  file=sys.stderr)
        return 0 if report["coverage"]["all_windows_read"] else 1
    except READ_ERRORS as exc:
        parser.exit(2, f"Cannot create local scan: {exc}\n")


if __name__ == "__main__":
    sys.exit(main())
