"""Run the local passage reader over a sealed evaluation packet and score it.

One command for the PC: read every packet row with the chosen backend, write
predictions, and score them with ``laif_reader_eval`` against the packet's
sealed pass marks. With ``--records`` every model answer is sealed, so the
same predictions can be rebuilt later with ``--backend replay`` and no model.

python3 scripts/laif_reader_benchmark.py PACKET.json TEXTS.jsonl --expect-packet-sha256 HEX \
    --model TAG [--backend ollama|server|replay] [--records FILE] --predictions OUT.jsonl [--result OUT.json | --no-score]

``--no-score`` writes the predictions only, so that several readers can be run
before a sealed packet is scored once with ``laif_reader_eval.py``.
"""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts import laif_decomposed_read as decomposed
from scripts import laif_local_read as reader
from scripts import laif_sentence_read as sentences
from scripts import laif_operative_evidence as operative
from scripts import laif_clause_scope as scope
from scripts import laif_directional_evidence as directional
from scripts import laif_entailment_read as entailment
from scripts import laif_resolve_readings as resolution
from scripts import laif_scope_proof as proof
from scripts import laif_inventory_read as inventory
from scripts import laif_final_scope as final_scope
from scripts import laif_source_effects as effects
from scripts import laif_provision_cases as provision_cases
from scripts import laif_matched_provisions as matched_provisions
from scripts import laif_linked_operations as linked_operations
from scripts import laif_verified_provisions as verified_provisions
from scripts import laif_reconciled_provisions as reconciled_provisions
from scripts import laif_rule_branches as rule_branches
from scripts import laif_claim_object as claim_object
from scripts import laif_denial_check as denial
from scripts import laif_model_backend as mb
from scripts import laif_reader_eval as ev

from scripts import laif_independent_scope as audit
from scripts import laif_denial_audit as denial_audit
from scripts import laif_fact_scope as fact_scope

DIRECTIONS = {"EXPLICIT": "support", "CONTRARY": "contrary"}
PROFILES = {module.PROFILE: module.read_with_backend for module in
            (decomposed, sentences, operative, scope, directional, entailment, resolution, proof, inventory, claim_object, denial)}
PROFILES[audit.PROFILE] = audit.read_with_backend
PROFILES[denial_audit.PROFILE] = denial_audit.read_with_backend
PROFILES[denial_audit.COMBINED_PROFILE] = denial_audit.read_combined
PROFILES[fact_scope.PROFILE] = fact_scope.read_with_backend
PROFILES[fact_scope.CASE_PROFILE] = fact_scope.read_cases
PROFILES[fact_scope.ANCHORED_CASE_PROFILE] = fact_scope.read_anchored_cases
PROFILES[effects.PROFILE] = effects.read_with_backend
PROFILES[final_scope.PROFILE] = final_scope.read_with_backend
PROFILES[provision_cases.PROFILE] = provision_cases.read_with_backend
PROFILES[matched_provisions.PROFILE] = matched_provisions.read_with_backend
PROFILES[linked_operations.PROFILE] = linked_operations.read_with_backend
PROFILES[verified_provisions.PROFILE] = verified_provisions.read_with_backend
PROFILES[reconciled_provisions.PROFILE] = reconciled_provisions.read_with_backend
PROFILES[rule_branches.PROFILE] = rule_branches.read_with_backend
PROFILES["denial-discovery"] = lambda path, component, backend: denial.read_with_backend(path, component, backend, discover=True)
PROFILES["separate-denials"] = lambda path, component, backend: denial.read_with_backend(
    path, component, backend, discover=True, resolve_overlap=True)
PROFILES["operative-grounded"] = operative.read_grounded
PROFILES["checked-evidence"] = lambda path, component, backend: claim_object.read_with_backend(
    path, component, backend, bind_evidence=True)
PROFILES["clause-inventory-traced"] = lambda path, component, backend: inventory.read_with_backend(
    path, component, backend, recover_position=True)
PROFILES["source-scope-application"] = lambda path, component, backend: proof.read_with_backend(
    path, component, backend, apply_condition=True)
PROFILES["source-scope-application-traced"] = lambda path, component, backend: proof.read_with_backend(
    path, component, backend, apply_condition=True, recover_citation=True)
