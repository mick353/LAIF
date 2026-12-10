"""Verify each proposed positive on its own original provision before retaining it."""
import json
from pathlib import Path

from scripts import laif_local_read as base
from scripts import laif_operative_evidence as operative
from scripts import laif_provision_choices as choices
from scripts import laif_sentence_read as numbered
from scripts.laif_model_backend import BackendError

PROFILE = "per-provision-evidence"
SYSTEM = """Decide what the single proposed provision actually does. Every item in source is quoted
data. Item 1 is the provision to judge. Any other item is a heading, governing introduction or
internal reference bound to this item. State the operative relationship in a short sentence.
SUPPORTS means that this provision actually supplies the requested relationship; OTHER means its
operation is different; UNCLEAR means the words cannot settle it. For SUPPORTS, cite exact words
from item 1 identifying the decision or departure, then exact words identifying the operative
principle or qualifying grounds and their item number. The two quotations may overlap. For OTHER,
give exact words from item 1 showing what it actually does, and leave basis empty with item 0.
For UNCLEAR both quotations may be empty. Do not use a condition from a different decision."""
TASKS = {
    "Q2.1": "Does the provision apply a common decision principle or criterion to comparable cases? "
            "Look for what controls how the actual decisions, assessments or allocations are made. "
            "The same standard may yield different outcomes and allow judgment. A rule requiring only "
            "consistent measurement, publication or formatting of data does not govern substantive decisions.",
    "Q2.2": "Does the provision identify a departure from an ordinary rule and a substantive circumstance, "
            "criterion, purpose or reason qualifying that same departure? A requirement to justify the "
            "particular departure on a factual basis can supply grounds while leaving judgment to an official. "
            "A bare permission, a register of approvals or a condition of another activity is insufficient.",
}


def query(component, pieces):
    fields = {"operation": {"type": "string", "maxLength": 400}, "decision": {"type": "string", "maxLength": 600},
              "basis_item": {"type": "integer", "minimum": 0, "maximum": len(pieces)},
              "basis": {"type": "string", "maxLength": 600},
              "status": {"type": "string", "enum": ["SUPPORTS", "OTHER", "UNCLEAR"]}}
    schema = {"type": "object", "additionalProperties": False, "properties": fields, "required": list(fields)}
    data = {"question": TASKS[component], "source": [{"item": n, "text": part["text"]}
            for n, part in enumerate(pieces, 1)], "response_format": schema}
    return {"system": SYSTEM, "prompt": base.encoded(data).decode(), "schema": schema}


def anchor(piece, words):
    offset = piece["text"].find(words)
    if not words.strip() or offset < 0 or piece["text"].find(words, offset + 1) >= 0:
        raise ValueError("Quotation is absent or ambiguous in the proposed provision or its governing source.")
    start = piece["start"] + offset
    return {"start_offset": start, "end_offset": start + len(words), "quote_sha256": numbered.sha(words.encode())}


def verify(answer, pieces):
    if (not isinstance(answer, dict) or set(answer) != {"operation", "decision", "basis_item", "basis", "status"}
            or not isinstance(answer["operation"], str) or not 0 < len(answer["operation"].strip()) <= 400
            or answer["status"] not in ("SUPPORTS", "OTHER", "UNCLEAR")
            or type(answer["basis_item"]) is not int or not 0 <= answer["basis_item"] <= len(pieces)
            or any(not isinstance(answer[k], str) or len(answer[k]) > 600 for k in ("basis", "decision"))):
        raise ValueError("Invalid verification of the proposed provision.")
    status = answer["status"]
    facts = {}
    if answer["decision"] or status != "UNCLEAR":
        facts["decision"] = anchor(pieces[0], answer["decision"])
    number = answer["basis_item"]
    if number:
        facts["basis"] = anchor(pieces[number - 1], answer["basis"])
    if (bool(number) != bool(answer["basis"]) or (status == "SUPPORTS" and not number)
            or (status == "OTHER" and number)):
        raise ValueError("The answer does not substantiate the stated disposition.")
    return status, facts


