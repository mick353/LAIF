"""Model backends for LAIF documentary readers, with sealed reading records.

A reader asks a backend for one structured JSON answer. The backend reports who
answered (runtime, model and how strongly that identity is established) and
returns the raw answer text. Every answer can be written to a reading record so
the same report can be rebuilt later without the model (``ReplayBackend``).

Backends:

* ``OllamaBackend``: local Ollama on a loopback port. The model digest is
  verified by the runtime before and after generation (same checks as the
  released local reader).
* ``LocalServerBackend``: a chat-completions server on this machine (llama.cpp
  server, LM Studio, vLLM). Only loopback addresses are accepted: passages never
  leave the machine. For pinned models LAIF checks the SHA-256 of the GGUF
  identified by the running llama.cpp model worker and records its build.
* ``ReplayBackend``: answers only from sealed reading records. It is used for
  tests, the release gate, report regeneration and checking published results.
* ``--backend cloud`` (opt-in, decision D2): the bring-your-own cloud AI
  adapter in ``laif_cloud_backend``. It is the only module allowed to call an
  external AI service; it is imported only when chosen, needs
  ``--allow-external-ai`` and prints a notice that text leaves the machine on
  every run. It is never used by the gate or tests.

Standard library only.
"""
from __future__ import annotations

import hashlib
import http.client
import ipaddress
import json
import os
import re
import stat
import urllib.parse
from pathlib import Path, PureWindowsPath

RECORD_SCHEMA = "laif.reading-record.v1"
MAX_RESPONSE_BYTES = 2_000_000
LOOPBACK_NAMES = {"localhost"}


class BackendError(ValueError):
    """The backend could not produce a complete, trustworthy answer."""


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical(value) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def request_digest(request: dict) -> str:
    return sha(canonical(request))


def _is_loopback(host: str) -> bool:
    if host.lower() in LOOPBACK_NAMES:
        return True
    try:
        return ipaddress.ip_address(host.strip("[]")).is_loopback
    except ValueError:
        return False


def _http_json(host, port, method, path, body=None, timeout=600):
    # Loopback only: callers validate the host before connecting.
    conn = http.client.HTTPConnection(host, port, timeout=timeout)
    try:
        conn.request(method, path, body=None if body is None else canonical(body),
                     headers={"Content-Type": "application/json"})
        response = conn.getresponse()
        raw = response.read(MAX_RESPONSE_BYTES + 1)
        if response.status != 200:
            raise BackendError(f"{method} {path} returned HTTP {response.status}.")
        if len(raw) > MAX_RESPONSE_BYTES:
            raise BackendError("Model response exceeded the size limit.")
        value = json.loads(raw)
        if not isinstance(value, dict):
            raise BackendError("Expected a JSON object from the model server.")
        return value
    finally:
        conn.close()


