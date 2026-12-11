"""Capture and verify exact model calls for a checked-scope scan window."""
from copy import deepcopy
from pathlib import Path

from scripts import laif_claim_object as checked
from scripts import laif_denial_audit as scope
from scripts import laif_independent_scope as independent
from scripts import laif_local_read as reader
from scripts import laif_model_backend as models
from scripts import laif_operative_evidence as operative
from scripts import laif_scope_proof as proof
from scripts import laif_sentence_read as segments

PROFILE = scope.COMBINED_PROFILE
PROTOCOL = scope.COMBINED_PROTOCOL


def fingerprint():
    modules = (scope, independent, checked, proof, operative, segments, reader, models)
    sources = [Path(__file__), *(Path(module.__file__) for module in modules)]
    return reader.sha(reader.encoded({source.name: reader.sha(source.read_bytes()) for source in sources}))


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


def read(path, component, row, backend):
    recording = WindowRecording(backend)
    result = scope.read_combined(path, component, recording, row["start_line"], row["end_line"], **selection(row))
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
    expected = scope.read_combined(path, method["component_id"], replay, row["start_line"], row["end_line"], **selection(row))
    if replay.used != replay.records.keys():
        raise ValueError("The checked-scope archive contains unused model calls.")
    expected["method"]["replayed"] = False
    saved = {key: value for key, value in receipt.items() if key != "sealed_model_calls"}
    if reader.encoded(expected) != reader.encoded(saved):
        raise ValueError("The checked-scope receipt differs from its sealed offline replay.")
