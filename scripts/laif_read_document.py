"""Run and replay an evidence-first reading of every extracted passage in a document."""
from __future__ import annotations

import argparse
from bisect import bisect_right
import json
from pathlib import Path
import re
import sys

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts import laif_local_read as reader
from scripts import laif_model_backend as mb
from scripts.laif_llm_session import ReadingFailure
from scripts import laif_scan_local_readings as scanner
from scripts.laif_pdf_reading_coverage import unread_pages
from scripts.laif_prepare_reading_source import render, locations
from scripts.laif_reading_structure import source, structure
from scripts.laif_review_local_scan import verify
from scripts.laif_scan_checkpoint import open_checkpoint

SCHEMA = "laif.document-reading-plan.v1"
ARCHIVE_NAME = re.compile(r"attempt-[0-9]{6}\.json")


def discover(original, components, window_bytes, *, split_long_lines=False, protocol=None, long_line_policy=None):
    text, manifest = source(original)
    windows, _ = scanner.plan_windows(text, window_bytes, split_long_lines=split_long_lines,
                                      long_line_policy=long_line_policy)
    inventory = {
        "original_sha256": manifest["source_sha256"],
        "extracted_text_sha256": manifest["extracted_text_sha256"],
        "extractor": manifest["backend"],
        "requested_components": list(components),
        "windows": len(windows),
        "readable_windows": sum(w["status"] == "pending" for w in windows),
        "model_calls_if_all_readable_windows_attempted": len(components) * sum(w["status"] == "pending" for w in windows),
        "original_units_without_text": [u["location"] for u in manifest["units"] if u["start"] is None],
        "extraction_limitations": manifest["limitations"],
    }
    if protocol in scanner.scope.READERS:
        inventory["planned_window_readings"] = inventory.pop("model_calls_if_all_readable_windows_attempted")
        inventory["calls_per_window_may_vary"] = True
    if long_line_policy == scanner.BOUNDARY_CONTEXT and (unavailable := unread_pages(original, manifest)):
        inventory["unavailable_original_pages"] = unavailable
    return text, manifest, inventory


def select(ids):
    return [component for component in reader.COMPONENTS if not ids or component in ids]


def bind(original, folder, components, window_bytes, config=None):
    text, manifest, inventory = discover(
        original, components, window_bytes, protocol=(config or {}).get("protocol"),
        long_line_policy=(config or {}).get("long_line_policy"))
    # For native and plain-text inputs the scanner receives the same
    # frozen UTF-8 representation against which locations were mapped.
    located_text = folder / "source.txt"
    plan_file = folder / "plan.json"
    plan = {"schema": SCHEMA, "window_bytes": window_bytes, "config": config,
            "source_map": manifest, "inventory": inventory}
    frozen = render(plan)
    body = text.encode()
    if not folder.exists() and config is not None:
        folder.mkdir(parents=True, exist_ok=False)
        reader.write_new(located_text, text)
        reader.write_new(plan_file, frozen.decode())
    if plan_file.read_bytes() != frozen or located_text.read_bytes() != body:
        raise ValueError("Original, extraction, reader settings or requested scope differs from the saved plan. Use a new folder.")
    return plan, located_text


def latest(folder, component):
    archive = folder / component
    if not archive.is_dir():
        return None, archive / "attempt-000001.json"
    files = sorted(p for p in archive.iterdir() if ARCHIVE_NAME.fullmatch(p.name))
    if not files:
        return None, archive / "attempt-000001.json"
    count = int(files[-1].stem.split("-")[1])
    if count == 999999:
        raise ValueError("Attempt archive limit reached.")
    return files[-1], archive / f"attempt-{count + 1:06d}.json"


