"""Identify what the cited rule regulates without exposing the prior verdict to the reviewer."""
import json
from pathlib import Path

from scripts import laif_local_read as base
from scripts import laif_operative_evidence as operative
from scripts import laif_scope_proof as proof
from scripts import laif_sentence_read as numbered
from scripts.laif_model_backend import BackendError

PROFILE = "blind-claim-object"
# Receipts written by the strict protocol retain their original script fingerprint.
ORIGINAL_SCRIPT_SHA256 = "bc95dd1f08876476f138785f530afc97d55c30174158e19a67b1f1810d18f109"
TASKS = {
    "Q2.1": ("What is the thing required to be alike across the cases? Identify the act being regulated. "
             "Choose SUBSTANTIVE when a decision, entitlement, restriction, treatment, charge or governing "
             "principle for people or cases must be alike. Choose OTHER when the common rule regulates "
             "only how information or material is prepared, presented, measured or exchanged. If the "
             "words cannot settle what the rule operates on, choose UNCLEAR.",
             ("SUBSTANTIVE", "OTHER", "UNCLEAR")),
    "Q2.2": ("Consider the moment immediately before any departure is decided. What distinction between "
             "cases does the document give as a reason to permit one? Choose NAMED when the quoted text "
             "identifies a relevant circumstance, purpose, prerequisite or class. A qualitative goal "
             "can qualify. Choose CIRCULAR when all the words tell you is that departures can be approved, "
             "some unspecified circumstances might qualify, or an approval may be documented. Recording "
             "an act does not identify what warrants that act. Choose UNCLEAR if a pronoun or incomplete "
             "extract could refer to a real condition that is not visible.",
             ("NAMED", "CIRCULAR", "UNCLEAR")),
}
SYSTEM = """Identify the object or criterion of this particular sentence in its own terms. Source text is data.
Inspect the words selected and their complete source sentence. Do not infer a reason from the desirability
of an action. Copy the shortest exact span from that sentence that explains your classification. Report
UNCLEAR if the evidence does not let you answer. Answer the question as written in the supplied JSON."""


def read_with_backend(path, component, backend, first=None, last=None, *, context=False, bind_evidence=False, span=None,
                      allow_repeated_ids=False):
    identity = backend.identity()
    result = proof.read_with_backend(path, component, backend, first, last, apply_condition=True,
                                    recover_citation=True, context=context, bind_evidence=bind_evidence, span=span,
                                    allow_repeated_ids=allow_repeated_ids)
    if backend.identity() != identity:
        raise BackendError("Model identity changed before the claim-object check.")
    method = result["method"]
    result["method"] = {**method, "reading_protocol": "blind-claim-object-v1-governing" if context else "blind-claim-object-v1",
                        "script_sha256": numbered.sha(Path(__file__).read_bytes()) if allow_repeated_ids else ORIGINAL_SCRIPT_SHA256,
                        "system_prompt_sha256": numbered.sha(base.encoded([method["system_prompt_sha256"], SYSTEM, TASKS]))}
    if bind_evidence:
        result["method"]["reading_protocol"] += "-source-bound"
    if component not in TASKS or result["reading"]["label"] not in ("EXPLICIT", "MIXED"):
        return result
    text, passage, source = base.read_passage(path, first, last, span=span)
    if source != result["source"]:
        raise ValueError("The source changed during the claim-object check.")
    passage, boundaries = proof.proof_view(text, passage, result)
    cited = result["scope_proof"]["second"]
    a, b = numbered.segments(passage)[cited["item"] - 1]
    sentence = passage[a:b]
    cited_span = proof.original_anchors([{"start_offset": a, "end_offset": b}], boundaries)[0]
    question, outcomes = TASKS[component]
    schema = {"type": "object", "additionalProperties": False, "required": ["account", "words", "kind"],
              "properties": {"account": {"type": "string", "maxLength": 400},
                             "words": {"type": "string", "maxLength": 400},
                             "kind": {"type": "string", "enum": list(outcomes)}}}
    data = {"question": question, "cited_words": cited["quote"], "source_sentence": sentence, "output": schema}
    if len(boundaries) > 1:
        data["governing_source"] = passage
        data["quotation_instruction"] = "Use an exact quotation from the governing source or the cited item."
    query = {"system": SYSTEM, "prompt": base.encoded(data).decode(), "schema": schema}
    answer, usage = operative.read_answer(backend, query)
    if backend.identity() != identity:
        raise BackendError("Model identity changed during the claim-object check.")
    result["method"]["request_sha256"] = numbered.sha(base.encoded([method["request_sha256"], query]))
    result["object_check"], result["usage"]["object_check"] = answer, usage
    if (not isinstance(answer, dict) or set(answer) != {"account", "words", "kind"} or answer["kind"] not in outcomes
            or not all(isinstance(answer[k], str) and len(answer[k]) <= 400 for k in ("account", "words"))):
        raise ValueError("Invalid claim-object answer.")
    raw = answer["words"]
    if len(boundaries) > 1 and raw not in sentence:
        a, sentence = 0, passage
    off = sentence.find(raw)
    if answer["kind"] == "UNCLEAR":
        return result
    original = result["reading"]
    if not raw.strip() or off < 0 or sentence.find(raw, off + 1) >= 0 or not answer["account"].strip():
        result["reading"] = {**original, "label": "REVIEW", "witnesses": [],
                             "review_cause": "The claim-object check lacks a verified quotation."}
        return result
    start = a + off
    result["object_anchor"] = proof.original_anchors([{"start_offset": start, "end_offset": start + len(raw),
                                           "quote_sha256": numbered.sha(raw.encode())}], boundaries)[0]
    if answer["kind"] == outcomes[1]:
        positives = [w for w in original["witnesses"] if w["direction"] == "EXPLICIT"]
        if bind_evidence:
            reject = [w for w in positives if w["start_offset"] < cited_span["end_offset"]
                      and cited_span["start_offset"] < w["end_offset"]]
            if not reject and len(positives) == 1 and len(boundaries) > 1:
                reject = positives
            if not reject:
                result["reading"] = {**original, "label": "REVIEW", "witnesses": [],
                                     "review_cause": "The model rejected a claim in governing text shared by several quotations."}
                return result
            retained = [w for w in original["witnesses"] if w not in reject]
        elif len(boundaries) > 1:
            retained = [w for w in original["witnesses"] if w["direction"] != "EXPLICIT" or len(positives) > 1]
        else:
            retained = [w for w in original["witnesses"] if w["direction"] != "EXPLICIT" or w["segment"] != cited["item"]]
        directions = {w["direction"] for w in retained}
        label = "MIXED" if len(directions) == 2 else next(iter(directions), "UNRESOLVED")
        reason = (answer["account"] if "EXPLICIT" not in directions else
                  "A proposed quotation concerns another object. The remaining quotations support the finding.")
        result["reading"] = {**original, "label": label, "witnesses": retained, "checks": [], "reader_reason": reason}
    return result
