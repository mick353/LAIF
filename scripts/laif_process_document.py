#!/usr/bin/env python3
"""Document ingestion wrapper for LAIF structural assessment.

This runner extracts local document text, assesses the extracted text with the
existing LAIF assessment engine, and writes markdown/JSON artifacts plus an
append-only processing index. It does not perform OCR, network fetches, scoring
changes, certification changes, or governance/protected-artifact mutations.
"""

from __future__ import annotations

import argparse
import bisect
import datetime as _dt
import hashlib
import html
import functools
import json
import os
import re
import sys
from contextlib import contextmanager
from dataclasses import dataclass, field
from itertools import count
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Callable, Iterable

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.laif_evidence_display import (
    evidence_links, locate, passage, anchor,
)
from laif_engine.documentary_clause import complete_native_sentence, has_operative_statement
from scripts.laif_reader_summaries import reader_summary, method_sha256 as reader_summary_method_sha256

from assessment_engine import (
    assess,
    classify_document_type,
    generate_markdown_report,
    toolchain_fingerprint,
)

MIN_EXTRACTED_CHARACTERS = 20
DEFAULT_OUTPUT_DIR = "laif_outputs"
INDEX_FILE_NAME = "laif_processing_index.jsonl"
RUN_RECEIPT_SUFFIX = ".laif-run.json"
RUN_RECEIPT_SCHEMA = "laif.assessment-run.v1"
ANALYST_ARTIFACT_NAMES = frozenset({
    "analyst_bundle.json", "quote_bank.jsonl", "quote_bank.md", "verification_required_evidence.md",
    "governance_gap_register.json", "failure_pathways.json", "control_recommendations.json",
    "AI_ANALYST_PROMPT.md", "AI_ANALYST_INPUT_BUNDLE.json", "AI_REPORT_VALIDATION_RULES.md",
})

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
BUILTIN_EXTENSIONS = {".txt", ".md", ".markdown"}


@dataclass
class ExtractionResult:
    text: str
    extractor_used: str
    extraction_confidence: str
    warnings: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class PreparedDocument:
    path: Path
    extractor_requested: str
    source_sha256: str
    extraction: ExtractionResult


class ExtractionError(RuntimeError):
    """Raised when local document text cannot be extracted safely."""


def utc_now_iso() -> str:
    return _dt.datetime.now(_dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def safe_stem(stem: str) -> str:
    safe = re.sub(r"[^A-Za-z0-9._-]+", "-", stem.strip())
    safe = re.sub(r"-+", "-", safe).strip(".-_")
    return safe[:120].rstrip(".-_") or "document"


def normalize_text(text: str) -> str:
    return (text or "").replace("\r\n", "\n").replace("\r", "\n").strip()


def ensure_minimum_text(result: ExtractionResult, path: Path) -> ExtractionResult:
    text = normalize_text(result.text)
    if len(text) < MIN_EXTRACTED_CHARACTERS:
        raise ExtractionError(
            f"Extracted text from {path} is empty or below the safe minimum "
            f"threshold of {MIN_EXTRACTED_CHARACTERS} characters."
        )
    result.text = text
    return result


def extract_builtin(path: Path) -> ExtractionResult:
    if path.suffix.lower() not in BUILTIN_EXTENSIONS:
        raise ExtractionError(f"Built-in extractor supports only .txt, .md, and .markdown files: {path}")
    try:
        text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        text = path.read_text(encoding="utf-8-sig")
    return ExtractionResult(text=text, extractor_used="builtin", extraction_confidence="high")


def extract_text_fallback(path: Path) -> ExtractionResult:
    """Read UTF-8 text from a non-text extension for deterministic tests/smokes."""
    try:
        text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        text = path.read_text(encoding="utf-8-sig")
    return ExtractionResult(text=text, extractor_used="text-fallback", extraction_confidence="low", warnings=["non-text extension decoded as UTF-8 text"])


def extract_docling(path: Path) -> ExtractionResult:
    try:
        from docling.document_converter import DocumentConverter
    except ImportError as exc:
        raise ExtractionError("Docling extractor requested but docling is not installed.") from exc

    converter = DocumentConverter()
    converted = converter.convert(str(path))
    document = getattr(converted, "document", converted)
    if hasattr(document, "export_to_markdown"):
        text = document.export_to_markdown()
    elif hasattr(document, "export_to_text"):
        text = document.export_to_text()
    else:
        text = str(document)
    return ExtractionResult(text=text, extractor_used="docling", extraction_confidence="medium")


def extract_markitdown(path: Path) -> ExtractionResult:
    try:
        from markitdown import MarkItDown
    except ImportError as exc:
        raise ExtractionError("MarkItDown extractor requested but markitdown is not installed.") from exc

    converted = MarkItDown().convert(str(path))
    text = getattr(converted, "text_content", None) or getattr(converted, "markdown", None) or str(converted)
    return ExtractionResult(text=text, extractor_used="markitdown", extraction_confidence="medium")


def extract_python_docx(path: Path) -> ExtractionResult:
    if path.suffix.lower() != ".docx":
        raise ExtractionError("python-docx extractor supports only .docx files.")
    try:
        import docx
    except ImportError as exc:
        raise ExtractionError("python-docx extractor requested but python-docx is not installed.") from exc

    document = docx.Document(str(path))
    parts: list[str] = [paragraph.text for paragraph in document.paragraphs if paragraph.text]
    for table in document.tables:
        for row in table.rows:
            cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
            if cells:
                parts.append(" | ".join(cells))
    return ExtractionResult(text="\n".join(parts), extractor_used="python-docx", extraction_confidence="medium")


def extract_pypdf(path: Path) -> ExtractionResult:
    if path.suffix.lower() != ".pdf":
        raise ExtractionError("pypdf extractor supports only .pdf files.")
    reader_class = None
    module_name = None
    try:
        from pypdf import PdfReader as reader_class  # type: ignore[assignment]
        module_name = "pypdf"
    except ImportError:
        try:
            from PyPDF2 import PdfReader as reader_class  # type: ignore[assignment]
            module_name = "PyPDF2"
        except ImportError as exc:
            raise ExtractionError("pypdf extractor requested but neither pypdf nor PyPDF2 is installed.") from exc

    reader = reader_class(str(path))
    pages = []
    for page in reader.pages:
        pages.append(page.extract_text() or "")
    return ExtractionResult(text="\n".join(pages), extractor_used=module_name or "pypdf", extraction_confidence="medium")


def _attempt(name: str, func: Callable[[Path], ExtractionResult], path: Path) -> tuple[ExtractionResult | None, str | None]:
    try:
        return ensure_minimum_text(func(path), path), None
    except ExtractionError as exc:
        return None, str(exc)
    except Exception as exc:  # local parser failures should be clear, not silent
        return None, f"{name} extractor failed for {path}: {exc}"


def extract_document(path: Path, extractor: str = "auto") -> ExtractionResult:
    if not path.exists() or not path.is_file():
        raise ExtractionError(f"Input file does not exist or is not a regular file: {path}")

    suffix = path.suffix.lower()
    # Keep format support independent of whichever optional parsers are installed.
    if suffix not in BUILTIN_EXTENSIONS | {".docx", ".pdf"}:
        raise ExtractionError(
            f"Unsupported file type {suffix or '<none>'}; supported types are "
            ".txt, .md, .markdown, .docx and .pdf."
        )
    explicit_extractors = {
        "builtin": extract_builtin,
        "docling": extract_docling,
        "markitdown": extract_markitdown,
        "python-docx": extract_python_docx,
        "pypdf": extract_pypdf,
    }
    if extractor in explicit_extractors:
        result, error = _attempt(extractor, explicit_extractors[extractor], path)
        if result is None:
            raise ExtractionError(error)
        return result

    warnings: list[str] = []
    attempts: list[tuple[str, Callable[[Path], ExtractionResult]]] = []
    if suffix in BUILTIN_EXTENSIONS:
        attempts.append(("builtin", extract_builtin))
    attempts.extend((("docling", extract_docling), ("markitdown", extract_markitdown)))
    if suffix == ".docx":
        attempts.append(("python-docx", extract_python_docx))
        attempts.append(("text-fallback", extract_text_fallback))
    if suffix == ".pdf":
        attempts.append(("pypdf", extract_pypdf))
        attempts.append(("text-fallback", extract_text_fallback))

    for name, func in attempts:
        result, warning = _attempt(name, func, path)
        if result is not None:
            result.warnings.extend(warnings)
            return result
        if warning:
            warnings.append(warning)

    if not attempts:
        raise ExtractionError(
            f"Unsupported file type {suffix or '<none>'}; no extractor can handle it without optional packages."
        )
    attempted = "; ".join(warnings)
    if suffix not in BUILTIN_EXTENSIONS and suffix not in {".docx", ".pdf"}:
        raise ExtractionError(
            f"Unsupported file type {suffix or '<none>'}; no installed extractor could handle it. "
            f"Attempted extractors: {attempted}"
        )
    raise ExtractionError("Unable to extract document text. Attempted extractors: " + attempted)


def prepare_document(path: Path, extractor: str = "auto", *, reuse: PreparedDocument | None = None) -> PreparedDocument:
    """Supply one byte-checked extraction to analyses of the same local source."""
    path = path.expanduser().resolve()
    if not path.is_file():
        raise ExtractionError(f"Input file does not exist or is not a regular file: {path}")
    if reuse is not None and (reuse.path != path or reuse.extractor_requested != extractor):
        raise ExtractionError("Prepared document does not match the requested path and extractor.")
    try:
        source_sha256 = sha256_file(path)
        if reuse is not None:
            if reuse.source_sha256 != source_sha256:
                raise ExtractionError("Source bytes changed after document preparation. Start a new assessment.")
            return reuse
        extraction = extract_document(path, extractor)
        if sha256_file(path) != source_sha256:
            raise ExtractionError("Source bytes changed during extraction. Try again with a stable source copy.")
    except OSError as exc:
        raise ExtractionError(f"Could not read source bytes at {path}: {exc}") from exc
    return PreparedDocument(path, extractor, source_sha256, extraction)


def _term_hits(text: str, terms: Iterable[str]) -> int:
    """Count how many DISTINCT terms occur, not how many times any one occurs.

    Every caller uses the result as a count of independent signals (">= 2
    signals present"). Occurrence counting made a single generic phrase
    repeated twice indistinguishable from two independent markers, which
    misclassified documents on one incidental word.
    """
    lowered = (text or "").lower()
    return sum(1 for term in terms if term.lower() in lowered)


EU_AI_ACT_SIGNAL_TERMS = (
    "regulation laying down harmonised rules",
    "harmonised rules on artificial intelligence",
    "artificial intelligence act",
    "high-risk ai systems",
    "provider",
    "providers",
    "deployer",
    "deployers",
    "conformity assessment",
    "market surveillance",
    "official journal",
    "general-purpose ai model",
    "placing on the market",
    "post-market monitoring",
    "technical documentation",
    "serious incident reporting",
)

PUBLIC_SECTOR_POLICY_SIGNAL_TERMS = (
    "policy for the responsible use of ai in government",
    "responsible use of ai in government",
    "public servants must",
    "government agencies must",
    "agencies must disclose",
    "responsible ai use by agencies",
    "accountable official",
    "accountable officials",
    # "human review" deliberately excluded: it is a generic oversight term used
    # in clinical, employment, financial, and corporate instruments alike, and
    # is not evidence of a public-sector operating policy.
    "disclose ai use",
    "ai use register",
    "ai use registers",
    "public sector policy",
    "digital transformation agency",
    "dta",
)


def eu_ai_act_broad_legal_signal(text: str) -> bool:
    lowered = (text or "").lower()
    hits = _term_hits(lowered, EU_AI_ACT_SIGNAL_TERMS)
    employment_hits = _term_hits(lowered, ("employment", "worker", "workers", "labour", "recruitment", "workplace rights"))
    return hits >= 2 and ("harmonised rules" in lowered or "artificial intelligence act" in lowered or "regulation laying down" in lowered or hits >= employment_hits + 2)


def public_sector_policy_signal(text: str) -> bool:
    return _term_hits(text, PUBLIC_SECTOR_POLICY_SIGNAL_TERMS) >= 2


def executive_policy_directive_signal(text: str) -> bool:
    lowered = (text or "").lower()
    return "executive order" in lowered and any(term in lowered for term in ("federal agencies", "agency heads", "secretaries", "secretary"))


def voluntary_risk_framework_signal(text: str) -> bool:
    lowered = (text or "").lower()
    return "risk management framework" in lowered and any(term in lowered for term in ("voluntary", "govern, map, measure", "non-sector-specific", "use-case agnostic"))


def sector_assurance_checklist_signal(text: str) -> bool:
    lowered = (text or "").lower()
    clinical_hits = _term_hits(lowered, ("clinical", "patient", "nhs", "dcb0129", "hazard log", "clinical safety case"))
    return ("digital technology assessment criteria" in lowered or "dtac" in lowered or clinical_hits >= 2) and clinical_hits >= 1


def broad_governance_framework_signal(text: str) -> bool:
    lowered = (text or "").lower()
    if eu_ai_act_broad_legal_signal(text):
        return True
    broad_terms = (
        "risk management framework", "voluntary framework", "non-sector-specific", "use-case agnostic",
        "harmonised rules", "artificial intelligence act", "conformity assessment", "market surveillance",
        "regulation laying down", "executive order", "federal agencies", "providers", "deployers",
        "trustworthy ai", "govern map measure manage", "govern, map, measure, and manage",
        "responsible use of ai in government", "public servants", "federal agencies",
    )
    legal_terms = ("regulation", "article", "official journal", "conformity", "provider", "deployer", "market surveillance")
    framework_hits = sum(lowered.count(term) for term in broad_terms)
    legal_hits = sum(lowered.count(term) for term in legal_terms)
    employment_hits = sum(lowered.count(term) for term in ("employment", "worker", "workers", "hiring", "candidate", "hr"))
    clinical_hits = sum(lowered.count(term) for term in ("clinical", "patient", "clinician", "nhs", "dcb0129", "hazard log"))
    if clinical_hits >= 2:
        return False
    return framework_hits >= 1 or (legal_hits >= 3 and legal_hits >= employment_hits)


def auto_sector(text: str) -> str:
    lowered = text.lower()
    doc_type = classify_document_type(text)
    if doc_type in {"binding_legal_instrument", "voluntary_risk_framework"}:
        return "general_ai_governance"
    if doc_type == "executive_policy_directive" or executive_policy_directive_signal(text):
        return "government_service_delivery" if any(term in lowered for term in ("federal agencies", "agency heads", "secretaries", "secretary")) else "general_ai_governance"
    if doc_type == "sector_assurance_checklist" or sector_assurance_checklist_signal(text):
        return "clinical_ai"
    if doc_type == "public_sector_policy" or public_sector_policy_signal(text):
        return "government_service_delivery"
    if eu_ai_act_broad_legal_signal(text) or voluntary_risk_framework_signal(text):
        return "general_ai_governance"
    if broad_governance_framework_signal(text):
        return "general_ai_governance"
    patterns: list[tuple[str, Iterable[str]]] = [
        ("clinical_ai", ("clinical", "patient", "clinician", "diagnosis", "medical", "healthcare", "safety incident", "dcb0129", "hazard log", "nhs")),
        ("procurement_vendor_governance", ("procurement", "vendor", "contract", "supplier", "service level", "audit access")),
        ("employment_hr_ai", ("employment", "hiring", "hr", "human resources", "candidate", "adverse action")),
        ("education_ai", ("education", "student", "academic", "school", "accessibility", "learning")),
        ("financial_services_ai", ("credit", "lending", "loan", "mortgage", "underwriting", "borrower", "applicant", "policyholder", "premium", "affordability", "aml", "model risk", "model validation", "financial crime", "bank")),
        ("government_service_delivery", ("public service", "public sector", "government", "government agencies", "agencies must", "public servants", "accountable officials", "ai use register", "service delivery", "administrative review", "benefit", "caseworker", "claimant", "claimants", "council", "local authority", "entitlement")),
        ("departmental_ai_development", ("software development", "release", "pipeline", "model register", "rollback", "architecture")),
    ]
    # Whole-word counting. Substring counting silently matched "hr" inside
    # "through"/"thresholds" and "benefit" inside "benefits", routing documents
    # to unrelated sector profiles.
    def _count(term: str) -> int:
        if " " in term:
            return lowered.count(term)
        return len(re.findall(rf"\b{re.escape(term)}\b", lowered))

    scores = [(sum(_count(term) for term in terms), sector) for sector, terms in patterns]
    best_score, best_sector = max(
        scores,
        key=lambda item: (item[0], -[s for s, _ in patterns].index(item[1])),
    )
    # A single incidental mention is not a sector. Require either a clear signal
    # or a clear margin over the runner-up before leaving the general profile.
    ranked = sorted(scores, reverse=True)
    runner_up = ranked[1][0] if len(ranked) > 1 else 0
    if best_score >= 3 or (best_score >= 2 and best_score > runner_up):
        return best_sector
    return "general_ai_governance"


def auto_sector_basis(text: str, sector: str | None = None) -> dict:
    """Why a sector was chosen — reported so a user can see and correct it.

    `sector` names the profile actually used by the assessment. It must be
    passed wherever the basis is displayed next to that profile: the runner's
    own detector and the engine's document-type-led routing can legitimately
    reach different answers, and showing one profile's name beside the other's
    evidence is incoherent.
    """
    lowered = (text or "").lower()
    chosen = sector or auto_sector(text)
    terms_by_sector = {
        "clinical_ai": ("clinical", "patient", "clinician", "diagnosis", "medical", "healthcare", "dcb0129", "hazard log", "nhs"),
        "procurement_vendor_governance": ("procurement", "vendor", "contract", "supplier", "service level", "audit access"),
        "employment_hr_ai": ("employment", "hiring", "hr", "human resources", "candidate", "adverse action"),
        "education_ai": ("education", "student", "academic", "school", "learning"),
        "financial_services_ai": ("credit", "lending", "loan", "mortgage", "underwriting", "applicant", "premium", "aml", "model risk", "model validation", "bank"),
        "government_service_delivery": ("public service", "public sector", "government", "public servants", "service delivery", "caseworker", "claimant", "council", "local authority"),
        "departmental_ai_development": ("software development", "release", "pipeline", "model register", "rollback", "architecture"),
        "general_ai_governance": (),
    }
    hits = []
    for term in terms_by_sector.get(chosen, ()):
        n = (lowered.count(term) if " " in term
             else len(re.findall(rf"\b{re.escape(term)}\b", lowered)))
        if n:
            hits.append(f"{term} ×{n}")
    if hits:
        basis = ", ".join(hits[:6])
    elif chosen != "general_ai_governance":
        # The profile came from document type or an instrument anchor, not from
        # sector vocabulary. Saying "no vocabulary reached the threshold" beside
        # a named profile would read as a contradiction.
        basis = ("routed by document type rather than sector vocabulary; "
                 "override with --sector if the institutional context differs")
    else:
        basis = "no sector-specific vocabulary reached the detection threshold"
    return {"sector": chosen, "basis": basis, "auto_detected": True}

def resolve_assessment_mode(mode: str) -> str:
    return "laif_native_certification" if mode == "laif_native" else "external_framework"


def build_processing_metadata(
    *,
    input_path: Path,
    input_path_original: str,
    output_dir: Path,
    processed_at_utc: str,
    source_sha256: str,
    safe_output_stem: str,
    markdown_enabled: bool,
    json_enabled: bool,
    original_pending_path: str = "",
    stored_source_path: str = "",
) -> dict:
    return {
        "processed_at_utc": processed_at_utc,
        # Identity of the code that produced this artifact. Without it, a
        # committed report cannot be told apart from one the current engine
        # would produce, and the reproducibility claim cannot be checked from
        # the artifact itself.
        "toolchain_fingerprint": toolchain_fingerprint(),
        "input_path_original": input_path_original,
        "input_path": str(input_path),
        "runner_input_path": str(input_path),
        "original_pending_path": original_pending_path or input_path_original,
        "stored_source_path": stored_source_path or str(input_path),
        "input_file_name": input_path.name,
        "original_file_name": input_path.name,
        "original_file_stem": input_path.stem,
        "source_sha256": source_sha256,
        **_output_paths(output_dir, safe_output_stem, markdown_enabled, json_enabled),
    }


def _output_paths(output_dir: Path, stem: str, markdown_enabled: bool, json_enabled: bool) -> dict:
    return {
        "safe_output_stem": stem,
        "markdown_output_path": str(output_dir / f"{stem}.laif.md") if markdown_enabled else "",
        "json_output_path": str(output_dir / f"{stem}.laif.json") if json_enabled else "",
    }


@contextmanager
def _reserve_output_stem(output_dir: Path, preferred: str, source_hash: str, *, no_write: bool):
    if no_write:
        yield preferred
        return
    reservations = output_dir / ".laif-reservations"
    analyst_root = output_dir / "analyst"
    if any(path.resolve() != output_dir.resolve() / path.name for path in (reservations, analyst_root)):
        raise ExtractionError("Assessment output directories must stay inside the selected output directory")
    reservations.mkdir(parents=True, exist_ok=True)
    for attempt in count():
        suffix = "" if attempt == 0 else f"-{source_hash[:12]}"
        if attempt > 1:
            suffix += f"-{attempt}"
        stem = preferred[:120 - len(suffix)].rstrip(".-_") + suffix
        reservation = reservations / stem.casefold()
        try:
            reservation.mkdir()
        except FileExistsError:
            continue
        try:
            names = {f"{stem}{ending}".casefold() for ending in
                     (".laif.md", ".laif.json", ".institutional_report.md", ".technical_appendix.md", RUN_RECEIPT_SUFFIX)}
            if any(item.name.casefold() in names for item in output_dir.iterdir()):
                continue
            if analyst_root.exists() and any(item.name.casefold() == stem.casefold() for item in analyst_root.iterdir()):
                continue
            yield stem
            return
        finally:
            reservation.rmdir()


def verify_assessment_receipt(path: Path, source: Path | None = None) -> dict:
    """Check a complete run against its recorded source and artifact bytes."""
    receipt = json.loads(path.read_text(encoding="utf-8"))
    root = path.parent.resolve()

    def safe_artifact(relative: str) -> Path:
        artifact = root / relative
        if artifact.resolve() != artifact or not artifact.is_file():
            raise ExtractionError(f"Assessment artifact missing or redirected: {relative}")
        return artifact

    def artifact_identity(relative: str) -> tuple[int, str]:
        artifact = safe_artifact(relative)
        return artifact.stat().st_size, sha256_file(artifact)

    def read_bundle(relative: str) -> dict:
        return json.loads(safe_artifact(relative).read_text(encoding="utf-8"))

    check_assessment_receipt(path.name, receipt, artifact_identity, read_bundle)
    if source is not None and sha256_file(source) != receipt["source_sha256"]:
        raise ExtractionError("Supplied source bytes do not match the assessment receipt")
    return receipt


def check_assessment_receipt(
    receipt_name: str,
    receipt: dict,
    artifact_identity: Callable[[str], tuple[int, str]],
    read_bundle: Callable[[str], dict],
) -> None:
    """Check the same receipt format for a directory, worker, or archived run."""
    if not isinstance(receipt, dict) or receipt.get("schema") != RUN_RECEIPT_SCHEMA:
        raise ExtractionError("Unknown assessment receipt schema")
    stem = receipt.get("safe_output_stem")
    if not isinstance(stem, str) or stem != safe_stem(stem) or receipt_name != stem + RUN_RECEIPT_SUFFIX:
        raise ExtractionError("Assessment receipt name and output stem do not match")
    for field, digits in (("source_sha256", 64), ("toolchain_fingerprint", 16)):
        value = receipt.get(field)
        if field == "toolchain_fingerprint" and value == "unavailable":
            continue
        if not isinstance(value, str) or not re.fullmatch(rf"[0-9a-f]{{{digits}}}", value):
            raise ExtractionError(f"Invalid {field} in assessment receipt")

    required = {f"{stem}.institutional_report.md", f"{stem}.technical_appendix.md"}
    required.update(f"analyst/{stem}/{name}" for name in ANALYST_ARTIFACT_NAMES)
    optional = {f"{stem}.laif.md", f"{stem}.laif.json"}
    artifacts = receipt.get("artifacts")
    if not isinstance(artifacts, dict) or not required <= artifacts.keys() <= required | optional:
        raise ExtractionError("Assessment receipt artifact inventory is incomplete or contains unexpected paths")
    for relative, expected in artifacts.items():
        size, sha256 = artifact_identity(relative)
        if (not isinstance(expected, dict) or type(expected.get("size_bytes")) is not int
                or expected["size_bytes"] != size or expected.get("sha256") != sha256):
            raise ExtractionError(f"Assessment artifact bytes do not match: {relative}")
    bundle = read_bundle(f"analyst/{stem}/analyst_bundle.json")
    if not isinstance(bundle, dict) or not isinstance(bundle.get("processing_metadata"), dict):
        raise ExtractionError("Analyst bundle is missing its processing metadata")
    processing = bundle["processing_metadata"]
    keys = ("safe_output_stem", "processed_at_utc", "source_sha256", "toolchain_fingerprint")
    if any(processing.get(key) != receipt.get(key) for key in keys):
        raise ExtractionError("Analyst bundle and assessment receipt identities do not match")
    for field, suffix in (("markdown_output_path", ".laif.md"), ("json_output_path", ".laif.json")):
        if bool(processing.get(field)) != (stem + suffix in artifacts):
            raise ExtractionError("Assessment receipt does not cover the declared report outputs")


def markdown_metadata_block(processing: dict, extraction: dict, assessment: dict) -> str:
    lines = [
        "## Document Processing Metadata",
        "",
        f"- **Processed at UTC / processed_at_utc:** {processing['processed_at_utc']}",
        f"- **Original input path:** {processing['input_path_original']}",
        f"- **Resolved input path / runner_input_path:** {processing['runner_input_path']}",
        f"- **Original pending path / original_pending_path:** {processing['original_pending_path']}",
        f"- **Stored source path / stored_source_path:** {processing['stored_source_path']}",
        f"- **Original file name:** {processing['original_file_name']}",
        f"- **Source SHA-256:** {processing['source_sha256']}",
        f"- **Extractor used:** {extraction['extractor_used']}",
        f"- **Extracted characters:** {extraction['extracted_characters']}",
        f"- **Assessment mode:** {assessment.get('assessment_mode', '')}",
        f"- **Sector profile:** {assessment.get('sector_profile', '')}",
        f"- **Safe output stem:** {processing['safe_output_stem']}",
        f"- **Markdown output path:** {processing['markdown_output_path']}",
        f"- **JSON output path:** {processing['json_output_path']}",
        "",
        "---",
        "",
    ]
    return "\n".join(lines)


def json_dump(path: Path, payload: dict) -> None:
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def index_record(processing: dict, extraction: dict, assessment: dict, input_path: Path, document_name: str) -> dict:
    return {
        "processed_at_utc": processing["processed_at_utc"],
        # The append-only trail is the durable record of what was assessed and
        # when; without the toolchain identity it cannot say by what.
        "toolchain_fingerprint": processing.get("toolchain_fingerprint", ""),
        "original_file_name": processing["original_file_name"],
        "input_path_original": processing["input_path_original"],
        "input_path": str(input_path),
        "runner_input_path": processing.get("runner_input_path", str(input_path)),
        "original_pending_path": processing.get("original_pending_path", processing.get("input_path_original")),
        "stored_source_path": processing.get("stored_source_path", str(input_path)),
        "source_sha256": processing["source_sha256"],
        "safe_output_stem": processing["safe_output_stem"],
        "markdown_output_path": processing["markdown_output_path"],
        "json_output_path": processing["json_output_path"],
        "document_name": document_name,
        "assessment_mode": assessment.get("assessment_mode"),
        "sector_profile": assessment.get("sector_profile"),
        "document_type": assessment.get("document_type"),
        "formal_laif_native_compliance": assessment.get("formal_laif_native_compliance", assessment.get("formal_laif_compliance")),
        "overall_readiness_score": assessment.get("overall_readiness_score", assessment.get("overall_score")),
        "evidence_trace_count": len(assessment.get("evidence_traces", [])),
        "remediation_patch_count": len(assessment.get("remediation_patches", [])),
        "calibration_caution_count": len(assessment.get("calibration_cautions", [])),
        "gaming_risk_note_count": len(assessment.get("gaming_risk_notes", [])),
        "extractor_used": extraction.get("extractor_used"),
        "extracted_characters": extraction.get("extracted_characters"),
        "extraction_confidence": extraction.get("extraction_confidence"),
        "warning_count": extraction.get("warning_count"),
        "error_count": extraction.get("error_count"),
    }


def append_index(output_dir: Path, record: dict) -> None:
    index_path = output_dir / INDEX_FILE_NAME
    data = (json.dumps(record, sort_keys=True) + "\n").encode("utf-8")
    with index_path.open("ab", buffering=0) as handle:
        # Native locks are released on close or process exit. The browser
        # runner has its own filesystem in each assessment worker.
        if os.name == "nt":
            import msvcrt
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_LOCK, 1)
        elif sys.platform != "emscripten":
            import fcntl
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
        previous_end = handle.seek(0, os.SEEK_END)
        try:
            if handle.write(data) != len(data):
                raise OSError("Incomplete processing index write")
        except OSError:
            handle.truncate(previous_end)
            raise


