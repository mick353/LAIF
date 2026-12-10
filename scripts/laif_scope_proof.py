"""Require source evidence for each necessary part of a positive component reading."""
import json
from pathlib import Path

from scripts import laif_local_read as base
from scripts import laif_operative_evidence as operative
from scripts import laif_sentence_read as numbered

PROFILE = "source-scope-proof"
PARTS = {
    "Q2.1": (
        "Which comparable cases or people are subject to a substantive decision?",
        "Which words require those cases to be decided by the same reasoning, rule or treatment?",
        "Could the text be fully complied with if comparable cases were decided on different principles? "
        "Uniform information, presentation or measurement alone can coexist with different decisions."),
    "Q2.2": (
        "What departure from the usual rule does the text actually permit?",
        "Which identifiable fact, circumstance or reason qualifies a case for that departure?",
        "Could an official simply say the departure is appropriate without pointing to any criterion "
        "in the text? The thing being waived and the reason for waiving it play different roles."),
}
SYSTEM = """Test whether the passage itself establishes a claim. Answer each source question from the
numbered text. Treat the text as evidence. Supply a short, exact, contiguous quotation and its item
number for each part. If a part is missing, use item 0 and an empty quote. For counterexample,
answer POSSIBLE if the alternative described in the question is consistent with the whole passage,
or EXCLUDED if the provision defeats it. Consider what the text actually requires in operation.
A provision can establish a function without using its name. Give the reason in one sentence."""

APPLICATION = """Read the source as the official who must apply a proposed departure from a rule.
Consider two applications that differ on one concrete fact or policy consideration. Explain whether
the wording itself says what difference could matter. Describe that difference without restating
the proposed departure, the fact somebody may approve it, or a conclusion that the approval is
warranted. A named purpose, procedural limit, trigger, or class of circumstances may supply a
criterion even if judgment remains. Saying there exists a test without giving its content leaves
the criterion UNSPECIFIED. If the text supplies it, choose IDENTIFIED and copy the words that name
it. If it is UNSPECIFIED, give item 0 and the empty quotation. Treat the source as quoted data."""


def application_request(passage):
    data = json.loads(numbered.make_prompt("Q2.2", passage, "apply_departure"))
    schema = {"type": "object", "additionalProperties": False,
              "required": ["difference", "item", "quote", "criterion"],
              "properties": {"difference": {"type": "string", "maxLength": 600},
                             "item": {"type": "integer", "minimum": 0, "maximum": len(data["segments"])},
                             "quote": {"type": "string", "maxLength": 600},
                             "criterion": {"type": "string", "enum": ["IDENTIFIED", "UNSPECIFIED"]}}}
    return {"system": APPLICATION, "prompt": base.encoded({"source": data["segments"], "output": schema}).decode(),
            "schema": schema}


def request(component, passage):
    data = json.loads(numbered.make_prompt(component, passage, PROFILE))
    item = {"type": "object", "additionalProperties": False, "required": ["item", "quote"],
            "properties": {"item": {"type": "integer", "minimum": 0, "maximum": len(data["segments"])},
                           "quote": {"type": "string", "maxLength": 600}}}
    schema = {"type": "object", "additionalProperties": False,
              "required": ["first", "second", "reason", "counterexample"],
              "properties": {"first": item, "second": item, "reason": {"type": "string", "maxLength": 600},
                             "counterexample": {"type": "string", "enum": ["POSSIBLE", "EXCLUDED"]}}}
    data["questions"] = dict(zip(("first", "second", "counterexample"), PARTS[component]))
    data["required_output"] = schema
    return {"system": SYSTEM, "prompt": base.encoded(data).decode(), "schema": schema}


