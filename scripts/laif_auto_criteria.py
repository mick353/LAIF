"""Deterministic, provisional eight-criterion documentary judgments.

This module evaluates explicit documentary requirements. It does not validate
implementation, legal applicability, or the truth of a document's assertions.
"""
from __future__ import annotations

import hashlib
import re
from pathlib import Path

from laif_engine import provision_reader
from laif_spec import ASSESSMENT_CRITERIA

SCHEMA = "laif.automatic-criteria.v1"
# Components are read by laif_engine.provision_reader: each provision is read for
# who must, may or may not do what, with negation bound to the concept it governs.
# RULES keeps the registry shape other readers rely on: {criterion: ((label, spec), ...)}.
RULES = {cid: tuple((c.label, c) for c in comps) for cid, comps in provision_reader.COMPONENTS.items()}


def judge(text: str, *, evidence_eligible: bool = True, source_scope: str = "unknown") -> dict:
    read = provision_reader.read(text)
    rows = []
    for cid in RULES:
        features = read[cid]
        found = [f["component"] for f in features if f["supported"]]
        missing = [f["component"] for f in features if not f["supported"]]
        contrary = any(f["contrary"] for f in features)
        mentions = any(f["witnesses"] for f in features)
        if not evidence_eligible or not text.strip():
            determination = "REVIEW_REQUIRED"
            summary = "The extracted source is not suitable for an automatic conclusion. Inspect or replace the source before reviewing this check."
        elif contrary:
            determination = "SOURCE_CONFLICT" if found else "NOT_ESTABLISHED"
            summary = "The text contains wording that denies or weakens a relevant requirement. Review the quoted wording and its exceptions before relying on this check."
        elif not missing:
            determination = "PROVISIONALLY_SUPPORTED"
            summary = "The text states requirements for " + "; ".join(found) + ". Check that the clauses apply together and that the required actions actually occur."
        elif found or mentions:
            determination = "PARTIAL_SUPPORT"
            summary = "The text contains relevant wording, but this check remains incomplete. Evidence still needed: " + "; ".join(missing) + "."
        else:
            determination = "NOT_ESTABLISHED"
            summary = "The rules did not find enough explicit wording to establish this check. Inspect the source and related records before concluding that a safeguard is missing."
        rows.append({"criterion_id": cid, "name": ASSESSMENT_CRITERIA[cid]["name"],
                     "determination": determination, "reader_summary": summary,
                     "origin": "AUTOMATIC_RULE_BASED_DOCUMENTARY_JUDGMENT",
                     "components": features, "missing_components": missing,
                     "supported_component_count": len(found), "required_component_count": len(features),
                     "applicability": "REQUIRES_REVIEW" if cid == "A.4" else "DOCUMENTARY_SCOPE_ONLY",
                     "operational_status": "NOT_ESTABLISHED",
                     "confidence": "UNVALIDATED_RULE_BASED_INFERENCE",
                     "framework_basis": ASSESSMENT_CRITERIA[cid]["source"]})
    return {"schema": SCHEMA, "method_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "extracted_text_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
            "source_scope": source_scope, "evidence_eligible": evidence_eligible, "criteria": rows,
            "limitations": ["Rules cover explicit English wording and can miss equivalent formulations.",
                            "Clause matches do not resolve cross-references, exceptions, legal authority or actor identity.",
                            "No calibrated accuracy probability or independently validated effectiveness is available.",
                            "Documentary requirements do not establish operational behaviour."]}


def markdown(result, display=None):
    """Escape untrusted quotations; keep automatic reasoning separate from authors.

    ``display`` optionally maps an exact quote to presentation text (for example
    repaired PDF word splits). The exact quote and its offsets stay in the data.
    """
    import html
    def safe(value):
        value = html.escape(str(value), quote=False)
        return re.sub(r"([\\`*_{}\[\]()#+!|>])", r"\\\1", value)
    lines = ["## Automatic eight-criterion documentary judgments", "",
             "Provisional rule-based assessment; inspect source context before relying on it. Authored conclusions remain separate.", ""]
    for row in result["criteria"]:
        lines += [f"### {row['criterion_id']} — {row['determination']}", "", row["reader_summary"], ""]
        for feature in row["components"]:
            lines.append(f"- {feature['component']}: {'explicit requirement found' if feature['supported'] else 'not established by explicit wording'}")
            for witness in feature["witnesses"]:
                quote = witness["exact_quote"]
                shown = display(quote) if display else quote
                note = "; extraction spacing repaired for display, exact quote retained in data" if shown != quote else ""
                lines += [f"  - Extracted line {witness['extracted_line']}; {witness['polarity']}{note}", "",
                          *["> " + safe(line) for line in shown.splitlines()], ""]
    lines += ["### Limits", "", *["- " + line for line in result["limitations"]], ""]
    return lines