class OllamaBackend:
    kind = "ollama"

    def __init__(self, model: str, port: int = 11434, options: dict | None = None, *, effort=None):
        if isinstance(port, bool) or not isinstance(port, int) or not 1 <= port <= 65535:
            raise ValueError("Use a local TCP port between 1 and 65535.")
        if not model or model.lower().endswith(("-cloud", ":cloud")):
            raise ValueError("A local model is required.")
        self.model, self.port, self.options = model, port, dict(options or {})
        self.effort = effort
        self._identity = None

    def _api(self, endpoint, data=None):
        return _http_json("127.0.0.1", self.port, "GET" if data is None else "POST", "/api/" + endpoint, data)

    def _digest(self):
        for record in self._api("tags").get("models", []):
            if record.get("name") == self.model and isinstance(record.get("digest"), str) and len(record["digest"]) == 64:
                return record["digest"]
        raise BackendError("The exact model tag must already be installed on this machine.")

    def identity(self) -> dict:
        if self._identity is None:
            details = self._api("show", {"model": self.model})
            if details.get("remote_model") or details.get("remote_host") or not (details.get("details") or {}).get("parameter_size"):
                raise BackendError("The model must have local weights.")
            version = self._api("version").get("version")
            if not isinstance(version, str) or not version:
                raise BackendError("The local runtime version is missing.")
            self._identity = {"backend": self.kind, "runtime": "Ollama", "version": version, "model": self.model,
                              "model_digest": self._digest(), "identity_basis": "runtime-verified digest",
                              "location": "local", "options": self.options}
            if self.effort:
                if self.effort not in (details.get("thinking") or {}).get("values", []):
                    self._identity = None
                    raise BackendError("The installed model does not advertise this thinking level.")
                self._identity["options"] = {**self.options, "local_thinking": self.effort,
                                             "minimum_generation_budget": 4096}
        return self._identity

    def generate(self, system: str, prompt: str, schema: dict, max_tokens: int) -> dict:
        ident = self.identity()
        options = {**self.options, "num_predict": max(4096, max_tokens) if self.effort else max_tokens}
        payload = {"model": self.model, "system": system, "prompt": prompt, "format": schema,
                   "stream": False, "think": self.effort or False, "keep_alive": "15m", "options": options}
        response = self._api("generate", payload)
        reasoning = response.pop("thinking", None)
        if self.effort and not (isinstance(reasoning, str) and reasoning.strip()):
            raise BackendError("Local runtime returned no indication of requested reasoning.")
        if response.get("model") != self.model or response.get("done") is not True or response.get("done_reason") != "stop":
            raise BackendError("The local model did not finish the requested generation normally.")
        if not isinstance(response.get("response"), str):
            raise BackendError("The local model returned no structured answer.")
        if self._digest() != ident["model_digest"]:
            raise BackendError("The local model tag changed during generation.")
        return {"text": response["response"], "finish": "stop",
                "usage": {"prompt_tokens": response.get("prompt_eval_count"), "output_tokens": response.get("eval_count")}}


DEFAULT_MODEL = "swift-qwen4-35b-a3b-laif"
SWIFT_PIN = "e8b3afdd3494e4b6230fe15e627bda6fdac972787de7110701f55f3fce307052"
LEGACY_GGUF_MODEL = "qwen4-35b-a3b-laif-isolated"
DEFAULT_MODEL_EFFORT = "low"
WORKSTATION_GGUF_SHA256 = "2bb22714289826d7b9e0ba376c3ce47d08bce39abe598745857c44d88c09bdbf"
PINNED_WEIGHTS = {
    "qwen3.8-27b-q8_0": WORKSTATION_GGUF_SHA256,
    "qwen3.8-27b-q8_0-plain": WORKSTATION_GGUF_SHA256,
    "qwen4-35b-a3b-laif": "daea797ee6a0390bb39e5326cc8655400d2adaff038a9ef663991723546af1f5",
    DEFAULT_MODEL: SWIFT_PIN,
    LEGACY_GGUF_MODEL: "daea797ee6a0390bb39e5326cc8655400d2adaff038a9ef663991723546af1f5",
}


def _local_gguf(raw_path):
    if not isinstance(raw_path, str) or not raw_path or raw_path.startswith(("//", "\\\\")):
        raise BackendError("The model worker must report an absolute local GGUF path.")
    path = Path(raw_path)
    if not path.is_absolute() or path.suffix.lower() != ".gguf":
        raise BackendError("The model worker must report an absolute local GGUF path.")
    if os.name == "nt":
        # Checking the drive before resolving it also avoids opening a mapped network path.
        import ctypes
        if ctypes.windll.kernel32.GetDriveTypeW(path.anchor) not in (2, 3, 6):
            raise BackendError("The model file must be on a local drive.")
    path = path.resolve(strict=True)
    if str(path).startswith(("//", "\\\\")) or path.suffix.lower() != ".gguf":
        raise BackendError("The model file resolves outside a local GGUF path.")
    if os.name == "nt" and ctypes.windll.kernel32.GetDriveTypeW(path.anchor) not in (2, 3, 6):
        raise BackendError("The model file must resolve to a local drive.")
    if re.search(r"-[0-9]{5}-of-[0-9]{5}\.gguf$", path.name, re.IGNORECASE):
        raise BackendError("A single SHA-256 cannot identify a sharded weights set.")
    return path