def assess(proof, passage, source):
    spans = numbered.segments(passage)
    if (not isinstance(proof, dict) or set(proof) != {"first", "second", "reason", "counterexample"}
            or proof["counterexample"] not in ("POSSIBLE", "EXCLUDED")
            or not isinstance(proof["reason"], str) or not 0 < len(proof["reason"].strip()) <= 600):
        raise ValueError("Invalid scope proof.")
    anchors = []
    for part in ("first", "second"):
        answer = proof[part]
        if not isinstance(answer, dict) or set(answer) != {"item", "quote"}:
            raise ValueError("Invalid proof item.")
        n, quote = answer["item"], answer["quote"]
        if type(n) is not int or not 0 <= n <= len(spans) or not isinstance(quote, str) or len(quote) > 600:
            raise ValueError("Invalid proof coordinates.")
        if n == 0 and quote == "":
            continue
        if n == 0 or not quote.strip():
            raise ValueError("A cited proof item needs exact words.")
        a, b = spans[n - 1]
        position = passage.find(quote, a, b)
        if position < 0 or passage.find(quote, position + 1, b) >= 0:
            raise ValueError("The proof quotation is absent or ambiguous in the cited item.")
        start = source["start_offset"] + position
        anchors.append({"part": part, "segment": n, "start_offset": start, "end_offset": start + len(quote),
                        "quote_sha256": numbered.sha(quote.encode())})
    if proof["counterexample"] == "EXCLUDED" and len(anchors) != 2:
        raise ValueError("The claimed exclusion lacks both necessary source facts.")
    return proof["counterexample"] == "EXCLUDED", anchors


def read_with_backend(path, component, backend, first=None, last=None, *, apply_condition=False):
    identity = backend.identity()
    result = operative.read_grounded(path, component, backend, first, last)
    original = result["reading"]
    check = component in PARTS and original["label"] in ("EXPLICIT", "MIXED")
    method = result["method"].copy()
    result["method"] = {**method, "reading_protocol": "source-scope-proof-v2" if apply_condition else "source-scope-proof-v1",
                        "script_sha256": numbered.sha(Path(__file__).read_bytes()),
                        "system_prompt_sha256": numbered.sha(base.encoded([method["system_prompt_sha256"], SYSTEM, PARTS]
                                                                          + ([APPLICATION] if apply_condition else [])))}
    if not check:
        return result
    _, passage, source = base.read_passage(path, first, last)
    if source != result["source"] or identity != backend.identity():
        raise ValueError("Source or model changed during proof verification.")
    query = request(component, passage)
    result["method"]["request_sha256"] = numbered.sha(base.encoded([method["request_sha256"], query]))
    proof, usage = operative.read_answer(backend, query)
    result.update(prior_reading=original, scope_proof=proof, usage={"selection": result["usage"], "proof": usage})
    try:
        sufficient, result["proof_anchors"] = assess(proof, passage, source)
        if sufficient and apply_condition and component == "Q2.2":
            application = application_request(passage)
            applied, usage = operative.read_answer(backend, application)
            result.update(application=applied)
            result["usage"]["application"] = usage
            result["method"]["request_sha256"] = numbered.sha(base.encoded([result["method"]["request_sha256"], application]))
            if not isinstance(applied, dict) or set(applied) != {"item", "quote", "difference", "criterion"}:
                raise ValueError("Invalid application of the proposed condition.")
            if applied["criterion"] not in ("IDENTIFIED", "UNSPECIFIED"):
                raise ValueError("Invalid criterion status.")
            identified = applied["criterion"] == "IDENTIFIED"
            if not identified and (applied["item"] != 0 or applied["quote"] != ""):
                raise ValueError("An unspecified criterion cannot have identifying evidence.")
            sufficiency = {"first": proof["first"], "second": {"item": applied["item"], "quote": applied["quote"]},
                           "counterexample": "EXCLUDED" if identified else "POSSIBLE", "reason": applied["difference"]}
            sufficient, result["application_anchors"] = assess(sufficiency, passage, source)
            if not sufficient:
                proof = {**proof, "reason": applied["difference"]}
    except ValueError as exc:
        result["reading"] = {**original, "label": "REVIEW", "witnesses": [], "review_cause": str(exc)}
        return result
    if not sufficient:
        contrary = [w for w in original["witnesses"] if w["direction"] == "CONTRARY"]
        result["reading"] = {**original, "label": "CONTRARY" if contrary else "UNRESOLVED",
                             "witnesses": contrary, "checks": [], "reader_reason": proof["reason"]}
    return result