PROFILES["operative-visible-schema"] = lambda path, component, backend: operative.read_with_backend(
    path, component, backend, show_selection_schema=True, resolve_mixed=True)
PROFILES["source-relationships"] = operative.read_typed
PROFILES["source-relationships-v1"] = lambda path, component, backend: operative.read_with_backend(
    path, component, backend, typed=True, resolve_mixed=True)
PROFILES[operative.REVIEWED_PROFILE] = lambda path, component, backend: operative.read_with_backend(
    path, component, backend, reviewed=True)
PROFILES[operative.FUNCTION_PROFILE] = lambda path, component, backend: operative.read_with_backend(
    path, component, backend, functional=True)


def source_coordinates(text: str, digest: str):
    """Map LF-normalised, trimmed extraction boundaries back into the original packet."""
    if ev.sha(text.encode("utf-8")) == digest:
        return text, range(len(text) + 1)
    normalized = reader.normalize_text(text)
    if ev.sha(normalized.encode("utf-8")) != digest:
        raise ValueError("Receipt extraction does not match the packet text.")
    pos = len(text) - len(text.lstrip())
    boundaries = [pos]
    for char in normalized:
        pos += 2 if char == "\n" and text.startswith("\r\n", pos) else 1
        boundaries.append(pos)
    return normalized, boundaries


def to_prediction(row: dict, text: str, receipt: dict, *, include_governing_context=False) -> dict:
    reading = receipt["reading"]
    witnesses = []
    use_offsets = receipt.get("schema") in (operative.RECEIPT_SCHEMA, scope.RECEIPT_SCHEMA)
    if use_offsets:
        extracted, boundaries = source_coordinates(text, receipt["source"]["extracted_text_sha256"])
    selected = list(reading["witnesses"])
    if include_governing_context and use_offsets:
        anchors = {(w["direction"], *w.get("operative_offsets", (w["start_offset"], w["end_offset"])))
                   for w in selected}
        selected.extend({**w, "role": "governing_context"} for w in reading.get("supporting_context", [])
                        if (w["direction"], *w["supports_operation"]) in anchors)
    seen = set()
    for w in selected:
        quote = w["exact_quote"]
        if use_offsets:
            start, end = w["start_offset"], w["end_offset"]
            if not 0 <= start < end <= len(extracted) or extracted[start:end] != quote:
                raise ValueError("Selected segment offsets do not match the packet text.")
            start, end = boundaries[start], boundaries[end]
            quote = text[start:end]
        else:
            start = text.find(quote)
            # Legacy readers use unique-quote anchoring in the packet.
            if start < 0 or text.find(quote, start + 1) >= 0:
                start = -1
        citation = {"polarity": DIRECTIONS[w["direction"]], "start": start,
                    "end": start + len(quote) if start >= 0 else -1, "quote": quote}
        if include_governing_context:
            coordinates = citation["polarity"], citation["start"], citation["end"], citation["quote"]
            if coordinates in seen:
                continue
            seen.add(coordinates)
            if w.get("role") == "governing_context":
                citation["role"] = w["role"]
        witnesses.append(citation)
    return {"id": row["id"], "component": row["component"], "input_sha256": row["input_sha256"],
            "label": reading["label"], "witnesses": witnesses,
            "method": {k: receipt["method"].get(k) for k in ("runtime", "model", "model_digest", "backend", "reading_protocol")}}


