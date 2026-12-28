#!/usr/bin/env python3
"""Offline, research-neutral evidence dossier from a local governance document.

This is a presentation/reviewer workflow, not a new LAIF scoring or certification
mode. Automated extraction cannot prove an absent safeguard, legal status or
real-world control effectiveness. Unreviewed dossiers contain observations,
questions and limitations, never asserted institutional findings.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import html
import json
import re
import sys
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

from scripts.laif_evidence_display import locate, locate_review, passage, evidence_links
from assessment_engine import assess, toolchain_fingerprint
from laif_spec import ASSESSMENT_CRITERIA
from laif_criteria_review import validate_criteria_review, criterion_template
from scripts.laif_auto_criteria import judge as automatic_judge
from scripts.laif_functional_evidence import analyse as functional_evidence
from scripts.laif_reader_summaries import add_reader_summaries
from scripts.laif_process_document import (
    ExtractionError, PreparedDocument, build_extraction_quality_profile, build_low_confidence_quote_candidates,
    build_quote_bank, build_verification_required_evidence, prepare_document,
    preferred_word_extractor, safe_stem, sha256_file,
)

SCHEMA = "laif.research-dossier.v1"
ANNOTATION_SCHEMA = "laif.research-annotations.v1"
SCOPES = ("unknown", "excerpt", "declared_full_document")
STATES = ("unknown", "historical", "asserted_current")
CLAIM_TYPES = ("OBSERVATION", "INFERENCE", "HYPOTHESIS")
MAX_OBSERVATIONS = 12
DEFAULT_QUESTION = "Which governance commitments and evidence requirements are explicit in the supplied material?"
REVIEW_QUESTIONS = (
    "Which human interests, actors, duties and conditions does the source explicitly connect?",
    "Are obligations binding here, or does their force arise from another instrument or contract?",
    "What external law, guidance or operational documentation could qualify an apparent gap?",
    "What independent evidence would distinguish a stated control from an implemented one?",
    "How can decisions be contested, changed, suspended or reversed in the full governance setting?",
    "What counterexample or alternative reading would overturn the provisional interpretation?",
)


class ResearchInputError(ValueError):
    """Invalid research input or attempted unsupported attribution."""


def _nonblank(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _unique_object(pairs: list[tuple[str, Any]]) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ResearchInputError(f"duplicate JSON key {key!r}")
        result[key] = value
    return result


def _reject_constant(value: str) -> None:
    raise ResearchInputError(f"non-standard JSON constant {value}")


def _read_json(path: Path) -> dict:
    try:
        parsed = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_unique_object,
                            parse_constant=_reject_constant)
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ResearchInputError(f"cannot read JSON {path.name}: {exc}") from exc
    if not isinstance(parsed, dict):
        raise ResearchInputError("research annotations must be a JSON object")
    return parsed


def _report_date(raw: str | None) -> str:
    if raw is None:
        return dt.datetime.now(dt.timezone.utc).date().isoformat()
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", raw):
        raise ResearchInputError("report date must use YYYY-MM-DD")
    try:
        return dt.date.fromisoformat(raw).isoformat()
    except ValueError as exc:
        raise ResearchInputError("invalid report date") from exc


def _local_extractor(path: Path, preferred: str) -> str:
    expected = {
        ".txt": "builtin", ".md": "builtin", ".markdown": "builtin",
        ".docx": "python-docx", ".pdf": "pypdf",
    }
    suffix = path.suffix.lower()
    if suffix not in expected:
        raise ResearchInputError("supported local formats: .txt, .md, .markdown, .docx, .pdf")
    if preferred == "auto-local":
        preferred = preferred_word_extractor() if suffix == ".docx" else expected[suffix]
    if suffix == ".docx" and preferred == "word-body":
        return preferred
    if preferred != expected[suffix]:
        raise ResearchInputError(f"incorrect local extractor for {suffix}: use {expected[suffix]}")
    return preferred


def _prepare_local(path: Path, preferred: str, prepared: PreparedDocument | None) -> PreparedDocument:
    try:
        return prepare_document(path, _local_extractor(path, preferred), reuse=prepared)
    except ExtractionError as exc:
        raise ResearchInputError(
            f"{exc} Open the original and confirm the text can be read. "
            "Retain the original if a checked text export or transcription is needed."
        ) from exc


def _extract_local(path: Path, preferred: str):
    """Return only the extraction for callers reproducing a saved review session."""
    requested = "pypdf" if preferred == "PyPDF2" else preferred
    extraction = _prepare_local(path, requested, None).extraction
    if extraction.extractor_used != preferred:
        raise ResearchInputError(f"Saved extractor {preferred} differs from available extractor {extraction.extractor_used}.")
    return extraction


def _observations(text: str, records: list[dict], eligible: bool, limit: int) -> list[dict]:
    if not eligible:
        return []
    output = []
    seen = set()
    for record in records:
        quote = record.get("exact_quote")
        start, end = record.get("start_offset"), record.get("end_offset")
        if (not _nonblank(quote) or not isinstance(start, int) or not isinstance(end, int)
                or start < 0 or end > len(text) or end <= start or text[start:end] != quote):
            # An extraction inconsistency is not a usable scholarly quotation.
            continue
        identity = (start, end)
        if identity in seen:
            continue
        seen.add(identity)
        output.append({
            "evidence_id": f"E{len(output)+1:03d}",
            "category": str(record.get("signal_category") or "source passage"),
            "exact_quote": quote,
            "start_char": start,
            "end_char": end,
            "extracted_line": text.count("\n", 0, start) + 1,
            "source_location": locate(text, start, end),
            "evidence_status": "EXTRACTED_TEXT_MATCH_ONLY",
            "interpretation_limit": "Passage exists in extracted text; it does not prove implementation, scope completeness or legal effect.",
        })
        if len(output) >= limit:
            break
    return output


def _source_review(text, quality, quotes, low, verification, automatic, extraction):
    """Explain an empty evidence inventory using recorded stages, without rescoring it."""
    if quality.get("primary_quote_eligible"):
        reason = "QUOTE_LOCATION_UNVERIFIED"
        summary = "The quotation rule allowed primary evidence, but no exact passage entered this dossier."
        action = "Check the proposed locations against the original and keep any discrepant wording out of citations."
    elif (extraction.extraction_confidence == "low" or "\ufffd" in text
          or (quality.get("extraction_quality_level") in {"limited", "poor"} and quality.get("damaged_token_density", 0) > 0)
          or any(note.startswith("No extractable text on:") for note in extraction.warnings)):
        reason = "EXTRACTION_NEEDS_INSPECTION"
        summary = "The extraction has a reliability warning or signs of damaged or missing text."
        action = "Compare the extracted wording with the original pages. If text is missing or garbled, keep the original and assess a checked transcription or a better text export as a separate source."
    elif verification:
        reason = "PASSAGES_REQUIRE_VERIFICATION"
        summary = "The search retained passages for verification. They require inspection in the original before citation."
        action = "Open the indicated passage in the original. Read the preceding and following clauses, check that the sentence is complete and record any exception."
    elif low or quotes:
        reason = "CANDIDATES_NOT_ADMITTED"
        summary = "The search produced candidate passages. None qualified for the dossier's quotation inventory."
        action = "Inspect the candidate locations in context. Check the actor, action, conditions and exceptions before recording a reading."
    else:
        reason = "NO_RETRIEVED_PASSAGES"
        summary = "LAIF extracted text but its quotation search returned no candidate passages."
        action = "Read the original sections that address the research question. Look for equivalent wording, cross-references and exceptions even when the search has no leads."

    locations = {}
    for record in [*verification, *low, *quotes]:
        start, end = record.get("start_offset"), record.get("end_offset")
        quote = record.get("exact_quote")
        if (type(start) is not int or type(end) is not int or not 0 <= start < end <= len(text)
                or not _nonblank(quote) or " ".join(text[start:end].split()) != " ".join(quote.split())):
            continue
        if (start, end) in locations:
            continue
        locations[(start, end)] = {
            "start_char": start, "end_char": end, "start_line": text.count("\n", 0, start) + 1,
            "end_line": text.count("\n", 0, end - 1) + 1,
            "span_sha256": hashlib.sha256(text[start:end].encode("utf-8")).hexdigest(),
        }
        if record.get("extraction_issue_reason"):
            locations[(start, end)]["inspection_note"] = record["extraction_issue_reason"].split(" / ", 1)[0]
    rows = automatic["criteria"]
    ordered_locations = [locations[key] for key in sorted(locations)]
    line_count = text.count("\n") + 1
    first = max(1, ordered_locations[0]["start_line"] - 1) if ordered_locations else 1
    last = min(line_count, ordered_locations[0]["end_line"] + 1) if ordered_locations else min(line_count, 5)
    return {
        "reason": reason, "explanation": summary, "next_step": action,
        "extraction_quality": quality.get("extraction_quality_level"),
        "damaged_token_density": quality.get("damaged_token_density"),
        "extraction_warnings": list(extraction.warnings), "extracted_lines": line_count,
        "primary_quote_records": len(quotes), "low_confidence_records": len(low),
        "verification_required_records": len(verification), "admitted_passages": 0,
        "criterion_checks_held": sum(row["determination"] == "REVIEW_REQUIRED" for row in rows),
        "criterion_checks_total": len(rows),
        "candidate_locations": ordered_locations, "suggested_lines": [first, last],
        "source_review_command": SOURCE_REVIEW_COMMAND.format(first=first, last=last),
    }


SOURCE_REVIEW_COMMAND = (
    'python -X utf8 scripts/laif_research_review.py "YOUR_DOSSIER.research_data.json" '
    '--verify-source "YOUR_ORIGINAL_FILE" --lines {first} {last}'
)


def _check_ids(raw: Any, allowed: set[str], label: str) -> list[str]:
    if not isinstance(raw, list) or any(not _nonblank(x) or x not in allowed for x in raw):
        raise ResearchInputError(f"{label} must list existing evidence IDs")
    if len(set(raw)) != len(raw):
        raise ResearchInputError(f"{label} must not contain duplicate evidence IDs")
    return raw


def _evidence_manifest_sha256(observations: list[dict]) -> str:
    """Identity of the exact admitted evidence IDs, offsets and quotations."""
    manifest = [
        {key: row[key] for key in ("evidence_id", "start_char", "end_char", "exact_quote")}
        for row in observations
    ]
    encoded = json.dumps(manifest, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _validated_annotations(path: Path | None, source_sha: str, manifest_sha: str,
                           observations: list[dict], data: dict | None = None) -> list[dict]:
    if path is None:
        return []
    data = _read_json(path) if data is None else data
    if (data.get("schema") != ANNOTATION_SCHEMA or data.get("source_sha256") != source_sha
            or data.get("evidence_manifest_sha256") != manifest_sha):
        raise ResearchInputError("annotation schema, source SHA-256 or evidence manifest SHA-256 mismatch")
    findings = data.get("findings")
    if not isinstance(findings, list):
        raise ResearchInputError("annotations.findings must be a list")
    allowed = {x["evidence_id"] for x in observations}
    bound = any(key in data for key in (
        "framework_source_sha256", "toolkit_source_sha256", "toolchain_fingerprint"))
    if bound and (data.get("framework_source_sha256") != sha256_file(ROOT / "LAIF_v1.2.txt")
                  or data.get("toolkit_source_sha256") != sha256_file(ROOT / "LAIF_Compliance_Toolkit.txt")
                  or data.get("toolchain_fingerprint") != toolchain_fingerprint()):
        raise ResearchInputError("annotation framework or Toolkit basis SHA-256 mismatch")
    if data.get("criteria_review") is not None:
        if not bound:
            raise ResearchInputError("criterion review requires current framework, Toolkit and toolchain identities")
        if data.get("criteria_review_protocol_sha256") != sha256_file(ROOT / "scripts/laif_criteria_review.py"):
            raise ResearchInputError("criterion-review protocol SHA-256 mismatch; generate a fresh template")
    output, seen = [], set()
    for item in findings:
        if not isinstance(item, dict):
            raise ResearchInputError("finding must be an object")
        fid = item.get("finding_id")
        if not isinstance(fid, str) or not re.fullmatch(r"F\d{3,5}", fid) or fid in seen:
            raise ResearchInputError("finding requires unique F001-style finding_id")
        seen.add(fid)
        statement = item.get("statement")
        reviewer = item.get("analyst_id")
        limits = item.get("limitations")
        claim_type = item.get("claim_type")
        alternatives = item.get("alternative_explanations")
        if (not all(_nonblank(x) for x in (statement, reviewer, limits))
                or claim_type not in CLAIM_TYPES
                or not isinstance(alternatives, list) or not alternatives
                or any(not _nonblank(x) for x in alternatives)):
            raise ResearchInputError(f"{fid}: statement, type, analyst, limitations and alternative explanation required")
        supporting = _check_ids(item.get("evidence_ids"), allowed, f"{fid}.evidence_ids")
        counter = _check_ids(item.get("counterevidence_ids", []), allowed, f"{fid}.counterevidence_ids")
        if not supporting:
            raise ResearchInputError(f"{fid}: at least one exact-source evidence reference required")
        criteria = item.get("criterion_ids", [])
        if (not isinstance(criteria, list) or any(not isinstance(x, str) or x not in ASSESSMENT_CRITERIA for x in criteria)
                or len(set(criteria)) != len(criteria)):
            raise ResearchInputError(f"{fid}: criterion_ids must be unique supported LAIF criterion IDs")
        output.append({
            "finding_id": fid, "claim_type": claim_type, "statement": statement.strip(),
            "evidence_ids": supporting, "counterevidence_ids": counter,
            "alternative_explanations": alternatives, "limitations": limits.strip(),
            "analyst_id": reviewer.strip(), "review_status": "ANALYST_SUBMITTED_UNVERIFIED",
            "criterion_ids": criteria,
            "method_basis_status": "HASH_BOUND_ANALYST_CLAIM" if bound else "UNBOUND_LEGACY_ANNOTATION",
        })
    return output


def source_candidates(path, extraction, source_sha):
    text = extraction.text
    # The existing engine supplies candidate evidence/sector heuristics only.
    # Its scoring, certification and stronger inferred narratives are not used.
    assessed = assess(path.stem, "uploaded_document", text, sector="auto",
                      assessment_mode="external_framework", include_automatic_criteria=False)
    processing = {"original_file_name": path.name, "stored_source_path": path.name,
                  "source_sha256": source_sha}
    extraction_meta = {"extractor_used": extraction.extractor_used,
                       "extraction_confidence": extraction.extraction_confidence,
                       "warnings": extraction.warnings}
    low = build_low_confidence_quote_candidates(text, processing, extraction_meta, assessed)
    quotes = build_quote_bank(text, processing, extraction_meta, assessed, low)
    verification_required = build_verification_required_evidence(
        low, processing, extraction_meta, admitted_quotes=quotes)
    quality = build_extraction_quality_profile(text, extraction_meta, quotes,
                                               verification_required, low)
    return quality, quotes, low, verification_required


def provision_review(text, *, eligible):
    """Preserve navigation only when the existing source gate is closed."""
    result = functional_evidence(text, eligible=eligible)
    if not result["eligible"]:
        found = functional_evidence(text, eligible=True)
        result["inspection_locations"] = [
            {k: item[k] for k in ("start_char", "end_char", "extracted_line", "quote_sha256")}
            for item in found["items"]]
        result["inspection_locations"].extend(found.get("additional_locations", []))
        result["inspection_locations"].sort(key=lambda row: row["start_char"])
        result["locations_omitted"] = 0
    return result


def build_dossier(path: Path, *, extractor: str = "auto-local", source_scope: str = "unknown",
                  instrument_status: str = "unknown", jurisdiction: str = "", source_url: str = "",
                  question: str = DEFAULT_QUESTION, date: str | None = None,
                  review_file: Path | None = None, max_quotes: int = 8, prepared: PreparedDocument | None = None) -> dict:
    if source_scope not in SCOPES or instrument_status not in STATES:
        raise ResearchInputError("unknown source scope or instrument status")
    if not _nonblank(question) or not 1 <= max_quotes <= MAX_OBSERVATIONS:
        raise ResearchInputError("research question and max-quotes (1–12) are required")
    if source_url:
        try:
            parsed_url = urlsplit(source_url)
        except ValueError as exc:
            raise ResearchInputError("source URL is malformed") from exc
        if (parsed_url.scheme != "https" or not parsed_url.netloc
                or parsed_url.username or parsed_url.password):
            raise ResearchInputError("source URL must be an HTTPS attribution URL without credentials; it is not fetched")
    date = _report_date(date)
    path = path.expanduser().resolve()
    prepared = _prepare_local(path, extractor, prepared)
    extraction = prepared.extraction
    source_sha = prepared.source_sha256
    text = extraction.text
    quality, quotes, low, verification_required = source_candidates(path, extraction, source_sha)
    eligible = bool(quality.get("primary_quote_eligible"))
    observations = _observations(text, quotes, eligible, max_quotes)
    manifest_sha = _evidence_manifest_sha256(observations)
    review_data = _read_json(review_file) if review_file else None
    findings = _validated_annotations(review_file, source_sha, manifest_sha, observations, review_data)
    try:
        criteria_review = add_reader_summaries(validate_criteria_review(review_data.get("criteria_review") if review_data else None, text))
    except ValueError as exc:
        raise ResearchInputError(str(exc)) from exc
    locate_review(criteria_review, text)
    criterion_keys = {row["criterion_id"] for row in criteria_review["criteria"]} if criteria_review else set()
    limits = [
        "Passage selection is heuristic and non-exhaustive; relevant clauses can be missed.",
        "Source scope and instrument status are operator declarations, not verified by this software.",
        "Exact extracted passages require inspection against the original document before external citation.",
        "Extracted-text character and line offsets are not verified page or original-byte citations.",
        "A missing lexical signal does not establish that an obligation, right or safeguard is absent.",
        "Other legal instruments, procedures and operational evidence may change the interpretation.",
        "The method has no independently validated sensitivity, specificity or legal-validity measure.",
        "Analyst identities and annotations are recorded but not independently authenticated.",
    ]
    if source_scope != "declared_full_document":
        limits.insert(0, "Only an excerpt or scope-unknown text was supplied: no document-wide absence claims are warranted.")
    if extraction.warnings:
        limits.append("Extraction warnings require manual review: " + "; ".join(extraction.warnings))
    automatic = automatic_judge(text, evidence_eligible=eligible, source_scope=source_scope)
    source_review = None
    if not observations:
        source_review = _source_review(text, quality, quotes, low, verification_required, automatic, extraction)
        limits.append("Automatic findings that need an admitted quotation must abstain. Inspect the original in context.")
    return {
        "schema": SCHEMA,
        "status": "ANALYST_ANNOTATED_DRAFT" if findings or criteria_review else (
            "EVIDENCE_REVIEW_REQUIRED" if not observations else "AUTOMATIC_DOCUMENTARY_DRAFT"),
        "report_date": date,
        "research_question": question.strip(),
        "source": {
            "file_name": path.name, "source_sha256": source_sha,
            "extracted_text_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
            "source_scope": source_scope, "instrument_status": instrument_status,
            "jurisdiction_claim": jurisdiction.strip() or "not supplied",
            "source_url_claim": source_url or "not supplied",
            "provenance": "LOCAL_DOCUMENT_NOT_AUTHORITY_VERIFIED",
            "extracted_characters": len(text), "extractor": extraction.extractor_used,
            "extraction_confidence": extraction.extraction_confidence,
        },
        "method": {
            "analytical_lens": "Law-Aligned Intelligence Framework (LAIF) v1.2, openly disclosed, not endorsed or legally authoritative",
            "method_version": "research-neutral-presentation-v1",
            "renderer_sha256": sha256_file(Path(__file__).resolve()),
            "functional_method_sha256": sha256_file(ROOT / "scripts/laif_functional_evidence.py"),
            "assessment_channel": "external_framework_candidate_signals_only",
            "sampling_design": "Heuristic candidate retrieval only; not random, comprehensive, or an estimator of safeguard prevalence.",
            "internal_engine_fingerprint": toolchain_fingerprint(),
            "criteria_review_protocol_sha256": sha256_file(ROOT / "scripts/laif_criteria_review.py"),
            "framework_source_sha256": sha256_file(ROOT / "LAIF_v1.2.txt"),
            "toolkit_source_sha256": sha256_file(ROOT / "LAIF_Compliance_Toolkit.txt"),
            "scores_and_certification_excluded": True,
            "inference_policy": "Automatic criterion judgments are provisional rule-based documentary inferences; authored findings are separate. Absence, legal effect, implementation and validity require further evidence.",
        },
        "evidence": observations,
        "evidence_manifest_sha256": manifest_sha,
        "reviewer_findings": findings,
        "criteria_review": criteria_review,
        "automatic_criteria": automatic,
        "functional_evidence": provision_review(text, eligible=automatic["evidence_eligible"]),
        **({"source_review": source_review} if source_review is not None else {}),
        "criteria_coverage": [
            {"criterion_id": key, **criterion,
             "finding_ids": [row["finding_id"] for row in findings if key in row["criterion_ids"]],
             "status": "AUTHOR_DETERMINATION_SUPPLIED" if key in criterion_keys else ("ANALYST_CLAIMS_ATTACHED_REVIEW_REQUIRED" if any(key in row["criterion_ids"] for row in findings) else "NOT_ASSESSED")}
            for key, criterion in ASSESSMENT_CRITERIA.items()
        ],
        "review_questions": list(REVIEW_QUESTIONS),
        "limitations": limits,
        "low_confidence_candidate_count": len(low),
        "verification_required_evidence_count": len(verification_required),
        "primary_quote_grade": eligible,
        "independent_replication": "NOT_PERFORMED",
        "scholarly_validation": "NOT_ESTABLISHED",
    }


def _md_text(value: Any) -> str:
    # User documents and reviewer inputs are not trusted Markdown. Escaping
    # HTML alone leaves image links, embedded Markdown and fake headings active.
    escaped = html.escape(str(value), quote=False).replace("\r", " ").replace("\n", " ")
    return re.sub(r"([\\`*_{}\[\]()#+!|>~])", r"\\\1", escaped)


def _blockquote(value: str) -> str:
    return "\n".join("> " + _md_text(line) for line in value.splitlines())


def render_markdown(dossier: dict) -> str:
    source = dossier["source"]
    evidence = dossier["evidence"]
    lines = [
        f"# Source-bounded AI governance evidence review — {_md_text(source['file_name'])}",
        "",
        "**Status:** " + _md_text(dossier["status"]) + " — scholarly working draft, not a certified conclusion.",
        "**Research question:** " + _md_text(dossier["research_question"]),
        "**Date:** " + dossier["report_date"],
        "",
        "## Source identity and coverage",
        "",
        "- Source file: " + _md_text(source["file_name"]),
        "- SHA-256 (original bytes): " + source["source_sha256"],
        "- SHA-256 (extracted text): " + source["extracted_text_sha256"],
        "- SHA-256 (admitted evidence manifest): " + dossier["evidence_manifest_sha256"],
        "- Research renderer SHA-256: " + dossier["method"]["renderer_sha256"],
        "- Provision search SHA-256: " + dossier["method"].get("functional_method_sha256", "not recorded in legacy dossier"),
        "- LAIF principal text SHA-256: " + dossier["method"].get("framework_source_sha256", "not recorded in legacy dossier"),
        "- Toolkit source SHA-256: " + dossier["method"].get("toolkit_source_sha256", "not recorded in legacy dossier"),
        "- Declared scope: " + _md_text(source["source_scope"]),
        "- Declared instrument status: " + _md_text(source["instrument_status"]),
        "- Jurisdiction (supplied, unverified): " + _md_text(source["jurisdiction_claim"]),
        "- Origin URL (supplied, not fetched): " + _md_text(source["source_url_claim"]),
        "- Extraction: " + _md_text(source["extractor"]) + "; source status not independently authenticated.",
        "",
        "## Method and inference controls",
        "",
        "The source was locally extracted and candidate passages were located through a selective, heuristic "
        "retrieval method that can miss relevant material. Under the same input, code and dependencies the "
        "candidate extraction can be repeated; no independent replication or sampling validity is claimed. "
        "The analytical lens is LAIF v1.2, disclosed for methodological transparency; "
        "its adoption is neither a subject nor an aim of this assessment. Internal scores, rankings and "
        "LAIF-native certification results are excluded.",
        "",
        "Passage presence is an observation; a claim about implementation, absence of protection, legal effect or "
        "comparative superiority is an interpretation requiring additional evidence and expert review.",
        "",
        "## Observations: exact extracted passages",
        "",
    ]
    if not evidence:
        guide = dossier.get("source_review")
        lines += ["**Abstention:** this dossier contains no admitted quotations.", ""]
        if guide:
            lines += [_md_text(guide["explanation"]), "",
                      f"Extraction produced {source['extracted_characters']:d} characters across {guide['extracted_lines']:d} lines. "
                      f"{guide['criterion_checks_held']:d} of {guide['criterion_checks_total']:d} automatic criterion checks "
                      "require review. Wording matches below are leads for inspection.", "",
                      "| Quotation stage | Records |", "| --- | ---: |",
                      f"| Primary quotation records | {guide['primary_quote_records']:d} |",
                      f"| Low-confidence retrieval records | {guide['low_confidence_records']:d} |",
                      f"| Records requiring verification | {guide['verification_required_records']:d} |",
                      f"| Passages admitted to this dossier | {guide['admitted_passages']:d} |", "",
                      "A passage can appear at several stages. Each row counts its own records.", "",
                      _md_text(guide["next_step"]), ""]
            for location in guide["candidate_locations"]:
                note = " " + _md_text(location["inspection_note"]) if location.get("inspection_note") else ""
                lines.append(f"- Extracted lines {location['start_line']:d}–{location['end_line']:d}, "
                             f"characters {location['start_char']:d}–{location['end_char']:d} (exclusive end).{note}")
            if guide["candidate_locations"]:
                lines.append("")
        else:
            lines += ["This saved dossier predates detailed quotation-stage diagnostics. Its empty inventory alone "
                      "cannot establish why the search stopped. Inspect the original source in context.", ""]
        first, last = guide["suggested_lines"] if guide else (1, 1)
        command = SOURCE_REVIEW_COMMAND.format(first=int(first), last=int(last))
        lines += ["Supply the saved dossier and original file paths to open these extracted lines. "
                  "Change the two numbers to inspect another inclusive range, starting at line 1.",
                  "", "```text", command, "```", "",
                  "The command checks the original file, extracted text and saved quotations before showing the "
                  "requested lines. Compare them with the original layout before citing a passage.", ""]
    for row in evidence:
        lines += [f"### {row['evidence_id']} — retrieval hint: {_md_text(row['category'])}", ""]
        lines += passage(row, row["evidence_id"], "research", source=dossier["source"]["file_name"])
        lines += ["This establishes only that the passage appears in the extracted text.", ""]
    functional = dossier.get("functional_evidence")
    if functional and functional.get("inspection_locations"):
        lines += ["## Locations for source verification", "",
                  "Check the original at these locations. No quotation or judgment was admitted here.", ""]
        for loc in functional["inspection_locations"]:
            lines.append(f"- Line {loc['extracted_line']}, characters {loc['start_char']}–{loc['end_char']}")
        if functional["locations_omitted"]:
            lines.append(f"- Further locations omitted: {functional['locations_omitted']}")
        lines.append("")
    if functional and functional["eligible"]:
        lines += ["## Provisions to inspect", "",
                  f"Located {functional['located']} passages in {functional['examined']} blocks. "
                  f"Showing {len(functional['items'])}. The links identify review questions only. "
                  "They do not count toward the 24 formal requirements. Check conditions and exceptions in context.", ""]
        if functional.get("additional_locations"):
            lines += ["### Further passages in the source", "",
                      "These locations have no detailed card. Inspect them in the retained extract.", ""]
            for loc in functional["additional_locations"]:
                lines.append(f"- Line {loc['extracted_line']}, characters {loc['start_char']}–{loc['end_char']}")
            lines.append("")
        for item in functional["items"]:
            lines += ["### " + _md_text(item["evidence_id"]) + " · " +
                      _md_text(", ".join(r["title"] for r in item["routes"])), ""]
            if item.get("context"):
                context = item["context"]
                lines += [f"Before the series, line {context['extracted_line']}", "", _blockquote(context["exact_quote"]), ""]
            lines += [f"Extracted line {item['extracted_line']} · characters {item['start_char']}–{item['end_char']}",
                      "", _blockquote(item["exact_quote"]), ""]
            if item["cut"]:
                lines += ["A long passage was split. Inspect the adjacent text.", ""]
            for statement in item["statements"]:
                value = item["exact_quote"][statement["start"]:statement["end"]]
                lines += ["- " + _md_text(statement["label"]) + " · " + _md_text(value)]
            for route in item["routes"]:
                lines += ["- " + _md_text(route["criterion"]) + " · " + _md_text(route["check"])]
            lines.append("")
    automatic = dossier.get("automatic_criteria")
    if automatic:
        from scripts.laif_auto_criteria import markdown as automatic_markdown
        if not evidence and automatic.get("evidence_eligible") is False:
            # The generic rule summary recommends replacing even a readable source.
            # Use the dossier's observed retrieval explanation for this presentation.
            rows = [{**row, "reader_summary": "This criterion requires source review. "
                     "Use the inspection steps above to examine any wording matches in context."}
                    if row["determination"] == "REVIEW_REQUIRED" else row for row in automatic["criteria"]]
            automatic = {**automatic, "criteria": rows}
        lines += automatic_markdown(automatic)
    lines += ["## Analyst interpretations and counterevidence", ""]
    if not dossier["reviewer_findings"] and not dossier.get("criteria_review"):
        lines += [
            "No analyst findings were supplied. The software deliberately does not convert undetected patterns "
            "into claims of missing safeguards or turn candidate quotations into legal conclusions.",
            "",
        ]
    if dossier.get("criteria_review"):
        from laif_process_document import criteria_review_sections
        lines += criteria_review_sections(dossier["criteria_review"], dossier["source"]["file_name"])
    for finding in dossier["reviewer_findings"]:
        lines += [
            f"### {_md_text(finding['finding_id'])} — {_md_text(finding['claim_type'])}",
            "",
            _md_text(finding["statement"]),
            "",
            "- Supporting passages: " + evidence_links(finding["evidence_ids"], "research"),
            "- Potential counterevidence passages: " + (
                evidence_links(finding["counterevidence_ids"], "research") or "none nominated; not proof of absence"),
            "- Alternative explanations: " + "; ".join(_md_text(x) for x in finding["alternative_explanations"]),
            "- Limits: " + _md_text(finding["limitations"]),
            "- Analyst (identity not authenticated): " + _md_text(finding["analyst_id"]),
            "- Review status: analyst-submitted; independent corroboration not established.",
            "- Method-basis binding: " + _md_text(finding.get("method_basis_status", "not recorded in legacy dossier")),
            "",
        ]
        for identity in dict.fromkeys(finding["evidence_ids"] + finding["counterevidence_ids"]):
            item = next(row for row in evidence if row["evidence_id"] == identity)
            lines += passage(item, identity, "research", source=dossier["source"]["file_name"], with_anchor=False)
    lines += ["## LAIF criteria coverage", "",
              "This records which criteria have analyst claims attached, not which criteria pass. Unmapped criteria remain NOT_ASSESSED. Pattern matches and filled fields do not certify substantive coherence or a deployment.", ""]
    for row in dossier.get("criteria_coverage", []):
        lines += [f"- **{row['criterion_id']} — {_md_text(row['name'])}:** {row['status']}. Source: {_md_text(row['source'])}. Findings: {', '.join(row['finding_ids']) or 'none'}. {_md_text(row['question'])}"]
    lines += ["", "## Questions for source and expert review", ""]
    lines += [f"{idx}. {_md_text(question)}" for idx, question in enumerate(dossier["review_questions"], start=1)]
    lines += ["", "## Limitations and next evidence", ""]
    lines += ["- " + _md_text(note) for note in dossier["limitations"]]
    lines += [
        "",
        "**Research status:** computationally repeatable candidate extraction; independent replication, "
        "construct validity, inter-reviewer agreement and substantive legal review have not been established.",
        "",
        "**Required next step:** verify source/version, inspect full context, test alternative interpretations "
        "and seek independent review before any public analytical conclusion.",
        "",
    ]
    return "\n".join(lines)


def review_template(dossier: dict, *, include_criteria: bool = False) -> dict:
    return {
        "schema": ANNOTATION_SCHEMA,
        "source_sha256": dossier["source"]["source_sha256"],
        "evidence_manifest_sha256": dossier["evidence_manifest_sha256"],
        "framework_source_sha256": dossier["method"].get("framework_source_sha256"),
        "toolkit_source_sha256": dossier["method"].get("toolkit_source_sha256"),
        "toolchain_fingerprint": dossier["method"].get("internal_engine_fingerprint"),
        "criteria_review_protocol_sha256": dossier["method"].get("criteria_review_protocol_sha256"),
        "instructions": ("Add source-supported findings with unique finding_id, claim_type "
                         "(OBSERVATION/INFERENCE/HYPOTHESIS), statement, evidence_ids, "
                         "counterevidence_ids, at least one alternative explanation, limitations "
                         "and analyst_id. Optional criterion_ids map claims to the listed LAIF criteria. "
                         "Keep the source/evidence/framework/Toolkit hashes and toolchain fingerprint unchanged. "
                         "A populated file is still an unverified analyst claim."),
        "available_evidence_ids": [x["evidence_id"] for x in dossier["evidence"]],
        "available_criteria": [{"criterion_id": key, **row} for key, row in ASSESSMENT_CRITERIA.items()],
        "findings": [],
        "criteria_review": criterion_template() if include_criteria else None,
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Generate a non-promotional, source-bounded scholarly evidence dossier offline.")
    parser.add_argument("source", type=Path, help="Local .txt, .md, .docx or .pdf governance document")
    parser.add_argument("--scope", choices=SCOPES, default="unknown", help="Operator-declared source completeness")
    parser.add_argument("--instrument-status", choices=STATES, default="unknown")
    parser.add_argument("--jurisdiction", default="")
    parser.add_argument("--source-url", default="", help="Attribution only; no network retrieval")
    parser.add_argument("--question", default=DEFAULT_QUESTION)
    parser.add_argument("--date", help="YYYY-MM-DD; provide for deterministic report dates")
    parser.add_argument("--criteria-template", action="store_true", help="include unfilled records for all eight LAIF criteria")
    parser.add_argument("--review-file", type=Path, help="Optional human analyst findings from prior review template")
    parser.add_argument("--extractor", choices=("auto-local", "builtin", "python-docx", "word-body", "pypdf"), default="auto-local")
    parser.add_argument("--max-quotes", type=int, default=8, help="1–12 exact extracted passages")
    parser.add_argument("--output-dir", type=Path, default=Path("laif_outputs/research"))
    parser.add_argument("--preview", action="store_true", help="Print report without writing any file")
    parser.add_argument("--require-evidence", action="store_true", help="Nonzero exit if no quote-grade evidence is available")
    return parser


def main(argv: list[str] | None = None, *, prepared: PreparedDocument | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        dossier = build_dossier(args.source, extractor=args.extractor, source_scope=args.scope,
                                instrument_status=args.instrument_status, jurisdiction=args.jurisdiction,
                                source_url=args.source_url, question=args.question, date=args.date,
                                review_file=args.review_file, max_quotes=args.max_quotes, prepared=prepared)
        if args.require_evidence and not dossier["evidence"]:
            guide = dossier["source_review"]
            raise ResearchInputError("No quote-grade evidence admitted. " + guide["explanation"] + " " + guide["next_step"]
                                     + " Use --preview without --require-evidence to inspect the guidance.")
        report = render_markdown(dossier)
        if args.preview:
            print(report)
            return 0
        args.output_dir.mkdir(parents=True, exist_ok=True)
        # Include the complete dossier content in the output identity so that a
        # later date, question, scope or analyst annotation cannot silently
        # overwrite a different earlier dossier for the same source document.
        dossier_bytes = json.dumps(dossier, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
        run_digest = hashlib.sha256(dossier_bytes.encode("utf-8")).hexdigest()[:12]
        stem = safe_stem(args.source.stem) + "-" + dossier["source"]["source_sha256"][:10] + "-" + run_digest
        report_path = args.output_dir / f"{stem}.research_report.md"
        data_path = args.output_dir / f"{stem}.research_data.json"
        template_path = args.output_dir / f"{stem}.review_template.json"
        report_path.write_text(report, encoding="utf-8")
        data_path.write_text(dossier_bytes, encoding="utf-8")
        template_path.write_text(json.dumps(review_template(dossier, include_criteria=args.criteria_template), indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(f"Research report: {report_path}")
        print(f"Evidence JSON: {data_path}")
        print(f"Human review template: {template_path}")
        print(f"Status: {dossier['status']} | Source SHA-256: {dossier['source']['source_sha256']}")
        return 0
    except (ResearchInputError, OSError, UnicodeError, TypeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
