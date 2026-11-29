#!/usr/bin/env python3
"""Process a local queue of LAIF documents.

This orchestration layer scans pending inputs, shells out to the Phase 3T
``scripts/laif_process_document.py`` runner for each supported document, stores
per-document outputs under processed/failed run folders, and writes both a latest
batch summary and a timestamped batch-summary history entry.
"""

from __future__ import annotations

import argparse
from contextlib import contextmanager
import datetime as _dt
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from uuid import uuid4

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from laif_engine.identity import toolchain_fingerprint
from scripts.laif_process_document import ExtractionError, RUN_RECEIPT_SUFFIX, verify_assessment_receipt

SUPPORTED_EXTENSIONS = (".txt", ".md", ".markdown", ".docx", ".pdf")
ASSESSMENT_MODES = ("external_framework", "laif_native")
SECTOR_CHOICES = (
    "auto",
    "general_ai_governance",
    "government_service_delivery",
    "departmental_ai_development",
    "procurement_vendor_governance",
    "clinical_ai",
    "employment_hr_ai",
    "education_ai",
    "financial_services_ai",
)
EXTRACTOR_CHOICES = ("auto", "builtin", "docling", "markitdown", "python-docx", "pypdf")
COMMIT_MODES = ("copy", "move", "archive")
def _resolve_runner() -> Path:
    """Locate the single-document runner independently of the working directory.

    An operator batching a folder of documents runs this from that folder, not
    from the repository root. Resolving the runner relative to the cwd made
    every document in the batch fail with a file-not-found error attributed to
    the document rather than to the invocation.
    """
    beside = Path(__file__).resolve().parent / "laif_process_document.py"
    if beside.is_file():
        return beside
    return Path("scripts") / "laif_process_document.py"


PHASE_3T_RUNNER = _resolve_runner()


def utc_now() -> _dt.datetime:
    return _dt.datetime.now(_dt.timezone.utc)


def utc_now_iso() -> str:
    return utc_now().replace(microsecond=0).isoformat().replace("+00:00", "Z")