def read_verified(raw, path, plan, component, previous_file=None):
    receipt = json.loads(raw)
    verify(receipt, path)
    method = receipt["method"]
    config = plan["config"]
    if method.get("scope_profile_sha256") != config.get("scope_profile_sha256"):
        raise ValueError("The receipt uses another checked-scope reader.")
    if method.get("long_line_policy") != config.get("long_line_policy"):
        raise ValueError("The receipt belongs to a different long-line plan.")
    expected = {"model": config["model"], "reading_protocol": config["protocol"],
                "window_bytes": plan["window_bytes"], "options": config["options"], "max_windows": None}
    if receipt["component_id"] != component or any(method[key] != value for key, value in expected.items()):
        raise ValueError("The receipt belongs to a different component, plan or reader configuration.")
    # A pre-runtime refusal has no model identity and cannot contribute evidence.
    identity = {key: method[key] for key in config["runtime"]}
    unread = all(row["status"] in ("withheld", "blocked") for row in receipt["windows"])
    preflight_only = unread and not receipt["witness_index"] and all(
        value is None or value == config["runtime"][key] for key, value in identity.items())
    if identity != config["runtime"] and not preflight_only:
        raise ValueError("The receipt uses another model digest or runtime version.")
    if receipt["source"]["source_sha256"] != plan["inventory"]["extracted_text_sha256"]:
        raise ValueError("The receipt belongs to different reading text.")
    if "refined_windows" in method:
        if previous_file is None:
            raise ValueError("The refined reading requires the archived original attempt.")
        original = previous_file.read_bytes()
        if reader.sha(original) != method["refinement_parent_sha256"]:
            raise ValueError("The archived original attempt changed.")
        parent = read_verified(original, path, plan, component, archived_parent(previous_file, original))
        if (scanner.refinement_ids(parent) != method["refined_windows"] or
                method.get("earlier_refinements", []) != scanner.refinement_steps(parent["method"])):
            raise ValueError("The refined windows differ from the original evidence failures.")
        accepted = {(r["start_offset"], r["end_offset"]): r["receipt"] for r in parent["windows"] if r["status"] == "read"}
        history = receipt["processing_history"]
        from_parent = history["previous_scan_windows"]
        cached = history["checkpoint_windows"]
        requested = history["new_model_windows"]
        recorded = from_parent + cached + requested
        attempted = [r["window_id"] for r in receipt["windows"] if r["status"] in ("read", "failed", "identity_mismatch")]
        if any(type(n) is not int for n in recorded) or sorted(recorded) != attempted:
            raise ValueError("The recovery history differs from the attempted source ranges.")
        prior_ids = set(from_parent)
        reused_ids = prior_ids | set(cached)
        for row in receipt["windows"]:
            prior = accepted.get((row["start_offset"], row["end_offset"]))
            if prior is not None and row.get("receipt") != prior:
                raise ValueError("A previously verified reading was replaced during recovery.")
            if ((row["window_id"] in prior_ids and prior is None)
                    or (row["window_id"] in reused_ids and row["status"] != "read")):
                raise ValueError("The recovery history records an unverified reading as reused.")
    return receipt


def archived_parent(path, raw):
    digest = json.loads(raw)["method"].get("refinement_parent_sha256")
    if digest is None:
        return None
    # A later retry can still use the original, even after partial refined attempts.
    for number in range(int(path.stem.split("-")[1]) - 1, 0, -1):
        candidate = path.with_name(f"attempt-{number:06d}.json")
        if reader.sha(candidate.read_bytes()) == digest:
            return candidate
    raise ValueError("The archived original attempt changed.")


