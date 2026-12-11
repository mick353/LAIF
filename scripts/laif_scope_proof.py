"""Require source evidence for each necessary part of a positive component reading."""
import json
from pathlib import Path

from scripts import laif_local_read as base
from scripts import laif_operative_evidence as operative
from scripts import laif_sentence_read as numbered
from scripts.laif_model_backend import BackendError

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


def proof_view(text, passage, result):
    """Rebuild one governing scope from exact original slices, with a reversible offset map."""
    source = result["source"]
    parts = [(source["start_offset"], source["start_offset"] + len(passage))]
    scopes = {tuple(sorted(set(w.get("governed_by_offsets", [])) | set(w.get("references_offsets", []))))
              for w in result["reading"]["witnesses"] if w["direction"] == "EXPLICIT"}
    if len(scopes) > 1:
        return None, []
    context_rows = {r["start"]: r for field in ("governing_context", "referenced_context")
                    for r in result.get(field, [])}
    for start in next(iter(scopes), ()):
        row = context_rows[start]
        if text[start:row["end"]] != row["text"]:
            raise ValueError("Governing text no longer matches the original document.")
        parts.append((start, row["end"]))
    if len(parts) == 1:
        return passage, [(0, len(passage), source["start_offset"])]
    pieces, boundaries = [], []
    cursor = 0
    for start, end in sorted(set(parts)):
        fragment = text[start:end]
        pieces.append(fragment)
        boundaries.append((cursor, cursor + len(fragment), start))
        cursor += len(fragment) + 1
    return "\n".join(pieces), boundaries


def original_anchors(anchors, boundaries):
    mapped = []
    for row in anchors:
        start, end = row["start_offset"], row["end_offset"]
        part = next(((a, source) for a, b, source in boundaries if a <= start < end <= b), None)
        if part is None:
            raise ValueError("Proof crosses disjoint source ranges.")
        a, source = part
        mapped.append({**row, "start_offset": source + start - a, "end_offset": source + end - a})
    return mapped


def bind_support(result):
    """Attach a confirmed positive only to its original, source-verified supporting witnesses."""
    original = result["reading"]
    anchors = result.get("proof_anchors", []) + result.get("application_anchors", [])
    if not anchors or original["label"] not in ("EXPLICIT", "MIXED"):
        return
    references = {r["start"]: r for field in ("governing_context", "referenced_context")
                  for r in result.get(field, [])}
    supported = []
    attached = set()
    for w in original["witnesses"]:
        if w["direction"] != "EXPLICIT":
            supported.append(w)
            continue
        direct = {i for i, p in enumerate(anchors) if w["start_offset"] <= p["start_offset"] < p["end_offset"] <= w["end_offset"]}
        if not direct:
            continue
        supported.append(w)
        attached.update(direct)
        for key in (*w.get("governed_by_offsets", []), *w.get("references_offsets", [])):
            r = references[key]
            attached.update(i for i, p in enumerate(anchors) if r["start"] <= p["start_offset"] < p["end_offset"] <= r["end"])
    if len(attached) != len(anchors):
        result["reading"] = {**original, "label": "REVIEW", "witnesses": [],
                             "review_cause": "The verified source facts do not belong to the proposed positive quotation and its governing text."}
    else:
        result["reading"] = {**original, "witnesses": supported}


def read_with_backend(path, component, backend, first=None, last=None, *, apply_condition=False, context=False,
                      recover_citation=False, bind_evidence=False, span=None, allow_repeated_ids=False):
    identity = backend.identity()
    result = operative.read_with_backend(path, component, backend, first, last, resolve_mixed=True, context=context,
                                         span=span, allow_repeated_ids=allow_repeated_ids)
    if backend.identity() != identity:
        raise BackendError("Model identity changed during the initial selection.")
    original = result["reading"]
    check = component in PARTS and original["label"] in ("EXPLICIT", "MIXED")
    method = result["method"].copy()
    protocol = "source-scope-proof-v3" if recover_citation else "source-scope-proof-v2" if apply_condition else "source-scope-proof-v1"
    result["method"] = {**method, "reading_protocol": protocol,
                        "script_sha256": numbered.sha(Path(__file__).read_bytes()),
                        "system_prompt_sha256": numbered.sha(base.encoded([method["system_prompt_sha256"], SYSTEM, PARTS]
                                                                          + ([APPLICATION] if apply_condition else [])))}
    if context:
        result["method"]["reading_protocol"] += "-governing"
    if bind_evidence:
        result["method"]["reading_protocol"] += "-source-bound"
    if not check:
        return result
    text, passage, source = base.read_passage(path, first, last, span=span)
    if source != result["source"] or identity != backend.identity():
        raise ValueError("Source or model changed during proof verification.")
    passage, boundaries = proof_view(text, passage, result)
    if passage is None:
        result["proof_scope_limit"] = "The positive quotations have different governing provisions."
        result["prior_reading"] = original
        result["reading"] = {**original, "label": "REVIEW", "witnesses": [], "review_cause": result["proof_scope_limit"]}
        return result
    query = request(component, passage)
    result["method"]["request_sha256"] = numbered.sha(base.encoded([method["request_sha256"], query]))
    proof, usage = operative.read_answer(backend, query)
    if backend.identity() != identity:
        raise BackendError("Model identity changed during the scope proof.")
    result.update(prior_reading=original, scope_proof=proof, usage={"selection": result["usage"], "proof": usage})
    try:
        sufficient, anchors = assess(proof, passage, {"start_offset": 0})
        result["proof_anchors"] = original_anchors(anchors, boundaries)
        if sufficient and apply_condition and component == "Q2.2":
            application = application_request(passage)
            applied, usage = operative.read_answer(backend, application)
            if backend.identity() != identity:
                raise BackendError("Model identity changed during the application check.")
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
            cited = {"item": applied["item"], "quote": applied["quote"]}
            if (recover_citation and identified and type(cited["item"]) is int and cited["item"] == 0
                    and isinstance(cited["quote"], str) and cited["quote"].strip()
                    and cited["quote"] in proof["second"]["quote"] and passage.count(cited["quote"]) == 1):
                # A missing item number can be reconstructed without a new interpretation only when
                # the exact words lie within the earlier, verified ground for this same departure.
                cited["item"] = proof["second"]["item"]
                result["recovered_application_item"] = cited["item"]
            sufficiency = {"first": proof["first"], "second": cited,
                           "counterexample": "EXCLUDED" if identified else "POSSIBLE", "reason": applied["difference"]}
            sufficient, anchors = assess(sufficiency, passage, {"start_offset": 0})
            result["application_anchors"] = original_anchors(anchors, boundaries)
            if not sufficient:
                proof = {**proof, "reason": applied["difference"]}
    except BackendError:
        raise
    except ValueError as exc:
        result["reading"] = {**original, "label": "REVIEW", "witnesses": [], "review_cause": str(exc)}
        return result
    if not sufficient:
        contrary = [w for w in original["witnesses"] if w["direction"] == "CONTRARY"]
        result["reading"] = {**original, "label": "CONTRARY" if contrary else "UNRESOLVED",
                             "witnesses": contrary, "checks": [], "reader_reason": proof["reason"]}
    elif bind_evidence:
        bind_support(result)
    return result