def compact_utc_timestamp() -> str:
    return utc_now().strftime("%Y%m%dT%H%M%S%fZ")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def json_dump(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as handle:
        temporary = Path(handle.name)
    try:
        temporary.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def pending_candidates(pending_dir: Path) -> list[Path]:
    if not pending_dir.exists():
        return []
    return sorted((p for p in pending_dir.iterdir() if p.is_file() and p.name != ".gitkeep"), key=lambda p: p.name.lower())


def prior_successes(args: argparse.Namespace) -> dict[tuple[str, str], list[Path]]:
    candidates: dict[tuple[str, str], list[Path]] = {}
    for path in sorted(args.processed_dir.glob("*/metadata/metadata.json"), reverse=True):
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if not isinstance(payload, dict) or payload.get("status") != "success":
            continue
        if payload.get("run_id") != path.parents[1].name or any(
            payload.get(key) != getattr(args, key) for key in ("mode", "sector", "extractor", "commit_mode")
        ):
            continue
        digest, name = payload.get("source_sha256"), payload.get("original_file_name")
        if isinstance(digest, str) and isinstance(name, str):
            candidates.setdefault((digest, name), []).append(path)
    return candidates


def checked_run(run_dir: Path, name: str, digest: str) -> dict:
    run_dir = run_dir.resolve()
    receipts = list((run_dir / "reports").glob(f"*{RUN_RECEIPT_SUFFIX}"))
    if len(receipts) != 1:
        raise ExtractionError("Expected one completion receipt in the saved reports")
    stored_source = run_dir / "source" / name
    if stored_source.resolve() != stored_source or receipts[0].resolve() != receipts[0]:
        raise ExtractionError("Archived source or completion receipt is redirected")
    receipt = verify_assessment_receipt(receipts[0], stored_source)
    if receipt["source_sha256"] != digest:
        raise ExtractionError("Archived source differs from the queued source")
    return receipt


def verified_prior(candidates: list[Path], source: Path, digest: str, commit_mode: str) -> dict | None:
    fingerprint = toolchain_fingerprint()
    for path in candidates:
        run_dir = path.parents[1]
        try:
            receipt = checked_run(run_dir, source.name, digest)
            if fingerprint == "unavailable" or receipt["toolchain_fingerprint"] != fingerprint:
                continue
            if commit_mode == "archive":
                manifest = json.loads((run_dir / "archive_manifest.json").read_text(encoding="utf-8"))
                if not isinstance(manifest, dict) or manifest.get("source_sha256") != digest:
                    continue
        except (OSError, ValueError, ExtractionError):
            continue
        return {"metadata_path": str(path), "run_id": run_dir.name, "status": "success"}
    return None


def make_run_id(source: Path) -> str:
    safe_stem = "".join(ch if ch.isalnum() or ch in "._-" else "-" for ch in source.stem).strip(".-_") or "document"
    return f"{compact_utc_timestamp()}__{safe_stem[:80]}_{uuid4().hex[:12]}"


def copy_source(source: Path, destination_dir: Path) -> Path:
    destination_dir.mkdir(parents=True, exist_ok=True)
    destination = destination_dir / source.name
    shutil.copy2(source, destination)
    return destination


def run_phase_3t(source_path: Path, reports_dir: Path, mode: str, sector: str, extractor: str, original_pending_path: Path | str = "", stored_source_path: Path | str = "") -> subprocess.CompletedProcess[str]:
    command = [
        sys.executable,
        str(PHASE_3T_RUNNER),
        str(source_path),
        "--output-dir",
        str(reports_dir),
        "--mode",
        mode,
        "--sector",
        sector,
        "--extractor",
        extractor,
        "--original-pending-path",
        str(original_pending_path or source_path),
        "--stored-source-path",
        str(stored_source_path or source_path),
    ]
    return subprocess.run(command, encoding="utf-8", capture_output=True, check=False,
                          env={**os.environ, "PYTHONIOENCODING": "utf-8"})


def write_archive_manifest(run_dir: Path, original_source: Path, archived_source: Path, source_sha256: str) -> None:
    json_dump(
        run_dir / "archive_manifest.json",
        {
            "archived_at_utc": utc_now_iso(),
            "commit_mode": "archive",
            "original_source_path": str(original_source),
            "archived_source_path": str(archived_source),
            "source_sha256": source_sha256,
        },
    )


def write_run_metadata(metadata_dir: Path, payload: dict) -> Path:
    metadata_dir.mkdir(parents=True, exist_ok=True)
    metadata_path = metadata_dir / "metadata.json"
    json_dump(metadata_path, payload)
    return metadata_path


def restore_claim(claimed: Path, source: Path) -> None:
    """Restore the original name without replacing a newly arrived input."""
    if os.name == "nt":
        claimed.rename(source)
    else:
        os.link(claimed, source, follow_symlinks=False)
        claimed.unlink()


def recover_moves(pending: Path) -> tuple[list[str], list[dict]]:
    restored: list[str] = []
    blocked: list[dict] = []
    for folder in sorted((pending / ".laif-batch").glob("move-*")):
        try:
            if folder.is_symlink() or not folder.is_dir():
                raise OSError("Unexpected recovery location")
            held = list(folder.iterdir())
            if held:
                if len(held) != 1 or not (held[0].is_symlink() or held[0].is_file()):
                    raise OSError("Unexpected files in recovery folder")
                source = pending / held[0].name
                restore_claim(held[0], source)
                restored.append(str(source))
            folder.rmdir()
        except OSError as exc:
            blocked.append({"status": "failed", "recovery_path": str(folder), "error": str(exc)})
    return restored, blocked


def finish_move(source: Path, digest: str) -> str:
    """Only remove the processed bytes. Keep replacements and interrupted claims recoverable."""
    if not source.exists():
        return "pending_already_absent"
    if sha256_file(source) != digest:
        return "changed_source_left_pending"
    state = source.parent / ".laif-batch"
    state.mkdir(exist_ok=True)
    claim_dir = Path(tempfile.mkdtemp(prefix="move-", dir=state))
    claimed = claim_dir / source.name
    try:
        source.rename(claimed)
        # A relative symlink still refers to its target from the queue directory.
        read_from = source.parent / claimed.readlink() if claimed.is_symlink() else claimed
        if sha256_file(read_from) == digest:
            claimed.unlink()
            return "matching_source_removed"
        # Someone replaced the queued file while it was being claimed. Restore
        # without overwriting another new arrival. Otherwise retain the claim.
        restore_claim(claimed, source)
        return "changed_source_left_pending"
    except OSError as exc:
        if os.path.lexists(claimed):
            raise OSError(f"Pending input retained for recovery at {claimed}: {exc}") from exc
        raise
    finally:
        if not os.path.lexists(claimed):
            claim_dir.rmdir()


def process_one(source: Path, args: argparse.Namespace) -> dict:
    run_id = make_run_id(source)
    run_dir = args.processed_dir / run_id
    run_dir.mkdir()
    source_dir = run_dir / "source"
    reports_dir = run_dir / "reports"
    metadata_dir = run_dir / "metadata"
    started = utc_now_iso()

    copied_source = copy_source(source, source_dir)
    source_hash = sha256_file(copied_source)
    completed = run_phase_3t(copied_source, reports_dir, args.mode, args.sector, args.extractor, source, copied_source)
    integrity_error = ""
    if completed.returncode == 0:
        try:
            checked_run(run_dir, source.name, source_hash)
        except (OSError, ValueError, ExtractionError) as exc:
            integrity_error = f"Assessment completion could not be verified: {exc}"
    finished = utc_now_iso()
    metadata = {
        "status": "success" if completed.returncode == 0 and not integrity_error else "failed",
        "run_id": run_id,
        "started_at_utc": started,
        "finished_at_utc": finished,
        "processed_at_utc": finished,
        "original_source_path": str(source),
        "original_pending_path": str(source),
        "stored_source_path": str(copied_source),
        "runner_input_path": str(copied_source),
        "reports_dir": str(reports_dir),
        "metadata_dir": str(metadata_dir),
        "source_sha256": source_hash,
        "source_file_name": source.name,
        "original_file_name": source.name,
        "mode": args.mode,
        "sector": args.sector,
        "extractor": args.extractor,
        "commit_mode": args.commit_mode,
        "returncode": completed.returncode,
        "stdout": completed.stdout,
        "stderr": completed.stderr,
    }

    if metadata["status"] == "success":
        if args.commit_mode == "archive":
            write_archive_manifest(run_dir, source, copied_source, source_hash)
        metadata_path = write_run_metadata(metadata_dir, metadata)
        result = {
            "status": "success", "run_id": run_id, "source_path": str(source),
            "original_pending_path": str(source), "stored_source_path": str(copied_source),
            "runner_input_path": str(copied_source), "original_file_name": source.name,
            "source_sha256": source_hash, "metadata_path": str(metadata_path), "reports_dir": str(reports_dir),
        }
        if args.commit_mode == "move":
            result["pending_action"] = finish_move(source, source_hash)
        return result

    failed_run_dir = args.failed_dir / run_id
    if failed_run_dir.exists():
        raise FileExistsError(f"Earlier failed run already exists at {failed_run_dir}; new evidence retained at {run_dir}")
    shutil.move(run_dir, failed_run_dir)
    failed_metadata_dir = failed_run_dir / "metadata"
    error = integrity_error or completed.stderr or completed.stdout or "Document processing failed."
    metadata["error"] = error.strip()
    (failed_run_dir / "error.txt").write_text(error.strip() + "\n", encoding="utf-8")
    metadata["stored_source_path"] = str(failed_run_dir / "source" / source.name)
    metadata["runner_input_path"] = str(failed_run_dir / "source" / source.name)
    metadata["reports_dir"] = str(failed_run_dir / "reports")
    metadata["metadata_dir"] = str(failed_metadata_dir)
    metadata_path = write_run_metadata(failed_metadata_dir, metadata)
    return {"status": "failed", "run_id": run_id, "source_path": str(source), "original_pending_path": str(source), "stored_source_path": metadata["stored_source_path"], "runner_input_path": metadata["runner_input_path"], "original_file_name": source.name, "source_sha256": source_hash, "metadata_path": str(metadata_path), "error_path": str(failed_run_dir / "error.txt")}


def _load_document_bundle(success: dict) -> dict:
    reports_dir = Path(success.get("reports_dir", ""))
    # The runner namespaces the analyst directory by document stem; each
    # processed document has its own reports directory, so there is exactly one.
    candidates = sorted((reports_dir / "analyst").glob("*/analyst_bundle.json"))
    bundle_path = candidates[0] if candidates else reports_dir / "analyst" / "analyst_bundle.json"
    payload: dict = {"success": success, "bundle": {}, "institutional_reports": []}
    if bundle_path.exists():
        try:
            payload["bundle"] = json.loads(bundle_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            payload["bundle"] = {}
    payload["institutional_reports"] = [str(p) for p in sorted(reports_dir.glob("*.institutional_report.md"))]
    payload["technical_appendices"] = [str(p) for p in sorted(reports_dir.glob("*.technical_appendix.md"))]
    return payload


# Gap types that mean "this document does not create enough testable
# expectations", as distinct from "this expectation is unclosed".
NOT_ASSESSABLE_GAP_TYPES = frozenset({
    "insufficient_operative_content",
    "declaratory_without_operative_commitment",
    "vocabulary_without_operative_effect",
})


def _not_assessable(row: dict) -> bool:
    return bool(set(row.get("gap_types") or ()) & NOT_ASSESSABLE_GAP_TYPES)


def _matrix_cell(row: dict, gap_type: str, present: str, absent: str) -> str:
    """One governance-force cell, derived from this document's gap register."""
    if _not_assessable(row):
        return "not assessable"
    return present if gap_type in set(row.get("gap_types") or ()) else absent


def write_batch_institutional_outputs(summary: dict, args: argparse.Namespace) -> dict:
    docs = [_load_document_bundle(success) for success in summary.get("successes", [])]
    output_root = args.output_summary.parent if args.output_summary.parent != Path("") else Path(".")
    output_root.mkdir(parents=True, exist_ok=True)
    batch_id = summary.get("batch_run_id")
    all_quotes = []
    all_gaps = []
    all_controls = []
    doc_rows = []
    type_counts: dict[str, int] = {}
    force_rows = []
    for doc in docs:
        bundle = doc.get("bundle", {})
        meta = bundle.get("document_metadata", {})
        doc_type = meta.get("document_type", "unknown_governance_document")
        type_counts[doc_type] = type_counts.get(doc_type, 0) + 1
        quotes = bundle.get("quote_bank", [])
        gaps = bundle.get("gap_register", [])
        controls = bundle.get("control_recommendations", [])
        all_quotes.extend(quotes)
        for gap in gaps:
            row = dict(gap)
            row["source_document"] = meta.get("original_file_name")
            all_gaps.append(row)
        for ctrl in controls:
            row = dict(ctrl)
            row["source_document"] = meta.get("original_file_name")
            all_controls.append(row)
        doc_rows.append({
            "file": meta.get("original_file_name") or doc.get("success", {}).get("original_file_name"),
            "document_type": doc_type,
            "sector_profile": meta.get("sector_profile"),
            "institutional_reports": doc.get("institutional_reports", []),
            "technical_appendices": doc.get("technical_appendices", []),
            "quote_count": len(quotes),
            "gap_count": len(gaps),
            "control_count": len(controls),
            # Sorted list, not a set: this row is serialised into the batch
            # bundle, and a set is not JSON-encodable.
            "gap_types": sorted({gap.get("gap_type", "") for gap in gaps}),
        })
        force_rows.append(f"- **{doc_rows[-1]['file']}:** {doc_type}; sector {doc_rows[-1]['sector_profile']}; quotes {len(quotes)}; gaps {len(gaps)}.")
    # "Common" means recurring across the portfolio. A gap type seen in one
    # document out of several is that document's gap, not the portfolio's.
    gap_type_documents: dict[str, set[str]] = {}
    for row in doc_rows:
        for gap_type in row.get("gap_types") or ():
            gap_type_documents.setdefault(gap_type, set()).add(row.get("file") or "")
    # Most widespread first: "most urgent" must mean the gap the largest part of
    # the portfolio shares, not the one that sorts first alphabetically.
    recurring_gap_types = [gt for gt, _n in sorted(
        ((gt, len(files)) for gt, files in gap_type_documents.items() if len(files) >= 2),
        key=lambda item: (-item[1], item[0]))]
    single_document_gap_types = sorted(gt for gt, files in gap_type_documents.items() if len(files) == 1)
    all_gap_types = sorted(gap_type_documents)

    def _first_doc(*types: str) -> dict:
        return next((row for row in doc_rows if row.get("document_type") in types), {})

    strongest_legal = _first_doc("binding_legal_instrument")
    strongest_voluntary = _first_doc("voluntary_risk_framework")
    # Public-sector and institutional operating policies are different sources
    # with different authority; collapsing them mislabels a bank standard or a
    # university policy as government policy.
    strongest_public_policy = _first_doc("public_sector_policy", "executive_policy_directive")
    strongest_internal_policy = _first_doc("internal_policy", "implementation_guide")
    strongest_clinical_sector = _first_doc("sector_assurance_checklist")
    strongest_procurement = _first_doc("procurement_assessment_form")
    urgent_gap = (recurring_gap_types[0] if recurring_gap_types
                  else "no gap type recurs across this portfolio")
    matrix_rows = []
    for row in doc_rows:
        dt = row.get("document_type")
        matrix_rows.append(
            "| {file} | {legal} | {policy} | {assurance} | {operational} | {evidence} | {lifecycle} | {accountability} | {redress} | {readiness} |".format(
                file=row.get("file"),
                legal="high" if dt == "binding_legal_instrument" else "limited",
                policy="high" if dt in {"executive_policy_directive", "public_sector_policy", "internal_policy"} else "medium" if dt == "binding_legal_instrument" else "limited",
                assurance="high" if dt in {"sector_assurance_checklist", "procurement_assessment_form"} else "medium" if dt == "technical_standard" else "limited",
                operational="requires local closure" if row.get("gap_count", 0) else "review required",
                evidence="quote-backed, sufficiency not presumed" if row.get("quote_count", 0) else "source review required",
                # Derived from each document's own gap register, not asserted.
                # Where the document creates too few expectations to test — a
                # values statement, an extract, a term list — the absence of a
                # gap is not the presence of a control, and every column says so.
                lifecycle=_matrix_cell(row, "lifecycle_without_change_control",
                                       "gap: change after approval not governed",
                                       "no change-control gap detected"),
                accountability=_matrix_cell(row, "obligation_without_owner",
                                            "gap: duties without a named owner",
                                            "no ownership gap detected"),
                redress=_matrix_cell(row, "incident_reporting_without_redress",
                                     "gap: no challenge route for affected people",
                                     "no redress gap detected"),
                readiness=("not assessable from this document"
                           if _not_assessable(row)
                           else "ready for control mapping, not standalone assurance"),
            )
        )
    report_lines = [
        f"# Batch Institutional Governance Report — {batch_id}", "",
        "## Batch identity", "",
        f"- **Batch run ID:** {batch_id}", f"- **Processed at UTC:** {summary.get('processed_at_utc')}", f"- **Success count:** {summary.get('success_count')}", f"- **Failed count:** {summary.get('failed_count')}", "",
        "## Processed file list", "",
    ]
    for row in doc_rows:
        report_lines.append(f"- {row['file']} — {row['document_type']} — institutional reports: {', '.join(row['institutional_reports'])}")
    report_lines += ["", "## Document type summary", "", json.dumps(type_counts, indent=2, sort_keys=True), "", "## Governance-force matrix", "", "| Document | Legal force | Policy force | Assurance/procurement force | Operational closure | Evidence sufficiency | Lifecycle control | Accountability closure | Redress/contestability | Implementation readiness |", "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    report_lines.extend(matrix_rows or ["| n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |"] )
    report_lines += [
        "", "## Governance force comparison", "",
    ]
    report_lines.extend(force_rows or ["- No successful documents were available for comparison."])
    report_lines += [
        "", "## Portfolio source roles", "",
        f"- **Strongest legal source:** {strongest_legal.get('file', 'none detected')}.",
        f"- **Strongest voluntary governance design source:** {strongest_voluntary.get('file', 'none detected')}.",
        f"- **Strongest public-sector operating policy:** {strongest_public_policy.get('file', 'none detected')}.",
        f"- **Strongest institutional operating policy:** {strongest_internal_policy.get('file', 'none detected')}.",
        f"- **Strongest procurement instrument:** {strongest_procurement.get('file', 'none detected')}.",
        f"- **Strongest clinical/sector assurance source:** {strongest_clinical_sector.get('file', 'none detected')}.",
        f"- **Most urgent recurring control gap:** {urgent_gap}.",
        "", "## Gaps across the portfolio", "",
    ]
    if recurring_gap_types:
        report_lines.append(f"Recurring in two or more documents ({len(doc_rows)} assessed):")
        report_lines.extend(f"- {gap_type} — {len(gap_type_documents[gap_type])} documents"
                            for gap_type in recurring_gap_types)
    else:
        report_lines.append(
            f"No gap type recurs across the {len(doc_rows)} documents assessed. "
            f"The gaps below belong to a single document each and should be "
            f"actioned there rather than as a portfolio programme.")
    if single_document_gap_types:
        report_lines += ["", "Single-document gaps:"]
        report_lines.extend(
            f"- {gap_type} — {sorted(gap_type_documents[gap_type])[0]}"
            for gap_type in single_document_gap_types)
    if not all_gap_types:
        report_lines.append("- No gap was detected in any document in this batch.")
    report_lines += ["", "## Cross-document failure pathways", "", "- Portfolio-level failure can occur when multiple source documents are cited as assurance while no combined owner, evidence register, threshold, cadence, or escalation model is implemented.", "", "## Priority implementation roadmap", ""]
    for ctrl in all_controls[:10]:
        report_lines.append(f"- **{ctrl.get('control_id')} ({ctrl.get('priority')}):** {ctrl.get('control_name')} — source: {ctrl.get('source_document')}")
    report_lines += ["", "## Recommended combined operating model", "", "Create a combined operating model with a legal-obligation map, policy implementation tracker, sector assurance register, evidence sufficiency matrix, lifecycle review gate, named accountability sign-off, redress/contestability pathway, and implementation-readiness dashboard. Link each source document to accountable owners, implementation artifacts, quote IDs, gap IDs, control IDs, review cadence, thresholds, escalation gates, and decision consequences.", "", "## Links/paths to each document institutional report", ""]
    for row in doc_rows:
        for report in row.get("institutional_reports", []):
            report_lines.append(f"- {report}")
    paths = {
        "batch_institutional_report": output_root / "batch_institutional_report.md",
        "portfolio_gap_register": output_root / "portfolio_gap_register.json",
        "portfolio_control_roadmap": output_root / "portfolio_control_roadmap.md",
        "batch_quote_bank": output_root / "batch_quote_bank.md",
        "batch_ai_prompt": output_root / "batch_ai_prompt.md",
        "batch_ai_input_bundle": output_root / "batch_ai_input_bundle.json",
    }
    paths["batch_institutional_report"].write_text("\n".join(report_lines) + "\n", encoding="utf-8")
    json_dump(paths["portfolio_gap_register"], {"batch_run_id": batch_id, "gaps": all_gaps})
    roadmap = ["# Portfolio Control Roadmap", ""] + [f"- **{c.get('control_id')} ({c.get('priority')}):** {c.get('control_name')} — owner: {c.get('owner')} — source: {c.get('source_document')}" for c in all_controls]
    paths["portfolio_control_roadmap"].write_text("\n".join(roadmap) + "\n", encoding="utf-8")
    quote_md = ["# Batch Quote Bank", ""]
    for q in all_quotes:
        quote_md += [f"## {q.get('quote_id')} — {q.get('original_file_name')} — {q.get('signal_category')}", "", f"> {q.get('exact_quote')}", ""]
    paths["batch_quote_bank"].write_text("\n".join(quote_md), encoding="utf-8")
    paths["batch_ai_prompt"].write_text("# Batch AI Analyst Prompt\n\nUse only the provided deterministic batch AI input bundle, quote IDs, gap IDs, control IDs, and source metadata. Do not invent quotes, legal claims, obligations, scores, documents, actors, controls, certifications, or legal-validity conclusions.\n", encoding="utf-8")
    json_dump(paths["batch_ai_input_bundle"], {"batch_metadata": summary, "documents": doc_rows, "quote_bank": all_quotes, "portfolio_gap_register": all_gaps, "portfolio_control_roadmap": all_controls})
    # Also copy batch-level outputs into a subdirectory under the timestamped summaries
    # area for workflow artifacts without polluting the historical summary JSON glob.
    artifact_dir = args.batch_summaries_dir / f"{batch_id}_institutional_artifacts"
    artifact_dir.mkdir(parents=True, exist_ok=True)
    for name, path in paths.items():
        target = artifact_dir / path.name
        shutil.copyfile(path, target)
    return {name: str(path) for name, path in paths.items()}

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Process pending LAIF input documents as a deterministic batch.")
    parser.add_argument("--pending-dir", type=Path, default=Path("laif_inputs/pending"))
    parser.add_argument("--processed-dir", type=Path, default=Path("laif_inputs/processed"))
    parser.add_argument("--failed-dir", type=Path, default=Path("laif_inputs/failed"))
    parser.add_argument("--batch-summaries-dir", type=Path, default=Path("laif_inputs/batch_summaries"))
    parser.add_argument("--mode", choices=ASSESSMENT_MODES, default="external_framework")
    parser.add_argument("--sector", choices=SECTOR_CHOICES, default="auto")
    parser.add_argument("--extractor", choices=EXTRACTOR_CHOICES, default="auto")
    parser.add_argument("--commit-mode", choices=COMMIT_MODES, default="copy")
    parser.add_argument("--reprocess", action="store_true", default=False)
    parser.add_argument("--max-files", type=int, default=20)
    parser.add_argument("--output-summary", type=Path, default=Path("laif_batch_summary.json"))
    parser.add_argument("--fail-fast", action="store_true", default=False)
    return parser


@contextmanager
def queue_lock(pending: Path):
    state = pending / ".laif-batch"
    state.mkdir(parents=True, exist_ok=True)
    with (state / "queue.lock").open("a+b") as handle:
        handle.seek(0)
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise OSError(f"Cannot take the batch queue lock at {state}: {exc}") from exc
        yield


def run_queue(args: argparse.Namespace) -> int:
    started = utc_now_iso()
    batch_run_id = f"{compact_utc_timestamp()}__batch"
    for directory in (args.pending_dir, args.processed_dir, args.failed_dir, args.batch_summaries_dir):
        directory.mkdir(parents=True, exist_ok=True)

    successes: list[dict] = []
    recovered_inputs, failures = recover_moves(args.pending_dir)
    skipped: list[dict] = []
    attempted = 0
    candidates = {} if args.reprocess else prior_successes(args)

    for source in pending_candidates(args.pending_dir):
        if failures and args.fail_fast:
            skipped.append({"source_path": str(source), "file_name": source.name, "reason": "fail_fast"})
            continue
        suffix = source.suffix.lower()
        if suffix not in SUPPORTED_EXTENSIONS:
            skipped.append({"source_path": str(source), "file_name": source.name, "reason": "unsupported_extension", "extension": suffix})
            continue

        try:
            source_hash = sha256_file(source)
            prior = verified_prior(candidates.get((source_hash, source.name), []), source, source_hash, args.commit_mode)
            if prior:
                duplicate = {"source_path": str(source), "file_name": source.name, "reason": "duplicate_source_sha256", "source_sha256": source_hash, "prior": prior}
                if args.commit_mode == "move":
                    duplicate["pending_action"] = finish_move(source, source_hash)
                skipped.append(duplicate)
                continue
            if attempted >= args.max_files:
                skipped.append({"source_path": str(source), "file_name": source.name, "reason": "max_files_reached", "max_files": args.max_files})
                continue
            attempted += 1
            result = process_one(source, args)
        except OSError as exc:
            failures.append({"status": "failed", "source_path": str(source), "original_file_name": source.name, "error": str(exc)})
            continue
        if result["status"] == "success":
            successes.append(result)
        else:
            failures.append(result)

    finished = utc_now_iso()
    timestamped_summary_path = args.batch_summaries_dir / f"{batch_run_id}.json"
    summary = {
        "batch_run_id": batch_run_id,
        "started_at_utc": started,
        "finished_at_utc": finished,
        "processed_at_utc": finished,
        "timestamped_summary_path": str(timestamped_summary_path),
        "latest_summary_path": str(args.output_summary),
        "pending_dir": str(args.pending_dir),
        "processed_dir": str(args.processed_dir),
        "failed_dir": str(args.failed_dir),
        "batch_summaries_dir": str(args.batch_summaries_dir),
        "mode": args.mode,
        "sector": args.sector,
        "extractor": args.extractor,
        "commit_mode": args.commit_mode,
        "reprocess": args.reprocess,
        "max_files": args.max_files,
        "success_count": len(successes),
        "failed_count": len(failures),
        "skipped_count": len(skipped),
        "recovered_inputs": recovered_inputs,
        "successes": successes,
        "failures": failures,
        "skipped": skipped,
    }
    summary["batch_institutional_outputs"] = write_batch_institutional_outputs(summary, args)
    json_dump(timestamped_summary_path, summary)
    json_dump(args.output_summary, summary)
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 1 if failures else 0


def run(args: argparse.Namespace) -> int:
    try:
        with queue_lock(args.pending_dir):
            return run_queue(args)
    except OSError as exc:
        print(f"LAIF batch stopped: {exc}", file=sys.stderr)
        return 1


def main(argv: list[str] | None = None) -> int:
    return run(build_parser().parse_args(argv))


if __name__ == "__main__":
    raise SystemExit(main())