def run(original, folder, components, model, port, window_bytes, gpu_layers, protocol, *,
        split_long_lines=False, recover_invalid=False, backend=None, long_line_policy=None):
    if not model.strip() or model.lower().endswith(("-cloud", ":cloud")):
        raise ValueError("Choose an installed local model tag.")
    if (port is not None and not 1 <= port <= 65535) or gpu_layers is not None and not 0 <= gpu_layers <= 999:
        raise ValueError("Port must be 1–65535 and GPU layers must be 0–999.")
    options = dict(reader.OPTIONS)
    if gpu_layers is not None:
        options["num_gpu"] = gpu_layers
    if backend is None and port is None:
        if gpu_layers is not None:
            raise ValueError("Configure GPU layers on llama-server when using the default local backend.")
        backend = mb.LocalServerBackend(mb.DEFAULT_BASE_URL, model,
                                        options={k: v for k, v in options.items() if k != "num_predict"})
    if backend is None:
        runtime = scanner.runtime_identity(port, model)
    else:
        identity = backend.identity()
        model = identity["model"]
        runtime = {k: identity.get(k) for k in ("model_digest", "version", "backend", "runtime", "identity_basis", "location")}
        runtime.update(reader.runtime_settings(identity))
        options = identity["options"]
    if protocol in scanner.scope.READERS:
        if backend is None or backend.kind != "local-server":
            raise ValueError("Checked scope requires a local llama-server backend.")
        scanner.scope.validate_identity(identity)
    config = {"model": model, "runtime": runtime, "options": options, "protocol": protocol}
    if protocol in scanner.scope.READERS:
        config["scope_profile_sha256"] = scanner.scope.fingerprint(protocol)
    long_line_policy = long_line_policy or (scanner.CHARACTER_RANGES if split_long_lines else None)
    if long_line_policy:
        config["long_line_policy"] = long_line_policy
    plan, path = bind(original, folder, components, window_bytes, config)
    for index, component in enumerate(components, 1):
        previous_file, next_file = latest(folder, component)
        previous = parent_file = None
        if previous_file:
            raw = previous_file.read_bytes()
            parent_file = archived_parent(previous_file, raw)
            previous = read_verified(raw, path, plan, component, parent_file)
        if previous and previous["coverage"]["all_windows_read"]:
            continue
        print(f"Reading {component} ({index}/{len(components)})", file=sys.stderr, flush=True)
        next_file.parent.mkdir(exist_ok=True)
        if recover_invalid and previous and scanner.refinement_ids(previous):
            parent_file = previous_file
        while True:
            checkpoint_name = f"refined-{parent_file.stem}.sqlite" if parent_file else "progress.sqlite"
            with open_checkpoint(next_file.parent / checkpoint_name) as checkpoint:
                receipt = scanner.scan(path, component, model, port, window_bytes,
                                       gpu_layers=gpu_layers, protocol=protocol, checkpoint=checkpoint,
                                       long_line_policy=long_line_policy, refine_from=parent_file, backend=backend)
            raw = render(receipt)
            read_verified(raw, path, plan, component, parent_file)
            reader.write_new(next_file, raw.decode())
            if not recover_invalid or not scanner.refinement_ids(receipt):
                break
            parent_file, next_file = latest(folder, component)
        if not receipt["coverage"]["all_windows_read"]:
            print(f"{component}: {receipt['status']}. See the receipt for unread passages.", file=sys.stderr, flush=True)
        if receipt["integrity_errors"]:
            raise ValueError("The reader detected an identity error. See the saved attempt.")
        if backend is None and receipt["method"]["model_digest"] is None and plan["inventory"]["readable_windows"]:
            raise ValueError("The local reader could not be reached. Rerun with the same model when available.")
    result = replay(original, folder)
    raw = render(result)
    summary = folder / ("reading-" + reader.sha(raw) + ".json")
    if not summary.exists():
        reader.write_new(summary, raw.decode())
    elif summary.read_bytes() != raw:
        raise ValueError("The existing reading summary does not match the replay.")
    return result


def context_lookup(text, units):
    nodes = structure(text, units)
    starts = [node["start"] for node in nodes]
    by_offset = {node["start"]: node for node in nodes}

    def lookup(start):
        index = bisect_right(starts, start) - 1
        if index < 0 or start >= nodes[index]["end"]:
            return []
        node = nodes[index]
        enclosing = []
        while node["parent"] is not None:
            node = by_offset[node["parent"]]
            enclosing.append({key: node[key] for key in ("kind", "text", "location", "start", "end")})
        return enclosing[::-1]

    return lookup


def location_lookup(original, manifest, text):
    """Map normalized text back to line numbers, retaining leading blank lines in the original."""
    if manifest["backend"] != "builtin":
        return lambda a, b: locations(manifest, a, b)
    raw = original.read_bytes()
    contents = raw.decode("utf-8").replace("\r\n", "\n").replace("\r", "\n")
    if reader.sha(raw) != manifest["source_sha256"] or contents.strip() != text:
        raise ValueError("The original text changed during location mapping.")
    first = contents[:len(contents) - len(contents.lstrip())].count("\n") + 1
    starts = [0] + [i + 1 for i, c in enumerate(text) if c == "\n"]

    def locate(a, b):
        if not 0 <= a < b <= len(text):
            raise ValueError("Quotation outside the mapped source.")
        start = first + bisect_right(starts, a) - 1
        end = first + bisect_right(starts, b - 1) - 1
        return [f"Line {start}" if start == end else f"Lines {start}–{end}"]

    return locate


