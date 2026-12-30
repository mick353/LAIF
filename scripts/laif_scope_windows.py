"""Capture and verify exact model calls for a checked-scope scan window."""
from copy import deepcopy
from pathlib import Path

from scripts import laif_claim_object as checked
from scripts import laif_denial_audit as scope
from scripts import laif_fact_scope as facts
from scripts import laif_final_scope as final_scope
from scripts import laif_governing_context as context
from scripts import laif_independent_scope as independent
from scripts import laif_local_read as reader
from scripts import laif_linked_operations as linked
from scripts import laif_matched_provisions as matched
from scripts import laif_model_backend as models
from scripts import laif_operative_evidence as operative
from scripts import laif_provision_cases as cases
from scripts import laif_reading_structure as structure
from scripts import laif_scope_proof as proof
from scripts import laif_sentence_read as segments
from scripts import laif_source_effects as effects

PROFILE = scope.COMBINED_PROFILE
WORKSTATION_PROFILE = linked.PROFILE
PROTOCOL = scope.COMBINED_PROTOCOL
PROFILES = {PROFILE: PROTOCOL, facts.PROFILE: facts.PROTOCOL, facts.CASE_PROFILE: facts.CASE_PROTOCOL,
            facts.ANCHORED_CASE_PROFILE: facts.ANCHORED_CASE_PROTOCOL, effects.PROFILE: effects.PROTOCOL,
            final_scope.PROFILE: final_scope.PROTOCOL, cases.PROFILE: cases.PROTOCOL,
            matched.PROFILE: matched.PROTOCOL, linked.PROFILE: linked.PROTOCOL}
READERS = {PROTOCOL: scope.read_combined, facts.PROTOCOL: facts.read_with_backend,
           facts.CASE_PROTOCOL: facts.read_cases, facts.ANCHORED_CASE_PROTOCOL: facts.read_anchored_cases,
           effects.PROTOCOL: effects.read_with_backend, final_scope.PROTOCOL: final_scope.read_with_backend,
           cases.PROTOCOL: cases.read_with_backend, matched.PROTOCOL: matched.read_with_backend,
           linked.PROTOCOL: linked.read_with_backend}
# Older windows remain verifiable against their original reader requests.
ORIGINAL_FACT_FINGERPRINT = "fd731560b2f1fc89f226b61bce2061e16762bc5fd43b937547dbba0a2a8fe70a"
ANCHORED_FINGERPRINT = "0a0153a610fe1fe8a0fbc2a195cad3df48334e63df9609bc4da3035f41cc00c6"
PAIR_FACT_FINGERPRINT = "fc6452a635de3a9217acce25562bf260a96676d47c899450d8bc0518aee32c01"
MATCHED_STUDY_FACT_FINGERPRINT = "2a4b6370b2bb5631522ec93a9e607d2238925eb6fd03c46a0eb32447c9bb118d"
ORIGINAL_FINGERPRINTS = {
    PROTOCOL: {
        "f9935205f1753e80d619e039aedbd92d58b05d1962eb8301a73f42d146ec7ed9",
        "54475214e0001c95b9bed4b1c65adbd0667426c4292eb2a83c6c9c1175ed91b9",
        "9412e20566c42f598f312463478a1b8a7e3a094acc5e2a912395c0bb06228f95",
        "e8fbef48692d1c91a92f2eead34a7a24168913ba55d6a22aa44e5e5675e590ee",
        "d2b35f15f7bf499aded9c849e4de705a7b85a7ef73100897d6605df9721b3b12",
        "156b27ef5620f3127e72ac71fc1d367ae7894c4a39cb37f25d9292c7fde35c9d",
        "d8a2a1055390acf466de48f859c1292595e56d794555cf0342155aa8ed8a1e7b",
    },
    facts.PROTOCOL: {ORIGINAL_FACT_FINGERPRINT, "35ddaa07b7402b044686b41ca73aadee7b9347253d4d9b2bddbd89b991198e0f",
                     ANCHORED_FINGERPRINT, "e5d490150ff92190925699848de3e6905c34619c3479dd58e29244e5e1d56003",
                     PAIR_FACT_FINGERPRINT, MATCHED_STUDY_FACT_FINGERPRINT},
    facts.CASE_PROTOCOL: {ORIGINAL_FACT_FINGERPRINT, "35ddaa07b7402b044686b41ca73aadee7b9347253d4d9b2bddbd89b991198e0f",
                          ANCHORED_FINGERPRINT, "e5d490150ff92190925699848de3e6905c34619c3479dd58e29244e5e1d56003",
                          PAIR_FACT_FINGERPRINT, MATCHED_STUDY_FACT_FINGERPRINT},
    facts.ANCHORED_CASE_PROTOCOL: {"35ddaa07b7402b044686b41ca73aadee7b9347253d4d9b2bddbd89b991198e0f",
                                   ANCHORED_FINGERPRINT, "e5d490150ff92190925699848de3e6905c34619c3479dd58e29244e5e1d56003",
                                   PAIR_FACT_FINGERPRINT, MATCHED_STUDY_FACT_FINGERPRINT},
    effects.PROTOCOL: {"21d9f49358e02edc3eb37f95f751f38bd88c7048f9282d3b2a0e131f6259764b",
                       "1f4786372814e6eebd9d48c2595b3fda9f8c266a97b6f5eaa884b4d1cc413064",
                       "dfca15d9dc336b14f2ec1450a344661bf6b5b5e783ccccf29f9fa19865a20cef",
                       "f76db861027bf38b8dbf53693dbae02b72872771772f50399a6a693fe9fd0137"},
    final_scope.PROTOCOL: {"bd0af420cb07187489f9a85922dbbe84ce549995368da8b956b46c82f001ebc5",
                           "56f4fdba13f5e1cae8d3589a9aa8b6ad3e5dac564fa61a85138ed2b32cb0a040",
                           "43f310206b0ee5b604df744334605069a577028b481817ae7ed2baa5c3f4f3ab"},
    cases.PROTOCOL: {"92bf23453e4b617512b7f9ecdbe7d1430bdfb927f08426c3069a9aea67cf7bc2",
                     "bababf0d862c925999bae2c5cb70c601c86defd1975c8a0350eb4e1c4609eeb7"},
    matched.PROTOCOL: {"d720b6ea9cdcdab83aff5604ab893541b289ffaa30b38ec90a878f7ce43e696d"},
}


