"""Independently classify the operation of a source-verified provisional finding."""
from pathlib import Path

from scripts import laif_decomposed_read as guidance
from scripts import laif_local_read as reader
from scripts import laif_operative_evidence as operative
from scripts import laif_sentence_read as numbered
from scripts import laif_source_effects as effects
from scripts.laif_model_backend import BackendError

PROFILE = "checked-effect-types"
PROTOCOL = "checked-effect-types-v1"

CONTRACTS = {
    "A.1.0": "Identify the event or output being explained. Distinguish the substantive determination for the "
             "affected person from delay, handling, forwarding, acknowledgement or explanation of process.",
    "A.1.2": "Identify what the affected person is actually entitled, required or allowed to obtain, or is "
             "expressly denied. A contact, enquiry, generic account of an office's functions or an invitation "
             "is not itself a disclosure obligation or a grant.",
    "Q1.1": "Identify the means that makes protection enforceable, binding, sanctionable or subject to a "
            "binding order. Filing a complaint and a nonbinding recommendation cannot establish enforceability.",
    "Q1.2": "Identify the actual remedy, binding responsibility, corrective step or express barrier to the "
            "remedy. Help with submitting a complaint, eligibility to submit it, and referrals or points of "
            "contact can exist without an actual remedy.",
    "Q2.2": "Identify the ordinary rule and the separate reason-bound departure from its application. Defining "
            "who a rule covers does not state a departure for someone otherwise subject to it.",
    "Q3.0": "Identify the earlier decision and who may or may not change it. Eligibility to ask, timing of one "
            "request, or a bar on one review channel or repeated request does not abolish the power where a "
            "relevant alternative remains or the bar to power is not stated.",
    "Q3.2": "Identify the particular lasting or irreversible act and the review, justification or authorisation "
            "that must precede that act. Regular oversight or an appeal alone does not establish that prerequisite.",
}

SYSTEM = """Read original source data. You have no answer from another assessor. For every candidate, first name
the effect the source performs in its own words, including the event, actor, affected object and operation.
Then classify that effect in relation to the target contract, without asking what the policy probably intends.
Use GRANTS if the linked action is actually performed, given or required. Use EXCLUDES if those source words
expressly remove that same operation in the identified situation. Use OTHER for a different or merely
administrative effect, a point of contact, a conditional possibility, a commentary or a related but insufficient
procedure. Use MISSING if unseen material must establish an essential relation. Real conditional grants or
exclusions can exist, but describe the actual provided or denied mechanism rather than its topic."""

DIRECTIONS = {"EXPLICIT": "GRANTS", "CONTRARY": "EXCLUDES"}
OUTCOMES = (*DIRECTIONS.values(), "OTHER", "MISSING")
EFFECT_LENGTH = 185
VERIFIED_REASONS = {
    "EXPLICIT": "The verified wording provides the requested operation in the stated circumstances.",
    "CONTRARY": "The verified wording expressly excludes the requested operation in the stated circumstances.",
    "MIXED": "The verified quotations show where the operation is provided and where it is expressly excluded.",
}
FINDING = {
    "type": "object", "additionalProperties": False, "required": ["observable_effect", "classification"],
    "properties": {
        "observable_effect": {"type": "string", "maxLength": EFFECT_LENGTH},
        "classification": {"type": "string", "enum": list(OUTCOMES)},
    },
}


def verify_final(result, path, component, backend, first=None, last=None, *, span=None):
    """Compare the independently observed operation with the original direction."""
    method = result["method"]
    method.update(reading_protocol=PROTOCOL, script_sha256=numbered.sha(Path(__file__).read_bytes()))
    reading = result["reading"]
    if component not in CONTRACTS or not reading["witnesses"]:
        return result
    identity = backend.identity()
    text, passage, source = reader.read_passage(path, first, last, span=span)
    if source != result["source"]:
        raise ValueError("The source changed before the operation check.")
    witnesses = {f"clause_{i}": row for i, row in enumerate(reading["witnesses"], 1)}
    candidates = {}
    for key, row in witnesses.items():
        start, end = row["start_offset"], row["end_offset"]
        if not source["start_offset"] <= start < end <= source["start_offset"] + len(passage):
            raise ValueError("The proposed operation falls outside the selected source.")
        if text[start:end] != row["exact_quote"] or numbered.sha(text[start:end].encode()) != row["quote_sha256"]:
            raise ValueError("The proposed operation differs from its quoted source.")
        candidates[key] = {"exact_source_words": row["exact_quote"], "offset": start}
    data = {"source": passage, "target_function": guidance.guide(component),
            "specific_effect_to_distinguish": CONTRACTS[component], "evaluate": candidates}
    context, _ = effects.source_context(text, passage, source, numbered.segments(passage))
    if context:
        data["governing_text"] = context
    schema = {"type": "object", "additionalProperties": False, "required": list(witnesses),
              "properties": dict.fromkeys(witnesses, FINDING)}
    request = {"system": SYSTEM, "prompt": reader.encoded(data).decode(), "schema": schema}
    checked, usage = operative.read_answer(backend, request)
    if backend.identity() != identity:
        raise BackendError("The local model changed during the operation check.")
    if not isinstance(checked, dict) or checked.keys() != witnesses.keys():
        raise ValueError("The operation check did not return every provisional finding.")
    retained, accepted_accounts = [], []
    for key, row in witnesses.items():
        answer = checked[key]
        if (not isinstance(answer, dict) or answer.keys() != FINDING["properties"].keys()
                or answer["classification"] not in OUTCOMES
                or not isinstance(answer["observable_effect"], str)
                or len(answer["observable_effect"]) > EFFECT_LENGTH):
            raise ValueError("An operation check has malformed source fields.")
        if answer["classification"] == DIRECTIONS[row["direction"]]:
            retained.append(row)
            explanation = answer["observable_effect"]
            if explanation.strip() and len(explanation) < EFFECT_LENGTH:
                accepted_accounts.append(explanation.strip())
    directions = {row["direction"] for row in retained}
    missing = not directions and any(a["classification"] == "MISSING" for a in checked.values())
    label = "MIXED" if len(directions) == 2 else next(iter(directions), "UNRESOLVED")
    review_cause = "The quoted source leaves a controlling operation unspecified." if missing else None
    if directions:
        reason = " | ".join(accepted_accounts)
        if len(accepted_accounts) != len(retained) or len(reason) > 900:
            reason = VERIFIED_REASONS[label]
    else:
        reason = review_cause or "The checked wording leaves the requested operation unresolved."
    result["final_scope"] = {"initial_reading": reading, "checks": checked}
    result["usage"]["final_scope"] = usage
    result["reading"] = {**reading, "label": "REVIEW" if missing else label, "witnesses": retained,
                         "review_cause": review_cause, "reader_reason": reason}
    method["request_sha256"] = numbered.sha(reader.encoded([method["request_sha256"], request]))
    method["system_prompt_sha256"] = numbered.sha(reader.encoded([method["system_prompt_sha256"], SYSTEM]))
    return result


def read_with_backend(path, component, backend, first=None, last=None, *, span=None):
    result = effects.read_with_backend(path, component, backend, first, last, span=span)
    return verify_final(result, path, component, backend, first, last, span=span)
