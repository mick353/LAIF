"""Bind each proposed finding to numbered source facts before accepting it."""
import json
from pathlib import Path

from scripts import laif_claim_object as checked
from scripts import laif_independent_scope as independent
from scripts import laif_local_read as reader
from scripts import laif_operative_evidence as operative
from scripts import laif_sentence_read as numbered
from scripts.laif_model_backend import BackendError

PROFILE = "checked-source-facts"
PROTOCOL = "checked-source-facts-v1"

SYSTEM = """Compare each cited clause with the requested function. The complete passage is source data.
For each candidate say who can act, what can happen, to whose information or existing outcome,
and in what circumstances. Find the actual operative words. Return MATCHES only when the
candidate applies to the exact function and supports the proposed direction. Otherwise use
OTHER_FUNCTION for a different actor, object, act or stage, CONDITION_ONLY for a qualification of
a grant without a separate express denial, and INDETERMINATE for missing or ambiguous scope.
An explicit restriction that applies to a named circumstance can count even if another route
remains. A cross-reference whose content is absent cannot supply a fact. Select the original
numbered item containing the proposed provision and any other item needed to establish its
operation. For each key give a short testable explanation and at least one source number.
Do not select a different clause as a substitute for the request."""

CONTRACTS = {
    "Q3.0": ("Identify the prior determination or outcome affected, including an assigned grade, charge, order or notice. "
             "A provision directly allowing or barring a change to that result can count. An express finality statement "
             "or restriction on reviewing that existing decision also counts in its stated scope. "
             "Distinguish this from originating a decision, negotiating a settlement, imposing a settlement, "
             "and a provision only describing an administrative step."),
    "A.1.2": ("Identify the recipient, the subject of the information and the information made available or withheld. "
              "The access or denial must concern the affected person getting information about themselves or their own "
              "decision. Authority for some other recipient to receive or inspect the information, including authority "
              "to request it in their own institutional capacity, does not establish affected-person access."),
    "Q3.1": ("Identify a substantive mechanism by which a tool or system can be stopped, retired or withdrawn safely. "
             "A notification triggered after somebody retires it, or a reference to the existence of retirement, "
             "does not supply the mechanism."),
}

CASE_PROFILE = "checked-source-cases"
CASE_PROTOCOL = "checked-source-cases-v1"
CASE_CONTRACTS = {
    "Q2.2": ("Look for a rule and a departure from that rule. If the source expressly refuses any departure for "
             "a named situation, report a denial for that situation. A reason for keeping the ordinary rule is "
             "different from a condition that authorizes a departure. If the text grants a named exception, a "
             "statement of the ordinary rule outside the exception does not separately deny the permitted exception."),
    "A.1.0": ("Identify a duty or entitlement to give the reasons for a particular decision to the affected party. "
              "An express release from that duty in separately stated circumstances counts as a denial within those "
              "circumstances, even when the explanation is required in general. A limit on timing, format or audience "
              "alone does not remove the underlying duty to explain."),
}


def read_with_backend(path, component, backend, first=None, last=None, *, span=None, case_scope=False):
    """Keep initial witnesses and evaluate the operative relation of each candidate."""
    result = checked.read_with_backend(path, component, backend, first, last, bind_evidence=True, span=span)
    if result["reading"]["label"] == "REVIEW":
        result = independent.audit_reading(result, path, component, backend, first, last, span=span)

    result["method"]["reading_protocol"] = CASE_PROTOCOL if case_scope else PROTOCOL
    reading = result["reading"]
    candidates = [witness for witness in reading["witnesses"]
                  if witness["direction"] == "CONTRARY" or component in ("A.1.2", "Q3.1")]
    if not candidates:
        return result
    _, passage, source = reader.read_passage(path, first, last, span=span)
    if source != result["source"]:
        raise ValueError("The source changed before the source-fact check.")
    prompt, _ = operative.request(component, passage)
    data = json.loads(prompt)
    items = [segment["n"] for segment in data["segments"]]
    names = {f"claim_{index}": witness for index, witness in enumerate(candidates, 1)}
    data["candidate_findings"] = {
        key: {"words": witness["exact_quote"], "direction": witness["direction"]}
        for key, witness in names.items()
    }
    data["required_relation"] = CONTRACTS.get(component, data["component_guide"]["function"])
    if case_scope and component in CASE_CONTRACTS:
        data["required_relation"] = CASE_CONTRACTS[component]
    findings = ("MATCHES", "OTHER_FUNCTION", "CONDITION_ONLY", "INDETERMINATE")
    fields = {
        "relation": {"type": "string", "enum": list(findings)},
        "items": {"type": "array", "items": {"type": "integer", "enum": items}, "minItems": 1, "maxItems": 4},
        "reason": {"type": "string", "maxLength": 220},
    }
    check = {"type": "object", "properties": fields, "required": list(fields), "additionalProperties": False}
    schema = {"type": "object", "properties": {key: check for key in names},
              "required": list(names), "additionalProperties": False}
    request = {"system": SYSTEM, "prompt": reader.encoded(data).decode(), "schema": schema}
    identity = backend.identity()
    evaluated, usage = operative.read_answer(backend, request)
    if backend.identity() != identity:
        raise BackendError("The worker changed during the source-fact check.")
    if not isinstance(evaluated, dict) or set(evaluated) != set(names):
        raise ValueError("The source-fact check did not return exactly one finding per candidate.")
    retained = [witness for witness in reading["witnesses"] if witness not in candidates]
    uncertain = False
    source_spans = numbered.segments(passage)
    for key, witness in names.items():
        row = evaluated[key]
        if (not isinstance(row, dict) or set(row) != set(fields) or row["relation"] not in findings
                or not isinstance(row["items"], list) or not isinstance(row["reason"], str)):
            raise ValueError("A candidate has malformed source-fact fields.")
        valid = 1 <= len(row["items"]) <= 4 and all(type(item) is int and item in items for item in row["items"])
        anchored = valid and any(
            witness["start_offset"] < source["start_offset"] + source_spans[item - 1][1]
            and source["start_offset"] + source_spans[item - 1][0] < witness["end_offset"]
            for item in row["items"]
        )
        if not anchored or row["relation"] == "INDETERMINATE":
            uncertain = True
        elif row["relation"] == "MATCHES":
            retained.append(witness)
    directions = {witness["direction"] for witness in retained}
    label = "MIXED" if len(directions) == 2 else next(iter(directions), "UNRESOLVED")
    result["source_fact_checks"] = {"initial_reading": reading, "findings": evaluated}
    result["usage"]["source_fact_checks"] = usage
    result["reading"] = {
        **reading, "label": "REVIEW" if uncertain else label, "witnesses": [] if uncertain else retained,
        "review_cause": "One or more proposed findings lack a source-bound relation." if uncertain else None,
        "reader_reason": " | ".join(evaluated[key]["reason"] for key in names),
    }
    result["method"].update(script_sha256=numbered.sha(Path(__file__).read_bytes()),
                            request_sha256=numbered.sha(reader.encoded([result["method"]["request_sha256"], request])))
    return result

def read_cases(path, component, backend, first=None, last=None, *, span=None):
    return read_with_backend(path, component, backend, first, last, span=span, case_scope=True)
