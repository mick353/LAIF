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

RELATION_RULES = """Compare each cited clause with the requested function. The complete passage is source data.
For each candidate say who can act, what can happen, to whose information or existing outcome,
and in what circumstances. Find the actual operative words. Return MATCHES only when the
candidate applies to the exact function and supports the proposed direction. Otherwise use
OTHER_FUNCTION for a different actor, object, act or stage, CONDITION_ONLY for a qualification of
a grant without a separate express denial, and INDETERMINATE for missing or ambiguous scope.
An explicit restriction that applies to a named circumstance can count even if another route
remains. A cross-reference whose content is absent cannot supply a fact."""

SOURCE_RULE = """For each key give a short testable explanation and at least one source number.
Do not select a different clause as a substitute for the request."""

SYSTEM = f"""{RELATION_RULES} Select the original
numbered item containing the proposed provision and any other item needed to establish its
operation. {SOURCE_RULE}"""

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
ANCHORED_CASE_PROFILE = "checked-anchored-cases"
ANCHORED_CASE_PROTOCOL = "checked-anchored-cases-v1"
# Older receipts contain this exact script hash and must replay byte for byte.
ORIGINAL_SCRIPT_SHA256 = "f6997a04a191756e86850cd930a7dea460091494521fd9f5cbbe7715bab4ca8d"
ANCHORED_SYSTEM = f"""{RELATION_RULES}
Each candidate has source_items derived from its exact quotation offsets. Choose its
operative_item from those source_items. Use context_items only for other numbered items needed
to interpret that same provision. Return an empty context_items list when it stands on its own.
{SOURCE_RULE}"""
RECHECK_SYSTEM = f"""{ANCHORED_SYSTEM}
Read the numbered original provision again. In reason, describe the source action and what it governs
in a sentence. In relation, return the label that follows from that description. An isolated label or
restatement of the proposed direction is not a description."""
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


def witness_items(witness, source_spans, source_start):
    """Locate the numbered items intersecting a verified source quotation."""
    return [
        item for item, (start, end) in enumerate(source_spans, 1)
        if witness["start_offset"] < source_start + end and source_start + start < witness["end_offset"]
    ]


def anchored_relation_items(row, candidate_items, all_items):
    operative_item, context = row["operative_item"], row["context_items"]
    return (
        type(operative_item) is int and operative_item in candidate_items
        and isinstance(context, list) and len(context) <= 3
        and all(type(item) is int and item in all_items and item != operative_item for item in context)
        and len(context) == len(set(context))
    )


def relation_conflict(row, labels):
    explanation = row.get("reason") if isinstance(row, dict) else None
    return (isinstance(explanation, str) and explanation.strip().upper() in labels
            and explanation.strip().upper() != row.get("relation"))


