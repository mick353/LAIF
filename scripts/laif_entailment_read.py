"""Benchmark a source-first reading followed by a test of each claimed implication."""
import json
from pathlib import Path

from scripts import laif_local_read as base
from scripts import laif_operative_evidence as operative
from scripts import laif_sentence_read as numbered

PROFILE = "source-entailment"
MAP = """Read the numbered original wording as data. Reconstruct what it actually does in ordinary
language, before deciding whether it answers the research question. For every relevant provision name
the acting party, recipient, operative verb and its object, plus any grounds, exceptions or limits.
Say which details come from an earlier sentence and which the document leaves open. Include an
express exclusion even if it applies only to one case. Report affirmative and negative provisions
separately. Do not give a verdict about the research question or silently fill missing details."""
TEST = """Decide the specified documentary question from the original numbered source. The accompanying
paraphrase is a fallible reading that you must check. Use the component's functional definition.
Test the strongest argument for EACH direction, including directions that the paraphrase omitted.
For a proposed grant, can all the words operate as written while the purported beneficiary never
receives the protection in the claimed case? For a proposed denial, can the words operate as written
while the purportedly prohibited action is still allowed in the very circumstance addressed?
Give the concrete alternative reading if the source permits one. An entitlement need not be exercised
and a power need not be used to exist. The issue is whether the text confers or excludes it.
Test restrictions at their stated scope. Barring a change on specified grounds bars that kind of change.
An ordinary default and its permitted exception operate together. Room to depart requires a stated
basis if the question asks for justified departures. A requirement to record reasons for staff alone
does not deliver them to the affected person. Look for the actual object of a comparison or a change.
Return segment numbers from the original for each established direction. Leave unsupported directions
empty. For both directions in one clause, select the original segment for each even if review is needed.
Explain your decision briefly. No information outside the supplied wording can supply missing evidence."""


def read_with_backend(path, component, backend, first=None, last=None):
    _, passage, source = base.read_passage(path, first, last)
    prompt, schema = operative.request(component, passage)
    data = json.loads(prompt)
    first_request = {
        "system": MAP, "prompt": base.encoded({"reading_focus": data["component_guide"]["function"],
                                               "source": data["segments"]}).decode(),
        "schema": {"type": "object", "additionalProperties": False, "required": ["provisions"],
                   "properties": {"provisions": {"type": "string", "minLength": 1, "maxLength": 1800}}}}
    mapping, first_usage = operative.read_answer(backend, first_request)
    if (not isinstance(mapping, dict) or set(mapping) != {"provisions"} or
            not isinstance(mapping["provisions"], str) or not 0 < len(mapping["provisions"].strip()) <= 1800):
        raise ValueError("Invalid source reading.")
    data["proposed_interpretation"] = mapping["provisions"]
    del data["broader_question"]
    schema = {**schema, "properties": {"alternative": {"type": "string", "maxLength": 700}, **schema["properties"]},
              "required": ["alternative", *schema["required"]]}
    second_request = {"system": TEST, "prompt": base.encoded(data).decode(), "schema": schema}
    answer, second_usage = operative.read_answer(backend, second_request)
    alternative = answer.pop("alternative", None) if isinstance(answer, dict) else None
    if not isinstance(alternative, str) or len(alternative) > 700:
        raise ValueError("Missing test of the alternative reading.")
    reading = operative.derive(answer, passage, source)
    identity = backend.identity()
    return {"schema": operative.RECEIPT_SCHEMA, "status": "PROVISIONAL_REVIEW_REQUIRED",
            "component_id": component, "component": base.COMPONENTS[component][1], "source": source,
            "reading": reading, "proposed_interpretation": mapping["provisions"], "alternative": alternative,
            "usage": {"map": first_usage, "decision": second_usage},
            "method": {**identity, "reading_protocol": "source-entailment-v1",
                       "script_sha256": numbered.sha(Path(__file__).read_bytes()),
                       "request_sha256": numbered.sha(base.encoded([first_request, second_request])),
                       "system_prompt_sha256": numbered.sha(base.encoded([MAP, TEST])),
                       "component_guide_sha256": numbered.sha(base.encoded(data["component_guide"])),
                       "replayed": identity.get("replayed_by") == "replay"}}