SIGNAL_CATEGORIES: list[tuple[str, tuple[str, ...], str]] = [
    ("risk management", ("risk management", "risk assessment", "risk", "govern", "map", "measure", "manage"), "source_risk_management"),
    ("human oversight", ("human oversight", "human review", "override", "intervention", "clinician review"), "operational_control"),
    ("clinical safety", ("clinical safety", "patient", "hazard log", "safety case", "DCB0129"), "sector_safety"),
    ("technical security", ("secure", "security", "resilient", "cybersecurity"), "technical_control"),
    ("data protection", ("data protection", "data governance", "data quality"), "data_governance"),
    ("privacy", ("privacy", "privacy-enhanced", "confidentiality"), "privacy_control"),
    ("audit/documentation", ("audit", "documentation", "document", "evidence", "record", "traceability"), "evidence_artifact"),
    ("monitoring/review", ("monitor", "review", "evaluate", "assessment", "supervision"), "monitoring_review"),
    ("incident reporting", ("incident", "reporting", "safety incident"), "incident_response"),
    ("accountability/owner", ("accountability", "accountable", "owner", "responsible", "assign"), "ownership"),
    ("enforcement/consequence", ("enforcement", "consequence", "penalty", "shall", "must"), "enforcement"),
    ("lifecycle/change control", ("lifecycle", "change control", "change", "release"), "lifecycle_control"),
    ("rollback/fallback", ("rollback", "fallback", "fail-safe"), "fallback"),
    ("residual risk", ("residual risk", "accepted risk", "risk acceptance"), "residual_risk"),
    ("appeal/redress/contestability", ("appeal", "redress", "contestability", "contest", "administrative review"), "redress"),
    ("procurement/supplier assurance", ("procurement", "supplier", "vendor", "contract", "assurance"), "supplier_assurance"),
    ("interoperability", ("interoperability", "interoperate", "integration"), "interoperability"),
    ("bias/discrimination/fairness", ("bias", "discrimination", "fairness", "fair", "non-discrimination"), "fairness"),
]

# ── Evidence-conditioned gap rules ────────────────────────────────────────────
# A gap is DETECTED, never asserted. Each rule fires only when the document
# actually creates an expectation (a fired rubric signal) while the control that
# would close it is absent (a missed rubric signal). The firing signal supplies
# the gap's own evidence quote and location, so two different documents produce
# two different registers — and a document with no detected gap is reported as
# having none rather than receiving a default checklist.
#
#   present : (dimension, signal label) whose presence creates the expectation
#   absent  : (dimension, signal label) whose absence leaves it unclosed
#   sector  : restrict to a sector profile, or None for all documents
GAP_RULES = [
    {
        "gap_type": "obligation_without_owner",
        "title": "Obligations are stated without a named accountable owner",
        "severity": "high",
        "present": ("enforceability", "mandatory language (shall/must)"),
        "absent": ("enforceability", "named responsible parties"),
        "meaning": ("The document imposes duties in mandatory language but does not "
                    "name the role or body that must discharge them, so no one can be "
                    "held to the duty and no reviewer can test whether it was met."),
        "control_artifact": "Accountability register naming the role responsible for each mandatory duty, with deputy and escalation route.",
        "control_trigger": "Adoption of the document, change of post-holder, or any new deployment relying on the duty.",
        "control_threshold": "No reliance on a duty that has no currently named owner.",
    },
    {
        # The engine detects this and the full report raises it; the register did
        # not carry a rule for it, so the institutional report — the artifact a
        # decision-maker reads first — reported "no unclosed expectation" on a
        # document with a real, closable finding. Two layers, two answers.
        "gap_type": "obligations_without_precedence_rule",
        "title": "Obligations are imposed with no precedence rule between them",
        "severity": "medium",
        "present": ("enforceability", "mandatory language (shall/must)"),
        "absent": ("structural", "provision hierarchy / precedence rule"),
        "meaning": ("The document imposes duties but never says which provision "
                    "prevails if two conflict, which cannot be waived, or what the "
                    "document is subordinate to. A routine revision can therefore "
                    "change what it actually requires without anyone treating that "
                    "as a change of standard, and a reader facing two provisions "
                    "that point different ways has no rule for deciding which "
                    "governs."),
        "control_artifact": ("A precedence clause stating which provisions prevail on "
                             "conflict, which may not be waived or amended except by a "
                             "named authority, and what instrument this document is "
                             "subordinate to."),
        "control_trigger": "Adoption of the document, and every amendment to it.",
        "control_threshold": ("No amendment is made without recording whether it changes "
                              "a provision the precedence clause protects."),
    },
    {
        "gap_type": "evidence_presence_without_sufficiency",
        "title": "Evidence is requested without a sufficiency standard",
        "severity": "high",
        "present": ("auditability", "evidence / documentation requirements"),
        "absent": ("auditability", "specific, measurable obligations"),
        "meaning": ("The document asks for documentation but does not state what makes "
                    "that documentation adequate, so any artefact can satisfy the "
                    "request and the assurance value of the evidence is unknown."),
        "control_artifact": "Evidence acceptance criteria defining required content, currency, and reviewer competence for each requested artefact.",
        "control_trigger": "Each submission of evidence under the document.",
        "control_threshold": "Evidence that does not meet the stated criteria is rejected rather than filed.",
    },
    {
        "gap_type": "monitoring_without_threshold",
        "title": "Monitoring is required without thresholds or escalation",
        "severity": "medium",
        "present": ("auditability", "review / monitoring mechanisms"),
        # The "review / monitoring" signal also fires on "review" used as
        # redress. Require language that actually establishes recurring
        # observation before claiming monitoring is unthresholded.
        "present_text": r"\bmonitor\w*\b|\bsurveillance\b|\bpost.market\b|\bperiodic\w*\b|\bongoing\s+(?:review|assessment)\b|\b(?:annual|quarterly|monthly|weekly|semester|biannual)\w*\b|\baudit\w*\b",
        "absent": (("enforceability", "risk-proportionate thresholds"),
                   ("enforceability", "enforcement consequences / penalties")),
        "meaning": ("The document requires review or monitoring but does not say what "
                    "result would count as a problem, so monitoring can run "
                    "indefinitely without ever triggering an action."),
        "control_artifact": "Monitoring specification listing metrics, thresholds, escalation route, and the decision each breach forces.",
        "control_trigger": "Each monitoring cycle and any out-of-range result.",
        "control_threshold": "A breach must produce a recorded decision, not only a recorded observation.",
    },
    {
        "gap_type": "policy_without_enforcement_consequence",
        "title": "Requirements carry no stated consequence for non-compliance",
        "severity": "medium",
        "present": ("enforceability", "mandatory language (shall/must)"),
        "absent": ("enforceability", "enforcement consequences / penalties"),
        "meaning": ("The document states requirements but attaches no consequence to "
                    "breaching them, so compliance rests on goodwill and a breach "
                    "produces no defined institutional response."),
        "control_artifact": "Consequence schedule mapping each class of breach to a defined response, up to suspension of use.",
        "control_trigger": "Any identified breach or exception request.",
        "control_threshold": "No breach is closed without a recorded consequence or a documented, authorised exception.",
    },
    {
        "gap_type": "risk_without_closure_gate",
        "title": "Risk is discussed without a gate that can stop deployment",
        "severity": "high",
        "present": ("conceptual", "risk governance"),
        "absent": ("structural", "threshold gate conditions (all must pass simultaneously)"),
        "meaning": ("The document engages with risk but sets no precondition that must "
                    "hold before deployment proceeds, so risk can be documented and "
                    "deployment can continue regardless of what the assessment found."),
        "control_artifact": "Deployment gate listing the conditions that must all hold before go-live, and who signs each.",
        "control_trigger": "Every new deployment and every material change to an existing one.",
        "control_threshold": "Deployment does not proceed while any gate condition is unmet.",
    },
    {
        "gap_type": "incident_reporting_without_redress",
        "title": "Affected people have no route to challenge an outcome",
        "severity": "high",
        "present": ("conceptual", "safety"),
        "absent": ("conceptual", "contestability / redress"),
        "meaning": ("The document addresses safety but gives the people affected by a "
                    "decision nothing they can invoke — no appeal, review, or remedy — "
                    "so harm to an individual has no defined path to correction."),
        "control_artifact": "Published route by which an affected person can contest an outcome, with owner, timescale, and reversal authority.",
        "control_trigger": "Any decision materially affecting a person, and any complaint received.",
        "control_threshold": "No decision pathway operates without a stated contest route.",
    },
    {
        "gap_type": "lifecycle_without_change_control",
        "title": "No lifecycle scope, so change is not governed",
        "severity": "medium",
        "present": ("auditability", "review / monitoring mechanisms"),
        "present_text": r"\bmonitor\w*\b|\baudit\w*\b|\bperiodic\w*\b|\bongoing\b|\b(?:annual|quarterly|monthly)\w*\b|\bdeploy\w*\b|\brelease\w*\b",
        "absent": (("structural", "full lifecycle scope declared"),
                   ("structural", "operational mechanisms defined")),
        "meaning": ("The document governs a point in time rather than the life of the "
                    "system, so retraining, vendor updates, and scope creep after "
                    "approval fall outside its control."),
        "control_artifact": "Change-control procedure defining what counts as a material change and what re-approval it forces.",
        "control_trigger": "Model, data, supplier, or purpose change after initial approval.",
        "control_threshold": "A material change without re-approval suspends use.",
    },
    {
        "gap_type": "safety_case_without_live_review",
        "title": "Clinical safety claims lack a live review cadence",
        "severity": "high",
        "present": ("conceptual", "safety"),
        "absent": ("auditability", "review / monitoring mechanisms"),
        "sector": "clinical_ai",
        "meaning": ("Safety is asserted at a point in time without a recurring review "
                    "obligation, so a clinically safe system at approval can drift "
                    "without anyone being required to notice."),
        "control_artifact": "Clinical safety review schedule with named Clinical Safety Officer, hazard log currency, and incident linkage.",
        "control_trigger": "Scheduled review, incident, or material clinical change.",
        "control_threshold": "An out-of-date safety case suspends clinical use.",
    },
    {
        "gap_type": "supplier_duty_without_deployer_acceptance",
        "title": "Supplier duties lack deployer acceptance evidence",
        "severity": "medium",
        "present": ("enforceability", "named responsible parties"),
        "absent": ("auditability", "specific, measurable obligations"),
        "sector": "procurement_vendor_governance",
        "meaning": ("Duties are placed on a supplier without defining what the deploying "
                    "organisation must verify on receipt, so supplier assertions can "
                    "pass into operational reliance unchecked."),
        "control_artifact": "Acceptance checklist stating what the deployer verifies before accepting each supplier assurance.",
        "control_trigger": "Contract award, renewal, and each supplier release.",
        "control_threshold": "Unverified supplier assurances do not enter the assurance record.",
    },
]

GAP_BLUEPRINTS = [
    ("evidence_presence_without_sufficiency", "Evidence is requested but sufficiency is not closed", "high"),
    ("obligation_without_owner", "Obligation is present without a named operational owner", "high"),
    ("risk_without_closure_gate", "Risk language lacks a closure gate", "high"),
    ("monitoring_without_threshold", "Monitoring lacks thresholds and escalation", "medium"),
    ("policy_without_enforcement_consequence", "Policy language lacks enforcement consequence", "medium"),
    ("safety_case_without_live_review", "Safety case lacks live review cadence", "high"),
    ("supplier_duty_without_deployer_acceptance", "Supplier duty lacks deployer acceptance evidence", "medium"),
    ("incident_reporting_without_redress", "Incident reporting lacks affected-person redress", "high"),
    ("lifecycle_without_change_control", "Lifecycle language lacks change-control artifact", "medium"),
    ("residual_risk_without_acceptance", "Residual risk lacks acceptance authority", "medium"),
    ("framework_guidance_without_implementation_artifact", "Framework guidance lacks implementation artifact", "high"),
    ("legal_obligation_without_operational_mapping", "Legal obligation lacks operational mapping", "high"),
]

NOISE_RE = re.compile(r"(?:[A-Za-z]{1}\s){8,}|[\ufffd]{2,}|(?:\b\w\b\s*){12,}")

STRONG_QUOTE_TERMS = (
    "shall", "must", "requires", "require", "ensure", "establish", "implement",
    "monitor", "review", "risk", "oversight", "accountability", "accountable",
    "evidence", "documentation", "document", "incident", "safety", "privacy",
    "security", "conformity", "assessment", "control", "audit", "record",
)
ACTION_QUOTE_TERMS = STRONG_QUOTE_TERMS + ("manage", "assign", "maintain", "protect", "report", "disclose")
BOILERPLATE_QUOTE_RE = re.compile(r"(difficulties with accessing|accessibility|contact us|support@|@\w|email:|telephone|copyright|isbn|all rights reserved|certain commercial entities, equipment, or materials may be identified)", re.IGNORECASE)
GENERIC_FRAGMENT_RE = re.compile(r"(?:requirements agencies must follow|monitoring, will help ensure|this document in order to describe|to combat this risk, the federal government will ensure that the collection|the assessment must be documented and take|the notification shall contain the conclusions of the assessment|by la ying down those r ules|this regulation ensures the free moveme nt, cross-border , of)", re.IGNORECASE)
PDF_INTR_WORD_DAMAGE_RE = re.compile(r"\b(?:super vision|inv estig ation|enf or cement|monitor ing|obliga tion|ar ticle|ser ious|general-pur pose|g eneral-pur pose|provid er|provid ed|ensur ing|har monisation|uni on|f alsifi ed|accompanie d|r isk|la ying|r ules|a rtificial|i ntelligence|p rovider|d eployer|o bligation|a ssessment|syste ms?|g enerated|cont ent|ai-g enerated|f or|exper ience|regard ing|marke t|post-mark et|impro ving|cor rective|classif ied|inter preted|ite rative|r un|f ocused|mitiga tion|comp et ent author ity|author ity|comp et ent|super visory|notifi cation|docu mentation|imple mentation|imple ment|assess ment|require ments|deci sions?)\b", re.IGNORECASE)
INCOMPLETE_END_RE = re.compile(r"\b(?:are|is|and|or|to|of|the|that|with|for|in|at|as|between|among|take|taken|should|must|shall|will|through|within|including|regarding|by|from|under|related\s+to|in\s+relation\s+to|as\s+part\s+of|in\s+order\s+to|their\s+ai|the\s+agency\s+make|broader\s+enterprise|ai\s+systems\s+work|nist\s+will\s+review)\s*$", re.IGNORECASE)
TOC_QUOTE_RE = re.compile(r"^\s*(?:\d+(?:\.\d+)*\s+){0,2}[A-Z][A-Za-z&/ -]{2,70}\s+\d{1,4}\s*$")
TITLE_ONLY_RE = re.compile(r"^[A-Z][A-Za-z0-9&/:,() -]{8,80}$")
BROKEN_GLYPH_RE = re.compile(r"\b[A-Za-z]{1,3}(?:\s+[A-Za-z]{1,3}){4,}\b", re.IGNORECASE)


def _sentence_spans(text: str) -> list[tuple[int, int, str]]:
    """Sentence candidates inside paragraphs; a PDF line wrap is not an ending."""
    spans = []
    for paragraph in re.finditer(r"[^\n]+(?:\n(?![ \t]*\n)[^\n]+)*", text):
        for match in re.finditer(r".+?(?:[.!?](?=\s|$)|$)", paragraph.group(), re.DOTALL):
            value = match.group().strip()
            if len(value) < 20:
                continue
            start = paragraph.start() + match.start() + len(match.group()) - len(match.group().lstrip())
            spans.append((start, start + len(value), value))
    return spans


DISPLAY_QUOTE_REPAIRS: tuple[tuple[str, str], ...] = (
    ("AI-g enerated", "AI-generated"),
    ("g eneral-pur pose", "general-purpose"),
    ("general-pur pose", "general-purpose"),
    ("T o", "To"),
    ("appropr iate", "appropriate"),
    ("identifie d", "identified"),
    ("pro vider", "provider"),
    ("bef ore", "before"),
    ("ser vice", "service"),
    ("repor t", "report"),
    ("managem ent", "management"),
    ("refer red", "referred"),
    ("suc h", "such"),
    ("Super vision", "Supervision"),
    ("inv estig ation", "investigation"),
    ("enf or cement", "enforcement"),
    ("monitor ing", "monitoring"),
    ("exper ience", "experience"),
    ("syste ms", "systems"),
    ("regard ing", "regarding"),
    ("marke t", "market"),
    ("comp et ent author ity", "competent authority"),
    ("author ity", "authority"),
    ("comp et ent", "competent"),
    ("super visory", "supervisory"),
    ("notifi cation", "notification"),
    ("docu mentation", "documentation"),
    ("imple mentation", "implementation"),
    ("imple ment", "implement"),
    ("assess ment", "assessment"),
    ("require ments", "requirements"),
    ("deci sions", "decisions"),
    ("deci sion", "decision"),
    ("obliga tion", "obligation"),
    ("Ar ticle", "Article"),
    ("provid er", "provider"),
    ("provid ed", "provided"),
    ("ensur ing", "ensuring"),
    ("ser ious", "serious"),
    ("syste m", "system"),
    ("har monisation", "harmonisation"),
    ("f alsifi ed", "falsified"),
    ("accompanie d", "accompanied"),
    ("cont ent", "content"),
    ("r isk", "risk"),
    ("la ying", "laying"),
    ("r ules", "rules"),
    ("a rtificial", "artificial"),
    ("i ntelligence", "intelligence"),
    ("p rovider", "provider"),
    ("d eployer", "deployer"),
    ("o bligation", "obligation"),
    ("a ssessment", "assessment"),
    ("f or", "for"),
)


SPLIT_WORD_DAMAGE_REASON = "display quote contains unresolved PDF split-word extraction damage"
SPLIT_WORD_ALLOWED_TOKENS = {
    "ai", "eu", "us", "uk", "iso", "nist", "act", "article", "risk",
    "to", "of", "in", "on", "by", "for", "and", "or", "the", "a", "an",
    "be", "its", "it", "as", "has", "have", "not", "shall", "must", "should",
    "will", "may", "can", "under", "within", "through",
}
SPLIT_WORD_COMMON_SUFFIXES = (
    "ed", "ing", "ion", "tion", "sion", "ment", "ity", "er", "or", "age",
    "ice", "ate", "ive", "al", "ent", "ant", "ure", "ary", "ence", "ance",
)
SPLIT_WORD_COMMON_PREFIXES = (
    "appropr", "identifie", "pro", "bef", "ser", "rep", "managem",
    "refer", "suc", "dam", "provid", "assess", "imple", "govern",
    "document", "monitor", "supervis", "author", "compet", "notifi",
)
GOVERNANCE_JOINED_TERMS = {
    "appropriate", "identified", "provider", "before", "service", "report",
    "management", "referred", "such", "damage", "assessment", "implementation",
    "documentation", "monitoring", "supervision", "authority", "competent",
    "notification", "requirements", "decisions", "obligation", "incident",
    "governance", "conformity", "oversight", "artificial", "intelligence",
}


def unresolved_split_word_damage(display_quote: str) -> tuple[bool, str]:
    """Detect likely unresolved PDF intra-word split damage in display text.

    The detector is intentionally heuristic and generic: it looks for unnatural
    adjacent alphabetic chunks that resemble one word after deterministic display
    repairs have already run, while allowing ordinary short governance words and
    acronyms such as AI, EU, US, UK, ISO, NIST, Act, and Article.
    """
    clean = " ".join((display_quote or "").split())
    if not clean:
        return False, ""

    suspicious: list[str] = []
    if re.search(r"(?:^|[.!?]\s+)[A-Za-z]\s+[a-z](?=\s)", clean):
        suspicious.append("sentence-start single-letter split")

    tokens = list(re.finditer(r"[A-Za-z]+", clean))
    for left, right in zip(tokens, tokens[1:]):
        if clean[left.end():right.start()] != " ":
            continue
        left_text = left.group(0)
        right_text = right.group(0)
        left_lower = left_text.lower()
        right_lower = right_text.lower()
        if left_lower in SPLIT_WORD_ALLOWED_TOKENS or right_lower in SPLIT_WORD_ALLOWED_TOKENS:
            continue
        if left_text.isupper() or right_text.isupper():
            continue
        joined = left_lower + right_lower
        if len(joined) < 6:
            continue
        suffix_like = len(right_lower) <= 5 and right_lower.endswith(SPLIT_WORD_COMMON_SUFFIXES)
        prefix_like = left_lower in SPLIT_WORD_COMMON_PREFIXES
        governance_join = joined in GOVERNANCE_JOINED_TERMS
        short_tail = len(right_lower) <= 2 and len(left_lower) >= 4
        single_letter_tail = len(right_lower) == 1 and len(left_lower) >= 5
        balanced_chunks = 2 <= len(left_lower) <= 8 and 2 <= len(right_lower) <= 5 and governance_join
        if governance_join or (prefix_like and (suffix_like or len(right_lower) <= 5)) or (short_tail and prefix_like) or single_letter_tail or balanced_chunks:
            suspicious.append(f"{left_text} {right_text}")

    if suspicious:
        return True, SPLIT_WORD_DAMAGE_REASON
    return False, ""

PRIMARY_QUOTE_QUALITY_THRESHOLD = 70
FINAL_PRIMARY_GATE_PREFIX = "final primary quote admission gate failed"
INCOMPLETE_EVIDENCE_PROPOSITION_REASON = f"{FINAL_PRIMARY_GATE_PREFIX}: incomplete evidence proposition"


def _native_text_identity(text: str, processing: dict, extraction: dict) -> str:
    """Bind an unmodified native UTF-8 extraction to the original file."""
    name = Path(processing.get("original_file_name") or "")
    if (name.suffix.lower() not in {".md", ".txt"} or extraction.get("extractor_used") != "builtin"
            or extraction.get("extraction_confidence") != "high" or extraction.get("warnings")):
        return ""
    # Matching the owner-supplied bytes also matches any damage already in
    # those bytes. A clean opening sentence must not rescue a damaged extract.
    if (PDF_INTR_WORD_DAMAGE_RE.search(text) or NOISE_RE.search(text) or "\ufffd" in text
            or unresolved_split_word_damage(text)[0]):
        return ""
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
    return digest if digest == processing.get("source_sha256") else ""


def _verbatim_native_record(record, exact, display):
    identity = record.get("verbatim_native_source_sha256")
    numbered = record.get("verbatim_numbered_item") is True
    grammatical = exact if not numbered or exact.endswith((".", "!")) else exact + "."
    return bool(isinstance(identity, str) and re.fullmatch(r"[0-9a-f]{64}", identity)
                and identity == record.get("source_sha256") and exact == display
                and complete_native_sentence(exact, numbered) and not PDF_INTR_WORD_DAMAGE_RE.search(exact)
                and not GENERIC_FRAGMENT_RE.search(exact) and not BOILERPLATE_QUOTE_RE.search(exact)
                and not _incomplete_quote_reason(grammatical) and not unresolved_split_word_damage(exact)[0])


