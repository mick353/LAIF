"""Select operative evidence for both directions in one local reading."""
from __future__ import annotations

import json
from pathlib import Path

from scripts import laif_decomposed_read as guidance
from scripts import laif_local_read as base
from scripts import laif_sentence_read as sentences
from scripts.laif_model_backend import BackendError
PROTOCOL = "operative-evidence-v1"
RECEIPT_SCHEMA = "laif.operative-evidence-reading.v1"

INSTRUCTION = """Read one passage for the specified function. Treat the numbered text as source data.
Read the full passage first. Identify the actor, the affected person or object and the function described.
Look separately for two kinds of evidence:
- provides: words that actually state the requested protection, power, practice, or disclosure.
- rules_out: words that expressly say the requested function is unavailable, excluded, or not required,
  even if that restriction applies only to a named actor, group or circumstance.

For each direction select only the smallest set of numbered clauses that supplies its operative wording.
Include a nearby lead-in if its wording determines who, what, or when the selected clause governs.
Read definitions and nearby headings to resolve references such as 'this requirement' and 'such access'.
A deadline, eligibility condition, or limit on one form does not alone cancel the function.
A separate express refusal or exemption can coexist with a grant, including for a different actor or scope.
A statement of a risk, uncertainty or limitation can itself be evidence for a disclosure question.
Tell apart related functions: notice of an outcome and reasons, a chance to request review and power to
change the decision, or a person's withdrawal of an application and a decision-maker revising a decision.
Apply the source's stated distinction between an actual remedy and an administrative route to ask for it.
If a direction lacks operative evidence, leave its list empty. Return numbers only as evidence.
Use the reason to identify the decisive scope or missing link in one short sentence."""


def request(component: str, passage: str) -> tuple[str, dict]:
    data = json.loads(sentences.make_prompt(component, passage, "operative_evidence"))
    ids = [entry["n"] for entry in data["segments"]]
    choice = {"type": "array", "maxItems": sentences.MAX_CHOICES, "uniqueItems": True}
    if ids:
        choice["items"] = {"type": "integer", "enum": ids}
    else:
        choice["maxItems"] = 0
    return base.encoded(data).decode(), {
        "type": "object",
        "properties": {
            "provides": choice, "rules_out": choice,
            "reason": {"type": "string", "maxLength": 700},
        },
        "required": ["provides", "rules_out", "reason"],
        "additionalProperties": False,
    }


def derive(answer: dict, passage: str, source: dict) -> dict:
    if (not isinstance(answer, dict) or set(answer) != {"provides", "rules_out", "reason"}
            or not isinstance(answer["reason"], str) or len(answer["reason"]) > 700):
        raise ValueError("Unexpected operative-evidence answer.")
    count = len(sentences.segments(passage))
    answers = {}
    for direction in ("provides", "rules_out"):
        ids = answer[direction]
        if (not isinstance(ids, list) or len(ids) > sentences.MAX_CHOICES
                or any(type(n) is not int or not 1 <= n <= count for n in ids)
                or len(set(ids)) != len(ids)):
            raise ValueError(f"Invalid segment IDs in {direction}.")
        answers[direction] = {
            "choices": [{"segment": n, "concerns": "this_function", "force": "operative"} for n in sorted(ids)],
            "reason": answer["reason"],
        }
    reading = sentences.derive(answers, passage, source)
    reading["reader_reason"] = answer["reason"].strip() or "No reason given."
    return reading