def fingerprint(protocol=PROTOCOL):
    modules = (scope, independent, checked, proof, operative, segments, reader, models)
    extended = (effects.PROTOCOL, final_scope.PROTOCOL, cases.PROTOCOL, matched.PROTOCOL, linked.PROTOCOL)
    if protocol in (facts.PROTOCOL, facts.CASE_PROTOCOL, facts.ANCHORED_CASE_PROTOCOL, *extended):
        modules += (facts,)
    if protocol in extended:
        modules += (effects, context, structure)
    if protocol in (final_scope.PROTOCOL, cases.PROTOCOL, matched.PROTOCOL, linked.PROTOCOL):
        modules += (final_scope,)
    if protocol in (cases.PROTOCOL, matched.PROTOCOL, linked.PROTOCOL):
        modules += (cases, cases.guides)
    if protocol in (matched.PROTOCOL, linked.PROTOCOL):
        modules += (matched,)
    if protocol == linked.PROTOCOL:
        modules += (linked,)
    from scripts import laif_swift_backend
    modules += (laif_swift_backend,)
    sources = [Path(__file__), *(Path(module.__file__) for module in modules)]
    return reader.sha(reader.encoded({source.name: reader.sha(source.read_bytes()) for source in sources}))


# Preserve sealed Windows captures from the previous workstation build.
PRE_SWIFT = {'checked-scope-review-v1': '76b80496126caae799ef9131adfb661501c6ee114a54c7da33c71f333503989f',
             'checked-source-facts-v1': 'f4a3fadea93e221a5eece67cafef3bf9276045f7413df4fa46347435131ed333',
             'checked-source-cases-v1': 'f4a3fadea93e221a5eece67cafef3bf9276045f7413df4fa46347435131ed333',
             'checked-anchored-cases-v1': 'f4a3fadea93e221a5eece67cafef3bf9276045f7413df4fa46347435131ed333',
             'checked-source-effects-v1': '76f9fed51eadd0c4c2f993c260d2214b0d226608bbcd699c39393a12d3de14ae',
             'checked-effect-types-v1': '4318eb39a6c0ff78983b9b1ff2550f57d59b533ecf69be826d9e641c3cd1bfd8',
             'checked-provision-cases-v1': '87efb21a9a841f15d593aa246df3e7895d395669ff8f2f7e895603f09257b110',
             'checked-matched-provisions-v1': '92c20f1f574f668b4bb49e2bd463d93802667e27ad494d59453a94ef41e16d59',
             'checked-linked-operations-v1': 'e84a49f73ddcbb3648846c75fea4e9dc3ff76e7031de57ad93e465efae898b6e'}

# Preserve captures made with Swift before the checked reader became the workstation default.
FIRST_SWIFT = {'checked-scope-review-v1': '3ca43fea946108e977341d06ed963ab36ac4b8b471cfe757a0dc32e6b4844908',
               'checked-source-facts-v1': 'ccd87adfe64cc2375f0e76bd950b965e19e84d6173425ba480b75585a28e9243',
               'checked-source-cases-v1': 'ccd87adfe64cc2375f0e76bd950b965e19e84d6173425ba480b75585a28e9243',
               'checked-anchored-cases-v1': 'ccd87adfe64cc2375f0e76bd950b965e19e84d6173425ba480b75585a28e9243',
               'checked-source-effects-v1': '9ad2f148c099ef6d68d777ad7852d37fa7db7dc614773f268058d34f94aec6d7',
               'checked-effect-types-v1': '7c071e7e3fb28bee20353eaaf898a5c80cb2e5a6ce6fb8b21df47627075200c8',
               'checked-provision-cases-v1': '9c0a6261ca08692428083fd6b1c0eefd5649942458b75b32edc80cf2b2358512',
               'checked-matched-provisions-v1': '8bc77c0eb09c134e3ac6ecf9a3046e9fe0bbcf3d3797c428e5340b40a31c189d',
               'checked-linked-operations-v1': '81a4eb4886599f4d97cb61187e0a78b8ebbfb403bd46906d46b1cc95aa6f0840'}