def replay(original, folder):
    saved = json.loads((folder / "plan.json").read_bytes())
    if saved["schema"] != SCHEMA:
        raise ValueError("Unknown document reading plan.")
    requested = saved["inventory"]["requested_components"]
    if requested != select(requested):
        raise ValueError("The plan has unknown, duplicate or unordered components.")
    plan, path = bind(original, folder, requested, saved["window_bytes"], saved["config"])
    if plan["config"] is None:
        raise ValueError("A stored run needs a pinned model configuration.")
    units = plan["source_map"]["units"]
    unavailable_pages = plan["inventory"].get("unavailable_original_pages", [])
    text = path.read_text(encoding="utf-8")
    enclosing = context_lookup(text, units)
    locate = location_lookup(original, plan["source_map"], text)
    rows = []
    for component in reader.COMPONENTS:
        row = {"component_id": component, "question": reader.COMPONENTS[component][1]}
        rows.append(row)
        if component not in requested:
            row.update(status="NOT_REQUESTED")
            continue
        record_path, _ = latest(folder, component)
        if record_path is None:
            row.update(status="NOT_RUN")
            continue
        raw = record_path.read_bytes()
        parent_file = archived_parent(record_path, raw)
        record = read_verified(raw, path, plan, component, parent_file)
        quotes = record["witness_index"]
        outcomes = record["coverage"].get("accepted_window_opinion_counts", {})
        row.update(status=record["status"], witness_count=len(quotes), window_opinion_counts=outcomes,
                   windows=record["coverage"], receipt=record_path.relative_to(folder).as_posix(),
                   receipt_sha256=reader.sha(raw))
        if unavailable_pages:
            row.update(status="INCOMPLETE_REVIEW_REQUIRED", unavailable_original_pages=unavailable_pages)
        if "refined_windows" in record["method"]:
            history = record["processing_history"]
            row["evidence_recovery"] = {"original_receipt": parent_file.relative_to(folder).as_posix(),
                                        "original_sha256": record["method"]["refinement_parent_sha256"],
                                        "refined_windows": record["method"]["refined_windows"],
                                        "reused_windows": sorted(history["previous_scan_windows"] + history["checkpoint_windows"])}
            if record["method"].get("earlier_refinements"):
                first = archived_parent(parent_file, parent_file.read_bytes())
                row["evidence_recovery"]["initial_receipt"] = first.relative_to(folder).as_posix()
                row["evidence_recovery"]["initial_sha256"] = reader.sha(first.read_bytes())
        row["passages"] = [
            {**quote, "original_locations": locate(quote["start_offset"], quote["end_offset"]),
             "enclosing_source": enclosing(quote["start_offset"])}
            for quote in quotes
        ]
        dependencies, governing = {}, {}
        for window in record["windows"]:
            if window["status"] != "read":
                continue
            receipt = window["receipt"]
            for gap in receipt.get("effect_discovery", {}).get("unresolved_references", []):
                start, end = gap["start"], gap["end"]
                dependencies[start, end, gap["reason"]] = {**gap, "original_locations": locate(start, end)}
            for clause in receipt.get("reading", {}).get("supporting_context", []):
                start, end = clause["start_offset"], clause["end_offset"]
                operation = tuple(clause["supports_operation"])
                governing[start, end, operation, clause["direction"]] = {
                    **clause, "original_locations": locate(start, end),
                }
        if dependencies:
            row["unresolved_source_references"] = [dependencies[key] for key in sorted(dependencies)]
        if governing:
            row["governing_evidence"] = [governing[key] for key in sorted(governing)]
    # “Read” measures coverage only. Silence and unresolved interpretations
    # remain distinct from an express exclusion supported by a quotation.
    completed = sum(row["status"] == "PROVISIONAL_REVIEW_REQUIRED" for row in rows)
    return {"schema": "laif.document-reading.v1", "plan_sha256": reader.sha(render(plan)),
            "inventory": plan["inventory"], "reader": plan["config"], "requested_components_completed": completed,
            "status": ("REQUESTED_SCOPE_READ" if completed == len(requested) else "INCOMPLETE_READING"),
            "components": rows,
            "meaning": "Verified locations support checking the proposed passage readings. Check each claim in context. "
                       "No document-wide finding of absence, certification or compliance is issued."}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    for name in ("plan", "run", "replay"):
        sub = actions.add_parser(name)
        sub.add_argument("original", type=Path, help="Original TXT, Markdown, DOCX or text-bearing PDF")
        if name != "replay":
            sub.add_argument("--component", action="append", choices=reader.COMPONENTS,
                             help="Read selected components; omit to read all")
            sub.add_argument("--window-bytes", type=int, default=reader.MAX_SOURCE_BYTES)
            sub.add_argument("--reading-profile", choices=scanner.READING_PROFILES, default="standard")
        if name != "plan":
            sub.add_argument("folder", type=Path, help="New or matching local reading folder")
        if name == "run":
            mb.add_arguments(sub, local_only=True)
            sub.add_argument("--gpu-layers", type=int)
    for action in ("consult", "consult-replay"):
        sub = actions.add_parser(action, help="Read and challenge a document-level interpretation")
        sub.add_argument("original", type=Path)
        sub.add_argument("folder", type=Path, help="Local evidence folder for these model readings")
        sub.add_argument("--json", action="store_true", help="Print the machine-readable review")
        sub.add_argument("--report-dir", type=Path,
                         help="Save the reading and exact extracted text in a new directory")
        if action == "consult":
            mb.add_arguments(sub, local_only=True)
            sub.add_argument("--gpu-layers", type=int)
            sub.add_argument("--component", action="append", choices=reader.COMPONENTS)
            sub.add_argument("--method", choices=("evidence-audit", "evidence-audit-v2", "evidence-audit-v3",
                                                "claim-scope", "claim-source-force", "claim-source-only",
                                                "mechanism-check", "mechanism-bounded", "linked-evidence",
                                                "linked-evidence-verify", "linked-evidence-trigger",
                                                "linked-evidence-indexed", "linked-evidence-complete",
                                                "linked-evidence-routes", "linked-evidence-qualified",
                                                "linked-evidence-scoped", "linked-evidence-reconciled",
                                                "linked-evidence-recovery"),
                             help="Use two blind readings and check the evidence supporting a proposed finding")
            sub.add_argument("--passage-bytes", type=int, default=10500,
                             help="Source byte budget for a model request (default 10500)")
    args = parser.parse_args(argv)
    try:
        if args.action in ("consult", "consult-replay"):
            from scripts import laif_llm_review as llm
            export = {"report_dir": args.report_dir} if args.report_dir else {}
            if args.action == "consult":
                mb.resolve_backend_arguments(args)
                if args.backend == "server" or args.local_effort:
                    from scripts.laif_llm_session import OPTIONS
                    options = mb.generation_options(OPTIONS, args.gpu_layers)
                    export["backend"] = mb.from_arguments(args, args.model, options, args.port)
                result = llm.review(args.original, args.folder, args.model, args.port, args.gpu_layers,
                                    select(args.component), passage_bytes=args.passage_bytes, method=args.method,
                                    **export)
            else:
                result = llm.review(args.original, args.folder, offline=True, **export)
            if not args.json:
                sys.stdout.buffer.write(llm.display(result).encode("utf-8"))
                return int(result["status"] == "INCOMPLETE_READING")
        elif args.action == "replay":
            result = replay(args.original, args.folder)
        else:
            selected = select(args.component)
            protocol = scanner.READING_PROFILES[args.reading_profile]
            default_policy = scanner.default_long_line_policy(protocol)
            if args.action == "plan":
                _, _, result = discover(args.original, selected, args.window_bytes, protocol=protocol,
                                        long_line_policy=default_policy)
            else:
                saved_plan = args.folder / "plan.json"
                policy = (json.loads(saved_plan.read_bytes())["config"].get("long_line_policy") if saved_plan.exists()
                          else default_policy)
                mb.resolve_backend_arguments(args)
                backend = None
                if args.backend == "server" or args.local_effort:
                    options = mb.generation_options(reader.OPTIONS, args.gpu_layers)
                    backend = mb.from_arguments(args, args.model, options, args.port)
                result = run(args.original, args.folder, selected, args.model, args.port,
                             args.window_bytes, args.gpu_layers, protocol,
                             long_line_policy=policy, recover_invalid=True, backend=backend)
    except (*scanner.READ_ERRORS, IndexError, ReadingFailure) as exc:
        parser.exit(2, f"Cannot read document: {exc}\n")
    sys.stdout.buffer.write(render(result))
    return 1 if result.get("status") == "INCOMPLETE_READING" else 0


if __name__ == "__main__":
    raise SystemExit(main())
