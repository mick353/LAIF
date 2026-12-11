"""Capture and verify exact model calls for a checked-scope scan window."""
from copy import deepcopy
from pathlib import Path

from scripts import laif_claim_object as checked
from scripts import laif_denial_audit as scope
from scripts import laif_fact_scope as facts
from scripts import laif_independent_scope as independent
from scripts import laif_local_read as reader
from scripts import laif_model_backend as models
from scripts import laif_operative_evidence as operative
from scripts import laif_scope_proof as proof
from scripts import laif_sentence_read as segments

PROFILE = scope.COMBINED_PROFILE
PROTOCOL = scope.COMBINED_PROTOCOL
PROFILES = {PROFILE: PROTOCOL, facts.PROFILE: facts.PROTOCOL, facts.CASE_PROFILE: facts.CASE_PROTOCOL,
            facts.ANCHORED_CASE_PROFILE: facts.ANCHORED_CASE_PROTOCOL}
READERS = {PROTOCOL: scope.read_combined, facts.PROTOCOL: facts.read_with_backend,
           facts.CASE_PROTOCOL: facts.read_cases, facts.ANCHORED_CASE_PROTOCOL: facts.read_anchored_cases}
# Older windows remain verifiable against their original reader requests.
ORIGINAL_FACT_FINGERPRINT = "fd731560b2f1fc89f226b61bce2061e16762bc5fd43b937547dbba0a2a8fe70a"
ORIGINAL_FINGERPRINTS = {
    PROTOCOL: {
        "f9935205f1753e80d619e039aedbd92d58b05d1962eb8301a73f42d146ec7ed9",
        "54475214e0001c95b9bed4b1c65adbd0667426c4292eb2a83c6c9c1175ed91b9",
    },
    facts.PROTOCOL: {ORIGINAL_FACT_FINGERPRINT},
    facts.CASE_PROTOCOL: {ORIGINAL_FACT_FINGERPRINT},
}


def fingerprint(protocol=PROTOCOL):
    modules = (scope, independent, checked, proof, operative, segments, reader, models)
    if protocol in (facts.PROTOCOL, facts.CASE_PROTOCOL, facts.ANCHORED_CASE_PROTOCOL):
        modules += (facts,)
    sources = [Path(__file__), *(Path(module.__file__) for module in modules)]
    return reader.sha(reader.encoded({source.name: reader.sha(source.read_bytes()) for source in sources}))


def verify_fingerprint(protocol, digest):
    if digest == fingerprint(protocol):
        return
    if digest not in ORIGINAL_FINGERPRINTS.get(protocol, ()):
        raise ValueError("Unsupported source-checked reader fingerprint.")


def validate_identity(identity):
    digest = identity.get("model_digest")
    if (
        identity.get("backend") != "local-server" or identity.get("runtime") != "llama.cpp"
        or identity.get("location") != "local" or not isinstance(digest, str)
        or len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest)
    ):
        raise ValueError("Checked scope requires a local llama-server model with pinned weights.")


class WindowRecording:
    """Seal each distinct call once, within the current window only."""

    def __init__(self, backend):
        self.backend = backend
        self.pinned = backend.identity()
        validate_identity(self.pinned)
        self.records = {}

    def identity(self):
        if self.backend.identity() != self.pinned:
            raise models.BackendError("The local model changed during the checked-scope window.")
        return self.pinned

    def generate(self, system, prompt, schema, max_tokens):
        identity = self.identity()
        key = models.request_digest(models._request(identity, system, prompt, schema, max_tokens))
        saved = self.records.get(key)
        if saved is None:
            response = self.backend.generate(system, prompt, schema, max_tokens)
            self.identity()
            saved = models.seal_response(identity, system, prompt, schema, max_tokens, response)
            self.records[key] = saved
        return deepcopy(saved["response"])


class WindowReplay(models.ReplayBackend):
    def _load(self, records):
        super()._load(records)
        self.used = set()

    def generate(self, system, prompt, schema, max_tokens):
        result = super().generate(system, prompt, schema, max_tokens)
        self.used.add(models.request_digest(models._request(self._identity, system, prompt, schema, max_tokens)))
        return deepcopy(result)


def selection(row):
    return {"span": (row["start_offset"], row["end_offset"])} if row.get("selection") else {}


def read(path, component, row, backend, protocol=PROTOCOL):
    recording = WindowRecording(backend)
    result = READERS[protocol](path, component, recording, row["start_line"], row["end_line"], **selection(row))
    return {**result, "sealed_model_calls": list(recording.records.values())}


def verify(receipt, path, row, method):
    records = receipt.get("sealed_model_calls")
    if not isinstance(records, list) or not records:
        raise ValueError("The checked-scope window has no sealed model calls.")
    replay = WindowReplay.from_records(records)
    identity = replay.identity()
    validate_identity(identity)
    for key in ("runtime", "version", "model", "model_digest", "options", "backend", "identity_basis", "location"):
        if identity.get(key) != method.get(key):
            raise ValueError(f"The checked-scope model archive differs from the planned {key}.")
    if reader.runtime_settings(identity) != reader.runtime_settings(method):
        raise ValueError("The checked-scope model archive differs from the planned runtime settings.")
    expected = READERS[method["reading_protocol"]](path, method["component_id"], replay, row["start_line"], row["end_line"], **selection(row))
    if replay.used != replay.records.keys():
        raise ValueError("The checked-scope archive contains unused model calls.")
    expected["method"]["replayed"] = False
    saved = {key: value for key, value in receipt.items() if key != "sealed_model_calls"}
    if reader.encoded(expected) != reader.encoded(saved):
        raise ValueError("The checked-scope receipt differs from its sealed offline replay.")