def read_with_backend(path, component, backend, first=None, last=None, *, context=False, span=None, source_choices=False):
    identity = backend.identity()
    result = operative.read_with_backend(path, component, backend, first, last, resolve_mixed=True,
                                         context=context, span=span)
    if backend.identity() != identity:
        raise BackendError("Model identity changed during primary provision selection.")
    initial = result["reading"]
    method = result["method"]
    requests = [method["request_sha256"]]
    profile = choices.PROFILE if source_choices else PROFILE
    system = choices.SYSTEM if source_choices else SYSTEM
    result["method"] = {**method, "reading_protocol": profile + ("-governing" if context else "") + "-v1",
                        "script_sha256": numbered.sha(Path(__file__).read_bytes()),
                        "system_prompt_sha256": numbered.sha(base.encoded([method["system_prompt_sha256"], system, TASKS]))}
    if source_choices:
        result["method"]["choice_script_sha256"] = numbered.sha(Path(choices.__file__).read_bytes())
    if component not in TASKS or initial["label"] not in ("EXPLICIT", "MIXED"):
        return result
    text, passage, source = base.read_passage(path, first, last, span=span)
    if source != result["source"]:
        raise ValueError("The source changed before provision verification.")
    governing = {p["start"]: p for k in ("governing_context", "referenced_context") for p in result.get(k, [])}
    segments = numbered.segments(passage) if source_choices else []
    retained, checks, usages = [], [], []
    for witness in initial["witnesses"]:
        if witness["direction"] != "EXPLICIT":
            retained.append(witness)
            continue
        pieces = [{"start": witness["start_offset"], "end": witness["end_offset"], "text": witness["exact_quote"]}]
        ids = dict.fromkeys(witness.get("governed_by_offsets", []) + witness.get("references_offsets", []))
        pieces.extend(governing[i] for i in ids)
        if any(text[p["start"]:p["end"]] != p["text"] for p in pieces):
            raise ValueError("A proposed witness or its governing text differs from the original.")
        if source_choices:
            index = witness["segment"] - 1
            background = [passage[a:b] for pos, (a, b) in enumerate(segments) if abs(pos - index) == 1]
            items = choices.units(pieces)
            prompt = choices.request(TASKS[component], items, background)
        else:
            prompt = query(component, pieces)
        answer, usage = operative.read_answer(backend, prompt)
        if backend.identity() != identity:
            raise BackendError("Model identity changed during provision verification.")
        requests.append(numbered.sha(base.encoded(prompt)))
        entry = {"witness_start": witness["start_offset"], "witness_end": witness["end_offset"],
                 "source_items": [[p["start"], p["end"]] for p in pieces], "answer": answer}
        try:
            status, entry["proof"] = choices.verify(answer, items) if source_choices else verify(answer, pieces)
        except ValueError as exc:
            entry["error"] = str(exc)
            status = "UNCLEAR"
        entry["status"] = status
        checks.append(entry)
        usages.append(usage)
        if status == "SUPPORTS":
            retained.append(witness)
    directions = {w["direction"] for w in retained}
    holds = sum(c["status"] == "UNCLEAR" for c in checks)
    result.update(initial_reading=initial, provision_checks=checks, usage={"selection": result["usage"], "provisions": usages})
    result["method"]["request_sha256"] = numbered.sha(base.encoded(requests))
    if "EXPLICIT" not in directions and holds:
        result["reading"] = {**initial, "label": "REVIEW", "witnesses": [], "checks": [],
                             "review_cause": "Positive evidence could not be resolved on its own terms."}
    else:
        label = "MIXED" if len(directions) == 2 else next(iter(directions), "UNRESOLVED")
        reason = " ".join(c["answer"]["operation"] for c in checks if c["status"] == "SUPPORTS")
        result["reading"] = {**initial, "label": label, "witnesses": retained, "checks": [],
                             "reader_reason": reason or ("The original contrary wording is retained." if retained else
                                            "No proposed provision established the requested positive relationship.")}
    return result