def default_profile(args):
    """Use the checked reader for new managed Swift readings. Every other route keeps its original default."""
    if args.reading_profile:
        return args.reading_profile
    backend = getattr(args, "backend", "server")
    if backend == "server" and getattr(args, "model", models.DEFAULT_MODEL) == models.DEFAULT_MODEL:
        return WORKSTATION_PROFILE
    if backend == "replay" and args.records and args.records.exists():
        if linked.INVENTORY.splitlines()[0] in args.records.read_text(encoding="utf-8"):
            return WORKSTATION_PROFILE
    return "standard"


# Readings captured with Basalt 0.11.0. Replayable, not evidence that the engines read alike.
BASALT_011 = {'checked-scope-review-v1': '23045a26b3e5eb0ed6e7ef2244b95261f39fde18f1ceceaa5f67da62164dba5e',
             'checked-source-facts-v1': '9baebb066add93a0fd3708dcf3554e72443da07b8725118f1cc1e8e631c0e023',
             'checked-source-cases-v1': '9baebb066add93a0fd3708dcf3554e72443da07b8725118f1cc1e8e631c0e023',
             'checked-anchored-cases-v1': '9baebb066add93a0fd3708dcf3554e72443da07b8725118f1cc1e8e631c0e023',
             'checked-source-effects-v1': '9303b9c4e746c4521bae52c73e3790f8681add62ad72491b850b73cb642c570a',
             'checked-effect-types-v1': '44168272ba829863606c922c5996de8d6369fa8c39a9415347bfab38cb809ce0',
             'checked-provision-cases-v1': 'e3ff78cb051a54617436e438868a816e750a6204ec4bd819adc6ed0fee562a0c',
             'checked-matched-provisions-v1': 'f861bf409e4a3a59cb8eaf177f3b031951c7c91cdc74f2d5b3da6662229dae69',
             'checked-linked-operations-v1': '3d6ded4c198865f4773b663fd59955a3135c5312c928a4c8d5c5f1f17b98e9a5'}


def verify_fingerprint(protocol, digest):
    if digest == fingerprint(protocol) or digest in (PRE_SWIFT.get(protocol), FIRST_SWIFT.get(protocol), BASALT_011.get(protocol)):
        return
    if digest not in ORIGINAL_FINGERPRINTS.get(protocol, ()):
        raise ValueError("Unsupported source-checked reader fingerprint.")


def validate_identity(identity):
    digest = identity.get("model_digest")
    swift = (identity.get("runtime") == "Basalt" and identity.get("model") == models.DEFAULT_MODEL
             and digest == models.SWIFT_PIN and identity.get("identity_basis") == "managed Basalt file SHA-256")
    if (
        identity.get("backend") != "local-server" or (identity.get("runtime") != "llama.cpp" and not swift)
        or identity.get("location") != "local" or not isinstance(digest, str)
        or len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest)
    ):
        raise ValueError("Checked scope requires a local llama-server or managed Swift model with pinned weights.")


class WindowRecording:
    """Seal each distinct call once, within the current window only."""

    def __init__(self, backend):
        self.backend = backend
        self.backend_identity = backend.identity()
        self.pinned = {key: value for key, value in self.backend_identity.items() if key != "replayed_by"}
        validate_identity(self.pinned)
        self.records = {}

    def identity(self):
        if self.backend.identity() != self.backend_identity:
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
    return capture(path, component, backend, protocol, row["start_line"], row["end_line"], **selection(row))


def capture(path, component, backend, protocol, first, last, *, span=None):
    recording = WindowRecording(backend)
    result = READERS[protocol](path, component, recording, first, last, span=span)
    return {**result, "sealed_model_calls": list(recording.records.values())}


def verify(receipt, path, row, method, *, records_path=None):
    records = receipt.get("sealed_model_calls")
    if isinstance(records, list) and records:
        replay = WindowReplay.from_records(records)
    elif records is None and records_path is not None:
        replay = WindowReplay(records_path)
    else:
        raise ValueError("The checked-scope receipt has no sealed model calls. Supply its local model archive.")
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
    expected["method"]["replayed"] = records_path is not None and records is None and method.get("replayed") is True
    saved = {key: value for key, value in receipt.items() if key != "sealed_model_calls"}
    if "source_selection_sha256" in saved["method"]:
        expected["method"]["source_selection_sha256"] = reader.selection_digest(expected["source"])
    if reader.encoded(expected) != reader.encoded(saved):
        raise ValueError("The checked-scope receipt differs from its sealed offline replay.")