def _file_stamp(info):
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def router_worker_settings(args, model, *, require_explicit=False):
    """Fingerprint effective worker controls independently of ephemeral ports and private paths."""
    if not isinstance(args, list) or not all(isinstance(x, str) for x in args):
        raise BackendError("The router must expose a list of model worker arguments.")
    keys = ("cache-type-k", "cache-type-v", "spec-type", "ctx-size", "parallel", "flash-attn",
            "n-gpu-layers", "spec-draft-n-max", "mmproj", "model", "alias")
    settings = {}
    for name in keys:
        flag = "--" + name
        if flag not in args and (not require_explicit or name in ("spec-draft-n-max", "mmproj")):
            settings[name] = None  # The recorded server build supplies its default.
            continue
        if args.count(flag) != 1:
            raise BackendError(f"Missing or repeated router flag {flag}.")
        i = args.index(flag) + 1
        if i >= len(args) or not args[i] or args[i].startswith("--"):
            raise BackendError(f"No value for {flag}.")
        value = args[i]
        settings[name] = PureWindowsPath(value).name if name in ("mmproj", "model") else value
    # Older presets omitted these flags. Preserve their existing identity.
    tuning_flags = ("cache-ram", "swa-checkpoints", "ctx-checkpoints", "batch-size", "ubatch-size", "reasoning-budget")
    for name in tuning_flags:
        flag = "--" + name
        if flag in args:
            index = args.index(flag) + 1
            if args.count(flag) != 1 or index >= len(args) or not args[index].lstrip("-").isdigit():
                raise BackendError(f"Missing or invalid router tuning flag {flag}.")
            settings[name] = args[index]
    prompt_cache = [value for value in ("--cache-prompt", "--no-cache-prompt") if value in args]
    if len(prompt_cache) > 1 or (prompt_cache and args.count(prompt_cache[0]) != 1):
        raise BackendError("The router advertised conflicting prompt-cache flags.")
    if prompt_cache:
        settings["cache-prompt"] = prompt_cache[0] == "--cache-prompt"
    if settings["alias"] is not None and settings["alias"] != model:
        raise BackendError("The model worker alias differs from the requested preset.")
    settings["mmproj-auto-disabled"] = "--no-mmproj-auto" in args
    return {"worker_flags": settings, "worker_flags_sha256": sha(canonical(settings))}