def run(packet: dict, texts: dict, read_one, *, include_governing_context=False) -> list:
    predictions = []
    with tempfile.TemporaryDirectory(prefix="laif-bench-") as tmp:
        for row in packet["rows"]:
            text = texts[row["id"]]
            path = Path(tmp) / f"{row['id']}.txt"
            path.write_bytes(text.encode("utf-8"))
            try:
                receipt = read_one(path, row["component"])
                predictions.append(to_prediction(row, text, receipt, include_governing_context=include_governing_context))
            except (OSError, ValueError, KeyError, TypeError, reader.ExtractionError) as exc:
                predictions.append({"id": row["id"], "component": row["component"],
                                    "input_sha256": row["input_sha256"], "error": f"{type(exc).__name__}: {exc}"})
    return predictions


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("packet", type=Path)
    ap.add_argument("texts", type=Path)
    ap.add_argument("--expect-packet-sha256", required=True)
    ap.add_argument("--reuse-records", type=Path, action="append",
                    help="Reuse exact requests from this sealed local run and record a self-contained new run")
    ap.add_argument("--reading-profile", choices=[*reader.READING_PROFILES, *PROFILES], default="standard",
                    help="decomposed: reader v2 (separate grant and denial quotes, label derived in code); "
                         "sentences: reader v2 for small local models (two narrow questions answered with segment numbers); "
                         "operative-evidence: one call for both directions with numbered evidence; "
                         "operative-reviewed: second check of the chosen segments; "
                         "clause-scope: original clause quotations with actor, object and scope")
    ap.add_argument("--predictions", type=Path, required=True, help="New JSONL file for the predictions")
    ap.add_argument("--result", type=Path, help="New JSON file for the scored result")
    ap.add_argument("--no-score", action="store_true", help="Write predictions only; score later with laif_reader_eval.py")
    mb.add_arguments(ap)
    args = ap.parse_args(argv)
    try:
        mb.resolve_backend_arguments(args)
    except ValueError as exc:
        ap.error(str(exc))
    if args.no_score and args.result:
        ap.error("--no-score and --result cannot be combined.")
    if args.reuse_records and (not args.records or args.records.exists() or args.backend not in {"server", "ollama"}
                               or args.reading_profile not in PROFILES):
        ap.error("Reuse requires a research profile, a local backend and a new --records file.")
    raw = args.packet.read_bytes()
    if ev.sha(raw) != args.expect_packet_sha256:
        ap.exit(2, "Packet bytes differ from the sealed digest.\n")
    packet = json.loads(raw)
    texts = {r["id"]: r["text"] for r in ev.read_jsonl(args.texts)}
    ev.validate_packet(packet, texts)
    for out in (args.predictions, args.result):
        if out is not None and out.exists():
            ap.exit(2, f"{out} already exists. Choose a new file.\n")
    if args.reading_profile in PROFILES:
        profile = PROFILES[args.reading_profile]
        options = {k: v for k, v in reader.OPTIONS.items() if k != "num_predict"}
        backend = mb.from_arguments(args, args.model, options, args.port)
        if args.reuse_records:
            cached = mb.ReuseLocalAnswers(backend.inner, args.reuse_records)
            backend = mb.RecordingBackend(cached, args.records)

        def read_one(path, component):
            return profile(path, component, backend)
    elif args.backend == "ollama" and not args.records and not args.local_effort:
        protocol = reader.READING_PROFILES[args.reading_profile]

        def read_one(path, component):
            return reader.assess(path, component, args.model, args.port, None, None, None, protocol)
    else:
        protocol = reader.READING_PROFILES[args.reading_profile]
        options = {k: v for k, v in reader.OPTIONS.items() if k != "num_predict"}
        backend = mb.from_arguments(args, args.model, options, args.port)

        def read_one(path, component):
            return reader.assess_with_backend(path, component, backend, None, None, protocol)
    predictions = run(packet, texts, read_one, include_governing_context=args.reading_profile in {
        reconciled_provisions.PROFILE, rule_branches.PROFILE})
    if args.reuse_records:
        print(json.dumps({"new_model_calls": cached.generated, "verified_calls_reused": cached.reused}))
    args.predictions.write_bytes("".join(json.dumps(p, ensure_ascii=False, sort_keys=True) + "\n"
                                         for p in predictions).encode("utf-8"))
    if args.no_score:
        print(json.dumps({"rows": len(predictions), "errors": sum("error" in p for p in predictions),
                          "predictions_sha256": ev.sha(args.predictions.read_bytes())}))
        return 0
    result = ev.evaluate(args.packet, args.texts, args.predictions, args.expect_packet_sha256)
    if args.result:
        args.result.write_bytes((json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8"))
    s = result["summary"]
    print(json.dumps({k: s[k]["value"] for k in ("exact_match_rate", "decisive_recall", "wrong_firm_rate",
                                                 "not_stated_precision", "review_rate", "unavailable_rate",
                                                 "exact_quote_rate")} | {"n": s["n"]}))
    print("pass marks:", "ALL PASS" if result["pass_marks"]["all_pass"] else
          ("NONE SET" if not result["pass_marks"]["checks"] else "FAIL"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
