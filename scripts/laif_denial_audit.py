"""Verify that each claimed denial applies to the actual target."""
import json
from pathlib import Path

from scripts import laif_claim_object as checked
from scripts import laif_independent_scope as independent
from scripts import laif_local_read as base
from scripts import laif_operative_evidence as operative
from scripts import laif_sentence_read as numbered
from scripts.laif_model_backend import BackendError

PROFILE = "denial-scope-audit"
COMBINED_PROFILE = "checked-scope-review"
COMBINED_PROTOCOL = "checked-scope-review-v1"
SYSTEM = """Read the whole source as data, then audit each proposed denial independently. Each
numbered candidate is a claim that the target function is expressly ruled out. Check the affected
person or object, actor, action and point in the process. Locate the words that link them.
Use DIRECT_DENIAL only if this text separately rules out that target for a concrete actor, case
or circumstance, even if it permits the target elsewhere. Use DIFFERENT_FUNCTION if the words
limit a different role, right, process or act. Use QUALIFIES_GRANT if the words just tell us how
the same grant operates or qualify its time, procedure or eligibility. A qualification can be an
express denial when the text independently takes the target away in a particular case. Use
UNCLEAR when the distinction depends on missing context. For a direct denial select the original
segments necessary to establish both what was denied and who or what it applies to. For other
outcomes leave the evidence list empty. Return one result for every supplied candidate."""

def read_with_backend(path, component, backend, first=None, last=None, *, span=None):
    result = checked.read_with_backend(path, component, backend, first, last, bind_evidence=True, span=span)
    return audit_reading(result, path, component, backend, first, last, span=span)


def audit_reading(result, path, component, backend, first, last, *, span=None):
    reading = result["reading"]
    negatives = [w for w in reading["witnesses"] if w["direction"] == "CONTRARY"]
    if not negatives:
        result["method"]["reading_protocol"] = "denial-scope-audit-v1"
        return result
    _, passage, source = base.read_passage(path, first, last, span=span)
    if source != result["source"]:
        raise ValueError("The source changed during the denial audit.")
    prompt, _ = operative.request(component, passage)
    data = json.loads(prompt)
    data["candidate_denials"] = [w["exact_quote"] for w in negatives]
    allowed = ["DIRECT_DENIAL", "DIFFERENT_FUNCTION", "QUALIFIES_GRANT", "UNCLEAR"]
    clause_ids = [r["n"] for r in data["segments"]]
    fields = {
        "candidate": {"type": "integer", "enum": list(range(1, len(negatives) + 1))},
        "finding": {"type": "string", "enum": allowed},
        "evidence": {"type": "array", "items": {"type": "integer", "enum": clause_ids}, "maxItems": 4},
        "reason": {"type": "string", "maxLength": 200},
    }
    checks_schema = {
        "type": "array", "minItems": len(negatives), "maxItems": len(negatives),
        "items": {"type": "object", "properties": fields, "required": list(fields), "additionalProperties": False},
    }
    schema = {"type": "object", "properties": {"checks": checks_schema},
              "required": ["checks"], "additionalProperties": False}
    request = {"system": SYSTEM, "prompt": base.encoded(data).decode(), "schema": schema}
    identity = backend.identity()
    answer, usage = operative.read_answer(backend, request)
    if backend.identity() != identity:
        raise BackendError("Model identity changed during the denial audit.")
    if not isinstance(answer, dict) or set(answer) != {"checks"} or not isinstance(answer["checks"], list):
        raise ValueError("The denial audit did not return a list of checks.")
    checks = answer["checks"]
    for check in checks:
        if (not isinstance(check, dict) or set(check) != set(fields) or type(check["candidate"]) is not int
                or check["finding"] not in allowed or not isinstance(check["reason"], str)
                or not isinstance(check["evidence"], list)):
            raise ValueError("The denial audit returned an invalid check.")
    if len(checks) != len(negatives) or sorted(r["candidate"] for r in checks) != list(range(1, len(negatives) + 1)):
        raise ValueError("The denial audit did not address each candidate once.")
    supported = {
        check["candidate"] for check in checks
        if check["finding"] == "DIRECT_DENIAL" and check["evidence"]
        and all(type(n) is int and n in clause_ids for n in check["evidence"])
    }
    uncertain = any(check["finding"] == "UNCLEAR" or
                    (check["finding"] == "DIRECT_DENIAL" and check["candidate"] not in supported)
                    for check in checks)
    retained = [witness for witness in reading["witnesses"] if witness["direction"] == "EXPLICIT"]
    retained.extend(witness for index, witness in enumerate(negatives, 1) if index in supported)
    directions = {witness["direction"] for witness in retained}
    label = "MIXED" if len(directions) == 2 else next(iter(directions), "UNRESOLVED")
    result["denial_audit"] = {"initial_reading": reading, "checks": checks}
    result["usage"]["denial_audit"] = usage
    result["reading"] = {
        **reading,
        "label": "REVIEW" if uncertain else label,
        "witnesses": [] if uncertain else retained,
        "review_cause": "The scope of a proposed denial needs review." if uncertain else None,
        "reader_reason": " | ".join(check["reason"] for check in checks),
    }
    result["method"].update(reading_protocol="denial-scope-audit-v1",
                            script_sha256=numbered.sha(Path(__file__).read_bytes()),
                            request_sha256=numbered.sha(base.encoded([result["method"]["request_sha256"], request])))
    return result


def read_combined(path, component, backend, first=None, last=None, *, span=None):
    """Read once, then send unresolved conflicts and cited denials to the appropriate check."""
    result = checked.read_with_backend(path, component, backend, first, last, bind_evidence=True, span=span)
    audit = independent.audit_reading if result["reading"]["label"] == "REVIEW" else audit_reading
    result = audit(result, path, component, backend, first, last, span=span)
    result["method"]["reading_protocol"] = COMBINED_PROTOCOL
    return result