class LocalServerBackend:
    """Local chat completions, with model-routed llama.cpp properties for pinned reads."""
    kind = "local-server"

    def __init__(self, base_url: str, model: str, *, options: dict | None = None,
                 weights_sha256: str | None = None, effort=None):
        parts = urllib.parse.urlsplit(base_url)
        if (parts.scheme != "http" or not parts.hostname or parts.username is not None
                or parts.password is not None or parts.query or parts.fragment):
            raise ValueError("Use a local http base URL such as http://127.0.0.1:8080/v1.")
        if not _is_loopback(parts.hostname):
            raise ValueError("Only a model server on this machine is supported; the passage must not leave it.")
        if not isinstance(model, str) or not model.strip():
            raise ValueError("A local server model id is required.")
        if weights_sha256 is not None and not re.fullmatch("[0-9a-f]{64}", weights_sha256):
            raise ValueError("weights_sha256 must be a lowercase SHA-256 hex digest.")
        if model == DEFAULT_MODEL and self.__class__ is LocalServerBackend:
            raise ValueError("Swift requires the managed Basalt backend.")
        known_hash = PINNED_WEIGHTS.get(model)
        if known_hash and weights_sha256 and known_hash != weights_sha256:
            raise ValueError("The requested weights hash conflicts with LAIF's pin for this model id.")
        if effort not in (None, "off", "none", "on", "low", "medium", "high"):
            raise ValueError("Choose a supported local thinking setting.")
        if effort is None and model in (DEFAULT_MODEL, LEGACY_GGUF_MODEL):
            effort = DEFAULT_MODEL_EFFORT
        self.effort = "off" if effort in (None, "none") else effort
        self.host, self.port = parts.hostname, parts.port or 80
        self.prefix = parts.path.rstrip("/")
        self.model, self.options = model, dict(options or {})
        context = self.options.get("num_ctx")
        if context is not None and (type(context) is not int or context < 1):
            raise ValueError("The requested model context must be a positive token count.")
        self.weights_sha256 = known_hash or weights_sha256
        self._identity = None
        self._verified_file = None

    def _call(self, method, path, body=None):
        return _http_json(self.host, self.port, method, self.prefix + path, body)

    def _props(self):
        root = self.prefix.removesuffix("/v1")
        query = urllib.parse.urlencode({"model": self.model})
        return _http_json(self.host, self.port, "GET", f"{root}/props?{query}")

    def _verify_file(self, reported_path):
        try:
            path = _local_gguf(reported_path)
            info = path.stat()
            if not stat.S_ISREG(info.st_mode):
                raise BackendError("The model worker must identify a regular GGUF file.")
            stamp = (path, _file_stamp(info))
            if stamp == self._verified_file:
                return
            with path.open("rb") as stream:
                opened = _file_stamp(os.fstat(stream.fileno()))
                # Windows can report a different ctime for an open handle than for its path,
                # so ctime is compared only between two readings of the same kind.
                if opened[:-1] != stamp[1][:-1]:
                    raise BackendError("The GGUF changed before verification.")
                if stream.read(4) != b"GGUF":
                    raise BackendError("The reported model file has no GGUF header.")
                stream.seek(0)
                digest = hashlib.sha256()
                for block in iter(lambda: stream.read(4 * 1024 * 1024), b""):
                    digest.update(block)
                if (_file_stamp(os.fstat(stream.fileno())) != opened
                        or _file_stamp(path.stat()) != stamp[1]):
                    raise BackendError("The GGUF changed during verification.")
            if digest.hexdigest() != self.weights_sha256:
                raise BackendError("The model worker's GGUF does not match the pinned SHA-256.")
            self._verified_file = stamp
        except OSError as exc:
            raise BackendError(f"Could not read the model worker's local GGUF: {exc}") from exc

    def identity(self) -> dict:
        listed = self._call("GET", "/models").get("data", [])
        entries = [item for item in listed if isinstance(item, dict) and item.get("id") == self.model]
        if len(entries) != 1:
            raise BackendError("The server does not list the requested model exactly once.")
        llama = (self.weights_sha256 is not None or self.effort != "off"
                 or entries[0].get("owned_by") in ("llamacpp", "llama.cpp"))
        authority = f"[{self.host}]" if ":" in self.host else self.host
        ident = {"backend": self.kind, "runtime": "local chat-completions server",
                 "server": f"http://{authority}:{self.port}{self.prefix}", "model": self.model,
                 "model_digest": self.weights_sha256, "location": "local", "options": dict(self.options),
                 "identity_basis": "server-reported model name only (weights not pinned)"}
        if llama:
            status = entries[0].get("status")
            if isinstance(status, dict) and "args" in status:
                ident.update(router_worker_settings(status["args"], self.model))
            props = self._props()
            version = props.get("build_info")
            context = (props.get("default_generation_settings") or {}).get("n_ctx")
            if not isinstance(version, str) or not version.strip() or type(context) is not int or context < 1:
                raise BackendError("The llama.cpp model worker must report its build and per-slot context.")
            if context < self.options.get("num_ctx", 0):
                raise BackendError(f"The worker context ({context}) is smaller than requested "
                                   f"({self.options['num_ctx']}); configure the server's per-slot context.")
            if self.weights_sha256:
                self._verify_file(props.get("model_path"))
                ident["identity_basis"] = "SHA-256 verified against the local GGUF reported by the model worker"
            levels = (props.get("chat_template_caps") or {}).get("reasoning_effort_levels", [])
            if self.effort not in ("on", "off") and self.effort not in levels:
                raise BackendError(f"The loaded chat template does not advertise distinct '{self.effort}' reasoning.")
            ident.update(runtime="llama.cpp", version=version, context_length=context)
            ident["options"]["local_thinking"] = self.effort
            if self.effort != "off":
                ident["options"]["minimum_generation_budget"] = 4096
                if self.model == "qwen4-35b-a3b-laif-isolated" and self.effort == "low":
                    ident["options"]["direct_answer_allowed"] = True
            template = props.get("chat_template")
            if isinstance(template, str):
                ident["chat_template_sha256"] = sha(template.encode("utf-8"))
        if self._identity is not None and ident != self._identity:
            raise BackendError("The local model server identity or settings changed.")
        self._identity = ident
        return ident

    def generate(self, system: str, prompt: str, schema: dict, max_tokens: int) -> dict:
        ident = self.identity()
        thinking = self.effort != "off"
        budget = max(max_tokens, 4096) if thinking else max_tokens
        body = {"model": self.model, "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                "temperature": self.options.get("temperature", 0), "max_tokens": budget,
                "response_format": {"type": "json_schema", "json_schema": {"name": "laif_reading", "strict": True, "schema": schema}}}
        if ident["runtime"] in ("llama.cpp", "Basalt"):
            usable_context = min(ident["context_length"], self.options.get("num_ctx", ident["context_length"]))
            if budget >= usable_context:
                raise BackendError("The reserved answer budget leaves no room for the input in the requested context.")
            body["chat_template_kwargs"] = {"enable_thinking": thinking}
            if self.effort != "on":
                body["reasoning_effort"] = self.effort if thinking else "none"
        if ident["runtime"] == "Basalt":
            body.pop("chat_template_kwargs", None)
        if "seed" in self.options:
            body["seed"] = self.options["seed"]
        response = self._call("POST", "/chat/completions", body)
        if ((ident["runtime"] in ("llama.cpp", "Basalt") or "model" in response)
                and response.get("model") != self.model):
            raise BackendError("The model id that answered differs from the requested model.")
        choices = response.get("choices")
        if not isinstance(choices, list) or len(choices) != 1:
            raise BackendError("Expected exactly one answer from the model server.")
        choice = choices[0]
        message = choice.get("message") or {}
        content = message.get("content")
        if choice.get("finish_reason") != "stop" or not isinstance(content, str):
            raise BackendError("The model did not finish the requested generation normally.")
        reasoning = message.get("reasoning_content")
        reasoning_observed = isinstance(reasoning, str) and bool(reasoning.strip())
        direct_answer_allowed = ident["options"].get("direct_answer_allowed", False)
        if thinking and not reasoning_observed and not direct_answer_allowed:
            raise BackendError("The model returned no indication of the requested reasoning.")
        if ident["runtime"] in ("llama.cpp", "Basalt"):
            if not thinking and isinstance(reasoning, str) and reasoning.strip():
                raise BackendError("The model returned reasoning despite the request to disable it.")
            usage = response.get("usage") or {}
            prompt_tokens, output_tokens = usage.get("prompt_tokens"), usage.get("completion_tokens")
            if (type(prompt_tokens) is not int or prompt_tokens < 1 or type(output_tokens) is not int
                    or not 1 <= output_tokens <= budget or prompt_tokens + budget > usable_context):
                raise BackendError("The token counts do not fit the requested input and reserved answer context.")
            self.identity()  # Recheck routed file, build and effective context after the answer.
        usage = response.get("usage") or {}
        token_counts = {"prompt_tokens": usage.get("prompt_tokens"), "output_tokens": usage.get("completion_tokens")}
        if direct_answer_allowed:
            # The pinned Qwen4 template can answer a simple request without a reasoning block.
            token_counts["reasoning_observed"] = reasoning_observed
        return {"text": content, "finish": "stop", "usage": token_counts}