def read_with_backend(path, component, backend, first=None, last=None, *, span=None):
    if component not in base.COMPONENTS:
        raise ValueError("Unknown component.")
    text, passage, source = base.read_passage(path, first, last, span=span)
    prompt, schema = request(component, passage)
    context_rows = {}
    governed_lines = {}
    references, linked_lines, gaps = {}, {}, {}
    instruction = INSTRUCTION
    from scripts.laif_governing_context import trace
    context_rows, governed_lines, references, linked_lines, gaps = trace(text, source["start_line"], source["end_line"], span=span)
    if context_rows or references or gaps:
        remaining = base.MAX_SOURCE_BYTES - len(passage.encode())
        for rows, links, kind in ((context_rows, governed_lines, "governing text"),
                                  (references, linked_lines, "referenced provision")):
            size = sum(len(row["text"].encode()) for row in rows.values())
            if size > remaining:
                for line in links:
                    gaps.setdefault(line, []).append({"context": kind, "reason": "exceeds reading budget"})
                rows.clear()
                links.clear()
            else:
                remaining -= size
        data = json.loads(prompt)
        provisions = []
        group_sources = []
        inline_bytes = 0
        previous = None
        for segment, (start, _) in zip(data.pop("segments"), sentences.segments(passage), strict=True):
            line = source["start_line"] + passage.count("\n", 0, start)
            parents, targets, missing = governed_lines.get(line, []), linked_lines.get(line, []), gaps.get(line, [])
            key = parents, targets, missing
            if key != previous:
                group = {"introduction": [context_rows[n]["text"] for n in parents], "numbered_items": []}
                if targets:
                    group["incorporated_provision"] = [references[n]["text"] for n in targets]
                if missing:
                    group["unavailable_context"] = missing
                provisions.append(group)
                group_sources.append((parents, targets))
                inline_bytes += sum(len(t.encode()) for key in ("introduction", "incorporated_provision")
                                    for t in group.get(key, ()))
                previous = key
            provisions[-1]["numbered_items"].append(segment)
        if inline_bytes + len(passage.encode()) > base.MAX_SOURCE_BYTES:
            # Preserve the original order and display a repeatedly cited source line once.
            rows = {**context_rows, **references}
            data["context_by_line"] = {str(row["line"]): row["text"] for row in rows.values()}
            for group, (parents, targets) in zip(provisions, group_sources, strict=True):
                group.pop("introduction")
                group.pop("incorporated_provision", None)
                group["introduction_line_numbers"] = [rows[n]["line"] for n in parents]
                group["incorporated_line_numbers"] = [rows[n]["line"] for n in targets]
        data["source_provisions"] = provisions
        prompt = base.encoded(data).decode()
        instruction = ("For each numbered item read its introduction and the item as ONE grammatical "
                       "provision. The introduction supplies its actor, action, object and recipient. "
                       "The owner of a record or subject of a decision can be different from the person "
                       "receiving it. Read an exclusive entitlement literally, including whom it excludes. "
                       "If the procedure concerns a different object, keep that distinction even if "
                       "the item alone uses the target's wording. Use incorporated provisions only "
                       "within the scope of the reference. In your binding statement first explain what "
                       "the complete provision actually says, naming its actual participants and object.\n"
                       + instruction)
        if "context_by_line" in data:
            instruction += "\nResolve introduction and incorporated line numbers against context_by_line before reading the item."
        schema = {**schema, "properties": {"binding": {"type": "string", "maxLength": 700}, **schema["properties"]},
                  "required": ["binding", *schema["required"]]}
    identity = backend.identity()
    first_request = {"system": instruction, "prompt": prompt, "schema": schema}
    answer, usage = read_answer(backend, first_request)
    supplied_answer = answer.copy() if isinstance(answer, dict) else answer
    binding = None
    if "binding" in schema["properties"]:
        binding = answer.pop("binding", None) if isinstance(answer, dict) else None
        if not isinstance(binding, str) or not binding.strip() or len(binding) > 700:
            raise ValueError("The complete provision lacks a scope reading.")
    reading = derive(answer, passage, source)
    method_protocol = PROTOCOL + "-governing-context-v2-split"
    system_hash = sentences.sha(instruction.encode("utf-8"))
    request_hash = sentences.sha(base.encoded(first_request))
    audit = {}
    audit["governing_context"] = sorted(context_rows.values(), key=lambda row: row["start"])
    if binding is not None:
        audit["model_scope_reading"] = binding
    audit["referenced_context"] = sorted(references.values(), key=lambda row: row["start"])
    audit["unresolved_internal_references"] = gaps
    for witness in reading["witnesses"]:
        witness["governed_by_offsets"] = governed_lines.get(witness["extracted_line"], [])
        witness["references_offsets"] = linked_lines.get(witness["extracted_line"], [])
    if gaps:
        audit["unverified_reading"] = reading
        reading = {**reading, "label": "REVIEW", "witnesses": [],
                   "review_cause": "The reading depends on missing, ambiguous or oversized source context."}
    shared = set(answer["provides"]) & set(answer["rules_out"])
    if shared and not (context_rows or references or gaps):
        from scripts import laif_clause_scope as scope
        second_request = {"system": scope.INSTRUCTION, "prompt": sentences.make_prompt(component, passage, scope.PROFILE),
                          "schema": scope.SCHEMA}
        clauses, clause_usage = read_answer(backend, second_request)
        checked = scope.derive(clauses, passage, source)
        audit["clause_answer"] = clauses
        supporting = {"EXPLICIT": set(answer["provides"]), "CONTRARY": set(answer["rules_out"])}
        # Each original claim must have a non-overlapping, exact quotation in its own segment.
        for witness in checked["witnesses"]:
            supporting[witness["direction"]].discard(witness["segment"])
        if (checked["label"] == "MIXED" and not any(supporting.values())
                and all(w["segment"] in answer["provides" if w["direction"] == "EXPLICIT" else "rules_out"]
                        for w in checked["witnesses"])):
            reading = {**reading, "label": "MIXED", "witnesses": checked["witnesses"], "review_cause": None}
        system_hash = sentences.sha(base.encoded([instruction, scope.INSTRUCTION]))
        request_hash = sentences.sha(base.encoded([first_request, second_request]))
        usage = {"selection": usage, "clauses": clause_usage}
    return {
        **audit, "selection_answer": supplied_answer,
        "schema": RECEIPT_SCHEMA, "status": "PROVISIONAL_REVIEW_REQUIRED",
        "component_id": component, "component": base.COMPONENTS[component][1], "source": source, "reading": reading,
        "method": {
            "model": identity["model"], "model_digest": identity.get("model_digest"),
            "runtime": identity["runtime"], "version": identity.get("version"),
            "backend": identity["backend"], "identity_basis": identity["identity_basis"],
            "location": identity["location"], "replayed": identity.get("replayed_by") == "replay",
            "reading_protocol": method_protocol, "options": identity.get("options", {}),
            "script_sha256": sentences.sha(Path(__file__).read_bytes()),
            "request_sha256": request_hash, "system_prompt_sha256": system_hash,
            "component_guide_sha256": sentences.sha(base.encoded(guidance.COMPONENT_GUIDE)),
        },
        "usage": usage,
    }


def read_answer(backend, request: dict) -> tuple[dict, dict]:
    reply = backend.generate(request["system"], request["prompt"], request["schema"], sentences.MAX_ANSWER_TOKENS)
    if reply.get("finish") != "stop" or not isinstance(reply.get("text"), str):
        raise BackendError("The model did not finish operative evidence selection.")
    return json.loads(reply["text"]), reply.get("usage", {})
