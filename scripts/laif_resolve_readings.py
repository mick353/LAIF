"""Resolve divergent readings against the original wording on disclosed research packets."""
import json
from pathlib import Path

from scripts import laif_entailment_read as entailment
from scripts import laif_local_read as base
from scripts.laif_model_backend import BackendError
from scripts import laif_operative_evidence as operative
from scripts import laif_sentence_read as numbered

PROFILE = "resolve-evidence"
SYSTEM = """The proposed readings of this passage differ. Each can be mistaken. Return your own judgment
using only numbered original wording, including its operative context. Test both readings against
what would actually happen to the affected party in the concrete situation. Identify any extra
premise either reading needs: a different decision-maker, a different recipient, a different object,
an unidentified justification, or a provision outside the text. An actual function may be present
under another name. A bare reference does not establish the content of a missing rule.
Check whether a general rule is genuinely absolute or already includes the exception in question.
A stated exception on particular grounds is different from a refusal to make any exception, and
a limit on one party is different from a limit on another. Keep an express prohibition at its real
scope. Read all source items before selecting evidence. Provide the smallest original item numbers
establishing each direction. Give the source-based reason for your decision."""


def proposal(reading):
    return {"interpretation": reading["reader_reason"], "conclusion": reading["label"],
            "evidence": [{"item": w["segment"], "effect": w["direction"]} for w in reading["witnesses"]]}


def read_with_backend(path, component, backend, first=None, last=None):
    transport = backend
    pinned = transport.identity()
    replies = {}

    class PassageCalls:
        def identity(self):
            if transport.identity() != pinned:
                raise BackendError("Model identity changed between readings of the same passage.")
            return pinned

        def generate(self, system, prompt, schema, limit):
            self.identity()
            key = numbered.sha(base.encoded([system, prompt, schema, limit]))
            if key not in replies:
                replies[key] = transport.generate(system, prompt, schema, limit)
            return replies[key]

    backend = PassageCalls()
    left = entailment.read_with_backend(path, component, backend, first, last)
    right = operative.read_typed(path, component, backend, first, last)
    # For a component without specialised relationship questions this is already the base reading.
    primary = (right if right["method"]["reading_protocol"].startswith(operative.PROTOCOL) else
               operative.read_grounded(path, component, backend, first, last))
    if not (primary["source"] == left["source"] == right["source"]):
        raise ValueError("The source changed between the two readings.")
    reading = primary["reading"]
    candidates = [primary, left] if primary is right else [primary, left, right]
    used = [item["method"]["request_sha256"] for item in candidates]
    usage = {"proposals": [item["usage"] for item in candidates]}
    if any(item["reading"]["label"] != reading["label"] for item in candidates):
        _, passage, source = base.read_passage(path, first, last)
        if source != left["source"]:
            raise ValueError("The source changed before the alternative readings could be checked.")
        prompt, schema = operative.request(component, passage)
        data = json.loads(prompt)
        data["alternatives"] = sorted([proposal(item["reading"]) for item in candidates], key=base.encoded)
        request = {"system": SYSTEM, "prompt": base.encoded(data).decode(), "schema": schema}
        final, usage["resolution"] = operative.read_answer(backend, request)
        reading = operative.derive(final, passage, source)
        used.append(numbered.sha(base.encoded(request)))
    return {**left, "reading": reading, "usage": usage,
            "method": {**left["method"], "reading_protocol": "source-resolution-v2",
                       "script_sha256": numbered.sha(Path(__file__).read_bytes()),
                       "system_prompt_sha256": numbered.sha(base.encoded([
                           *(c["method"]["system_prompt_sha256"] for c in candidates), SYSTEM])),
                       "request_sha256": numbered.sha(base.encoded(used))}}