class ReplayBackend:
    """Answer only from sealed reading records; never contacts a model."""
    kind = "replay"

    def __init__(self, records_path: Path):
        self._load(json.loads(line) for line in Path(records_path).read_bytes().splitlines() if line.strip())

    @classmethod
    def from_records(cls, records):
        """Verify embedded sealed model answers using the same archive format."""
        backend = cls.__new__(cls)
        backend._load(records)
        return backend

    def _load(self, records):
        self.records = {}
        self.repeated_records = 0
        identities = set()
        for original in records:
            if not isinstance(original, dict):
                raise BackendError("A sealed model response must be an object.")
            rec = original.copy()
            if rec.get("schema") != RECORD_SCHEMA:
                raise BackendError("Unsupported reading record schema.")
            seal = rec.pop("record_sha256", None)
            if seal != sha(canonical(rec)):
                raise BackendError("A reading record does not match its seal.")
            if request_digest(rec["request"]) != rec["request_sha256"]:
                raise BackendError("A reading record request does not match its digest.")
            # Separate windows or verification passes can issue the same
            # request. Check every seal first, then require identical content
            # including the response, identity and usage. Python equality
            # alone conflates distinct JSON values such as true and 1.
            if rec["request_sha256"] in self.records:
                if canonical(self.records[rec["request_sha256"]]) != canonical(rec):
                    raise BackendError("Duplicate reading record with conflicting content.")
                self.repeated_records += 1
                continue
            self.records[rec["request_sha256"]] = rec
            identities.add(canonical(rec["identity"]))
        if len(identities) != 1:
            raise BackendError("Reading records must come from exactly one model identity.")
        self._identity = json.loads(identities.pop())

    def identity(self) -> dict:
        return {**self._identity, "replayed_by": self.kind}

    def has_request(self, system: str, prompt: str, schema: dict, max_tokens: int) -> bool:
        """Whether this archive contains the exact sealed request under its recorded identity."""
        return request_digest(_request(self._identity, system, prompt, schema, max_tokens)) in self.records

    def generate(self, system: str, prompt: str, schema: dict, max_tokens: int) -> dict:
        key = request_digest(_request(self._identity, system, prompt, schema, max_tokens))
        rec = self.records.get(key)
        if rec is None:
            raise BackendError("No sealed reading record exists for this exact request.")
        response = rec["response"]
        if "backend_error" in response:
            raise BackendError(response["backend_error"])
        return response