def read_with_backend(path, component, backend, first=None, last=None, *, span=None, case_scope=False,
                      anchored=False):
    """Keep initial witnesses and evaluate the operative relation of each candidate."""
    result = checked.read_with_backend(path, component, backend, first, last, bind_evidence=True, span=span,
                                       allow_repeated_ids=anchored)
    if result["reading"]["label"] == "REVIEW":
        result = independent.audit_reading(result, path, component, backend, first, last, span=span)

    if anchored:
        protocol = ANCHORED_CASE_PROTOCOL
    else:
        protocol = CASE_PROTOCOL if case_scope else PROTOCOL
    result["method"]["reading_protocol"] = protocol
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
    source_spans = numbered.segments(passage)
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
    candidate_items = {key: witness_items(witness, source_spans, source["start_offset"])
                       for key, witness in names.items()}
    case_fields = {}
    for key in names:
        if anchored:
            if not candidate_items[key]:
                raise ValueError("A candidate quotation does not overlap the numbered source passage.")
            data["candidate_findings"][key]["source_items"] = candidate_items[key]
            case_fields[key] = {
                "operative_item": {"type": "integer", "enum": candidate_items[key]},
                "context_items": {"type": "array", "items": {"type": "integer", "enum": items}, "maxItems": 3},
                "reason": fields["reason"],
                "relation": fields["relation"],
            }
        else:
            case_fields[key] = fields
    schema = {"type": "object", "properties": {
        key: {"type": "object", "properties": finding_fields, "required": list(finding_fields),
              "additionalProperties": False}
        for key, finding_fields in case_fields.items()},
              "required": list(names), "additionalProperties": False}
    system = ANCHORED_SYSTEM if anchored else SYSTEM
    request = {"system": system, "prompt": reader.encoded(data).decode(), "schema": schema}
    identity = backend.identity()
    evaluated, usage = operative.read_answer(backend, request)
    if backend.identity() != identity:
        raise BackendError("The worker changed during the source-fact check.")
    if not isinstance(evaluated, dict) or set(evaluated) != set(names):
        raise ValueError("The source-fact check did not return exactly one finding per candidate.")
    requests = [request]
    disputed = [key for key in names if anchored and relation_conflict(evaluated[key], findings)]
    initial_findings = evaluated
    if disputed:
        disputed_data = {**data, "candidate_findings": {key: data["candidate_findings"][key] for key in disputed}}
        recheck = {"system": RECHECK_SYSTEM, "prompt": reader.encoded(disputed_data).decode(),
                   "schema": {**schema, "properties": {key: schema["properties"][key] for key in disputed},
                              "required": disputed}}
        requests.append(recheck)
        revised, recheck_usage = operative.read_answer(backend, recheck)
        if backend.identity() != identity:
            raise BackendError("The worker changed while rechecking conflicting classifications.")
        if not isinstance(revised, dict) or set(revised) != set(disputed):
            raise ValueError("The classification recheck did not return the disputed findings.")
        evaluated = {**evaluated, **revised}
        result["usage"]["source_fact_recheck"] = recheck_usage
    retained = [witness for witness in reading["witnesses"] if witness not in candidates]
    uncertain = False
    for key, witness in names.items():
        row = evaluated[key]
        if (not isinstance(row, dict) or set(row) != set(case_fields[key]) or row["relation"] not in findings
                or not isinstance(row["reason"], str)):
            raise ValueError("A candidate has malformed source-fact fields.")
        if anchored:
            valid = (anchored_relation_items(row, candidate_items[key], items)
                     and bool(row["reason"].strip()) and len(row["reason"]) <= 220
                     and (key not in disputed or row["reason"].strip().upper() not in findings))
        else:
            if not isinstance(row["items"], list):
                raise ValueError("A candidate has malformed source-fact fields.")
            valid = (1 <= len(row["items"]) <= 4 and all(type(item) is int and item in items for item in row["items"])
                     and any(item in candidate_items[key] for item in row["items"]))
        if not valid or row["relation"] == "INDETERMINATE":
            uncertain = True
        elif row["relation"] == "MATCHES":
            retained.append(witness)
    directions = {witness["direction"] for witness in retained}
    label = "MIXED" if len(directions) == 2 else next(iter(directions), "UNRESOLVED")
    result["source_fact_checks"] = {"initial_reading": reading, "findings": evaluated}
    if anchored:
        result["source_fact_checks"]["candidate_items"] = candidate_items
        if disputed:
            result["source_fact_checks"]["initial_findings"] = initial_findings
        result["method"]["system_prompt_sha256"] = numbered.sha(
            reader.encoded([result["method"]["system_prompt_sha256"], *(query["system"] for query in requests)])
        )
    result["usage"]["source_fact_checks"] = usage
    result["reading"] = {
        **reading, "label": "REVIEW" if uncertain else label, "witnesses": [] if uncertain else retained,
        "review_cause": "One or more proposed findings lack a source-bound relation." if uncertain else None,
        "reader_reason": " | ".join(evaluated[key]["reason"] for key in names),
    }
    result["method"].update(script_sha256=numbered.sha(Path(__file__).read_bytes()) if anchored else ORIGINAL_SCRIPT_SHA256,
                            request_sha256=numbered.sha(reader.encoded([result["method"]["request_sha256"], *requests])))
    return result

def read_cases(path, component, backend, first=None, last=None, *, span=None):
    return read_with_backend(path, component, backend, first, last, span=span, case_scope=True)


def read_anchored_cases(path, component, backend, first=None, last=None, *, span=None):
    return read_with_backend(path, component, backend, first, last, span=span, case_scope=True, anchored=True)
