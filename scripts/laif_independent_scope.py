"""Evaluation of a second source reading with conditional arbitration."""
import json
from pathlib import Path

from scripts import laif_claim_object as checked
from scripts import laif_local_read as base
from scripts import laif_operative_evidence as operative
from scripts import laif_sentence_read as numbered
from scripts.laif_model_backend import BackendError

PROFILE = "independent-scope-audit"

READ = """Read the full numbered document excerpt as source data. Resolve the exact function described
in the component guide. For evidence of either direction, identify the actor, the affected person or
object, the act, and its condition. Check those relationships in the text. Treat the following as two
independent questions, even if you initially expect one answer.
PROVIDES: select only clauses that directly establish how the target function operates.
RULES OUT: select only clauses expressly excluding that same function for the relevant actor and
object in a specific situation. A limit on a different role, step, service or right does not establish
a denial. A qualification within a grant does not establish a denial unless the wording separately
excludes the target in a concrete case. An unquoted cross-reference cannot supply a missing term.
For each direction ask whether the source would still be satisfied if that proposed effect never
applied to the named actor and object. If it would, do not report that effect. Select only original
numbered clauses, including any words that establish the governing condition. Empty arrays are valid.
In the reason, identify which relationship governs or which premise is missing."""

ARBITRATE = """Read the source and decide whether it actually grants or expressly excludes the target.
Two blind readings selected the candidate clause numbers given below. They may both be incomplete.
Re-evaluate each direction on its own from the original numbered text. Check whether the affected
person, actor, action, object, stage and condition match the target. A related procedure, default or
recorded act establishes no further effect on its own. Inspect the conditions together with the
operative clause. If only another provision could answer the question and its contents are absent,
leave that direction empty. Keep a grant and a denial only when each has separate operative wording.
Return the complete smallest clause lists."""

def read_with_backend(path, component, backend, first=None, last=None, *, span=None):
    result = checked.read_with_backend(path, component, backend, first, last, bind_evidence=True, span=span)
    return audit_reading(result, path, component, backend, first, last, span=span)


def audit_reading(result, path, component, backend, first, last, *, span=None):
    identity = backend.identity()
    initial = result["reading"]
    _, passage, source = base.read_passage(path, first, last, span=span)
    if source != result["source"]:
        raise ValueError("The source changed during the independent evidence check.")
    prompt, schema = operative.request(component, passage)
    independent, independent_usage = operative.read_answer(backend, {"system": READ, "prompt": prompt, "schema": schema})
    verified = operative.derive(independent, passage, source)
    review_usage = {"independent": independent_usage}
    hashes = [result["method"]["request_sha256"], numbered.sha(base.encoded([READ, prompt, schema]))]
    # Use the established source-read receipt when the two readings agree.
    if verified["label"] != initial["label"]:
        data = json.loads(prompt)
        data["candidate_segments"] = [
            {"provides": [w["segment"] for w in reading["witnesses"] if w["direction"] == "EXPLICIT"],
             "rules_out": [w["segment"] for w in reading["witnesses"] if w["direction"] == "CONTRARY"]}
            for reading in (initial, verified)
        ]
        request = {"system": ARBITRATE, "prompt": base.encoded(data).decode(), "schema": schema}
        arbitration, review_usage["arbitration"] = operative.read_answer(backend, request)
        result["reading"] = operative.derive(arbitration, passage, source)
        hashes.append(numbered.sha(base.encoded(request)))
    if backend.identity() != identity:
        raise BackendError("Model identity changed during the independent audit.")
    result["scope_audit"] = {"initial_reading": initial, "independent_reading": verified}
    result["usage"].update(review_usage)
    result["method"].update(reading_protocol="independent-scope-audit-v1",
                            script_sha256=numbered.sha(Path(__file__).read_bytes()),
                            request_sha256=numbered.sha(base.encoded(hashes)))
    return result