def _request(identity, system, prompt, schema, max_tokens):
    # The request a record is keyed by: everything that can change the answer.
    routing = ({"worker_flags_sha256": identity["worker_flags_sha256"]} if "worker_flags_sha256" in identity else {})
    return {**routing, "backend": identity["backend"], "model": identity["model"], "model_digest": identity.get("model_digest"),
            "options": identity.get("options", {}), "system": system, "prompt": prompt, "schema": schema,
            "max_tokens": max_tokens}


def seal_response(identity, system, prompt, schema, max_tokens, response):
    request = _request(identity, system, prompt, schema, max_tokens)
    record = {"schema": RECORD_SCHEMA, "identity": identity, "request": request,
              "request_sha256": request_digest(request), "response": response}
    record["record_sha256"] = sha(canonical(record))
    return record


class RecordingBackend:
    """Wrap a live backend and append one sealed record per answer."""

    def __init__(self, inner, records_path: Path):
        self.inner, self.path = inner, Path(records_path)
        self.kind = inner.kind

    def identity(self) -> dict:
        return self.inner.identity()

    def generate(self, system: str, prompt: str, schema: dict, max_tokens: int) -> dict:
        ident = self.inner.identity()
        try:
            response = self.inner.generate(system, prompt, schema, max_tokens)
        except BackendError as exc:
            self._record(ident, system, prompt, schema, max_tokens, {"backend_error": str(exc)})
            raise
        self._record(ident, system, prompt, schema, max_tokens, response)
        return response

    def _record(self, identity, system, prompt, schema, max_tokens, response):
        record = seal_response(identity, system, prompt, schema, max_tokens, response)
        with self.path.open("ab") as stream:
            stream.write(canonical(record) + b"\n")


class ReuseLocalAnswers:
    """Answer identical local requests from verified records before contacting the same runtime."""
    def __init__(self, live, paths):
        if live.kind not in {"ollama", "local-server"}:
            raise BackendError("Saved-answer reuse requires a local model.")
        self.live, self.kind = live, live.kind
        self.pinned = live.identity()
        self.answers = {}
        self.reused = self.generated = 0
        for path in paths:
            saved = ReplayBackend(path)
            identity = saved.identity()
            identity.pop("replayed_by")
            if identity != self.pinned:
                raise BackendError("Saved records use a different model identity or runtime.")
            for digest, rec in saved.records.items():
                if "backend_error" in rec["response"]:
                    continue  # A new live run must be able to retry an earlier failure.
                if digest in self.answers and self.answers[digest] != rec["response"]:
                    raise BackendError("Saved records disagree on an identical model request.")
                self.answers[digest] = rec["response"]

    def identity(self):
        if self.live.identity() != self.pinned:
            raise BackendError("Local runtime identity changed during answer reuse.")
        return self.pinned

    def generate(self, system, prompt, schema, max_tokens):
        key = request_digest(_request(self.identity(), system, prompt, schema, max_tokens))
        if key in self.answers:
            self.reused += 1
            return self.answers[key]
        answer = self.live.generate(system, prompt, schema, max_tokens)
        self.generated += 1
        return answer


DEFAULT_BASE_URL = "http://127.0.0.1:8080/v1"
LEGACY_PORT = 11434