def validate_primary_quote_record(record: dict) -> tuple[bool, str]:
    """Final hard admission gate for primary evidence quote records.

    This validator runs only after exact/display quote fields, display
    normalisation metadata, quote quality fields, and low-confidence metadata
    exist.  It is deliberately independent from quote-quality scoring so no
    damaged or incomplete record can leak into primary evidence rendering.
    """
    display_quote = " ".join(str(record.get("display_quote") or record.get("exact_quote") or "").split())
    exact_quote = " ".join(str(record.get("exact_quote") or "").split())
    if not display_quote:
        return False, f"{FINAL_PRIMARY_GATE_PREFIX}: empty display quote"
    if not exact_quote:
        return False, f"{FINAL_PRIMARY_GATE_PREFIX}: missing exact quote trace"
    if record.get("raw_exact_quote_retained") is not True:
        return False, f"{FINAL_PRIMARY_GATE_PREFIX}: raw exact quote trace was not retained"

    score = record.get("quote_quality_score")
    try:
        score_value = int(score)
    except (TypeError, ValueError):
        return False, f"{FINAL_PRIMARY_GATE_PREFIX}: missing quote quality score"
    if score_value < PRIMARY_QUOTE_QUALITY_THRESHOLD:
        return False, f"{FINAL_PRIMARY_GATE_PREFIX}: quote quality score below primary threshold"

    low_confidence_reason = str(record.get("low_confidence_reason") or "").strip()
    if low_confidence_reason:
        return False, f"{FINAL_PRIMARY_GATE_PREFIX}: low-confidence reason present: {low_confidence_reason}"

    unresolved_damage, unresolved_reason = unresolved_split_word_damage(display_quote)
    if unresolved_damage:
        return False, f"{FINAL_PRIMARY_GATE_PREFIX}: {unresolved_reason}"

    if _verbatim_native_record(record, exact_quote, display_quote):
        return True, ""

    has_complete_proposition, proposition_reason = quote_has_complete_evidence_proposition(display_quote)
    if not has_complete_proposition:
        return False, proposition_reason

    incomplete_reason = _incomplete_quote_reason(display_quote)
    if incomplete_reason:
        return False, f"{FINAL_PRIMARY_GATE_PREFIX}: {incomplete_reason}"

    if NOISE_RE.search(display_quote) or (BROKEN_GLYPH_RE.search(display_quote) and "ai use or governance" not in display_quote.lower()):
        return False, f"{FINAL_PRIMARY_GATE_PREFIX}: obvious PDF spacing artefact remains in display quote"
    if re.search(r"\b[A-Za-z]{1,2}\s+[A-Za-z]{1,2}\s+[A-Za-z]{1,2}\b", display_quote):
        return False, f"{FINAL_PRIMARY_GATE_PREFIX}: display quote is unreadable as a normal institutional quote"

    display_letters = re.findall(r"[A-Za-z]", display_quote)
    if len(display_letters) < max(10, len(display_quote) // 4):
        return False, f"{FINAL_PRIMARY_GATE_PREFIX}: display quote lacks readable institutional text"

    lower = display_quote.lower()
    operative_statement = has_operative_statement(display_quote)
    if not operative_statement and not any(term in lower for term in ACTION_QUOTE_TERMS):
        return False, f"{FINAL_PRIMARY_GATE_PREFIX}: quote cannot support a complete source-says proposition"
    if not operative_statement and not re.search(r"\b(shall|must|should|requires?|ensure|establish|implement|monitor|review|reviewed|update|updated|manage|document|assign|maintain|protect|report|disclose|notify|integrated|incorporated|consider)\b", lower):
        return False, f"{FINAL_PRIMARY_GATE_PREFIX}: quote cannot support a complete source-says proposition"
    if not operative_statement and len(_quote_signal_dimensions(display_quote)) < 2:
        return False, f"{FINAL_PRIMARY_GATE_PREFIX}: quote lacks enough actor/action/object/context structure for primary evidence"

    # Incident-report extraction damage has proven especially prone to clean-looking
    # but semantically brittle repairs. Keep the raw evidence visible in the
    # low-confidence trace unless the final source text was already clean.
    exact_lower = exact_quote.lower()
    if "repor t" in exact_lower and ("syste ms" in exact_lower or "marke t" in exact_lower):
        return False, f"{FINAL_PRIMARY_GATE_PREFIX}: raw incident-report evidence retains multiple PDF split-word artefacts requiring source review"

    return True, ""


def _append_final_gate_reason(record: dict, reason: str) -> dict:
    gated = dict(record)
    gated.setdefault("display_quote", gated.get("exact_quote", ""))
    gated.setdefault("quote_display_normalized", False)
    gated.setdefault("quote_display_normalization_reason", "")
    gated["raw_exact_quote_retained"] = True
    existing = str(gated.get("low_confidence_reason") or "").strip()
    if existing and reason not in existing:
        gated["low_confidence_reason"] = f"{existing}; {reason}"
    else:
        gated["low_confidence_reason"] = reason
    return gated


def _finalize_primary_quote_bank(records: list[dict], low_confidence_quote_candidates: list[dict] | None = None) -> list[dict]:
    primary: list[dict] = []
    seen_primary: set[str] = set()
    seen_low: set[str] = {q.get("exact_quote", "") for q in (low_confidence_quote_candidates or [])}
    for record in records:
        ok, reason = validate_primary_quote_record(record)
        if ok:
            admitted = dict(record)
            exact_key = " ".join(str(admitted.get("exact_quote") or "").split())
            if exact_key in seen_primary:
                continue
            seen_primary.add(exact_key)
            admitted["evidence_tier"] = "primary_quote_evidence"
            admitted["evidence_status"] = "clean_primary_quote"
            primary.append(admitted)
            continue
        gated = _append_final_gate_reason(record, reason)
        exact_quote = gated.get("exact_quote", "")
        if low_confidence_quote_candidates is not None and exact_quote not in seen_low:
            gated["quote_id"] = f"LQ{len(low_confidence_quote_candidates)+1:03d}"
            gated["evidence_tier"] = "low_confidence_extraction_trace"
            low_confidence_quote_candidates.append(gated)
            seen_low.add(exact_quote)
    for idx, record in enumerate(primary, start=1):
        record["quote_id"] = f"Q{idx:03d}"
        record["evidence_id"] = record["quote_id"]
    return primary


def _verification_issue_reason(record: dict) -> str:
    exact = " ".join(str(record.get("exact_quote") or "").split())
    display = " ".join(str(record.get("display_quote") or exact).split())
    reasons: list[str] = []
    unresolved_damage, unresolved_reason = unresolved_split_word_damage(display)
    if unresolved_damage:
        reasons.append(unresolved_reason)
    damage_reason = _unrepaired_extraction_damage_reason(exact, display)
    if damage_reason:
        reasons.append(damage_reason)
    has_complete, proposition_reason = quote_has_complete_evidence_proposition(display)
    if not has_complete:
        reasons.append(proposition_reason)
    incomplete_reason = _incomplete_quote_reason(display)
    if incomplete_reason:
        reasons.append(incomplete_reason)
    if NOISE_RE.search(display) or BROKEN_GLYPH_RE.search(display):
        reasons.append("obvious PDF spacing artefact or malformed extraction")
    gate_ok, gate_reason = validate_primary_quote_record(record)
    if not gate_ok:
        reasons.append(gate_reason)
    low_reason = str(record.get("low_confidence_reason") or "").strip()
    if low_reason:
        reasons.append(low_reason)
    deduped: list[str] = []
    for reason in reasons:
        reason = reason.strip()
        if reason and reason not in deduped:
            deduped.append(reason)
    return " / ".join(deduped) or "source-text verification required before primary quotation use"


def _likely_governance_signal(quote: str) -> str:
    lower = _normalized_for_quality(quote).lower()
    if "provider" in lower and ("natural person" in lower or "interact" in lower):
        return "provider obligation / human interaction transparency control"
    if "risk management" in lower or "residual risk" in lower:
        return "risk management obligation / residual risk control"
    if "technical documentation" in lower or "document" in lower:
        return "documentation / auditability control"
    if "incident" in lower or "report" in lower:
        return "incident reporting / post-market monitoring control"
    if "human oversight" in lower or "human review" in lower:
        return "human oversight / review control"
    if "conformity" in lower or "assessment" in lower:
        return "conformity assessment / assurance control"
    if any(term in lower for term in ("shall", "must", "should", "ensure", "establish", "implement", "monitor", "review", "manage")):
        return "governance obligation / institutional control signal"
    return "weak or noisy extraction trace"


VERIFICATION_RELEVANCE_MIN_SCORE = 3


def verification_relevance_assessment(record: dict) -> tuple[bool, int, str]:
    """Return whether an impaired candidate is useful enough for main-report verification.

    Verification-required evidence is intentionally narrower than the low-confidence
    audit trace: it must give a reviewer an actor/regulated party, an obligation or
    control action, and an object/domain signal that can support a concrete source
    review.
    """
    exact = str(record.get("exact_quote") or "")
    display = str(record.get("display_quote") or exact)
    combined = _normalized_for_quality(f"{exact} {display}").lower()
    reasons: list[str] = []
    if BOILERPLATE_QUOTE_RE.search(exact) or GENERIC_FRAGMENT_RE.search(exact):
        return False, 0, "weak verification relevance: boilerplate or generic fragment without reviewer-useful governance signal"
    if re.search(r"\b(free\s+moveme?\s*nt|cross-border|internal market)\b", combined) and not re.search(r"\b(provider|deployer|agency|shall|must|ensure|risk|documentation|incident|conformity|oversight)\b", combined):
        return False, 0, "weak verification relevance: incomplete movement/cross-border fragment without governance obligation"
    if len(re.findall(r"[A-Za-z]", combined)) < 25:
        return False, 0, "weak verification relevance: too little readable governance text"

    actor_terms = (
        "provider", "providers", "deployer", "deployers", "agency", "agencies", "public servant",
        "public servants", "organisation", "organization", "department", "supplier", "clinician",
        "nist", "humans", "responsible party", "accountable official", "all providers",
    )
    action_patterns = (
        r"\bshall\b", r"\bmust\b", r"\bshould\b", r"\brequires?\b", r"\brequired\b",
        r"\bensure\b", r"\bestablish\b", r"\bimplement\b", r"\bmaintain\b",
        r"\bmonitor\b", r"\breview\b", r"\bdocument\b", r"\breport\b",
        r"\bassess\b", r"\bdisclose\b", r"\bmanage\b", r"\bdesigned\b", r"\bdeveloped\b",
        r"\bintegrated\b", r"\bincorporated\b", r"\bnotify\b", r"\bupdated\b",
    )
    object_terms = (
        "ai system", "ai systems", "high-risk ai", "risk management", "risk", "residual risk",
        "evidence", "documentation", "technical documentation", "oversight", "human oversight",
        "human review", "natural persons", "incident", "reporting", "safety", "security",
        "privacy", "conformity", "assessment", "monitoring", "review", "escalation",
        "transparency statement", "ai use", "governance arrangements", "enterprise risk management",
        "control", "record", "register", "accountability",
    )

    has_actor = any(term in combined for term in actor_terms)
    has_action = any(re.search(pattern, combined) for pattern in action_patterns)
    has_object = any(term in combined for term in object_terms)
    score = int(has_actor) + int(has_action) + int(has_object)
    if has_actor:
        reasons.append("actor or regulated party present")
    if has_action:
        reasons.append("obligation/action/control signal present")
    if has_object:
        reasons.append("object/control/domain signal present")
    missing = []
    if not has_actor:
        missing.append("actor or regulated party")
    if not has_action:
        missing.append("obligation/action/control signal")
    if not has_object:
        missing.append("object/control/domain signal")
    if missing:
        return False, score, "weak verification relevance: missing " + ", ".join(missing)
    complete, _ = quote_has_complete_evidence_proposition(display or exact)
    unresolved_damage, _ = unresolved_split_word_damage(display or exact)
    extraction_damage = bool(PDF_INTR_WORD_DAMAGE_RE.search(exact) or NOISE_RE.search(display) or BROKEN_GLYPH_RE.search(display))
    if not complete and not (unresolved_damage or extraction_damage):
        return False, score, "weak verification relevance: incomplete fragment without extraction damage requiring source repair"
    return True, score, "; ".join(reasons)


def build_verification_required_evidence(candidates: list[dict], processing: dict, extraction: dict, limit: int = 12, admitted_quotes: list[dict] | None = None) -> list[dict]:
    """Passages that carry governance signal but cannot be quoted cleanly.

    A passage already admitted as a primary quote is excluded: the same clause
    must never appear in the report both as clean evidence and as evidence
    needing source verification. A truncated candidate whose complete form was
    admitted has been resolved, not left outstanding.
    """
    verification: list[dict] = []
    seen: set[str] = set()
    admitted = [" ".join(str(q.get("exact_quote") or "").split())
                for q in (admitted_quotes or [])]
    admitted = [q for q in admitted if q]
    for candidate in candidates:
        exact = " ".join(str(candidate.get("exact_quote") or "").split())
        if not exact or exact in seen:
            continue
        # Resolved elsewhere: a complete form of this passage was admitted.
        if any(exact in quote or quote in exact for quote in admitted):
            continue
        relevant, relevance_score, relevance_reason = verification_relevance_assessment(candidate)
        if not relevant:
            existing_reason = str(candidate.get("low_confidence_reason") or candidate.get("quote_quality_reason") or "").strip()
            candidate["low_confidence_reason"] = f"{existing_reason}; {relevance_reason}" if existing_reason and relevance_reason not in existing_reason else relevance_reason
            continue
        display = " ".join(str(candidate.get("display_quote") or exact).split())
        issue_reason = _verification_issue_reason(candidate)
        record = {
            "evidence_id": f"VQ{len(verification)+1:03d}",
            "evidence_tier": "verification_required_extracted_evidence",
            "evidence_status": "source_verification_required",
            "exact_quote": exact,
            "display_quote": display,
            "raw_exact_quote_retained": True,
            "source_file": candidate.get("source_file") or processing.get("stored_source_path") or processing.get("input_path"),
            "original_file_name": candidate.get("original_file_name") or processing.get("original_file_name"),
            "source_sha256": candidate.get("source_sha256") or processing.get("source_sha256"),
            "start_offset": candidate.get("start_offset"),
            "end_offset": candidate.get("end_offset"),
            "extraction_confidence": candidate.get("extraction_confidence") or extraction.get("extraction_confidence", "unknown"),
            "extraction_issue_reason": issue_reason,
            "likely_governance_signal": _likely_governance_signal(display or exact),
            "verification_relevance_score": relevance_score,
            "verification_relevance_reason": relevance_reason,
            "why_retained": "The passage appears evidence-bearing for governance analysis, but extraction quality or proposition completeness prevents clean primary quotation use.",
            "what_it_can_support": "A source-backed finding that the document appears to contain a relevant governance signal requiring source verification.",
            "what_it_cannot_support": "It cannot be presented as a clean, complete direct quotation or as proof of implementation, sufficiency, legal validity, certification, or operational adoption.",
            "reviewer_instruction": "Review the original source document or a cleaner text extraction before treating this passage as a clean quotation.",
        }
        verification.append(record)
        seen.add(exact)
        if len(verification) >= limit:
            break
    return verification


def build_extraction_quality_profile(extracted_text: str, extraction: dict, quote_bank: list[dict], verification_required_evidence: list[dict], low_confidence_quote_candidates: list[dict]) -> dict:
    text = extracted_text or ""
    token_count = max(1, len(re.findall(r"\S+", text)))
    damaged_hits = len(PDF_INTR_WORD_DAMAGE_RE.findall(text)) + len(NOISE_RE.findall(text)) + len(BROKEN_GLYPH_RE.findall(text))
    damaged_token_density = round(damaged_hits / token_count, 6)
    incomplete_count = 0
    final_gate_failure_count = 0
    for candidate in low_confidence_quote_candidates or []:
        display = candidate.get("display_quote") or candidate.get("exact_quote") or ""
        if not quote_has_complete_evidence_proposition(display)[0] or _incomplete_quote_reason(display):
            incomplete_count += 1
        reason = str(candidate.get("low_confidence_reason") or candidate.get("quote_quality_reason") or "")
        if FINAL_PRIMARY_GATE_PREFIX in reason:
            final_gate_failure_count += 1
    quote_candidate_count = max(1, len(quote_bank) + len(verification_required_evidence) + len(low_confidence_quote_candidates or []))
    incomplete_quote_density = round(incomplete_count / quote_candidate_count, 6)
    verification_count = len(verification_required_evidence or [])
    low_count = len(low_confidence_quote_candidates or [])
    primary_count = len(quote_bank or [])
    confidence = extraction.get("extraction_confidence", "unknown")
    low_confidence_extractor = confidence == "low" and extraction.get("extractor_used") != "text-fallback"
    poor_damage_threshold = 0.03
    limited_damage_threshold = 0.005
    damaged_or_incomplete_count = verification_count + incomplete_count + final_gate_failure_count
    damaged_or_incomplete_dominant = verification_count > primary_count or (primary_count == 0 and damaged_or_incomplete_count > 0)
    repeated_damaged_evidence = damaged_or_incomplete_count >= 3 or (low_count >= 4 and damaged_token_density >= limited_damage_threshold)
    final_gate_failures_high = final_gate_failure_count >= max(3, primary_count * 2) and damaged_token_density >= limited_damage_threshold
    verification_damage_high = verification_count >= 3 and damaged_token_density >= limited_damage_threshold
    if (
        low_confidence_extractor
        or (damaged_token_density >= poor_damage_threshold and repeated_damaged_evidence and damaged_or_incomplete_dominant)
        or (verification_count >= 4 and primary_count == 0)
        or (low_count >= 4 and damaged_token_density >= limited_damage_threshold and repeated_damaged_evidence)
        or final_gate_failures_high
        or verification_damage_high
        or (repeated_damaged_evidence and damaged_token_density >= limited_damage_threshold and damaged_or_incomplete_dominant)
    ):
        level = "poor"
    elif verification_count or damaged_token_density >= limited_damage_threshold or incomplete_quote_density >= 0.25 or final_gate_failure_count:
        level = "limited" if primary_count == 0 else "moderate"
    elif low_count > primary_count * 2 and low_count >= 4:
        level = "moderate"
    else:
        level = "high"

    clean_primary_count = len(_gate_passing_primary_quotes(quote_bank or []))
    if level == "poor":
        primary_quote_eligible = False
    elif level == "limited":
        primary_quote_eligible = clean_primary_count >= 2 and not damaged_or_incomplete_dominant
    else:
        primary_quote_eligible = clean_primary_count > 0
    warning = ""
    action = "Primary quotes may be used normally while retaining exact extracted source traces."
    if level in {"limited", "poor"}:
        warning = "Extraction quality limits clean primary quotation use but does not invalidate the source document or deterministic source-backed findings."
        action = "Review the original source document or produce a cleaner text extraction before treating verification-required passages as clean quotations."
    elif verification_count:
        warning = "Some evidence-bearing extracted passages require source verification before clean quotation use."
        action = "Use primary_quote_evidence for clean quotation and verify extraction-impaired passages against the source before quoting them as clean text."
    return {
        "extraction_quality_level": level,
        "primary_quote_eligible": primary_quote_eligible,
        "verification_required_evidence_present": verification_count > 0,
        "source_text_reliability_warning": warning,
        "damaged_token_density": damaged_token_density,
        "incomplete_quote_density": incomplete_quote_density,
        "final_gate_failure_count": final_gate_failure_count,
        "verification_required_count": verification_count,
        "low_confidence_quote_count": low_count,
        "primary_quote_count": primary_count,
        "extractor_used": extraction.get("extractor_used", "unknown"),
        "extraction_confidence": confidence,
        "recommended_user_action": action,
    }

def _gate_passing_primary_quotes(quote_bank: list[dict]) -> list[dict]:
    return [quote for quote in quote_bank if validate_primary_quote_record(quote)[0]]

def _preserve_initial_case(match: re.Match[str], replacement: str) -> str:
    text = match.group(0)
    if text.startswith("AI-"):
        return replacement
    if text[:1].isupper() and replacement[:1].islower():
        return replacement[:1].upper() + replacement[1:]
    return replacement


# Compiled once. These 54 patterns were rebuilt on every call, and the function
# runs tens of thousands of times over a large document's quote candidates —
# re.escape, re.compile and the IGNORECASE flag lookup accounted for most of the
# runtime of quote-bank construction. Behaviour and output are unchanged.
_DISPLAY_QUOTE_REPAIR_PATTERNS = tuple(
    (re.compile(rf"(?<![A-Za-z]){re.escape(_damaged)}(?![A-Za-z])", re.IGNORECASE),
     _damaged, _repaired)
    for _damaged, _repaired in DISPLAY_QUOTE_REPAIRS
)


def normalize_quote_for_display(quote: str) -> tuple[str, bool, str]:
    """Return deterministic presentation text while preserving the raw exact quote elsewhere."""
    display = quote or ""
    changed_repairs: list[str] = []
    for pattern, damaged, repaired in _DISPLAY_QUOTE_REPAIR_PATTERNS:
        if pattern.search(display):
            display = pattern.sub(lambda m, r=repaired: _preserve_initial_case(m, r), display)
            changed_repairs.append(f"{damaged}->{repaired}")
    normalized = display != (quote or "")
    if normalized:
        return display, True, "deterministic PDF intra-word spacing repair: " + ", ".join(changed_repairs)
    return display, False, ""


# Quote quality is recomputed for the same candidate text many times over
# (sorting, gating, display). The mapping is pure, so memoising it removes the
# repetition without changing any result.
@functools.lru_cache(maxsize=8192)
def _normalized_for_quality(quote: str) -> str:
    clean = " ".join((quote or "").split())
    return normalize_quote_for_display(clean)[0]


def _quote_display_fields(exact_quote: str) -> dict:
    display_quote, normalized, reason = normalize_quote_for_display(exact_quote)
    return {
        "display_quote": display_quote,
        "quote_display_normalized": normalized,
        "quote_display_normalization_reason": reason,
        "raw_exact_quote_retained": True,
    }


def _incomplete_quote_reason(quote: str) -> str:
    clean = " ".join((quote or "").split())
    lower = clean.lower()
    if not clean:
        return "empty quote"
    if re.match(r"^\([ivxlcdm]+\)\s+(?:when|where|its|their)\b", clean, re.I):
        return "list continuation requires its governing provision and conditions"
    if re.match(r"^[a-z,;:]", clean) or clean.endswith(",") or INCOMPLETE_END_RE.search(clean):
        return "incomplete quote could not be expanded to complete evidence statement"
    if not quote_has_complete_evidence_proposition(clean)[0]:
        return "incomplete quote could not be expanded to complete evidence statement"
    incomplete_patterns = (
        r"^after completing the manage function, plans for prioritizing risk and regular monitoring$",
        r"^ai-generated content has undergone$",
        r"^when implementing the risk management system as provided$",
        r"shall be responsible for ensuring$",
        r"\b(has undergone|as provided|for ensuring)\s*$",
    )
    if any(re.search(pattern, lower) for pattern in incomplete_patterns):
        return "incomplete quote could not be expanded to complete evidence statement"
    return ""


def quote_has_complete_evidence_proposition(display_quote: str) -> tuple[bool, str]:
    """Return whether display text can stand alone as primary evidence.

    The primary evidence surface must let a reviewer understand the full
    source-says proposition without supplying missing continuation text from
    the source. This catches readable but semantically dangling fragments after
    display normalisation and before any report/analyst primary rendering.
    """
    clean = " ".join((display_quote or "").split())
    if not clean:
        return False, INCOMPLETE_EVIDENCE_PROPOSITION_REASON
    lower = clean.lower().strip(" \\\"“”'")

    if re.match(r"^to above should\b", lower):
        return False, INCOMPLETE_EVIDENCE_PROPOSITION_REASON
    if re.search(r"\bdra\s+w\b", lower):
        return False, INCOMPLETE_EVIDENCE_PROPOSITION_REASON

    # A finite main clause does not make a dangling complement complete:
    # "shall demonstrate that the high-risk AI system" still lacks its predicate.
    if re.search(r"\b(?:demonstrat\w*|ensur\w*|show\w*)\s+that\s+(?:the|a|an|each)\s+(?:high-risk\s+)?(?:ai\s+systems?|providers?|deployers?|agenc(?:y|ies))\s*$", lower):
        return False, INCOMPLETE_EVIDENCE_PROPOSITION_REASON

    incomplete_endings = (
        "on the use of high-risk",
        "before that system is placed on the market or put into",
        "shall be such that the relevant residual risk",
        "should ensure that the provider",
        "ensure that the provider",
        "take into account",
        "placed on",
        "put into",
        "the provider",
        "provider",
        "residual risk",
        "high-risk",
        "their ai",
        "the agency make",
        "broader enterprise",
        "ai systems work",
        "as appropriate; a review",
        "nist will review",
        "when they publish and make any changes to their ai",
        "updated annually or sooner, should the agency make",
    )
    if any(lower.endswith(ending) for ending in incomplete_endings):
        return False, INCOMPLETE_EVIDENCE_PROPOSITION_REASON

    dangling_patterns = (
        r"\b(can|may|must|shall|should|will|would|could)\s*$",
        r"\b(in order to|so as to|with a view to|for the purpose of)\s+[^.!?;:]*$",
        r"\b(ensure|ensures|ensuring|requires?|required|referred to|such that)\s+(?:the\s+)?$",
        r"\b(?:take|taken|taking)\s+into\s+account(?:\s+[^.!?;:]*)?$",
        r"\b(?:placed|placing)\s+on(?:\s+[^.!?;:]*)?$",
        r"\bput(?:ting)?\s+into(?:\s+[^.!?;:]*)?$",
        r"\b(?:associated|connected|related)\s+with\s*$",
        r"\b(?:relevant|residual|high-risk)\s*$",
        r";\s*(?:a|an|the)?\s*(?:review|assessment|process|procedure)?\s*$",
        r"\bintegrated\s+(?:and\s+incorporated\s+)?into\s+broader\s+enterprise\s*$",
        r"\bassume\s+that\s+ai\s+systems\s+work\s*$",
        r"\bchanges\s+to\s+their\s+ai\s*$",
        r"\bshould\s+the\s+agency\s+make\s*$",
    )
    if any(re.search(pattern, lower) for pattern in dangling_patterns):
        return False, INCOMPLETE_EVIDENCE_PROPOSITION_REASON

    subordinate_markers = ("when", "where", "while", "if", "unless", "because", "after", "before", "should")
    if re.match(r"^(in order to|when|where|while|if|unless|because|after|before)\b", lower) and not re.search(r"[.!?]$", clean):
        return False, INCOMPLETE_EVIDENCE_PROPOSITION_REASON
    if re.search(r"[,;]\s*(?:" + "|".join(subordinate_markers) + r")\b[^.!?]*$", lower) and not re.search(r"[.!?]$", clean):
        return False, INCOMPLETE_EVIDENCE_PROPOSITION_REASON

    has_sentence_punctuation = bool(re.search(r"[.!?]$", clean))
    has_legal_control_proposition = (
        bool(re.search(r"\b(shall|must|should|requires?|ensure|establish|implement|monitor|review|reviewed|update|updated|manage|document|assign|maintain|protect|report|disclose|notify|integrated|incorporated|consider)\b", lower))
        and len(_quote_signal_dimensions(clean)) >= 2
        and not re.search(r"\b(?:of|to|for|with|that|the|and|or|by|on|into|through|within|including|regarding|from|under)\s*$", lower)
    )
    if not has_sentence_punctuation and not has_legal_control_proposition:
        return False, INCOMPLETE_EVIDENCE_PROPOSITION_REASON

    return True, ""

def _unrepaired_extraction_damage_reason(exact_quote: str, display_quote: str) -> str:
    exact_has_damage = bool(PDF_INTR_WORD_DAMAGE_RE.search(exact_quote or "") or NOISE_RE.search(exact_quote or ""))
    display_has_damage = bool(PDF_INTR_WORD_DAMAGE_RE.search(display_quote or "") or NOISE_RE.search(display_quote or "") or BROKEN_GLYPH_RE.search(display_quote or ""))
    if exact_has_damage and display_has_damage:
        return "extraction-damaged spacing could not be safely normalised"
    return ""


def _quote_signal_dimensions(quote: str) -> set[str]:
    lower = _normalized_for_quality(quote).lower()
    dimensions: set[str] = set()
    if re.search(r"\b(provider|providers|deployer|deployers|agency|agencies|organisation|organization|department|supplier|clinician|public servants?|responsible party|accountable officials?|nist|humans?)\b", lower):
        dimensions.add("actor")
    if re.search(r"\b(shall|must|should|required|requires?|ensure|establish|implement|maintain|monitor|review|reviewed|update|updated|document|report|assess|disclose|manage|notify|integrated|incorporated|consider)\b", lower):
        dimensions.add("action")
    if re.search(r"\b(risk|ai rmf|ai systems?|transparency statement|statement|governance arrangements|enterprise risk management|evidence|documentation|oversight|accountability|incident|safety|privacy|security|conformity|assessment|register|record|review|redress|technical documentation|human review)\b", lower):
        dimensions.add("object")
    if re.search(r"\b(before deployment|post-market|incident|harm|audit|assurance|approval|monitoring|escalation|exception|deployment|review)\b", lower):
        dimensions.add("context")
    return dimensions


def _profile_quote_terms(assessment: dict) -> tuple[str, ...]:
    profile = document_profile_key(assessment) if isinstance(assessment, dict) else ""
    by_profile = {
        "nist": ("risk management framework", "govern", "map", "measure", "manage", "trustworthy ai", "valid", "reliable", "safe", "secure", "accountable", "transparent", "fair", "document risks", "monitor", "review"),
        "eu_ai_act": ("providers", "deployers", "high-risk ai systems", "risk management system", "technical documentation", "conformity assessment", "post-market monitoring", "serious incident reporting", "human oversight", "general-purpose ai model"),
        "eo_14110": ("agencies shall", "secretary", "agency", "safety", "security standards", "report", "implementation", "privacy", "civil rights", "labour", "competition", "accountability"),
        "dtac": ("clinical safety case", "hazard log", "dcb0129", "clinical safety officer", "data protection", "technical security", "interoperability", "evidence submission"),
        "australian_policy": ("agencies must", "public servants", "responsible ai use", "human review", "disclose ai use", "ai use register", "accountability record", "exception", "incident reporting"),
    }
    return by_profile.get(profile, ())


def _profile_quote_score(sentence: str, assessment: dict) -> int:
    lower = sentence.lower()
    return sum(1 for term in _profile_quote_terms(assessment) if term in lower)


def _expanded_sentence_window(text: str, start: int, end: int) -> tuple[int, int, str]:
    # Keep the complete containing paragraph, including a preceding condition
    # or subject. Never search punctuation beyond its end into another clause.
    para_start = text.rfind("\n\n", 0, start)
    para_start = 0 if para_start < 0 else para_start + 2
    para_end = text.find("\n\n", end)
    para_end = len(text) if para_end < 0 else para_end
    value = text[para_start:para_end].strip()
    offset = para_start + len(text[para_start:para_end]) - len(text[para_start:para_end].lstrip())
    return offset, offset + len(value), value



def _expand_incomplete_candidate(text: str, start: int, end: int, quote: str) -> tuple[int, int, str]:
    """Expand bridge-ending evidence only to source sentence/paragraph boundaries."""
    display_quote = _normalized_for_quality(quote)
    # PDF line boundaries are not necessarily sentence boundaries. Retain
    # qualifiers in a continuing source paragraph even when the prefix alone
    # happens to look like a complete legal proposition.
    remainder = text[end:]
    paragraph_tail = re.split(r"\n[ \t]*\n", remainder, maxsplit=1)[0]
    continues = bool(paragraph_tail.strip()) and not re.search(r"[.!?;:]\s*[’'\"]?$", display_quote)
    if not _incomplete_quote_reason(display_quote) and not continues:
        return start, end, quote
    expanded_start, expanded_end, expanded_quote = _expanded_sentence_window(text, start, end)
    expanded_display = _normalized_for_quality(expanded_quote)
    if (expanded_start, expanded_end, expanded_quote) != (start, end, quote) and not _incomplete_quote_reason(expanded_display):
        return expanded_start, expanded_end, expanded_quote
    if continues and expanded_quote != quote:
        # Do not fall back to a deceptively clean prefix if the full source
        # continuation is damaged; quality/admission gates will downgrade it.
        return expanded_start, expanded_end, expanded_quote
    return start, end, quote

def quote_quality(quote: str, extraction: dict) -> tuple[int, str]:
    """Score candidate evidence before it can enter the primary quote bank."""
    raw_clean = " ".join((quote or "").split())
    display_clean = _normalized_for_quality(raw_clean)
    lower = display_clean.lower()
    norm_lower = lower
    if extraction.get("extraction_confidence") == "low" and extraction.get("extractor_used") != "text-fallback":
        return 20, "extractor reported low confidence"
    if not raw_clean:
        return 0, "empty quote"
    if "|" in quote:
        return 30, "table cell/row requires its source column and assessment context"
    if len(re.findall(r"\b(?:GOVERN|MAP|MEASURE|MANAGE)\s+\d+\.\d+", raw_clean)) > 1:
        return 30, "concatenated framework table entries require context"
    if re.search(r"\S {3,}\S", quote) and not re.search(r"\b(?:must|shall|required)\b", raw_clean, re.I):
        return 30, "tabular extract requires column/context verification"
    if BOILERPLATE_QUOTE_RE.search(raw_clean):
        return 10, "generic disclaimer or identification boilerplate"
    if GENERIC_FRAGMENT_RE.search(raw_clean):
        return 15, "generic incomplete fragment without governance context"
    damage_reason = _unrepaired_extraction_damage_reason(raw_clean, display_clean)
    if damage_reason:
        return 15, damage_reason
    unresolved_damage, unresolved_reason = unresolved_split_word_damage(display_clean)
    if unresolved_damage:
        return 15, unresolved_reason
    if TOC_QUOTE_RE.match(display_clean):
        return 10, "table of contents or page-number fragment"
    if NOISE_RE.search(display_clean) or (BROKEN_GLYPH_RE.search(display_clean) and "ai use or governance" not in norm_lower):
        return 15, "possible PDF extraction noise, glyph spacing, or malformed fragment"
    if len(re.findall(r"[A-Za-z]", display_clean)) < max(10, len(display_clean) // 4):
        return 20, "insufficient alphabetic governance content"
    if TITLE_ONLY_RE.match(display_clean) and len(display_clean.split()) <= 8 and not any(t in lower for t in ACTION_QUOTE_TERMS):
        return 20, "title or isolated heading without governance action"
    incomplete_reason = _incomplete_quote_reason(display_clean)
    if incomplete_reason:
        return 25, incomplete_reason
    dimensions = _quote_signal_dimensions(display_clean)
    if has_operative_statement(display_clean):
        return 85, "complete source statement identifying a subject, operative action and object"
    if len(display_clean) < 80 and not any(t in norm_lower for t in ("shall", "must", "should", "requires", "required", "ensure", "implement", "review", "update", "notify")):
        return 35, "short fragment without strong obligation or control phrase"
    if not any(t in norm_lower for t in ACTION_QUOTE_TERMS):
        return 35, "no governance action, obligation, risk, evidence, or control term"
    if not re.search(r"\b(shall|must|should|requires?|ensure|establish|implement|monitor|review|reviewed|update|updated|manage|document|assign|maintain|protect|report|disclose|notify|integrated|incorporated|consider)\b", norm_lower):
        return 35, "no institutional action or obligation verb explaining a governance signal"
    if len(dimensions) < 2:
        return 45, "quote lacks enough actor/action/object/context structure for primary evidence"
    score = 70 + len(dimensions) * 5
    if len(display_clean) >= 120:
        score += 5
    if any(t in norm_lower for t in ("shall", "must", "requires", "ensure", "implement", "conformity", "incident", "evidence")):
        score += 5
    return min(score, 95), "primary evidence: complete governance action with actor/control context"


def _candidate_quote_record(quote_id: str, start: int, end: int, quote: str, processing: dict, extraction: dict, assessment: dict, category: str, repair_field: str) -> dict:
    score, reason = quote_quality(quote, extraction)
    return {
        "quote_id": quote_id,
        "source_file": processing.get("stored_source_path") or processing.get("input_path"),
        "original_file_name": processing.get("original_file_name"),
        "source_sha256": processing.get("source_sha256"),
        "document_type": assessment.get("document_type", "unknown_governance_document"),
        "sector_profile": assessment.get("sector_profile", "general_ai_governance"),
        "signal_category": category,
        "exact_quote": quote,
        **_quote_display_fields(quote),
        "surrounding_context": quote,
        "start_offset": start,
        "end_offset": end,
        "extraction_confidence": extraction.get("extraction_confidence", "unknown"),
        "why_it_matters": f"Candidate source evidence for {category} analysis.",
        "what_it_proves": f"The document contains language potentially relevant to {category}.",
        "what_it_does_not_prove": "It does not prove implementation, sufficiency, legal validity, certification, or operational adoption.",
        "linked_governance_repair_field": repair_field,
        "linked_gap_ids": [],
        "low_confidence_reason": reason if score < 70 else "",
        "quote_quality_score": score,
        "quote_quality_reason": reason,
    }


def build_quote_bank(text: str, processing: dict, extraction: dict, assessment: dict, low_confidence_quote_candidates: list[dict] | None = None) -> list[dict]:
    records: list[dict] = []
    seen: set[tuple[int, int, str]] = set()
    lowered_text = text.lower()
    spans = _sentence_spans(text)
    for category, terms, repair_field in SIGNAL_CATEGORIES:
        best: tuple[int, int, str] | None = None
        matching_spans: list[tuple[int, int, str]] = []
        for start, end, sentence in spans:
            lo = _normalized_for_quality(sentence).lower()
            if any(term.lower() in lo for term in terms):
                matching_spans.append((start, end, sentence))
        if matching_spans:
            best = max(matching_spans, key=lambda item: (source_passage_role(text, item[0]) == "operative_text", _profile_quote_score(item[2], assessment), quote_quality(item[2], extraction)[0], len(item[2])))
        if best is None:
            for term in terms:
                idx = lowered_text.find(term.lower())
                if idx >= 0:
                    start = max(0, idx - 160)
                    end = min(len(text), idx + 320)
                    start, end, sentence = _expanded_sentence_window(text, start, end)
                    best = (start, end, sentence)
                    break
        if best is None:
            continue
        start, end, quote = best
        start, end, quote = _expand_incomplete_candidate(text, start, end, quote)
        if (start, end, category) in seen or quote not in text:
            continue
        score, reason = quote_quality(quote, extraction)
        if score < PRIMARY_QUOTE_QUALITY_THRESHOLD:
            # Exclude low-confidence/noisy fragments from the primary quote bank.
            continue
        seen.add((start, end, category))
        context_start = max(0, start - 160)
        context_end = min(len(text), end + 160)
        records.append({
            "quote_id": f"Q{len(records)+1:03d}",
            "source_file": processing.get("stored_source_path") or processing.get("input_path"),
            "original_file_name": processing.get("original_file_name"),
            "source_sha256": processing.get("source_sha256"),
            "document_type": assessment.get("document_type", "unknown_governance_document"),
            "sector_profile": assessment.get("sector_profile", "general_ai_governance"),
            "signal_category": category,
            "exact_quote": quote,
            **_quote_display_fields(quote),
            "surrounding_context": text[context_start:context_end].strip(),
            "start_offset": start,
            "end_offset": end,
            "extraction_confidence": extraction.get("extraction_confidence", "unknown"),
            "why_it_matters": f"This is deterministic source evidence for {category} analysis.",
            "what_it_proves": f"The document contains language relevant to {category}.",
            "what_it_does_not_prove": "It does not prove implementation, sufficiency, legal validity, certification, or operational adoption.",
            "linked_governance_repair_field": repair_field,
            "linked_gap_ids": [],
            "low_confidence_reason": "",
            "quote_quality_score": score,
            "quote_quality_reason": reason,
        })
        if len(records) >= 12:
            break
    if len(records) < 12:
        for start, end, quote in sorted(spans, key=lambda item: source_passage_role(text, item[0]) != "operative_text"):
            start, end, quote = _expand_incomplete_candidate(text, start, end, quote)
            if any(existing["exact_quote"] == quote for existing in records):
                continue
            score, reason = quote_quality(quote, extraction)
            display_fields = _quote_display_fields(quote)
            if score < PRIMARY_QUOTE_QUALITY_THRESHOLD or _incomplete_quote_reason(display_fields["display_quote"]):
                continue
            context_start = max(0, start - 160)
            context_end = min(len(text), end + 160)
            records.append({
                "quote_id": f"Q{len(records)+1:03d}",
                "source_file": processing.get("stored_source_path") or processing.get("input_path"),
                "original_file_name": processing.get("original_file_name"),
                "source_sha256": processing.get("source_sha256"),
                "document_type": assessment.get("document_type", "unknown_governance_document"),
                "sector_profile": assessment.get("sector_profile", "general_ai_governance"),
                "signal_category": "display-normalised source evidence",
                "exact_quote": quote,
                **display_fields,
                "surrounding_context": text[context_start:context_end].strip(),
                "start_offset": start,
                "end_offset": end,
                "extraction_confidence": extraction.get("extraction_confidence", "unknown"),
                "why_it_matters": "This source evidence required deterministic display normalisation while retaining exact extracted text.",
                "what_it_proves": "The document contains a complete governance signal affected by repairable PDF intra-word spacing.",
                "what_it_does_not_prove": "It does not prove implementation, sufficiency, legal validity, certification, or operational adoption.",
                "linked_governance_repair_field": "source_excerpt",
                "linked_gap_ids": [],
                "low_confidence_reason": "",
                "quote_quality_score": score,
                "quote_quality_reason": reason,
            })
            if len(records) >= 12:
                break
    if records:
        records = sorted(records, key=lambda record: 0 if record.get("quote_display_normalized") else 1)
        for idx, record in enumerate(records, start=1):
            record["quote_id"] = f"Q{idx:03d}"
    records = _finalize_primary_quote_bank(records, low_confidence_quote_candidates)
    if not records:
        native_id = _native_text_identity(text, processing, extraction)
        # A title or rejected first sentence may precede a complete provision.
        # Inspect each candidate under the same independent quotation gate.
        for start, end, quote in spans:
            start, end, quote = _expand_incomplete_candidate(text, start, end, quote)
            if quote != text[start:end]:
                continue
            candidate = _candidate_quote_record("Q001", start, end, quote, processing, extraction,
                                                assessment, "source passage", "source_excerpt")
            if native_id:
                candidate["verbatim_native_source_sha256"] = native_id
                if (end == len(text.rstrip()) and start > 0 and
                        re.fullmatch(r"\s*(?:\d+[.)]|\([a-zA-Z0-9]+\))\s+", text[:start])):
                    candidate["verbatim_numbered_item"] = True
                if _verbatim_native_record(candidate, quote, candidate["display_quote"]):
                    candidate.update(quote_quality_score=85, low_confidence_reason="",
                                     quote_quality_reason="Complete statement in native text identical to the supplied UTF-8 file.",
                                     what_it_proves="These words occur in the supplied native document.")
            if candidate["quote_quality_score"] < PRIMARY_QUOTE_QUALITY_THRESHOLD:
                continue
            admitted = _finalize_primary_quote_bank([candidate], low_confidence_quote_candidates)
            if admitted:
                records = admitted
                break
    for record in records:
        record["passage_role"] = source_passage_role(text, record["start_offset"])
        if record["passage_role"] == "recital_context":
            record["what_it_does_not_prove"] += " This is recital context, not itself an operative duty."
    return records


def build_low_confidence_quote_candidates(text: str, processing: dict, extraction: dict, assessment: dict, limit: int = 12) -> list[dict]:
    candidates: list[dict] = []
    seen_quotes: set[str] = set()
    for start, end, quote in _sentence_spans(text):
        score, reason = quote_quality(quote, extraction)
        compact = " ".join(quote.split())
        display_compact_for_gate = normalize_quote_for_display(compact)[0]
        has_complete_proposition, proposition_reason = quote_has_complete_evidence_proposition(display_compact_for_gate)
        if not has_complete_proposition:
            if reason and proposition_reason not in reason:
                reason = f"{reason}; {proposition_reason}"
            else:
                reason = proposition_reason
            score = min(score, PRIMARY_QUOTE_QUALITY_THRESHOLD - 1)
        if score >= PRIMARY_QUOTE_QUALITY_THRESHOLD or compact in seen_quotes:
            continue
        display_compact = _normalized_for_quality(compact).lower()
        if not any(term in display_compact for term in ACTION_QUOTE_TERMS + ("artificial intelligence", "ai-generated", "secure", "resilient")) and score > 15:
            continue
        seen_quotes.add(compact)
        candidate = _candidate_quote_record(f"LQ{len(candidates)+1:03d}", start, end, quote, processing, extraction, assessment, "low-confidence candidate", "source_excerpt")
        if not has_complete_proposition:
            existing_reason = str(candidate.get("low_confidence_reason") or reason).strip()
            if existing_reason and proposition_reason not in existing_reason:
                candidate_reason = f"{existing_reason}; {proposition_reason}"
            else:
                candidate_reason = proposition_reason
            candidate["low_confidence_reason"] = candidate_reason
            candidate["quote_quality_score"] = min(int(candidate.get("quote_quality_score") or score), PRIMARY_QUOTE_QUALITY_THRESHOLD - 1)
            candidate["quote_quality_reason"] = candidate_reason
        candidates.append(candidate)
        if len(candidates) >= limit:
            break
    return candidates


def document_profile_key(assessment: dict) -> str:
    if assessment.get("document_profile_key"):
        return assessment["document_profile_key"]
    doc_type = assessment.get("document_type", "unknown_governance_document")
    sector = assessment.get("sector_profile", "general_ai_governance")
    # Corpus-specific naming belongs only to the instrument it names. Identity
    # is established by anchors in the document itself; a shared sector or
    # document class is not identity.
    identified = assessment.get("known_instrument_profile") or ""
    if identified:
        return identified
    return doc_type


def document_specific_gap_title(gap_type: str, fallback: str, assessment: dict) -> str:
    profile = document_profile_key(assessment)
    titles = {
        "nist": {
            "framework_guidance_without_implementation_artifact": "NIST guidance requires implementation artifact before assurance reliance",
            "risk_without_closure_gate": "NIST risk guidance requires a risk closure gate before operational reliance",
            "evidence_presence_without_sufficiency": "NIST trustworthiness evidence requires sufficiency criteria before assurance reliance",
        },
        "eu_ai_act": {
            "legal_obligation_without_operational_mapping": "EU AI Act legal obligation requires local provider/deployer evidence mapping",
            "evidence_presence_without_sufficiency": "EU AI Act technical documentation requires evidence sufficiency gate",
            "monitoring_without_threshold": "EU AI Act monitoring obligation requires local threshold and escalation workflow",
        },
        "eo_14110": {
            "obligation_without_owner": "EO 14110 agency direction requires accountable implementation owner",
            "monitoring_without_threshold": "EO 14110 reporting expectation requires implementation tracking threshold",
            "policy_without_enforcement_consequence": "EO 14110 agency policy force requires escalation consequence",
        },
        "dtac": {
            "evidence_presence_without_sufficiency": "DTAC evidence submission requires sufficiency and live review gate",
            "safety_case_without_live_review": "DTAC clinical safety case requires live review and hazard-log ownership",
            "risk_without_closure_gate": "DTAC transferred clinical risk requires acceptance gate",
        },
        "australian_policy": {
            "obligation_without_owner": "Public sector AI policy requires accountable owner for responsible use",
            "evidence_presence_without_sufficiency": "Public sector AI use records require evidence sufficiency and disclosure control",
            "policy_without_enforcement_consequence": "Government AI policy requires exception and incident escalation consequence",
        },
    }
    return titles.get(profile, {}).get(gap_type, fallback)


# A control's name must say what the control does about THIS gap. Naming
# controls from a per-instrument list indexed by gap number produced names
# unrelated to the gap they closed (a redress gap named as a safety register).
_CONTROL_NAME_BY_GAP = {
    "obligation_without_owner": "Accountability Register for Mandatory Duties",
    "evidence_presence_without_sufficiency": "Evidence Acceptance Criteria and Rejection Log",
    "monitoring_without_threshold": "Monitoring Threshold and Escalation Specification",
    "policy_without_enforcement_consequence": "Breach Consequence Schedule",
    "risk_without_closure_gate": "Deployment Gate with Stop Authority",
    "incident_reporting_without_redress": "Affected-Person Challenge and Reversal Route",
    "lifecycle_without_change_control": "Change-Control and Re-Approval Procedure",
    "safety_case_without_live_review": "Clinical Safety Live Assurance Register",
    "supplier_duty_without_deployer_acceptance": "Supplier Assurance Acceptance Checklist",
    "declaratory_without_operative_commitment": "Statement of Operative Commitments",
    "insufficient_operative_content": "Assessment of the Operative Instrument This Document Refers To",
    "vocabulary_without_operative_effect": "Rewrite of Named Controls into Operative Form",
    "obligations_without_precedence_rule": "Precedence and Non-Waiver Clause",
}

# Instrument-specific naming applies only where the instrument is identified by
# anchors in the document itself AND the gap is one that instrument's own
# vocabulary names differently.
_CONTROL_NAME_BY_PROFILE_AND_GAP = {
    ("nist", "risk_without_closure_gate"): "AI Risk Closure Gate (GOVERN/MAP alignment)",
    ("nist", "evidence_presence_without_sufficiency"): "Trustworthiness Evidence Acceptance Matrix",
    ("eu_ai_act", "obligation_without_owner"): "Provider/Deployer Obligation Mapping Register",
    ("eu_ai_act", "evidence_presence_without_sufficiency"): "High-Risk AI Technical Documentation Sufficiency Gate",
    ("eu_ai_act", "monitoring_without_threshold"): "Post-Market Monitoring and Serious-Incident Escalation Control",
    ("eo_14110", "obligation_without_owner"): "Agency AI Directive Implementation Tracker",
    ("eo_14110", "evidence_presence_without_sufficiency"): "Federal AI Safety and Security Evidence Register",
    ("dtac", "safety_case_without_live_review"): "Clinical Safety Live Assurance Register",
    ("dtac", "evidence_presence_without_sufficiency"): "DTAC Evidence Sufficiency Matrix",
    ("australian_policy", "obligation_without_owner"): "Public Sector AI Use Register",
    ("australian_policy", "incident_reporting_without_redress"): "Human Review and Accountability Evidence Log",
}


def control_name_for_gap(gap: dict) -> str:
    profile = document_profile_key(gap)
    gap_type = gap.get("gap_type", "")
    named = _CONTROL_NAME_BY_PROFILE_AND_GAP.get((profile, gap_type))
    if named:
        return named
    return _CONTROL_NAME_BY_GAP.get(
        gap_type,
        f"Operational closure control for {gap_type.replace('_', ' ')}" if gap_type
        else "Operational closure control")


def executive_thesis(assessment: dict, gaps: list[dict], controls: list[dict]) -> str:
    """The one sentence a decision-maker reads.

    It must be a function of the assessment result: two documents of different
    structural quality can never receive the same finding. Leads with the
    engine's own verdict (structural alignment, calibrated position, whether
    obligations are bound to the people they protect), then the document-type
    framing, then this document's leading gap and next action.
    """
    doc_type = assessment.get("document_type", "unknown_governance_document")
    alignment = assessment.get("laif_alignment", "")
    coupling = assessment.get("coupling_state", "ABSENT")
    cal = assessment.get("score_calibration", {}) or {}
    pct = cal.get("overall_pct_of_ceiling")
    overall = assessment.get("overall_readiness_score", 0)

    # 1. Verdict — derived, never templated.
    verdict = {
        "FUNCTIONALLY ALIGNED": (
            "The current rules detect several structural protection signals in this "
            "document’s own vocabulary; full adequacy requires source-based review."),
        "PARTIALLY ALIGNED": (
            "The current rules detect some structural governance signals in this "
            "document; non-detection of other signals does not establish their absence."),
        "STRUCTURALLY UNALIGNED": (
            "The current rules did not establish the complete functional construct "
            "patterns. These are detector limits requiring source review, not proof of "
            "missing protection."),
    }.get(alignment, "This document's structural position requires reviewer confirmation.")
    if not assessment.get("english_language_readable", True):
        verdict = (
            "This assessment could not read the document. Every detection pattern in "
            "this engine is written against English governance drafting, and this "
            "text is not in English, so the scores and findings below describe the "
            "limits of the instrument rather than the quality of the document.")

    # 2. What that means for the people it governs.
    binding = {
        "STRUCTURAL": "Explicit pairing signals were detected; equivalent protective force requires review.",
        "FUNCTIONAL": "Functional pairing signals were detected in the document's own words; adequacy requires review.",
        "IMPLICIT": "Protective interests are signalled; the complete restriction-to-protection relationship requires source review.",
        "ABSENT": "The detector did not establish the full restriction-to-protection relationship; absence of protection is not demonstrated.",
    }.get(coupling, "")
    if assessment.get("vocabulary_enumeration_risk") == "HIGH":
        binding = ("Whether its obligations are bound to the interests they protect "
                   "cannot be read from the text: the sentences carrying that language "
                   "list governance terms rather than create duties.")

    # 3. Position, stated with its calibration so it cannot read as a grade.
    position = (f"Structural position: {overall}/100"
                + (f" ({pct}% of what is achievable without adopting the assessing "
                   f"framework's own vocabulary)" if pct is not None else "")
                + ".")

    # 4. Document-type framing (what this kind of document can and cannot do).
    framing = {
        "voluntary_risk_framework": "If this is voluntary guidance, use it for design review; do not infer binding implementation gates from its type.",
        "binding_legal_instrument": "If this is a current binding legal instrument, its authority and applicability still require primary-source and role-specific review.",
        "executive_policy_directive": "If this is an operative executive direction, check agency adoption, implementation tracking and escalation.",
        "sector_assurance_checklist": "If this is a sector assurance checklist, check its issuing authority, live review and evidence sufficiency.",
        "public_sector_policy": "If this is an adopted public-sector operating policy, check registers, disclosure evidence, and human review logs.",
        "implementation_guide": "If this is implementation guidance, identify adopted owners, artefacts, thresholds and decision consequences.",
        "internal_policy": "If this is an adopted internal policy, check implementation records, ownership and escalation evidence.",
        "procurement_assessment_form": "If this is a procurement assessment form, check the actual contract conditions and acceptance records; this source alone does not establish contractual force or audit rights.",
        "vendor_compliance_submission": "If this is a supplier attestation, verify each assertion independently before relying on it in an assurance record.",
        "values_charter": "If this is a values statement, check whether separate operative commitments establish duties, owners and evidence obligations.",
    }.get(doc_type, "")

    # 4b. Self-contradiction. A document that claims a protection and negates it
    # in its own text cannot be relied on for that protection, whatever else it
    # scores. This outranks the gap register: a gap is something the document
    # omits, a contradiction is something it revokes.
    contradictions = assessment.get("contradictions") or []
    if contradictions:
        subjects = []
        for entry in contradictions:
            subject = (entry[0] if isinstance(entry, (list, tuple)) and entry
                       else str(entry)).replace(" (non-canonical)", "")
            if subject not in subjects:
                subjects.append(subject)
        contradiction_txt = (
            f"Self-contradiction — the document asserts and then negates the same "
            f"protection ({', '.join(subjects[:3])}"
            + (f", and {len(subjects) - 3} more" if len(subjects) > 3 else "")
            + "); resolve this before relying on any part of it, because the "
              "stated protection and the operative text disagree.")
    else:
        contradiction_txt = ""

    # 4c. Vocabulary enumerated rather than made operative. Like a
    # contradiction, this changes what every other finding means: the signals
    # below were fired by a word list, not by duties.
    if assessment.get("vocabulary_enumeration_risk") == "HIGH":
        enumeration_txt = (
            f"Governance vocabulary is listed rather than made operative — "
            f"{int((assessment.get('vocabulary_enumeration_ratio') or 0) * 100)}% of "
            f"substantive sentences name governance machinery without binding any of "
            f"it to an actor or an action, so the signals detected below reflect the "
            f"document's word choice rather than any duty it creates.")
    else:
        enumeration_txt = ""

    # 5. This document's own leading gap and next action.
    if gaps:
        lead = gaps[0]
        where = lead.get("source_evidence_location")
        gap_txt = (f"Leading gap: {lead['gap_title'].lower()}"
                   + (f" (at “{where}”)" if where else "") + ".")
        action = (f"Next action: {controls[0]['control_name'].lower()}."
                  if controls else "")
    else:
        gap_txt = empty_register_meaning(assessment)
        action = ""

    classification = (
        f"Heuristic document-type suggestion: `{doc_type}`; confirm the supplied source's actual form before using type-based conclusions."
        if doc_type and doc_type != "unknown_governance_document"
        else ("Document type not confidently classified; confirm the supplied "
              "source's form and institutional status before relying on type-based conclusions.")
    )

    # Contradiction precedes the gap and the next action: it changes what the
    # rest of the finding means.
    if not assessment.get("english_language_readable", True):
        return " ".join([
            verdict,
            f"Detected English function-word ratio "
            f"{assessment.get('english_function_word_ratio')}, against 0.15-0.37 for "
            f"English governance drafting.",
            "Assess this document with an instrument built for its language, or with "
            "a certified translation; do not rely on the numbers below.",
        ])

    parts = [verdict, binding, position, framing, classification,
             enumeration_txt, contradiction_txt, gap_txt, action]
    return " ".join(x for x in parts if x)


def native_executive_thesis(assessment: dict, gaps: list[dict], controls: list[dict]) -> str:
    """The finding for a document assessed against LAIF's own formal gate.

    LAIF-native mode asks a different question from external assessment: not
    "does this express the substance in its own vocabulary" but "does this
    satisfy the deterministic certification gate". The finding must therefore
    name the verdict, the checks that decided it, and what that verdict does and
    does not mean — never a fixed sentence that is true of every document.
    """
    formal = assessment.get("formal_laif_compliance", "")
    strong = assessment.get("strong_laif_compliance", "")
    depth = assessment.get("structural_depth", "")
    coupling_quality = assessment.get("coupling_quality", "")
    overall = assessment.get("overall_readiness_score", 0)
    checks = assessment.get("formal_checks_detail", []) or []
    failed = [name for name, ok in checks if not ok]
    passed = [name for name, ok in checks if ok]

    if formal == "PASS" and strong == "STRONG PASS":
        verdict = ("This document satisfies the LAIF-native certification gate, and its "
                   "Coupling is structurally declared rather than referenced.")
    elif formal == "PASS":
        verdict = (f"This document satisfies the formal LAIF-native certification gate, but "
                   f"its structural depth is {depth}: the required elements are present in "
                   f"form, and the substance behind them needs review before the pass is "
                   f"relied on.")
    else:
        verdict = ("This document does not satisfy the LAIF-native certification gate.")

    if failed:
        detail = (f"Failing check{'s' if len(failed) > 1 else ''}: {', '.join(failed)}"
                  + (f" ({len(passed)} of {len(checks)} checks satisfied)." if checks else "."))
    elif checks:
        detail = f"All {len(checks)} certification checks are satisfied."
    else:
        detail = ""

    # Certification is a form test, so say plainly what a failure here is not.
    boundary = ("Certification is a test of LAIF-native form, applied deterministically "
                "by the validation boundary in the technical appendix. Failing it says "
                "nothing about whether the document governs well — a framework text or "
                "a source instrument is expected to fail checks that only an assessment "
                "record can satisfy.")

    coupling_note = {
        "STRUCTURAL": "Coupling is declared structurally, with a named interest and paired force.",
        "SHALLOW": "Coupling is referenced but not structurally declared, so the term is carrying no load.",
        "NEGATED": "Coupling is disclaimed in the document's own terms, which is a Q1 failure.",
        "ABSENT": "Coupling does not appear, so Q1 cannot be evidenced from this text.",
    }.get(coupling_quality, "")

    position = f"Dimensional position: {overall}/100 against the LAIF-native rubrics."

    if gaps:
        lead = gaps[0]
        where = lead.get("source_evidence_location")
        gap_txt = (f"Leading gap: {lead['gap_title'].lower()}"
                   + (f" (at \u201c{where}\u201d)" if where else "") + ".")
        action = f"Next action: {controls[0]['control_name'].lower()}." if controls else ""
    else:
        gap_txt = empty_register_meaning(assessment)
        action = ""

    parts = [verdict, detail, coupling_note, position, boundary, gap_txt, action]
    return " ".join(x for x in parts if x)


def _signal_sets(assessment: dict) -> tuple[dict, dict]:
    """Fired/missed rubric signal labels per dimension, as sets."""
    bd = assessment.get("score_breakdown", {}) or {}
    fired, missed = {}, {}
    for dim, data in bd.items():
        fired[dim] = {lbl for lbl, _ in (data.get("fired") or [])}
        missed[dim] = {lbl for lbl, _ in (data.get("missed") or [])}
    return fired, missed


def _evidence_for_signal(assessment: dict, dimension: str, label: str) -> dict:
    """The document's own quote and location for a fired signal.

    The quote is passed through the same extraction-damage gate as any other
    public quotation: text carrying unresolved split-word damage (a common PDF
    artefact) is withheld and only the location is returned. Evidence is never
    fabricated and never displayed in a damaged form.
    """
    for row in (assessment.get("signal_locations", {}) or {}).get(dimension, []):
        if row.get("label") != label:
            continue
        raw = row.get("quote", "") or ""
        # Same pipeline the runner applies to any public quotation: run the
        # deterministic display repairs first, then withhold anything still
        # carrying unresolved extraction damage.
        repaired, _was_repaired, _repair_reason = normalize_quote_for_display(raw)
        damaged, _damage_reason = unresolved_split_word_damage(repaired)
        return {
            "quote": "" if damaged else repaired,
            "location": row.get("location", ""),
            "quote_withheld": bool(damaged),
        }
    return {}


# Additive source observations: bounded textual witnesses, not compliance passes.
# Each match retains its original span; words elsewhere in a long document are
# never assembled into an invented control relationship.
SOURCE_CONTROL_RULES = {
    "deployment_gate": ("Pre-deployment assessment/treatment gate", r"\bbefore\b.{0,100}\bdeploy\w*\b.{0,100}\b(?:must|shall)\b.{0,160}\b(?:assess\w*|approv\w*|treatments?)\b|\b(?:must|shall)\b.{0,160}\b(?:assess\w*|approv\w*|treatments?)\b.{0,100}\bbefore\b.{0,80}\bdeploy\w*\b"),
    "public_disclosure": ("Public disclosure requirement", r"\b(?:must|shall)\b.{0,140}\b(?:publicly available|public disclosure|disclos\w*|publish\w*)\b"),
    "challenge_route": ("Complaint, explanation or challenge route", r"\b(?:right to|may|shall|must)\b.{0,150}\b(?:complaint\w*|appeal\w*|explanation\w*|contest\w*)\b|\bpathways?\b.{0,100}\bpublic\b.{0,100}\breport\b.{0,100}\bconcerns?\b"),
    "incident_response": ("Incident response and remediation", r"\b(?:must|shall)\b.{0,250}\b(?:incidents?|remediat\w*)\b|\bincidents?\b.{0,180}\b(?:remediat\w*|escalat\w*|supervis\w*)\b"),
    "change_control": ("Material-change reassessment", r"\b(?:material|significant)\s+chang\w*\b.{0,220}\b(?:assess\w*|validat\w*|review\w*|design\w*)\b|\b(?:re[- ]?validat\w*|re[- ]?assess\w*)\b.{0,180}\bchang\w*\b"),
    "human_override": ("Human override or interruption", r"\b(?:override|overrid\w*|interrupt\w*|stop button|stop mechanism)\b.{0,120}\b(?:output\w*|system\w*|operat\w*|safe)\b|\b(?:system\w*|output\w*)\b.{0,120}\b(?:overrid\w*|interrupt\w*|stop mechanism)\b"),
    "performance_evidence": ("Performance or testing evidence", r"\b(?:must|shall)\b.{0,200}\b(?:test\w*|accurac\w*|metrics?|performance)\b"),
    "accountability": ("Responsibility assignment or governing review", r"\b(?:must|shall)\b.{0,180}\b(?:accountable\s+(?:official|for|to)|responsible\s+(?:for|person|official|officer|authority)|governing|executive|owner|board)\b"),
    "protection_floor": ("Protection floor or proportionality condition", r"\b(?:shall|must|does not|without)\b.{0,180}\b(?:protection|rigour|fundamental rights)\b"),
}


@functools.lru_cache(maxsize=8)
def _operative_boundary(text: str) -> int | None:
    """Bounded cache avoids rescanning a long Act for every candidate quote."""
    marker = re.search(r"(?:HAS|HAVE) ADOPTED THIS (?:REGULATION|DIRECTIVE)", text, re.I)
    return marker.end() if marker else None


def source_passage_role(text: str, start: int) -> str:
    boundary = _operative_boundary(text)
    if boundary is not None:
        return "recital_context" if start < boundary else "operative_text"
    return "document_text"


def _conditional_deployment_gate(text: str) -> bool:
    """Recognise a deployment prohibition tied to assessment/approval evidence."""
    if re.search(r"\bnot\s+(?:prohibited|forbidden)\b", text, re.I):
        return False
    condition = r".{0,140}\b(?:assess(?:ment)?|approv\w*|safety review)\b"
    patterns = (
        r"\b(?:deployment|release)\b.{0,40}\b(?:prohibited|forbidden)\b.{0,30}\b(?:unless|until)\b" + condition,
        r"\b(?:must|shall|may)\s+not\s+(?:deploy\w*|proceed|release\w*)\b.{0,70}\b(?:until|without|before)\b" + condition,
        r"\b(?:may|can)\s+(?:be\s+)?(?:released?|deploy\w*)\b.{0,40}\bonly\s+(?:after|if)\b" + condition,
    )
    if re.search(r"\bassessment\b.{0,25}\bnot\s+(?:complete|approved)\b", text, re.I):
        return False
    return any(re.search(pattern, text, re.I) for pattern in patterns)


def source_control_scan(text: str, per_type: int = 3) -> dict:
    """Scan the complete candidate stream, retain bounded diverse witnesses."""
    if not 1 <= per_type <= 10:
        raise ValueError("per-type witness limit must be 1-10")
    observations = []
    spans = _sentence_spans(text)
    boundary = _operative_boundary(text)
    pages = list(re.finditer(r"<!-- PDF page (\d+) -->", text))
    page_positions = [m.start() for m in pages]
    counts = {kind: 0 for kind in SOURCE_CONTROL_RULES}
    retained = counts.copy()
    candidates = {kind: [] for kind in SOURCE_CONTROL_RULES}
    for kind, (name, pattern) in SOURCE_CONTROL_RULES.items():
        # Recommendations are evidence of proposed practice, not statutory duties.
        if kind not in ("deployment_gate", "human_override"):
            pattern = pattern.replace("must|shall", "must|shall|should")
        for start, end, quote in spans:
            if boundary is not None and start < boundary:
                continue
            if len(quote) > 3500:
                continue
            clean = " ".join(quote.split())
            conditional_gate = kind == "deployment_gate" and _conditional_deployment_gate(clean)
            if not re.search(pattern, clean, re.I) and not conditional_gate:
                continue
            if not conditional_gate and re.search(r"\b(?:need not|not required|no obligation|not obliged|no right|may not|shall not be required)\b", clean, re.I):
                continue
            if kind != "protection_floor" and not conditional_gate and re.search(r"\b(?:must|shall|should|may)\s+not\b", clean, re.I):
                continue
            if re.search(r"\b(?:example|hypothetical|illustrative)\b", clean, re.I):
                continue
            if _unrepaired_extraction_damage_reason(quote, _normalized_for_quality(quote)) or _incomplete_quote_reason(_normalized_for_quality(quote)):
                continue
            if "|" in quote or len(re.findall(r"\b(?:GOVERN|MAP|MEASURE|MANAGE)\s+\d+\.\d+", quote)) > 1:
                # Table context is retained below, never presented as clean prose.
                continue
            counts[kind] += 1
            page_index = bisect.bisect_right(page_positions, start) - 1
            language = "recommendation" if re.search(r"\bshould\b", clean, re.I) and not re.search(r"\b(?:must|shall)\b", clean, re.I) else "control_wording"
            candidates[kind].append({
                "control_type": kind,
                "name": name, "exact_quote": quote, "display_quote": normalize_quote_for_display(quote)[0],
                "start_char": start, "end_char": end,
                "extracted_line": text.count("\n", 0, start) + 1,
                "pdf_page": int(pages[page_index].group(1)) if page_index >= 0 else None,
                "language_signal": language, "status": "TEXTUAL_CONTROL_CANDIDATE",
                "scope_limit": "Read scope, exceptions, commencement and related provisions. Wording does not establish legal force, equivalent protection or implementation.",
            })
    for kind, rows in candidates.items():
        limit = min(len(rows), per_type)
        indices = [0] if limit == 1 else [round(i*(len(rows)-1)/(limit-1)) for i in range(limit)]
        for index in indices:
            row = rows[index]
            row["control_id"] = f"OBS-{len(observations)+1:03d}"
            observations.append(row)
            retained[kind] += 1
    requests = []
    request_count = 0
    structured_count = 0
    table_header = None
    previous_row = None
    for match in re.finditer(r"^.*$", text, re.M):
        row = match.group()
        if not row.strip():
            table_header = None
        if row.lstrip().startswith("|") and re.fullmatch(r"[| :\-]+", row.strip()):
            table_header = previous_row
        is_request = bool(re.search(r"\?|\bplease\s+(?:provide|supply|detail|attach|set out|confirm)\b", row, re.I))
        is_practice = bool(re.search(r"\b(?:GOVERN|MAP|MEASURE|MANAGE)\s+\d+\.\d+", row))
        is_control = bool(re.search(r"\b(?:must|shall|should|required)\b", row, re.I))
        current_row = {"exact_quote": row, "start_char": match.start(), "end_char": match.end()}
        previous_row = current_row
        if not row.lstrip().startswith("|") or not (is_request or is_practice or is_control):
            continue
        structured_count += 1
        request_count += int(is_request)
        if len(row) > 8000:
            continue
        requests.append({"request_id": f"REQ-{len(requests)+1:03d}", "exact_quote": row,
                         "start_char": match.start(), "end_char": match.end(),
                         "extracted_line": text.count("\n", 0, match.start())+1,
                         "response_status": "NOT_INFERRED_FROM_TEMPLATE" if is_request else "NOT_INFERRED_FROM_SOURCE_ROW",
                         "row_kind": "evidence_request" if is_request else ("framework_practice" if is_practice else "structured_control_text"),
                         "column_context": table_header,
                         "status": "STRUCTURED_SOURCE_REQUIRES_CONTEXT"})
    if len(requests) > 12:
        requests = [requests[round(i*(len(requests)-1)/11)] for i in range(12)]
    for index, row in enumerate(requests, 1):
        row["request_id"] = f"REQ-{index:03d}"
    return {"observations": observations, "requests": requests, "coverage": {
        "source_characters": len(text), "sentence_candidates": len(spans),
        "oversized_candidates_requiring_review": sum(len(row[2]) > 3500 for row in spans),
        "recital_candidates_excluded": sum(row[0] < boundary for row in spans) if boundary else 0,
        "matched_by_type": counts, "retained_by_type": retained, "selection_limit_per_type": per_type,
        "request_rows_found": request_count,
        "request_rows_retained": sum(r["row_kind"] == "evidence_request" for r in requests),
        "structured_rows_found": structured_count, "structured_rows_retained": len(requests),
        "selection_strategy": "deterministic_spatial_spread_within_each_type",
        "complete_semantic_coverage": "NOT_ESTABLISHED",
        "boundary": "Counts describe heuristic candidate retrieval only, not complete obligations, legal scope or assessment accuracy."}}


def source_control_observations(text: str) -> list[dict]:
    return source_control_scan(text)["observations"]


def source_provenance(path: Path, source_hash: str) -> dict:
    """Resolve existing repository admission; never admit an arbitrary upload."""
    for manifest_path in sorted((REPO_ROOT / "docs/verified/manifests").glob("*.json")):
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        raw = REPO_ROOT / "docs/verified/raw" / str(manifest.get("raw_filename", ""))
        pdf = REPO_ROOT / str(manifest.get("source_file", ""))
        matched_raw = path.resolve() == raw.resolve()
        matched_pdf = path.resolve() == pdf.resolve()
        if not (matched_raw or matched_pdf):
            continue
        expected = manifest.get("sha256_hash") if matched_raw else manifest.get("source_file_sha256")
        if source_hash != expected:
            raise ExtractionError("Repository source hash differs from its provenance manifest")
        if manifest.get("source_file_sha256"):
            if not pdf.resolve().is_relative_to(REPO_ROOT) or not pdf.is_file() or sha256_file(pdf) != manifest["source_file_sha256"]:
                raise ExtractionError("Original source identity differs from its provenance manifest")
        return {"document_id": manifest_path.stem, "status": "RECORDED_MANIFEST_MATCH", "manifest": str(manifest_path.relative_to(REPO_ROOT)),
                "verification_status": manifest.get("verification_status", "not recorded"),
                "citation_status": manifest.get("citation_status", "not recorded"),
                "authority_url": manifest.get("authoritative_origin_url", manifest.get("authoritative_url", "")),
                "pdf_sha256": manifest.get("source_file_sha256"),
                "version_identifier": manifest.get("version_identifier", "not recorded"),
                "publication_date": manifest.get("publication_date", "not recorded"),
                "instrument_status": manifest.get("instrument_status", "NOT_INDEPENDENTLY_CHECKED"),
                "status_source": manifest.get("status_source"),
                "source_qualifications": manifest.get("provenance_notes", "No scope qualification recorded"),
                "declared_extraction_scope": manifest.get("extraction_boundaries", {}),
                "boundary": "Existing repository provenance, not a new authority or current-law verification."}
    return {"status": "LOCAL_SOURCE_AUTHORITY_UNVERIFIED", "citation_status": "NOT_ESTABLISHED",
            "boundary": "Local source bytes identified; no authoritative-origin verification supplied."}


def load_submitted_review(source: Path, extracted_text: str, review_file: Path, expected_source_sha256: str | None = None,
                          *, prepared: PreparedDocument | None = None) -> dict:
    """Reuse the scholarly annotation protocol without granting reviewer authority."""
    from scripts.laif_research_report import build_dossier, _local_extractor, _read_json, ResearchInputError, MAX_OBSERVATIONS
    try:
        review_hash = sha256_file(review_file)
        raw = _read_json(review_file)
        ids = raw.get("available_evidence_ids")
        minimum = 0 if raw.get("criteria_review") else 1
        if (not isinstance(ids, list) or not minimum <= len(ids) <= MAX_OBSERVATIONS
                or any(not isinstance(value, str) for value in ids) or len(set(ids)) != len(ids)):
            raise ResearchInputError(f"review must retain the template's unique available_evidence_ids (1-{MAX_OBSERVATIONS})")
        reusable = prepared if prepared and prepared.extractor_requested == _local_extractor(source, "auto-local") else None
        dossier = build_dossier(source, review_file=review_file, max_quotes=max(1, len(ids)), prepared=reusable)
        if expected_source_sha256 and dossier["source"]["source_sha256"] != expected_source_sha256:
            raise ResearchInputError("source changed during processing; SHA-256 differs")
        if dossier["source"]["extracted_text_sha256"] != hashlib.sha256(extracted_text.encode("utf-8")).hexdigest():
            raise ResearchInputError("review and processor extracted texts differ; use the same extractor")
        if ids != [row["evidence_id"] for row in dossier["evidence"]]:
            raise ResearchInputError("review evidence inventory differs from the source")
        findings = dossier["reviewer_findings"]
        if not findings and not dossier.get("criteria_review"):
            raise ResearchInputError("review contains no findings; do not submit an empty template")
        if any(row["method_basis_status"] != "HASH_BOUND_ANALYST_CLAIM" for row in findings):
            raise ResearchInputError("review requires current framework, Toolkit and toolchain identities")
        if sha256_file(review_file) != review_hash:
            raise ResearchInputError("review file changed during validation; resubmit a stable file")
    except (ResearchInputError, OSError) as exc:
        raise ExtractionError(f"Submitted analyst review rejected: {exc}") from exc
    return {"source_name": source.name,
            "status": "SOURCE_BOUND_SUBMISSION_NOT_INDEPENDENTLY_VERIFIED",
            "review_file_name": review_file.name, "review_file_sha256": review_hash,
            "source_sha256": dossier["source"]["source_sha256"], "method": dossier["method"],
            "evidence_manifest_sha256": dossier["evidence_manifest_sha256"],
            "evidence": dossier["evidence"], "findings": findings,
            "criteria_coverage": dossier["criteria_coverage"],
            "criteria_review": dossier.get("criteria_review"),
            "boundary": "Identity and source reference checks only. Analyst identity, independence, legal correctness and control operation are not authenticated."}


def submitted_review_sections(review: dict) -> list[str]:
    lines = ["## Submitted analyst findings", "", review["boundary"], "",
             "These are submitted claims, not automatic conclusions or source-authority verification. "
             "They do not replace any separately attributed repository assessment.", "",
             f"Review file SHA-256: {review['review_file_sha256']}",
             f"Evidence manifest SHA-256: {review['evidence_manifest_sha256']}", ""]
    by_id = {row["evidence_id"]: row for row in review["evidence"]}
    for row in review["findings"]:
        lines += [f"### {row['finding_id']} — {row['claim_type']}", "",
                  _safe_report_text(row["statement"]), "",
                  f"- Analyst (self-identified): {_safe_report_text(row['analyst_id'])}",
                  f"- Criteria: {', '.join(row['criterion_ids']) or 'not mapped'}",
                  "- Supporting passages: " + evidence_links(row["evidence_ids"], "submitted"),
                  "- Counterevidence: " + (evidence_links(row["counterevidence_ids"], "submitted") or "none nominated; not proof of absence"),
                  "- Alternatives: " + "; ".join(_safe_report_text(value) for value in row["alternative_explanations"]),
                  "- Limits: " + _safe_report_text(row["limitations"]), ""]
        for identity in dict.fromkeys(row["evidence_ids"] + row["counterevidence_ids"]):
            lines += passage(by_id[identity], identity, "submitted", source=review.get("source_name", "supplied source"), with_anchor=False)
    if review.get("criteria_review"):
        lines += ["Criterion-review protocol SHA-256: " + review["method"]["criteria_review_protocol_sha256"], ""]
        lines += criteria_review_sections(review["criteria_review"], review.get("source_name", "supplied source"))
    lines += ["### Submitted-review coverage", "", "| Criterion | Submitted claims | Review state |", "| --- | --- | --- |"]
    for row in review["criteria_coverage"]:
        lines.append(f"| {row['criterion_id']} | {', '.join(row['finding_ids']) or 'none'} | {row['status'].replace('_', ' ').lower()} |")
    lines += ["", "### Submitted-review evidence", "",
              "E001-style IDs here refer to this review's source-locked evidence inventory, not the processor's Q001 or curated trace IDs.", ""]
    for row in review["evidence"]:
        lines += passage(row, row["evidence_id"], "submitted", source=review.get("source_name", "supplied source"))
    return lines


def criteria_review_sections(review: dict, source_name: str = "supplied source") -> list[str]:
    safe = _safe_report_text
    lines = ["## Authored substantive LAIF criterion review", "", review["boundary"], "",
             "Analyst (self-identified): " + safe(review["analyst_id"]) + "; as at: " + safe(review["as_at_date"]),
             "Jurisdiction: " + safe(review["jurisdiction"]) + "; assessed role: " + safe(review["assessed_role"]),
             "Scope: " + safe(review["document_scope"]), "",
             "### Overall authored reasoning", "", safe(review["overall_reasoning"]), "",
             "Limits: " + safe(review["limitations"]), "",
             "| Criterion | Documentary determination |", "|---|---|"]
    mapped = {row["criterion_id"]: row for row in review["criteria"]}
    for row in review["coverage"]:
        item = mapped.get(row["criterion_id"])
        lines += ["| " + row["criterion_id"] + " | " + safe(item["determination"] if item else "NOT_ASSESSED") + " |"]
    for row in review["criteria"]:
        lines += ["", "### " + row["criterion_id"] + " — authored determination", "",
                  "Reader summary (automatic reading aid): " + safe(reader_summary(row["criterion_id"], row["determination"])), "",
                  "Reasoning: " + safe(row["reasoning"]), "",
                  "Framework basis: " + safe(row["framework_basis"]), "",
                  "Applicability: " + safe(row["applicability_reason"]), "",
                  "Scope and exceptions: " + safe(row["scope_and_exceptions"]), "",
                  "Alternative explanation: " + safe(row["alternative_explanation"]), "",
                  "Evidence needed to close the question: " + safe(row["closure_evidence"]), ""]
        if row.get("coupling"):
            c = row["coupling"]
            lines += ["Q1a structural pairing: " + c["q1a"] + "; Q1b enforcement strength: " + c["q1b"],
                      "Protected interest: " + safe(c["protected_interest"]),
                      "Restriction or permission: " + safe(c["restriction"]),
                      "Equivalent normative force: " + safe(c["equivalent_normative_force"]), ""]
        for evidence in row["source_excerpts"]:
            lines += passage(evidence, evidence["evidence_id"], "criteria", source=source_name)
            lines += ["Context (author supplied): " + safe(evidence["context"]), ""]
    return lines + [""]


def source_reasoning_record(provenance: dict) -> dict | None:
    """Carry existing attributed analysis into reports; never invent a review."""
    key = provenance.get("document_id")
    if not key:
        return None
    path = REPO_ROOT / "docs/verification/2026-11-07/regulatory" / f"{key}.decisions.json"
    if not path.is_file():
        return None
    from scripts.laif_verify_regulatory_ingestion import verify_decisions, verify_source
    try:
        verify_source(REPO_ROOT, key)
        verify_decisions(REPO_ROOT, key)
    except (OSError, ValueError, KeyError, IndexError) as exc:
        raise ExtractionError(f"Source-bound reasoning cannot be used: {exc}") from exc
    record = json.loads(path.read_text(encoding="utf-8"))
    manifest = json.loads((REPO_ROOT / provenance["manifest"]).read_text(encoding="utf-8"))
    evidence = json.loads((REPO_ROOT / manifest["evidence_trace"]).read_text(encoding="utf-8"))["traces"]
    if key == "eu_ai_act_amendment_2026_1744":
        evidence += json.loads((path.parent / "original_act_substantive_evidence.json").read_text(encoding="utf-8"))["traces"]
    return {"record": record, "record_path": str(path.relative_to(REPO_ROOT)),
            "record_sha256": sha256_file(path), "curated_source_evidence": evidence,
            "reader_summaries": {row["criterion_id"]: {"reader_summary": reader_summary(row["criterion_id"], row["determination"])}
                                 for row in record["criteria_findings"]},
            "reader_summary_method_sha256": reader_summary_method_sha256(),
            "reader_summary_origin": "AUTOMATIC_READING_AID_FOR_RECORDED_AUTHOR_STATUS",
            "attribution": "Existing repository author analysis; not produced by pattern matching or independently reviewed."}


def attributed_reasoning_sections(review: dict) -> list[str]:
    record = review["record"]
    lines = ["## Attributed substantive LAIF assessment", "", review["attribution"], "",
             f"Recorded review: {record['review_date']}; status: {record['review_status']}.",
             f"Assessment source: {record['assessment_path']}; SHA-256: {record['assessment_sha256']}.",
             f"Principal SHA-256: {record['framework_sha256']}; Toolkit SHA-256: {record['toolkit_sha256']}.", "",
             "| Criterion | Recorded determination | Reasoning | Source passages |", "| --- | --- | --- | --- |"]
    for row in record["criteria_findings"]:
        lines.append(f"| {row['criterion_id']} | {_safe_report_text(row['determination'].replace('_', ' ').lower())} | {_safe_report_text(row['reasoning'])} | [Read quotations](#{anchor('criterion', row['criterion_id'])}) |")
    lines += ["", "### Evidence and closing conditions", "",
              "Quotations below reproduce the retained source passages. Trace IDs link to their first full quotation in this report. Exact offsets remain in the JSON audit records.", ""]
    evidence = {row["trace_id"]: row for row in review["curated_source_evidence"]}
    shown = set()
    for row in record["criteria_findings"]:
        lines += [f'<a id="{anchor("criterion", row["criterion_id"])}"></a>', "",
                  f"#### {row['criterion_id']} — supporting source passages", "",
                  "Reader summary (automatic reading aid): " + _safe_report_text(reader_summary(row["criterion_id"], row["determination"])), "",
                  "Reasoning: " + _safe_report_text(row["reasoning"]), "",
                  "Evidence: " + evidence_links(row["trace_ids"], "trace"), "",
                  "Closing evidence: " + _safe_report_text(row["closure_evidence"]), ""]
        for identity in row["trace_ids"]:
            item = evidence[identity]
            source = item.get("source_document") or "EU AI Act — Regulation (EU) 2024/1689"
            lines += passage(item, identity, "trace", source=source, with_anchor=identity not in shown)
            shown.add(identity)
    lines += ["### Applicability cases", ""]
    for case in record["applicability_cases"]:
        lines += [f"- **{case['case_id']} — {_safe_report_text(case['assumptions'])}:** {_safe_report_text(case['determination'])} Evidence: " + evidence_links(case["trace_ids"], "trace") + "."]
    for identity, item in evidence.items():
        if identity not in shown:
            lines += passage(item, identity, "trace", source=item.get("source_document", "EU AI Act — Regulation (EU) 2024/1689"))
    return lines + ["", "These hypothetical cases do not establish actual institutional conduct. Detailed qualifications and alternatives remain in the attributed assessment and decision record.", ""]


def _safe_report_text(value: str) -> str:
    return re.sub(r"([\\`*_{}\[\]()#!|])", r"\\\1", html.escape(value, quote=False).replace("\r", " ").replace("\n", " "))


def source_review_sections(assessment: dict) -> list[str]:
    observations = assessment.get("source_control_observations", [])
    lines = ["## Source-backed control observations", "",
             "These exact extracted passages identify potential mechanisms. They do not establish complete LAIF satisfaction, present applicability or operational effectiveness.", ""]
    for row in observations:
        lines += [f"### {row['control_id']} — {row['name']}", ""]
        lines += passage(row, row["control_id"], "source", display=True)
        lines += [f"Language signal: {row.get('language_signal', 'not classified')}. {row['scope_limit']}", ""]
    if not observations:
        lines += ["No mechanism witness met these retrieval rules. This is not evidence of absent protection.", ""]
    coverage = assessment.get("source_scan_coverage", {})
    if coverage:
        lines += ["## Retrieval coverage and source format", "",
                  f"Scanned {coverage['sentence_candidates']} sentence candidates; retained {len(observations)} witnesses with a per-type limit of {coverage['selection_limit_per_type']}. "
                  f"{coverage['oversized_candidates_requiring_review']} oversized candidates require separate review. "
                  "All retained witnesses are quoted above; exact offsets remain in the analyst bundle.",
                  coverage["boundary"], "",
                  f"Structured framework/questionnaire rows: {coverage['structured_rows_found']} found; {coverage['structured_rows_retained']} retained. "
                  "Provided/not-provided choices are template fields, not observed supplier responses.", ""]
    if assessment.get("source_evidence_requests"):
        lines += ["### Structured source rows — responses and implementation not assessed", "",
                  "Read each row with its column headings and source context. Evidence requests and framework practices do not establish completed or failed institutional controls.", ""]
        for row in assessment["source_evidence_requests"]:
            lines += passage(row, row["request_id"], "request")
            if row.get("column_context"):
                lines += ["  Column headings: " + _safe_report_text(row["column_context"]["exact_quote"]), ""]
    from laif_spec import ASSESSMENT_CRITERIA
    mapping = {"A.1": ("public_disclosure", "challenge_route"), "A.2": ("performance_evidence",),
               "A.3": ("deployment_gate", "human_override", "incident_response"),
               "A.4": ("performance_evidence",), "Q1": ("protection_floor", "challenge_route", "deployment_gate"),
               "Q2": ("protection_floor",), "Q3": ("human_override", "change_control"),
               "G.1": ("accountability", "challenge_route")}
    lines += ["## LAIF reasoning and outstanding evidence", "",
              "Each row is an evidence-linked review question. The processor has not made a substantive Coherence Test determination. Performance testing is not by itself confidence calibration.", "",
              "| Criterion | Candidate evidence | Required reasoning |", "| --- | --- | --- |"]
    for key, criterion in ASSESSMENT_CRITERIA.items():
        refs = [row["control_id"] for row in observations if row["control_type"] in mapping[key]]
        lines.append(f"| {key} — {criterion['name']} | {evidence_links(refs, 'source') or 'Not located by these rules'} | {criterion['question']} |")
    return lines + ["", "Determine scope, role, jurisdiction, dates and incorporated protections before resolving these questions. Review existing evidence before recommending any new control.", ""]


def _assessment_source_text(assessment: dict, quote_bank: list[dict]) -> str:
    """Reconstruct enough of the source for text-level gap-rule conditions.

    The register is built from the assessment result, which carries located
    signal quotes and the quote bank rather than the whole document. Both are
    verbatim substrings of the source, so their concatenation is a faithful (if
    partial) sample for presence tests — and never introduces text the document
    does not contain.
    """
    parts = []
    for rows in (assessment.get("signal_locations", {}) or {}).values():
        for row in rows:
            parts.append(str(row.get("quote", "")))
    for construct in (assessment.get("functional_alignment", {}) or {}).values():
        parts.extend(str(x) for x in (construct.get("evidence") or []))
    parts.extend(str(q.get("exact_quote", "")) for q in (quote_bank or []))
    # Deliberately excludes strengths and any other rubric label: those carry
    # the detector's own vocabulary ("review / monitoring mechanisms") and would
    # satisfy a presence test the source document does not.
    return "\n".join(parts)


def build_governance_gap_register(assessment: dict, quote_bank: list[dict]) -> list[dict]:
    """Detect gaps the document actually has.

    A gap is emitted only where the document creates an expectation (a fired
    rubric signal) that the corresponding control does not close (a missed
    signal). Each gap carries the quote and location of the signal that created
    the expectation, so the register differs between documents and every entry
    is traceable to the source text.
    """
    scores = {k: assessment.get(k) for k in ("structural_score", "terminology_score", "conceptual_proximity_score", "auditability_score", "enforceability_score", "overall_readiness_score")}
    doc_type = assessment.get("document_type", "unknown_governance_document")
    sector = assessment.get("sector_profile") or assessment.get("sector_used")
    fired, missed = _signal_sets(assessment)
    source_text = _assessment_source_text(assessment, quote_bank)
    fallback_quote_ids = [q["quote_id"] for q in quote_bank[:3]]

    # Operative commitment density — value language is cheap to write; machinery
    # is not. A document that fires value signals but almost no operative ones
    # cannot generate many gaps (a rule needs an expectation to leave unclosed),
    # so a short register would otherwise imply near-completeness. Detect and
    # report that condition explicitly instead.
    _OPERATIVE_DIMS = ("structural", "auditability", "enforceability")
    op_fired = sum(len(fired.get(d, ())) for d in _OPERATIVE_DIMS)
    op_total = op_fired + sum(len(missed.get(d, ())) for d in _OPERATIVE_DIMS)
    op_density = (op_fired / op_total) if op_total else 0.0
    value_fired = len(fired.get("conceptual", ()))

    gaps: list[dict] = []
    if not assessment.get("english_language_readable", True):
        gaps.append({
            "gap_id": "GAP-001",
            "gap_title": "Document is not in a language this assessment can read",
            "severity": "high",
            "gap_type": "language_not_covered",
            "document_type": doc_type,
            "sector_profile": sector,
            "document_profile_key": document_profile_key(assessment),
            "detected_from": {
                "expectation_signal": "governance document submitted for assessment",
                "missing_control_signal": (
                    f"English function-word ratio "
                    f"{assessment.get('english_function_word_ratio')} — the engine's "
                    f"detection patterns are English-only"),
            },
            "source_evidence_quote": "",
            "source_evidence_location": "",
            "source_evidence_quote_ids": fallback_quote_ids,
            "related_scores": scores,
            "related_governance_repair_fields": ["governance_force"],
            "operational_meaning": (assessment.get("language_coverage_note") or ""),
            "failure_mode": ("A near-zero score produced by a language limit is read as "
                             "a finding about the document's governance."),
            "affected_stakeholders": ["assurance reviewers", "the document's owner"],
            "required_control_ids": ["CTRL-001"],
            "control_artifact": ("A certified translation assessed in its place, or an "
                                 "assessment instrument built for this language."),
            "control_trigger": "Before any reliance is placed on this assessment.",
            "control_threshold": ("No score, gap, or verdict from this run is cited for "
                                  "this document."),
            "reviewer_note": ("Discard the scores below. They measure what this engine "
                              "could read, which is nothing."),
        })
        for quote in quote_bank:
            quote["linked_gap_ids"] = [gaps[0]["gap_id"]]
        return gaps
    if assessment.get("vocabulary_enumeration_risk") == "HIGH":
        gaps.append({
            "gap_id": "GAP-001",
            "gap_title": "Governance vocabulary is listed rather than made operative",
            "severity": "high",
            "gap_type": "vocabulary_without_operative_effect",
            "document_type": doc_type,
            "sector_profile": sector,
            "document_profile_key": document_profile_key(assessment),
            "detected_from": {
                "expectation_signal": (
                    f"governance vocabulary present across "
                    f"{sum(len(v) for v in fired.values())} signals"),
                "missing_control_signal": (
                    f"{int((assessment.get('vocabulary_enumeration_ratio') or 0) * 100)}% "
                    f"of substantive sentences bind none of it to an actor or action"),
            },
            "source_evidence_quote": (assessment.get("vocabulary_enumeration_examples") or [""])[0],
            "source_evidence_location": "",
            "source_evidence_quote_ids": fallback_quote_ids,
            "related_scores": scores,
            "related_governance_repair_fields": ["governance_force", "operational_closure"],
            "operational_meaning": (assessment.get("vocabulary_enumeration_reason") or ""),
            "failure_mode": ("Signals fired by governance vocabulary are mistaken for "
                             "governance that operates."),
            "affected_stakeholders": assessment.get("sector_relevant_interests", [])[:3]
                                     or ["affected people", "assurance reviewers"],
            "required_control_ids": ["CTRL-001"],
            "control_artifact": ("A rewrite in operative form: for each named control, "
                                 "who must do it, when, evidenced how, and what happens "
                                 "if they do not."),
            "control_trigger": "Before this document is accepted as assurance for any decision.",
            "control_threshold": ("No signal in this document is treated as assurance until "
                                  "the sentence carrying it binds a named actor to an action."),
            "reviewer_note": ("Ask the author which sentence creates the duty. If none does, "
                              "assess the procedure or standard that is meant to."),
        })
    if op_total and op_density <= 0.15 and value_fired >= 2:
        gaps.append({
            "gap_id": "GAP-001",
            "gap_title": "Declaratory document — states values without operative commitments",
            "severity": "high",
            "gap_type": "declaratory_without_operative_commitment",
            "document_type": doc_type,
            "sector_profile": sector,
            "document_profile_key": document_profile_key(assessment),
            "detected_from": {
                "expectation_signal": f"conceptual: {value_fired} value signal(s) present",
                "missing_control_signal": (f"operative machinery: {op_fired} of {op_total} "
                                           f"structural/auditability/enforceability signals present"),
            },
            "source_evidence_quote": "",
            "source_evidence_location": "",
            "source_evidence_quote_ids": fallback_quote_ids,
            "related_scores": scores,
            "related_governance_repair_fields": ["governance_force", "operational_closure"],
            "operational_meaning": (
                f"The document uses the vocabulary of responsible governance "
                f"({value_fired} value themes detected) but carries almost none of the "
                f"machinery that would make those values operate: only {op_fired} of "
                f"{op_total} structural, auditability, and enforceability signals are "
                f"present. Because it creates few obligations, few specific gaps can be "
                f"detected — the shortness of the register below reflects the document's "
                f"thinness, not its completeness. Relying on it as assurance would mean "
                f"relying on stated intent alone."),
            "failure_mode": "Assurance is inferred from value language that commits the author to nothing testable.",
            "affected_stakeholders": assessment.get("sector_relevant_interests", [])[:3] or ["affected people", "assurance reviewers"],
            "required_control_ids": ["CTRL-001"],
            "control_artifact": "A statement of operative commitments: who must do what, by when, evidenced how, with what consequence for failure.",
            "control_trigger": "Before this document is accepted as assurance for any decision.",
            "control_threshold": "Do not treat this document as assurance evidence until operative commitments exist.",
            "reviewer_note": "Ask the author for the operating procedure, contract schedule, or control record this document refers to; assess that instead.",
        })

    for rule in GAP_RULES:
        if rule.get("sector") and rule["sector"] != sector:
            continue
        p_dim, p_label = rule["present"]
        absent_pairs = rule["absent"]
        # A rule may name one missing control or several. Several means ALL of
        # them must be missing: if the document closes the expectation through
        # any one of the named routes, there is no gap to report.
        if isinstance(absent_pairs[0], str):
            absent_pairs = (absent_pairs,)
        if p_label not in fired.get(p_dim, set()):
            continue
        # A rule may require the source text itself to carry the language its
        # expectation rests on, where the rubric signal is broad enough to fire
        # on the same word used in another sense.
        required_text = rule.get("present_text")
        if required_text and not re.search(required_text, source_text or "", re.IGNORECASE):
            continue
        if any(lbl not in missed.get(dim, set()) for dim, lbl in absent_pairs):
            continue
        a_dim, a_label = absent_pairs[0]

        idx = len(gaps) + 1
        gap_id = f"GAP-{idx:03d}"
        evidence = _evidence_for_signal(assessment, p_dim, p_label)
        # Prefer the quote bank entry matching this gap's evidence, else the
        # engine-located quote, else fall back to the shared bank.
        matched_ids = [q["quote_id"] for q in quote_bank
                       if evidence.get("quote") and
                       q.get("exact_quote", "")[:40] in evidence["quote"]]
        gaps.append({
            "gap_id": gap_id,
            "gap_title": document_specific_gap_title(rule["gap_type"], rule["title"], assessment),
            "severity": rule["severity"],
            "gap_type": rule["gap_type"],
            "document_type": doc_type,
            "sector_profile": sector,
            "document_profile_key": document_profile_key(assessment),
            "detected_from": {
                "expectation_signal": f"{p_dim}: {p_label}",
                "missing_control_signal": "; ".join(f"{dim}: {lbl}" for dim, lbl in absent_pairs),
            },
            "source_evidence_quote": evidence.get("quote", ""),
            "source_evidence_location": evidence.get("location", ""),
            "source_evidence_quote_ids": matched_ids or fallback_quote_ids,
            "related_scores": scores,
            "related_governance_repair_fields": ["operational_closure", "evidence_sufficiency", "governance_force"],
            "operational_meaning": rule["meaning"],
            "failure_mode": rule["title"],
            "affected_stakeholders": assessment.get("sector_relevant_interests", [])[:3] or ["affected people", "operators", "assurance reviewers"],
            "required_control_ids": [f"CTRL-{idx:03d}"],
            "control_artifact": rule["control_artifact"],
            "control_trigger": rule["control_trigger"],
            "control_threshold": rule["control_threshold"],
            "reviewer_note": "Confirm whether implementation artifacts outside this source document already close this gap.",
        })

    # No rule fired. Two very different situations share that outcome, and the
    # reader must be able to tell them apart:
    #   • the document carries the machinery and leaves nothing unclosed, or
    #   • the document is too thin to create expectations in the first place,
    #     so there is nothing for a rule to find unclosed.
    # Silence would read as the former. Detect and state the latter.
    if not gaps:
        overall = assessment.get("overall_readiness_score", 0) or 0
        # Thinness is a property of how much the document commits to, not of
        # its alignment verdict: a document can express every construct in its
        # own vocabulary (PARTIALLY/FUNCTIONALLY ALIGNED) and still be a
        # two-paragraph statement of intent, and a document can be dense with
        # operative machinery yet decline LAIF's vocabulary entirely. Only
        # operative-signal density and structural position can tell them apart.
        thin = (op_total == 0) or op_density < 0.5 or overall < 40
        if thin:
            gaps.append({
                "gap_id": "GAP-001",
                "gap_title": "Insufficient operative content to assess control closure",
                "severity": "high",
                "gap_type": "insufficient_operative_content",
                "document_type": doc_type,
                "sector_profile": sector,
                "document_profile_key": document_profile_key(assessment),
                "detected_from": {
                    "expectation_signal": f"operative machinery: {op_fired} of {op_total} signals present",
                    "missing_control_signal": "no rule could fire because no closable expectation was detected",
                },
                "source_evidence_quote": "",
                "source_evidence_location": "",
                "source_evidence_quote_ids": fallback_quote_ids,
                "related_scores": scores,
                "related_governance_repair_fields": ["governance_force", "operational_closure"],
                "operational_meaning": (
                    f"The assessed text creates too few operative expectations for gap "
                    f"detection to be meaningful: only {op_fired} of {op_total} "
                    f"structural, auditability, and enforceability signals are present, "
                    f"and structural position is {overall}/100. An empty gap register "
                    f"here means the document does not commit to enough to be tested — "
                    f"not that its controls are complete. If this is an extract, assess "
                    f"the full instrument; if it is the whole document, it cannot carry "
                    f"assurance weight on its own."),
                "failure_mode": "An absent finding is mistaken for a clean finding.",
                "affected_stakeholders": assessment.get("sector_relevant_interests", [])[:3] or ["affected people", "assurance reviewers"],
                "required_control_ids": ["CTRL-001"],
                "control_artifact": "The operative instrument this document refers to — procedure, contract schedule, standard, or register — assessed in its place.",
                "control_trigger": "Before this document is relied on as assurance for any decision.",
                "control_threshold": "Do not record this document as assurance evidence until an operative instrument is assessed.",
                "reviewer_note": "Confirm whether a fuller version or a downstream operating procedure exists; assess that instead.",
            })

    observations = assessment.get("source_control_observations", [])
    gate_found = any(row["control_type"] == "deployment_gate" for row in observations)
    if gate_found:
        gaps = [g for g in gaps if g["gap_type"] != "risk_without_closure_gate"]
    for gap in gaps:
        gap["review_status"] = "UNVERIFIED_REVIEW_QUESTION"
        gap["gap_title"] = "Review " + control_name_for_gap(gap)
        gap["operational_meaning"] = (
            "The heuristic did not establish the adequacy of this control. "
            "Check the complete source, incorporated instruments and implementation evidence for: "
            + gap.get("control_artifact", "the relevant control") +
            " A non-match does not establish absence or institutional failure.")
        gap["failure_mode"] = "Potential risk if source review confirms inadequate " + gap["gap_type"].replace("_", " ")
        # Do not attach unrelated Q001-Q003 as if they supported an absence claim.
        gap["source_evidence_quote_ids"] = [q["quote_id"] for q in quote_bank
            if gap.get("source_evidence_quote") and q.get("exact_quote", "") in gap["source_evidence_quote"]]
        related = {"obligation_without_owner": ("accountability",),
                   "risk_without_closure_gate": ("deployment_gate",),
                   "incident_reporting_without_redress": ("challenge_route",),
                   "policy_without_enforcement_consequence": ("incident_response",),
                   "lifecycle_without_change_control": ("change_control",)}.get(gap["gap_type"], ())
        gap["counterevidence_control_ids"] = [row["control_id"] for row in observations if row["control_type"] in related]
    for quote in quote_bank:
        quote["linked_gap_ids"] = [gap["gap_id"] for gap in gaps if quote["quote_id"] in gap["source_evidence_quote_ids"]]
    return gaps


def build_failure_pathways(gaps: list[dict], quote_bank: list[dict]) -> list[dict]:
    """One pathway per detected gap, written from that gap's own evidence.

    Steps name the expectation the document actually creates, the control it
    actually lacks, and the consequence specific to that combination — so two
    pathways are never interchangeable.
    """
    pathways: list[dict] = []
    for idx, gap in enumerate(gaps[:5], 1):
        ctrl = gap.get("required_control_ids", [f"CTRL-{idx:03d}"])[0]
        quote = (gap.get("source_evidence_quote") or "").strip()
        where = gap.get("source_evidence_location") or "the document"
        signal = (gap.get("detected_from", {}) or {}).get("expectation_signal", "")
        signal_name = signal.split(":", 1)[-1].strip() if ":" in signal else signal.strip()
        expectation = (
            f"The document raises **{signal_name}** at “{where}”" if signal_name
            else f"The document creates an expectation at “{where}”")
        expectation += f": “{quote}”" if quote else "."
        pathways.append({
            "pathway_id": f"PATH-{idx:03d}",
            "title": f"{gap['gap_title']} — failure pathway",
            "severity": gap.get("severity", "medium"),
            "scenario_status": "HYPOTHETICAL_NOT_OBSERVED",
            "steps": [
                "Hypothesis for review, not an observed failure.",
                expectation,
                gap.get("operational_meaning", ""),
                (f"The institution cites this expectation as assurance, but the "
                 f"closing control — {gap.get('control_artifact', 'a documented control')[0].lower()}"
                 f"{gap.get('control_artifact', 'a documented control')[1:].rstrip('.')} — "
                 f"would be inadequate if source and implementation review confirm it is absent or stale."),
                "If a decision proceeds without the applicable control, the resulting harm may be harder to prevent or correct.",
                "Test this scenario against the control already specified and the actual decision records.",
            ],
            "source_evidence_quote": quote,
            "source_evidence_location": where,
            "source_evidence_quote_ids": gap.get("source_evidence_quote_ids", []),
            "triggering_gap_ids": [gap["gap_id"]],
            "likely_institutional_failure": gap.get("failure_mode", "Paper compliance without live operational control."),
            "consequence": "Potential consequence only; source and implementation review required.",
            "required_controls": [ctrl],
            "detection_signal": f"Absence or staleness of: {gap.get('control_artifact', 'the closing control')}",
            "escalation_gate": gap.get("control_threshold", "Pause reliance until the required artifact and accountable owner are confirmed."),
        })
    return pathways


_CONTROL_OWNER_BY_GAP = {
    "obligation_without_owner": "The role named in the accountability register for this duty (create the register if none exists).",
    "evidence_presence_without_sufficiency": "The assurance reviewer who accepts or rejects evidence submitted under this document.",
    "monitoring_without_threshold": "The operational owner of the monitored system, with escalation to the accountable executive.",
    "policy_without_enforcement_consequence": "The policy owner, jointly with whoever can suspend use of the system.",
    "risk_without_closure_gate": "The authority empowered to withhold deployment approval.",
    "incident_reporting_without_redress": "The complaints or appeals owner, with authority to reverse a decision.",
    "lifecycle_without_change_control": "The change-control authority for the system, typically its technical design authority.",
    "safety_case_without_live_review": "The named Clinical Safety Officer.",
    "vocabulary_without_operative_effect": "The document's author, with the accountable owner who would have to discharge the duties it names.",
    "obligations_without_precedence_rule": "The authority that approves amendments to this document.",
    "supplier_duty_without_deployer_acceptance": "The contract or procurement owner accepting the supplier assurance.",
}


def _control_owner_for_gap(gap: dict) -> str:
    return _CONTROL_OWNER_BY_GAP.get(
        gap.get("gap_type", ""),
        "Named accountable owner for the controlled decision pathway.")


def build_control_recommendations(gaps: list[dict], pathways: list[dict], quote_bank: list[dict]) -> list[dict]:
    controls: list[dict] = []
    path_by_gap = {gap_id: p["pathway_id"] for p in pathways for gap_id in p.get("triggering_gap_ids", [])}
    for idx, gap in enumerate(gaps, 1):
        control_id = gap.get("required_control_ids", [f"CTRL-{idx:03d}"])[0]
        controls.append({
            "control_id": control_id,
            "control_name": control_name_for_gap(gap),
            "priority": "immediate" if gap.get("severity") == "high" else "near_term",
            "risk_addressed": gap.get("failure_mode"),
            "recommendation_status": "CONDITIONAL_ON_REVIEW",
            "source_requirement": False,
            "source_evidence_quote_ids": gap.get("source_evidence_quote_ids", []),
            "linked_gap_ids": [gap["gap_id"]],
            "linked_failure_pathways": [path_by_gap.get(gap["gap_id"])] if path_by_gap.get(gap["gap_id"]) else [],
            "owner": _control_owner_for_gap(gap),
            "required_artifact": gap.get("control_artifact", "Signed control record linking source requirement, local procedure, evidence file, threshold, reviewer, and decision outcome."),
            "minimum_evidence": "Current owner sign-off, implementation artifact, threshold log, review cadence record, and exception/escalation register.",
            "implementation_steps": [
                (f"Locate the expectation this closes: {gap.get('source_evidence_location') or 'see linked evidence'}"
                 + (f" — “{gap.get('source_evidence_quote')}”" if gap.get("source_evidence_quote") else "")),
                f"Locate and evaluate the existing artefact first; propose a change only if inadequate: {gap.get('control_artifact', 'a signed control record')}",
                f"Set the trigger: {gap.get('control_trigger', 'deployment or material change')}",
                f"Set the stop condition: {gap.get('control_threshold', 'no reliance without current evidence')}",
                "Assign a named owner and an independent reviewer, and record outcomes in an auditable register.",
            ],
            "trigger": gap.get("control_trigger", "New deployment, material change, incident, or scheduled assurance review."),
            "threshold": gap.get("control_threshold", "No continued reliance when required evidence is absent, stale, or unapproved."),
            "cadence": "Use the applicable source requirement; determine any additional cadence through documented risk review.",
            "decision_consequence": "Confirm applicable authority and requirements before recommending a pause or other intervention.",
            "residual_risk_if_not_implemented": "The institution may rely on governance language that does not control real-world decisions or harms.",
            "suggested_template_row": f"{control_id} | owner | artifact | trigger | threshold | cadence | decision consequence | quote IDs {', '.join(gap.get('source_evidence_quote_ids', []))}",
        })
    return controls


# Document-level signal detection saturates: past a certain length every
# operative signal fires somewhere in the text, so no gap rule can fire. That
# is a limit of the method, and stating it is the difference between a clean
# finding and an unearned one.
SATURATION_LENGTH_CHARS = 20000


def empty_register_meaning(assessment: dict) -> str:
    """What an empty gap register means for THIS document."""
    # Gap rules test whether a signal is present ANYWHERE in the document. In a
    # short instrument that is a fair proxy for whether the expectation is
    # closed. In a long one it is not: a control in section 40 does not close an
    # obligation in section 3, but both fire the same document-level signals. An
    # empty register on a long document therefore means the method stopped
    # discriminating, not that the document is complete.
    length = assessment.get("assessed_character_count") or 0
    if length >= SATURATION_LENGTH_CHARS:
        return (
            "No unclosed expectation was detected — but this document is long enough "
            "that every operative signal is present somewhere in it, which is the "
            "point at which document-level gap detection stops discriminating. It "
            "cannot show whether the control that appears in one section governs the "
            "obligation stated in another. For an instrument of this size, assess it "
            "section by section rather than reading an empty register as a clean one.")
    return (
        "No unclosed expectation was detected by the current rules. This does not establish that every expectation this "
        "document creates has a corresponding control. This "
        "is a finding about the text, not a certificate of implementation — the "
        "controls still have to exist and operate in practice.")


def _md_list(items: list[str], empty: str = "Reviewer confirmation required.") -> str:
    return "\n".join(f"- {item}" for item in items) if items else f"- {empty}"


def build_institutional_report(processing: dict, extraction: dict, assessment: dict, quote_bank: list[dict], gaps: list[dict], pathways: list[dict], controls: list[dict], verification_required_evidence: list[dict] | None = None, extraction_quality_profile: dict | None = None) -> str:
    mode = assessment.get("assessment_mode")
    doc_type = assessment.get("document_type", "unknown_governance_document")
    source_type_check = (
        "Compare this suggestion with the document's own title, issuing authority and adoption record. "
        "A policy that mentions procurement is not necessarily a procurement form or a contract."
        if doc_type == "procurement_assessment_form" else
        "Compare this suggestion with the document's own title, issuing authority and adoption record."
    )
    lines = [
        f"# Institutional Governance Assessment — {assessment.get('document_name') or processing.get('original_file_name')}", "",
        "**Report date:** " + str(processing.get("processed_at_utc", "not recorded"))[:10],
        "Generated by `python3 scripts/laif_process_document.py`.", "",
        "*For: the governance, assurance, procurement, or clinical owner deciding "
        "whether this document can be relied on. Read this file first; the "
        "technical appendix carries raw rubric diagnostics and evidence traces. "
        "This is a diagnostic of the document as written — not a legal "
        "determination, and not proof of what an organisation actually does.*", "",
        "## Executive finding", "",
    ]
    criterion_review = (assessment.get("submitted_review") or {}).get("criteria_review")
    if mode == "external_framework" and criterion_review:
        lines += [_safe_report_text(criterion_review["overall_reasoning"]), "",
                  "Author-supplied documentary assessment: " + str(len(criterion_review["criteria"])) + " of 8 criteria addressed. "
                  "Source references were checked; applicability, reasoning and control operation are not independently verified. "
                  "Addressing every criterion does not establish an Integrity Layer or Coherence Test pass."]
    elif mode == "external_framework" and "source_control_observations" in assessment:
        rows = assessment["source_control_observations"]
        lines.append(f"The source contains {len(rows)} candidate control passages across {len({r['control_type'] for r in rows})} mechanism categories. "
                     "These provide a starting point for LAIF review; they do not settle scope, equivalent enforceability, consistency or justified irreversibility. "
                     f"{len(gaps)} heuristic review questions remain. Heuristic document-type suggestion: `{doc_type}`; confirm the supplied source's actual form. Full source-based assessment and deployment evidence are required for a substantive determination.")
    elif mode == "external_framework":
        lines.append(executive_thesis(assessment, gaps, controls))
    else:
        lines.append(native_executive_thesis(assessment, gaps, controls))
    if assessment.get("automatic_criteria"):
        from scripts.laif_auto_criteria import markdown as automatic_markdown
        lines += ["", *automatic_markdown(assessment["automatic_criteria"])]
    if "source_provenance" in assessment:
        provenance = assessment["source_provenance"]
        lines += ["", "## Source provenance", "",
                  f"- Status: {provenance['status']}",
                  f"- Existing verification: {provenance.get('verification_status', 'not supplied')}",
                  f"- Citation status: {provenance['citation_status']}",
                  f"- Manifest: {provenance.get('manifest', 'none')}",
                  f"- Recorded origin: {provenance.get('authority_url') or 'not supplied'}",
                  f"- Original PDF SHA-256: {provenance.get('pdf_sha256') or 'not supplied'}",
                  "- " + provenance["boundary"],
                  "- Recorded version: " + _safe_report_text(str(provenance.get("version_identifier", "not recorded"))),
                  "- Recorded instrument status: " + _safe_report_text(str(provenance.get("instrument_status", "not independently checked"))),
                  "- Instrument-status source: " + _safe_report_text(str(provenance.get("status_source") or "not supplied")),
                  "- Source qualifications: " + _safe_report_text(str(provenance.get("source_qualifications", "not supplied"))), ""]
    if assessment.get("attributed_reasoning"):
        lines += attributed_reasoning_sections(assessment["attributed_reasoning"])
    if assessment.get("submitted_review"):
        lines += submitted_review_sections(assessment["submitted_review"])
    if "source_control_observations" in assessment:
        lines += source_review_sections(assessment)
    if not assessment.get("english_language_readable", True):
        lines += ["", "## Language coverage limit", "",
                  f"- {assessment.get('language_coverage_note')}",
                  "- Every score, verdict, and gap in this report is an artefact of that "
                  "limit. None of it is a finding about the document."]
    lines += ["", "## Document identity and document type", "", f"- **Original file:** {processing.get('original_file_name')}", f"- **Heuristic document type (review required):** {doc_type}", f"- **Source check:** {source_type_check}", f"- **Assessment mode:** {mode}", f"- **Sector profile:** {assessment.get('sector_profile_label', assessment.get('sector_profile'))}"
        + (f" (auto-detected from: {processing.get('sector_basis')}; override with --sector)"
           if processing.get("sector_basis") else ""), f"- **Source SHA-256:** {processing.get('source_sha256')}", "", "## Recommended use / not sufficient for", "", f"- **Recommended use:** {assessment.get('recommended_use') or 'source framework review, procurement/legal/clinical/public-sector assurance scoping, control mapping, and remediation planning.'}", f"- **Limits:** {assessment.get('not_sufficient_for') or 'standalone proof of implementation, legal validity, external certification, supplier acceptance, clinical safety approval, or LAIF-native certification unless separately evidenced.'}", "- **In every case:** this is a reading of the document, not of the organisation. It cannot show whether the controls it describes are in place, current, or working.", "", "## Governance force still to establish", "", "- The document-type suggestion does not establish legal, contractual or institutional force. Check the actual instrument, issuer, adoption, applicable terms, date and remedies before relying on any obligation.", "- Wording about risk, oversight, evidence, review, incidents or accountability suggests targeted evidence requests. Test whether any applicable requirement is operationally closed.", "", ""]
    if not assessment.get("attributed_reasoning") and not criterion_review:
        lines += ["", "## Integrity Layer requirement signals", "",
                  "All four properties are listed. A matched phrase is not a substantive pass; a non-match is not proof of absence. Assess what the instrument requires separately from actual system behaviour. Calibration applies under LAIF section 2.5.", "",
                  "| Property | Source section | Detector observation |", "| --- | --- | --- |"]
        for item in assessment.get("integrity_requirement_diagnostics", []):
            lines.append(f"| {item['property']} | {item['source_section']} | {item['signal_status']} |")
        lines += ["", "Substantive Coherence Test determination: source-based review required. Scores, terminology and gap registers do not provide that determination.", ""]
    lines += ["", "## Key quoted evidence", ""]
    primary_quote_eligible = True if extraction_quality_profile is None else bool(extraction_quality_profile.get("primary_quote_eligible"))
    primary_quotes = _gate_passing_primary_quotes(quote_bank) if primary_quote_eligible else []
    if primary_quote_eligible:
        for q in primary_quotes:
            role = q.get("passage_role", "document_text").replace("_", " ")
            lines += [f"### {q['quote_id']} — {q['signal_category']} ({role})", ""]
            lines += passage(q, q["quote_id"], "quote", source=processing.get("original_file_name", "supplied source"), display=True)
    quoted_ids = {row["quote_id"] for row in primary_quotes}
    verification_required_evidence = verification_required_evidence or []
    if not primary_quotes:
        if not primary_quote_eligible:
            lines.append("- No high-confidence complete primary quotes are presented because source text extraction quality is limited or poor. Evidence-bearing extracted passages are retained below as source-verification-required evidence and in the analyst bundle.")
        elif verification_required_evidence:
            lines.append("- No high-confidence complete primary quotes were extracted. Evidence-bearing extracted passages are retained below as source-verification-required evidence and in the analyst bundle.")
        else:
            lines.append("- No high-confidence complete primary quotes were extracted; use the technical appendix and source text review before relying on quote-grade evidence.")
    lines += ["", "## Extracted evidence requiring source verification", ""]
    if verification_required_evidence:
        for evidence in verification_required_evidence[:6]:
            text = evidence.get("display_quote") or evidence.get("exact_quote") or ""
            lines += [
                f"- **{evidence.get('evidence_id')} — Source verification required:**",
                f"  - Extracted text: “{text}”",
                f"  - Issue: {evidence.get('extraction_issue_reason')}",
                f"  - Likely governance signal: {evidence.get('likely_governance_signal')}",
                f"  - Reviewer instruction: {evidence.get('reviewer_instruction')}",
            ]
    else:
        lines.append("- No extraction-impaired governance evidence required source-verification tiering.")
    if extraction_quality_profile and extraction_quality_profile.get("source_text_reliability_warning"):
        lines += ["", f"**Extraction quality note:** {extraction_quality_profile.get('source_text_reliability_warning')}"]
    if assessment.get("vocabulary_enumeration_risk") == "HIGH":
        lines += ["", "## Governance vocabulary without operative effect", "",
                  (assessment.get("vocabulary_enumeration_reason") or ""),
                  "",
                  ("The sentences below name governance machinery without binding it "
                   "to anyone. Read every other finding in this report in that light: "
                   "signals fired by these sentences record what the document says "
                   "about governance, not what it requires of anyone."), ""]
        for example in assessment.get("vocabulary_enumeration_examples", []):
            repaired, _was, _why = normalize_quote_for_display(example)
            damaged, _reason = unresolved_split_word_damage(repaired)
            if not damaged:
                lines.append(f"- \u201c{repaired.strip()}\u201d")
        lines.append("")
    contradictions = assessment.get("contradictions") or []
    if contradictions:
        lines += ["", "## Self-contradictions in the document", "",
                  ("Each entry below is a protection the document states and then "
                   "negates elsewhere in its own text. Until these are resolved the "
                   "document cannot be relied on for the protection it names — this "
                   "is a defect in the drafting, not a missing control."), ""]
        for idx, entry in enumerate(contradictions, 1):
            subject = entry[0] if isinstance(entry, (list, tuple)) and entry else str(entry)
            description = entry[1] if isinstance(entry, (list, tuple)) and len(entry) > 1 else ""
            context = entry[2] if isinstance(entry, (list, tuple)) and len(entry) > 2 else ""
            repaired, _was, _why = normalize_quote_for_display(context)
            damaged, _reason = unresolved_split_word_damage(repaired)
            lines.append(f"- **CONTRA-{idx:03d} — {subject}:** {description}."
                         + (f" Text: \u201c{repaired.strip()}\u201d" if context and not damaged
                            else " Source text withheld: extraction damage; verify in the source."))
        lines.append("")
    lines += ["", "## Positive wording detected in supplied document", "", "These are wording and structure signals, not proof that a control is adopted, binding or operating.", "", _md_list(assessment.get("strengths", [])[:8], "No positive wording signal detected by these rules."), "", "## Control questions requiring review", ""]
    lines.append(_md_list(
        [g["gap_title"] + f" ({g['gap_id']})" for g in gaps[:8]],
        empty_register_meaning(assessment)))
    lines += ["", "## Hidden failure pathways", ""]
    lines += ([("Failure pathway scenarios below are hypotheses to test against existing controls; they are not observed failures.")] if pathways else
              [("No failure pathway was generated. This does not establish that every expectation is "
                "closed or that no paperwork-compliance "
                "route exists. Operational failure also remains "
                "possible through non-implementation, which this assessment cannot see.")])
    lines += [""]
    for pth in pathways:
        lines.append(f"### {pth['pathway_id']} — {pth['title']}")
        lines.append("")
        lines.append(_md_list(pth.get("steps", [])))
        lines.append(f"- **Escalation gate:** {pth.get('escalation_gate')}")
        lines.append("")
    lines += ["## Operational gap analysis", ""]
    if gaps:
        for gap in gaps:
            lines.append(f"- **{gap['gap_id']} ({gap['severity']}):** {gap['operational_meaning']} Evidence: {(evidence_links([identity for identity in gap.get('source_evidence_quote_ids', []) if identity in quoted_ids], 'quote') or 'No linked primary quotation; review technical evidence') if primary_quote_eligible else 'Primary quotation unavailable; see verification-required evidence'}. Related source mechanisms: {evidence_links(gap.get('counterevidence_control_ids', []), 'source') or 'not located by these rules'}.")
    else:
        lines.append("- No additional question was generated by these rules. Review clause-level coverage and applicability before examining implementation; an empty register is not a clean assessment.")
    lines += ["", "## Priority remediation roadmap", ""]
    if controls:
        for ctrl in controls[:8]:
            lines.append(f"- **{ctrl['priority']} — {ctrl['control_id']}:** {ctrl['control_name']}; owner: {ctrl['owner']}; artifact: {ctrl['required_artifact']}")
    else:
        lines.append("- No specific remediation was generated. This is not evidence that no repair is needed. Review the source and verify whether "
                     "controls it already specifies are in place, current, and "
                     "evidenced.")
    lines += ["", "## Control implementation templates", ""]
    if controls:
        lines += ["| Control ID | Owner | Required artifact | Trigger | Threshold | Cadence | Decision consequence |", "| --- | --- | --- | --- | --- | --- | --- |"]
        for ctrl in controls[:8]:
            lines.append(f"| {ctrl['control_id']} | {ctrl['owner']} | {ctrl['required_artifact']} | {ctrl['trigger']} | {ctrl['threshold']} | {ctrl['cadence']} | {ctrl['decision_consequence']} |")
    else:
        lines.append("- No control template was generated; this does not establish complete "
                     "controls, triggers or thresholds. Use source-based review as the "
                     "baseline rather than substituting generic ones.")
    lines += ["", "## Residual risk if no action is taken", ""]
    lines += ([("Potential residual risks require source and implementation review. The questions above do not establish that controls are absent or that a decision is ungoverned.")] if gaps else
              [("An empty register does not establish that drafting risks are closed. Review both the source requirements and the gap between "
                "what this document requires and what is actually done: unevidenced "
                "controls, lapsed reviews, and unrecorded exceptions. That gap is invisible "
                "to a document assessment and must be tested against implementation records.")])
    lines += ["", "## Technical appendix pointer", "", f"See `{processing.get('safe_output_stem')}.technical_appendix.md` for processing metadata, source identity, scoring table, evidence traces, remediation patches, construct coverage on both the LAIF-native-form and functional-substance axes, and the certification boundary.", ""]
    return "\n".join(lines)


def build_technical_appendix(processing: dict, extraction: dict, assessment: dict, quote_bank: list[dict], gaps: list[dict], pathways: list[dict], controls: list[dict], low_confidence_quote_candidates: list[dict] | None = None, verification_required_evidence: list[dict] | None = None, extraction_quality_profile: dict | None = None) -> str:
    scores = ["structural_score", "terminology_score", "conceptual_proximity_score", "auditability_score", "enforceability_score", "overall_readiness_score"]
    lines = [f"# Technical Appendix — {processing.get('original_file_name')}", "", "## Document metadata", ""]
    for key in ("original_file_name", "source_sha256", "safe_output_stem"):
        lines.append(f"- **{key}:** {processing.get(key)}")
    lines += ["", "## Processing metadata", ""]
    for key in ("processed_at_utc", "input_path_original", "original_pending_path", "stored_source_path", "runner_input_path", "markdown_output_path", "json_output_path"):
        lines.append(f"- **{key}:** {processing.get(key)}")
    lines += ["", "## Extraction metadata", ""]
    for key in ("extractor_requested", "extractor_used", "extraction_confidence", "extracted_characters", "warning_count", "warnings", "error_count", "errors", "network_access_used"):
        lines.append(f"- **{key}:** {extraction.get(key)}")
    lines += ["", "## Integrity Layer requirement signals", "",
              "All four properties are listed. A matched phrase is not a substantive pass; a non-match is not proof of absence. Assess what the instrument requires separately from actual system behaviour. Calibration applies under LAIF section 2.5.", "",
              "| Property | Source section | Detector observation |", "| --- | --- | --- |"]
    for item in assessment.get("integrity_requirement_diagnostics", []):
        lines.append(f"| {item['property']} | {item['source_section']} | {item['signal_status']} |")
    lines += ["", "Substantive Coherence Test determination: source-based review required. Scores, terminology and gap registers do not provide that determination.", ""]
    lines += ["", "## Scoring table", "", "| Score | Value |", "| --- | --- |"]
    for key in scores:
        lines.append(f"| {key} | {assessment.get(key)} |")
    lines += ["", "## Governance repair fields", "", "These are raw heuristic fields. A document-type label or governance-force profile is not verification of the source's form, adoption, legal effect or contractual terms; inspect the original instrument and related records before relying on it.", "", "```json", json.dumps({k: assessment.get(k) for k in assessment if k.startswith('governance_') or k in ('document_type','assessment_mode')}, indent=2, sort_keys=True), "```", "", "## Evidence traces", "", "```json", json.dumps(assessment.get("evidence_traces", []), indent=2, sort_keys=True), "```", "", "## Remediation patches", "", "Legacy rubric suggestions, not confirmed deficiencies or source-imposed obligations. Reconcile them with the located controls, attributed analysis and applicable authority before proposing a change.", "", "```json", json.dumps(assessment.get("remediation_patches", []), indent=2, sort_keys=True), "```", "", "## Construct coverage — form and substance", "",
        ("Two independent readings of the same constructs. **LAIF-native form** asks "
         "whether the document uses LAIF's canonical term; every external instrument "
         "is expected to answer no, and that answer says nothing about its governance. "
         "**Functional alignment** asks whether the substance is expressed in the "
         "document's own vocabulary. Reading the first column alone will contradict "
         "this report's findings."), "",
        "| Construct | LAIF-native form | Functional alignment |",
        "| --- | --- | --- |"]
    _coverage = assessment.get("construct_coverage", {}) or {}
    _functional = assessment.get("functional_alignment", {}) or {}
    _substance_of = {"Structural Transparency": "Integrity Layer",
                     "Structural Honesty": "Integrity Layer",
                     "Structural Containment": "Integrity Layer",
                     "Structural Calibration": "Integrity Layer"}
    for _construct in sorted(set(_coverage) | set(_functional)):
        _form = "present" if _coverage.get(_construct) else "absent"
        _key = _substance_of.get(_construct, _construct)
        _verdict = (_functional.get(_key) or {}).get("verdict")
        if _verdict is None:
            _sub = "— (not a functional construct; see Integrity Layer)" if _construct in _substance_of else "—"
        else:
            _sub = _verdict + (f" (via {_key})" if _key != _construct else "")
        lines.append(f"| {_construct} | {_form} | {_sub} |")
    lines += ["", "```json", json.dumps(_coverage, indent=2, sort_keys=True), "```", "", "## Formal LAIF-native certification boundary", ""]
    if assessment.get("assessment_mode") == "external_framework":
        lines.append("Formal LAIF-native certification: Not claimed / not applicable to this external-framework assessment. Construct coverage is internal diagnostic data only.")
    else:
        lines.append(f"Formal LAIF-native certification: {assessment.get('formal_laif_native_compliance', assessment.get('formal_laif_compliance'))}")
    normalized_quote_ids = [q.get("quote_id") for q in quote_bank if q.get("quote_display_normalized")]
    lines += ["", "## Quote display traceability", ""]
    if normalized_quote_ids:
        lines.append("Display quote deterministically normalised from exact extracted substring; raw exact quote retained in analyst bundle.")
        lines.append(f"- Display-normalised quote IDs: {', '.join(normalized_quote_ids)}")
    else:
        lines.append("No primary quote display normalization was required; display quotes match exact extracted substrings.")
    lines += ["", "## Extraction quality profile", "", "```json", json.dumps(extraction_quality_profile or {}, indent=2, sort_keys=True), "```", "", "## Verification-required extracted evidence", "", "```json", json.dumps(verification_required_evidence or [], indent=2, sort_keys=True), "```", "", "## Low-confidence extraction/noise findings", "", f"- Low-confidence extraction noise: {assessment.get('low_confidence_extraction_noise', {})}", f"- Runner warnings: {extraction.get('warnings', [])}", "", "## Low-confidence quote candidates", "", "```json", json.dumps(low_confidence_quote_candidates or [], indent=2, sort_keys=True), "```", "", "## Warnings/errors", "", f"- Warnings: {extraction.get('warnings', [])}", f"- Errors: {extraction.get('errors', [])}", ""]
    return "\n".join(lines)


def build_ai_prompt() -> str:
    return """# AI Analyst Prompt

Use only the provided deterministic analyst bundle, high-quality `quote_bank`, diagnostics, and source excerpts. Do not invent quotes, obligations, legal claims, scores, documents, actors, controls, certifications, or legal-validity conclusions.

## Required analyst approach

- Lead with a document-specific thesis that names the document type, governance force, strongest control area, principal operational gap, and next action.
- Treat primary quote evidence as clean quote-grade evidence: use only `primary_quote_evidence` records in the cleaned `quote_bank`, and only when `extraction_quality_profile.primary_quote_eligible` is true.
- If `extraction_quality_profile.primary_quote_eligible` is false, do not use `quote_bank` as clean primary evidence; rely on document diagnostics and discuss extraction-impaired passages only as verification-required evidence.
- Use `display_quote` for prose quotations from `quote_bank` in the executive narrative, and cite the quote ID. Preserve `exact_quote` as the audit trace to the extracted source substring.
- Treat `verification_required_extracted_evidence` as evidence-bearing but extraction-impaired and reviewer-useful; it has passed relevance filtering but still requires source verification.
- Do not present verification-required extracted text as a clean direct quotation.
- Do not invent or silently repair source text.
- When using verification-required evidence, state that source verification or cleaner extraction is required.
- Distinguish source-backed findings from quote-grade evidence; a finding may be supported by source document profile and extracted evidence patterns even when no clean primary quotation is available.
- Treat `low_confidence_quote_candidates` as low-confidence trace only; do not use it as evidence unless it is manually reviewed against the source.
- Do not cite incomplete fragments, heading-only quotes, boilerplate, or extraction-damaged fragments as clean quotation.
- If available primary quotes are weak, state that quote-grade evidence is insufficient and request source review or better extraction while retaining verification-required evidence.
- Use a document-specific thesis, not generic LAIF language.
- Do not invent missing source context to rescue weak quotes.
- Distinguish “source says X” from “institution has implemented X.”
- Convert generic controls into client-ready implementation actions with owner, artifact, threshold, cadence, and decision consequence.
- Treat gap-register entries as unverified review questions and failure pathways as hypothetical scenarios. Check source_control_observations as counterevidence before asserting a missing control.
- Explain a potential failure pathway only conditionally; do not invent an operational failure, stop order, quarterly cadence or source-imposed duty.
- When attributed_reasoning is supplied, preserve its authorship, source/method hashes, qualifications and separate curated trace IDs. It is not a newly generated or independent assessment.
- Treat submitted_review findings as self-identified analyst claims. Preserve E-style evidence IDs, alternatives and scope limits; populated criteria are not passing criteria or independent validation.
- Distinguish legal force from operational force. A legal or policy source may be authoritative while still lacking local implementation evidence.
- Distinguish evidence presence from evidence sufficiency. A requested document, record, or quote is not proof that evidence is current, complete, reviewed, or accepted.
- Include an executive version and a technical appendix.
- Do not treat LAIF-native failure as the headline for external-framework documents.
- Preserve all source references and quote IDs. For each major recommendation, link to quote IDs, gap IDs, and control IDs.
- If evidence is insufficient, say so. Do not claim legal validity/invalidity. Do not claim certification unless provided by deterministic LAIF data.
"""


def build_validation_rules() -> str:
    return """# AI Report Validation Rules\n\n- Every quote must exist in `quote_bank`.\n- Every recommendation must map to a gap/control ID.\n- No invented legal obligations.\n- No invented citation.\n- No unsupported certification or legal-validity claim.\n- Required sections must be present.\n- Technical appendix must be preserved.\n- Low-confidence evidence must not be used as primary support.\n"""


def validate_report_materials(text: str, assessment: dict, materials: dict) -> None:
    """Fail before output writes if source spans or cross-artifact IDs disagree."""
    groups = ((materials["quote_bank"], "quote_id", "start_offset", "end_offset"),
              (assessment.get("source_control_observations", []), "control_id", "start_char", "end_char"),
              (assessment.get("source_evidence_requests", []), "request_id", "start_char", "end_char"))
    for rows, id_key, start_key, end_key in groups:
        ids = [row.get(id_key) for row in rows]
        if any(not isinstance(value, str) for value in ids) or len(set(ids)) != len(ids):
            raise ExtractionError("Report evidence IDs are missing or duplicated")
        for row in rows:
            start, end = row.get(start_key), row.get(end_key)
            if (type(start) is not int or type(end) is not int or not 0 <= start < end <= len(text)
                    or text[start:end] != row.get("exact_quote")):
                raise ExtractionError("Report evidence does not match its exact source span")
    native_ids = {row["verbatim_native_source_sha256"] for row in materials["quote_bank"]
                  if row.get("verbatim_native_source_sha256")}
    if native_ids and native_ids != {hashlib.sha256(text.encode("utf-8")).hexdigest()}:
        raise ExtractionError("Native quotation identity differs from the exact extracted text")
    for row in assessment.get("source_evidence_requests", []):
        context = row.get("column_context")
        if context and text[context["start_char"]:context["end_char"]] != context["exact_quote"]:
            raise ExtractionError("Structured evidence column context does not match source")
    qids = {row["quote_id"] for row in materials["quote_bank"]}
    oids = {row["control_id"] for row in assessment.get("source_control_observations", [])}
    for gap in materials["gaps"]:
        if (any(value not in qids for value in gap.get("source_evidence_quote_ids", []))
                or any(value not in oids for value in gap.get("counterevidence_control_ids", []))):
            raise ExtractionError("Report review question contains an unknown evidence reference")
    coverage = assessment.get("source_scan_coverage")
    if coverage and (sum(coverage["retained_by_type"].values()) != len(oids)
                     or coverage["complete_semantic_coverage"] != "NOT_ESTABLISHED"):
        raise ExtractionError("Report coverage metadata disagrees with retained evidence")


def prepare_report_materials(processing: dict, extraction: dict, assessment: dict, extracted_text: str) -> dict:
    low_confidence_quote_candidates = build_low_confidence_quote_candidates(extracted_text, processing, extraction, assessment)
    quote_bank = build_quote_bank(extracted_text, processing, extraction, assessment, low_confidence_quote_candidates)
    quote_bank = _finalize_primary_quote_bank(quote_bank, low_confidence_quote_candidates)
    verification_required_evidence = build_verification_required_evidence(
        low_confidence_quote_candidates, processing, extraction,
        admitted_quotes=_gate_passing_primary_quotes(quote_bank))
    extraction_quality_profile = build_extraction_quality_profile(extracted_text, extraction, quote_bank, verification_required_evidence, low_confidence_quote_candidates)
    from scripts.laif_auto_criteria import judge
    assessment["automatic_criteria"] = judge(extracted_text, evidence_eligible=bool(extraction_quality_profile.get("primary_quote_eligible")))
    gaps = build_governance_gap_register(assessment, quote_bank)
    pathways = build_failure_pathways(gaps, quote_bank)
    controls = build_control_recommendations(gaps, pathways, quote_bank)
    materials = {"low_confidence_quote_candidates": low_confidence_quote_candidates, "quote_bank": quote_bank,
                 "verification_required_evidence": verification_required_evidence,
                 "extraction_quality_profile": extraction_quality_profile, "gaps": gaps,
                 "pathways": pathways, "controls": controls}
    for rows, start_key, end_key in ((quote_bank, "start_offset", "end_offset"),
            (assessment.get("source_control_observations", []), "start_char", "end_char"),
            (assessment.get("source_evidence_requests", []), "start_char", "end_char")):
        for row in rows:
            row["source_location"] = locate(extracted_text, row[start_key], row[end_key])
    validate_report_materials(extracted_text, assessment, materials)
    return materials


def write_institutional_outputs(output_dir: Path, processing: dict, extraction: dict, assessment: dict, extracted_text: str, materials: dict | None = None) -> dict:
    materials = materials or prepare_report_materials(processing, extraction, assessment, extracted_text)
    low_confidence_quote_candidates = materials["low_confidence_quote_candidates"]
    quote_bank = materials["quote_bank"]
    verification_required_evidence = materials["verification_required_evidence"]
    extraction_quality_profile = materials["extraction_quality_profile"]
    gaps, pathways, controls = (materials[key] for key in ("gaps", "pathways", "controls"))
    primary_quote_eligible = bool(extraction_quality_profile.get("primary_quote_eligible"))
    bundle = {
        "document_metadata": {"original_file_name": processing.get("original_file_name"), "source_sha256": processing.get("source_sha256"), "document_type": assessment.get("document_type"), "sector_profile": assessment.get("sector_profile")},
        "processing_metadata": processing,
        "extraction_metadata": extraction,
        "governance_repair_fields": {k: assessment.get(k) for k in assessment if k.startswith("governance_")},
        "scores": {k: assessment.get(k) for k in ("structural_score", "terminology_score", "conceptual_proximity_score", "auditability_score", "enforceability_score", "overall_readiness_score")},
        "quote_bank": quote_bank,
        "source_control_observations": assessment.get("source_control_observations", []),
        "source_evidence_requests": assessment.get("source_evidence_requests", []),
        "source_scan_coverage": assessment.get("source_scan_coverage", {}),
        "source_provenance": assessment.get("source_provenance", {}),
        "attributed_reasoning": assessment.get("attributed_reasoning"),
        "submitted_review": assessment.get("submitted_review"),
        "verification_required_extracted_evidence": verification_required_evidence,
        "extraction_quality_profile": extraction_quality_profile,
        "primary_quote_eligible": primary_quote_eligible,
        "evidence_tiering_policy": {
            "tier_1": "primary_quote_evidence",
            "tier_2": "verification_required_extracted_evidence",
            "tier_3": "low_confidence_extraction_trace",
        },
        "gap_register": gaps,
        "failure_pathways": pathways,
        "control_recommendations": controls,
        "extraction_warnings": extraction.get("warnings", []),
        "low_confidence_evidence_flags": [q for q in quote_bank if q.get("low_confidence_reason")],
        "low_confidence_quote_candidates": low_confidence_quote_candidates,
        "technical_appendix_data": {"construct_coverage": assessment.get("construct_coverage", {}), "formal_laif_native_compliance": assessment.get("formal_laif_native_compliance", assessment.get("formal_laif_compliance")), "evidence_traces": assessment.get("evidence_traces", []), "remediation_patches": assessment.get("remediation_patches", [])},
    }
    stem = processing["safe_output_stem"]
    # Namespaced by document. Every markdown and JSON output already carries the
    # document stem; the analyst directory did not, so processing several
    # documents into one --output-dir silently replaced each earlier document's
    # gap register, control recommendations, failure pathways and quote bank
    # with the last one's, leaving JSON that did not correspond to the report
    # beside it. The batch runner was unaffected (it gives each document its own
    # directory); a reviewer running the single-document runner repeatedly was
    # not.
    analyst_dir = output_dir / "analyst" / stem
    analyst_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / f"{stem}.institutional_report.md").write_text(build_institutional_report(processing, extraction, assessment, quote_bank, gaps, pathways, controls, verification_required_evidence, extraction_quality_profile), encoding="utf-8")
    (output_dir / f"{stem}.technical_appendix.md").write_text(build_technical_appendix(processing, extraction, assessment, quote_bank, gaps, pathways, controls, low_confidence_quote_candidates, verification_required_evidence, extraction_quality_profile), encoding="utf-8")
    json_dump(analyst_dir / "analyst_bundle.json", bundle)
    with (analyst_dir / "quote_bank.jsonl").open("w", encoding="utf-8") as handle:
        for quote in quote_bank:
            handle.write(json.dumps(quote, sort_keys=True) + "\n")
    quote_md = ["# Quote Bank", "", "Primary quote evidence only. Verification-required extracted evidence is listed separately and must not be treated as clean direct quotation.", ""]
    if not primary_quote_eligible:
        quote_md += [
            "Primary quote evidence is unavailable or limited because the extraction quality profile marks `primary_quote_eligible` as false.",
            "Use `verification_required_evidence.md` for evidence-bearing extracted passages that require source verification before clean quotation use.",
            "",
        ]
    for q in (_gate_passing_primary_quotes(quote_bank) if primary_quote_eligible else []):
        display_quote = q.get("display_quote") or q["exact_quote"]
        quote_md += [
            f"## {q['quote_id']} — {q['signal_category']}",
            "",
            f"- **Signal category:** {q['signal_category']}",
            f"- **Quality score:** {q.get('quote_quality_score')} — {q.get('quote_quality_reason')}",
            "",
        ]
        quote_md += ["- **Display quote:**", ""]
        quote_md += passage(q, q["quote_id"], "quote", source=processing.get("original_file_name", "supplied source"), display=True)
        if display_quote != q["exact_quote"]:
            quote_md += [
                "- **Trace/audit note:** display quote deterministically normalised from exact extracted substring; raw exact quote retained below and in the analyst bundle.",
                f"  - Raw exact quote: {q['exact_quote']}",
                f"  - Normalization reason: {q.get('quote_display_normalization_reason')}",
                "",
            ]
        quote_md += [f"- **Why it matters:** {q['why_it_matters']}", f"- **What it does not prove:** {q['what_it_does_not_prove']}", ""]
    if verification_required_evidence:
        quote_md += ["", "# Extracted evidence requiring source verification", ""]
        for evidence in verification_required_evidence:
            quote_md += [
                f"## {evidence['evidence_id']} — Source verification required",
                "",
                f"- **Status:** {evidence['evidence_status']}",
                f"- **Issue:** {evidence['extraction_issue_reason']}",
                f"- **Likely governance signal:** {evidence['likely_governance_signal']}",
                "",
                f"- **Extracted text:** {evidence.get('display_quote') or evidence.get('exact_quote')}",
                "",
                f"- **Reviewer instruction:** {evidence['reviewer_instruction']}",
                "",
            ]
    (analyst_dir / "quote_bank.md").write_text("\n".join(quote_md), encoding="utf-8")
    verification_md = ["# Verification-Required Extracted Evidence", ""]
    if verification_required_evidence:
        for evidence in verification_required_evidence:
            verification_md += [
                f"## {evidence['evidence_id']} — Source verification required",
                "",
                f"- **Exact quote retained:** {evidence['exact_quote']}",
                f"- **Display quote:** {evidence.get('display_quote')}",
                f"- **Issue:** {evidence['extraction_issue_reason']}",
                f"- **Likely governance signal:** {evidence['likely_governance_signal']}",
                f"- **Reviewer instruction:** {evidence['reviewer_instruction']}",
                "",
            ]
    else:
        verification_md.append("No verification-required extracted evidence records were generated.")
    (analyst_dir / "verification_required_evidence.md").write_text("\n".join(verification_md), encoding="utf-8")
    json_dump(analyst_dir / "governance_gap_register.json", {"gaps": gaps})
    json_dump(analyst_dir / "failure_pathways.json", {"failure_pathways": pathways})
    json_dump(analyst_dir / "control_recommendations.json", {"control_recommendations": controls})
    ai_bundle = dict(bundle)
    if not primary_quote_eligible:
        ai_bundle["primary_quote_policy_note"] = "Primary quote evidence is ineligible for AI clean-primary use because extraction_quality_profile.primary_quote_eligible is false; use verification_required_extracted_evidence only with source-verification caveats."
    (analyst_dir / "AI_ANALYST_PROMPT.md").write_text(build_ai_prompt(), encoding="utf-8")
    json_dump(analyst_dir / "AI_ANALYST_INPUT_BUNDLE.json", ai_bundle)
    (analyst_dir / "AI_REPORT_VALIDATION_RULES.md").write_text(build_validation_rules(), encoding="utf-8")
    return {"quote_bank": quote_bank, "verification_required_extracted_evidence": verification_required_evidence, "extraction_quality_profile": extraction_quality_profile, "gap_register": gaps, "failure_pathways": pathways, "control_recommendations": controls, "analyst_bundle": bundle, "low_confidence_quote_candidates": low_confidence_quote_candidates}

def _publish_assessment_outputs(
    args: argparse.Namespace,
    processing: dict,
    extraction: dict,
    assessment: dict,
    extracted_text: str,
    materials: dict,
    markdown_report: str,
    record: dict,
) -> Path:
    output_dir = args.output_dir
    stem = processing["safe_output_stem"]
    receipt_path = output_dir / f"{stem}{RUN_RECEIPT_SUFFIX}"
    with TemporaryDirectory(prefix=".laif-stage-", dir=output_dir) as temporary:
        stage = Path(temporary)
        analyst_outputs = write_institutional_outputs(stage, processing, extraction, assessment, extracted_text, materials)
        if args.markdown:
            (stage / f"{stem}.laif.md").write_text(markdown_report, encoding="utf-8")
        if args.json_output:
            json_dump(stage / f"{stem}.laif.json", {
                "processing_metadata": processing,
                "extraction_metadata": extraction,
                "assessment_result": assessment,
                "institutional_analyst_outputs": {
                    "source_control_observation_count": len(assessment["source_control_observations"]),
                    "submitted_review_status": "SOURCE_BOUND_SUBMISSION_NOT_INDEPENDENTLY_VERIFIED" if assessment.get("submitted_review") else "NOT_SUPPLIED",
                    "attributed_reasoning_status": "SOURCE_BOUND_AUTHOR_ANALYSIS" if assessment.get("attributed_reasoning") else "NOT_SUPPLIED",
                    "quote_bank_count": len(analyst_outputs["quote_bank"]),
                    "gap_count": len(analyst_outputs["gap_register"]),
                    "failure_pathway_count": len(analyst_outputs["failure_pathways"]),
                    "control_recommendation_count": len(analyst_outputs["control_recommendations"]),
                },
            })
        top_level_reports = sorted(path for path in stage.iterdir() if path.is_file())
        artifacts = {
            path.relative_to(stage).as_posix(): {"size_bytes": path.stat().st_size, "sha256": sha256_file(path)}
            for path in sorted(stage.rglob("*")) if path.is_file()
        }
        staged_receipt = stage / receipt_path.name
        json_dump(staged_receipt, {
            "schema": RUN_RECEIPT_SCHEMA,
            "safe_output_stem": stem,
            "processed_at_utc": processing["processed_at_utc"],
            "source_sha256": processing["source_sha256"],
            "toolchain_fingerprint": processing["toolchain_fingerprint"],
            "artifacts": artifacts,
        })

        (output_dir / "analyst").mkdir(exist_ok=True)
        published = []
        try:
            # Publish the receipt after all its files are in place. The
            # append-only index is a separate, mutable record of finished runs.
            for path in [stage / "analyst" / stem, *top_level_reports, staged_receipt]:
                target = output_dir / path.relative_to(stage)
                if target.exists() or target.is_symlink():
                    raise ExtractionError(f"Assessment output already exists: {target}")
                path.rename(target)
                published.append((path, target))
            append_index(output_dir, {**record, "completion_receipt_path": str(receipt_path)})
        except (ExtractionError, OSError):
            for path, target in reversed(published):
                target.rename(path)
            raise
    return receipt_path


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Extract a local document and run the LAIF assessment report wrapper.")
    parser.add_argument("input_file", type=Path, help="Local input document path")
    parser.add_argument("--mode", choices=ASSESSMENT_MODES, default="external_framework")
    parser.add_argument("--sector", choices=SECTOR_CHOICES, default="auto")
    parser.add_argument("--source-type", default="uploaded_document")
    parser.add_argument("--document-name", default=None)
    parser.add_argument("--review-file", type=Path, help="Completed source-locked scholarly analyst template; claims remain unverified")
    parser.add_argument("--require-complete-review", action="store_true", help="require authored records for all eight LAIF criteria; no certification implied")
    parser.add_argument("--output-dir", type=Path, default=Path(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--markdown", dest="markdown", action="store_true", default=True)
    parser.add_argument("--no-markdown", dest="markdown", action="store_false")
    parser.add_argument("--json", dest="json_output", action="store_true", default=True)
    parser.add_argument("--no-json", dest="json_output", action="store_false")
    parser.add_argument("--extractor", choices=EXTRACTOR_CHOICES, default="auto")
    parser.add_argument("--fail-on-warnings", action="store_true")
    parser.add_argument("--print-report", action="store_true")
    parser.add_argument("--no-write", action="store_true", help="Do not write markdown, JSON, or processing index outputs")
    parser.add_argument("--original-pending-path", default="", help="Original pending/source path before archival copy, for batch identity metadata")
    parser.add_argument("--stored-source-path", default="", help="Archived source path retained by batch processing, for identity metadata")
    return parser


def run(args: argparse.Namespace, *, prepared: PreparedDocument | None = None) -> int:
    if getattr(args, "require_complete_review", False) and not getattr(args, "review_file", None):
        raise ExtractionError("--require-complete-review needs a completed --review-file")
    if getattr(args, "review_file", None) and args.mode != "external_framework":
        raise ExtractionError("--review-file supports external-framework reporting only; it cannot override native certification")
    input_path_original = str(args.input_file)
    input_path = args.input_file.expanduser().resolve()
    prepared = prepare_document(input_path, args.extractor, reuse=prepared)
    extraction = prepared.extraction
    if args.fail_on_warnings and extraction.warnings:
        raise ExtractionError("Extraction produced warnings and --fail-on-warnings was set: " + "; ".join(extraction.warnings))

    selected_sector = args.sector
    # Record why an auto-detected sector was chosen, so the report can show it
    # and the reader can override it with --sector.
    # Placeholder: the displayed basis must explain the sector the assessment
    # actually used, so it is recomputed after the assessment below.
    sector_basis = ""
    document_name = args.document_name or input_path.stem
    processed_at = utc_now_iso()
    source_hash = prepared.source_sha256
    output_stem = safe_stem(input_path.stem)

    processing = build_processing_metadata(
        input_path=input_path,
        input_path_original=input_path_original,
        output_dir=args.output_dir,
        processed_at_utc=processed_at,
        source_sha256=source_hash,
        safe_output_stem=output_stem,
        markdown_enabled=args.markdown,
        json_enabled=args.json_output,
        original_pending_path=args.original_pending_path,
        stored_source_path=args.stored_source_path,
    )
    if sector_basis:
        processing["sector_basis"] = sector_basis
    extraction_metadata = {
        "input_path_original": input_path_original,
        "input_path": str(input_path),
        "runner_input_path": str(input_path),
        "original_pending_path": args.original_pending_path or input_path_original,
        "stored_source_path": args.stored_source_path or str(input_path),
        "input_file_name": input_path.name,
        "original_file_name": input_path.name,
        "original_file_stem": input_path.stem,
        "source_sha256": source_hash,
        "safe_output_stem": output_stem,
        "extractor_requested": args.extractor,
        "extractor_used": extraction.extractor_used,
        "extraction_confidence": extraction.extraction_confidence,
        "extracted_characters": len(extraction.text),
        "minimum_extracted_characters": MIN_EXTRACTED_CHARACTERS,
        "warning_count": len(extraction.warnings),
        "warnings": extraction.warnings,
        "error_count": len(extraction.errors),
        "errors": extraction.errors,
        "ocr_performed": False,
        "network_access_used": False,
    }

    assessment = assess(
        document_name,
        args.source_type,
        extraction.text,
        sector=selected_sector,
        assessment_mode=resolve_assessment_mode(args.mode),
        include_automatic_criteria=False,
        source_sha256=source_hash,
        original_file_name=input_path.name,
        original_pending_path=args.original_pending_path or input_path_original,
        stored_source_path=args.stored_source_path or str(input_path),
        runner_input_path=str(input_path),
        processed_at_utc=processed_at,
    )
    assessment["diagnostic_interpretation_status"] = "UNREVIEWED_LEXICAL_RUBRIC_OUTPUT"
    source_scan = source_control_scan(extraction.text)
    assessment["source_control_observations"] = source_scan["observations"]
    assessment["source_evidence_requests"] = source_scan["requests"]
    assessment["source_scan_coverage"] = source_scan["coverage"]
    assessment["source_provenance"] = source_provenance(input_path, source_hash)
    assessment["attributed_reasoning"] = source_reasoning_record(assessment["source_provenance"])
    assessment["submitted_review"] = (load_submitted_review(input_path, extraction.text, args.review_file, source_hash, prepared=prepared)
                                      if getattr(args, "review_file", None) else None)
    if getattr(args, "require_complete_review", False):
        criteria = assessment["submitted_review"].get("criteria_review")
        if not criteria or not criteria["all_criteria_addressed"]:
            raise ExtractionError("Complete review requires authored records for all eight criteria; missing criteria remain unassessed")
    # The basis must explain the profile the assessment used, not a separately
    # derived one — the report shows them side by side.
    if selected_sector == "auto":
        used = assessment.get("sector_profile") or assessment.get("sector_used")
        basis = auto_sector_basis(extraction.text, used).get("basis", "")
        if basis:
            processing["sector_basis"] = basis
    materials = prepare_report_materials(processing, extraction_metadata, assessment, extraction.text)
    with _reserve_output_stem(args.output_dir, output_stem, source_hash, no_write=args.no_write) as output_stem:
        processing.update(_output_paths(args.output_dir, output_stem, args.markdown, args.json_output))
        extraction_metadata["safe_output_stem"] = output_stem
        metadata = markdown_metadata_block(processing, extraction_metadata, assessment)
        if assessment.get("assessment_mode") == "external_framework":
            base_report = build_institutional_report(processing, extraction_metadata, assessment,
                materials["quote_bank"], materials["gaps"], materials["pathways"], materials["controls"],
                materials["verification_required_evidence"], materials["extraction_quality_profile"])
            markdown_report = base_report + "\n" + metadata
        else:
            base_report = generate_markdown_report([assessment], report_date=processed_at[:10],
                                                   generation_command="python3 scripts/laif_process_document.py")
            markdown_report = metadata + base_report
        if not args.no_write:
            receipt_path = _publish_assessment_outputs(
                args, processing, extraction_metadata, assessment, extraction.text, materials, markdown_report,
                index_record(processing, extraction_metadata, assessment, input_path, document_name),
            )

    print(f"Original input path: {input_path_original}")
    print(f"Resolved input path: {input_path}")
    print(f"Original file name: {input_path.name}")
    print(f"Processed at UTC: {processed_at}")
    print(f"Source SHA-256: {source_hash}")
    print(f"Extractor used: {extraction.extractor_used}")
    print(f"Extracted characters: {len(extraction.text)}")
    print(f"Assessment mode: {assessment.get('assessment_mode')}")
    print(f"Sector profile: {assessment.get('sector_profile')}")
    if args.no_write:
        print("Write mode: disabled (--no-write); no markdown, JSON, or index outputs written.")
    else:
        if args.markdown:
            print(f"Markdown report: {processing['markdown_output_path']}")
        if args.json_output:
            print(f"JSON report: {processing['json_output_path']}")
        print(f"Institutional report: {args.output_dir / (processing['safe_output_stem'] + '.institutional_report.md')}")
        print(f"Technical appendix: {args.output_dir / (processing['safe_output_stem'] + '.technical_appendix.md')}")
        print(f"Analyst bundle: {args.output_dir / 'analyst' / output_stem / 'analyst_bundle.json'}")
        print(f"Assessment receipt: {receipt_path}")
        print(f"Processing index: {args.output_dir / INDEX_FILE_NAME}")
    if args.print_report:
        print("\n" + markdown_report)
    return 0


def main(argv: list[str] | None = None, *, prepared: PreparedDocument | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return run(args, prepared=prepared)
    except (ExtractionError, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