def generation_options(settings, gpu_layers=None):
    options = {k: v for k, v in settings.items() if k != "num_predict"}
    if gpu_layers is not None:
        options["num_gpu"] = gpu_layers
    return options


def add_arguments(parser, *, local_only=False) -> None:
    """Shared command-line options for choosing a backend."""
    group = parser.add_argument_group("model backend")
    choices = ("server", "ollama") if local_only else ("server", "ollama", "replay", "cloud")
    group.add_argument("--backend", choices=choices, default="server",
                       help="Use managed Swift Qwen on this PC by default. Select ollama only for legacy runs.")
    group.add_argument("--model", help=f"Exact model id (managed default {DEFAULT_MODEL})")
    group.add_argument("--base-url", default=DEFAULT_BASE_URL, help=f"Local server address (default {DEFAULT_BASE_URL})")
    group.add_argument("--weights-sha256", help="Expected SHA-256 of the GGUF file loaded by llama-server")
    group.add_argument("--port", type=int, help="Local Ollama port, only with --backend ollama")
    group.add_argument("--local-effort", choices=("off", "on", "low", "medium", "high", "xhigh"),
                       help=f"Thinking level ({DEFAULT_MODEL_EFFORT} for the default model, off for other presets); "
                            "xhigh is supported only by legacy Ollama or its replay")
    if local_only:
        return
    group.add_argument("--records", type=Path, help="Append sealed reading records here (live) or read them (replay)")
    group.add_argument("--allow-external-ai", action="store_true",
                       help="Required with --backend cloud: confirm that passage text may be sent off this machine")
    group.add_argument("--cloud-effort", default="high", help="Cloud backend effort level (default high)")
    group.add_argument("--cloud-max-output-tokens", type=int, default=16000,
                       help="Cloud backend output budget, including the model's thinking (default 16000)")


def resolve_backend_arguments(args):
    """Resolve defaults for the selected backend after all options have been parsed."""
    if args.model is None:
        if args.backend == "server":
            args.model = DEFAULT_MODEL
        elif args.backend == "ollama":
            raise ValueError("--backend ollama requires an explicit installed --model.")
    args.port = legacy_port(args)


def legacy_port(args):
    if args.backend != "ollama":
        if args.port is not None:
            raise ValueError("--port requires --backend ollama. Use --base-url for llama-server.")
        return None
    return LEGACY_PORT if args.port is None else args.port


def local_backend(base_url, model, **kwargs):
    if model == DEFAULT_MODEL:
        from scripts.laif_swift_backend import SwiftBackend
        if base_url != DEFAULT_BASE_URL:
            raise ValueError("Swift manages its own loopback port. Omit --base-url.")
        return SwiftBackend(base_url, model, **kwargs)
    return LocalServerBackend(base_url, model, **kwargs)


def from_arguments(args, model: str, options: dict, port: int | None = None):
    if args.backend == "cloud" and args.local_effort is not None:
        raise ValueError("--local-effort applies to local models and their replays.")
    if args.backend == "replay":
        if not args.records:
            raise ValueError("--backend replay needs --records.")
        replay = ReplayBackend(args.records)
        if args.local_effort and replay.identity()["options"].get("local_thinking", "off") != args.local_effort:
            raise ValueError("The recorded thinking level differs from the requested local effort.")
        return replay
    if args.backend == "cloud":
        from scripts import laif_cloud_backend  # imported only on explicit opt-in
        if not model or model in PINNED_WEIGHTS:
            raise ValueError("--backend cloud requires an explicit cloud model id.")
        live = laif_cloud_backend.CloudBackend(model, effort=args.cloud_effort,
                                               max_output_tokens=args.cloud_max_output_tokens,
                                               acknowledged=args.allow_external_ai)
        return RecordingBackend(live, args.records) if getattr(args, "records", None) else live
    if args.backend == "server":
        if "num_gpu" in options:
            raise ValueError("Configure GPU layers on llama-server. --gpu-layers only applies to legacy Ollama.")
        live = local_backend(args.base_url, model, options=options, weights_sha256=args.weights_sha256,
                                  effort=args.local_effort)
    else:
        live = OllamaBackend(model, LEGACY_PORT if port is None else port, options,
                             effort=None if args.local_effort == "off" else args.local_effort)
    return RecordingBackend(live, args.records) if getattr(args, "records", None) else live
