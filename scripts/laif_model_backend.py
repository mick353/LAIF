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
  leave the machine, and the repository forbids external AI service calls. The
  runtime cannot prove which weights it loaded, so a declared weights hash is
  recorded as declared, not verified.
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
import urllib.parse
from pathlib import Path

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


class LocalServerBackend:
    """A chat-completions server on this machine (llama.cpp server, LM Studio, vLLM)."""
    kind = "local-server"

    def __init__(self, base_url: str, model: str, *, options: dict | None = None, weights_sha256: str | None = None):
        parts = urllib.parse.urlsplit(base_url)
        if parts.scheme != "http" or not parts.hostname:
            raise ValueError("Use a local http base URL such as http://127.0.0.1:8080/v1.")
        if not _is_loopback(parts.hostname):
            raise ValueError("Only a model server on this machine is supported; the passage must not leave it.")
        if weights_sha256 is not None and (len(weights_sha256) != 64 or any(c not in "0123456789abcdef" for c in weights_sha256)):
            raise ValueError("weights_sha256 must be a lowercase SHA-256 hex digest.")
        self.host, self.port = parts.hostname, parts.port or 80
        self.prefix = parts.path.rstrip("/")
        self.model, self.options, self.weights_sha256 = model, dict(options or {}), weights_sha256
        self._identity = None

    def _call(self, method, path, body=None):
        return _http_json(self.host, self.port, method, self.prefix + path, body)

    def identity(self) -> dict:
        if self._identity is None:
            listed = {m.get("id") for m in self._call("GET", "/models").get("data", []) if isinstance(m, dict)}
            if self.model not in listed:
                raise BackendError("The server does not list the requested model.")
            basis = ("declared weights hash (not verified by the runtime)" if self.weights_sha256
                     else "server-reported model name only (weights not pinned)")
            self._identity = {"backend": self.kind, "runtime": "local chat-completions server",
                              "server": f"http://{self.host}:{self.port}{self.prefix}",
                              "model": self.model, "model_digest": self.weights_sha256, "identity_basis": basis,
                              "location": "local", "options": self.options}
        return self._identity

    def generate(self, system: str, prompt: str, schema: dict, max_tokens: int) -> dict:
        self.identity()
        body = {"model": self.model, "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                "temperature": self.options.get("temperature", 0), "max_tokens": max_tokens,
                "response_format": {"type": "json_schema", "json_schema": {"name": "laif_reading", "strict": True, "schema": schema}}}
        if "seed" in self.options:
            body["seed"] = self.options["seed"]
        response = self._call("POST", "/chat/completions", body)
        choices = response.get("choices")
        if not isinstance(choices, list) or len(choices) != 1:
            raise BackendError("Expected exactly one answer from the model server.")
        choice = choices[0]
        content = (choice.get("message") or {}).get("content")
        if choice.get("finish_reason") != "stop" or not isinstance(content, str):
            raise BackendError("The model did not finish the requested generation normally.")
        usage = response.get("usage") or {}
        return {"text": content, "finish": "stop",
                "usage": {"prompt_tokens": usage.get("prompt_tokens"), "output_tokens": usage.get("completion_tokens")}}


class ReplayBackend:
    """Answer only from sealed reading records; never contacts a model."""
    kind = "replay"

    def __init__(self, records_path: Path):
        self.records = {}
        identities = set()
        for line in Path(records_path).read_bytes().splitlines():
            if not line.strip():
                continue
            rec = json.loads(line)
            if rec.get("schema") != RECORD_SCHEMA:
                raise BackendError("Unsupported reading record schema.")
            seal = rec.pop("record_sha256", None)
            if seal != sha(canonical(rec)):
                raise BackendError("A reading record does not match its seal.")
            if request_digest(rec["request"]) != rec["request_sha256"]:
                raise BackendError("A reading record request does not match its digest.")
            if rec["request_sha256"] in self.records:
                raise BackendError("Duplicate reading record.")
            self.records[rec["request_sha256"]] = rec
            identities.add(canonical(rec["identity"]))
        if len(identities) != 1:
            raise BackendError("Reading records must come from exactly one model identity.")
        self._identity = json.loads(identities.pop())

    def identity(self) -> dict:
        return {**self._identity, "replayed_by": self.kind}

    def generate(self, system: str, prompt: str, schema: dict, max_tokens: int) -> dict:
        key = request_digest(_request(self._identity, system, prompt, schema, max_tokens))
        rec = self.records.get(key)
        if rec is None:
            raise BackendError("No sealed reading record exists for this exact request.")
        return rec["response"]


def _request(identity, system, prompt, schema, max_tokens):
    # The request a record is keyed by: everything that can change the answer.
    return {"backend": identity["backend"], "model": identity["model"], "model_digest": identity.get("model_digest"),
            "options": identity.get("options", {}), "system": system, "prompt": prompt, "schema": schema,
            "max_tokens": max_tokens}


class RecordingBackend:
    """Wrap a live backend and append one sealed record per answer."""

    def __init__(self, inner, records_path: Path):
        self.inner, self.path = inner, Path(records_path)
        self.kind = inner.kind

    def identity(self) -> dict:
        return self.inner.identity()

    def generate(self, system: str, prompt: str, schema: dict, max_tokens: int) -> dict:
        ident = self.inner.identity()
        response = self.inner.generate(system, prompt, schema, max_tokens)
        request = _request(ident, system, prompt, schema, max_tokens)
        rec = {"schema": RECORD_SCHEMA, "identity": ident, "request": request,
               "request_sha256": request_digest(request), "response": response}
        rec["record_sha256"] = sha(canonical(rec))
        with self.path.open("ab") as stream:
            stream.write(canonical(rec) + b"\n")
        return response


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


def add_arguments(parser) -> None:
    """Shared command-line options for choosing a backend."""
    group = parser.add_argument_group("model backend")
    group.add_argument("--backend", choices=("ollama", "server", "replay", "cloud"), default="ollama",
                       help="ollama (default), server for a local chat-completions server, replay of sealed records, "
                            "or cloud (opt-in: your own key; passage text leaves this machine)")
    group.add_argument("--base-url", help="Local server base URL, for example http://127.0.0.1:8080/v1")
    group.add_argument("--weights-sha256", help="Declared SHA-256 of the model weights file (recorded as declared)")
    group.add_argument("--records", type=Path, help="Append sealed reading records here (live) or read them (replay)")
    group.add_argument("--allow-external-ai", action="store_true",
                       help="Required with --backend cloud: confirm that passage text may be sent off this machine")
    group.add_argument("--cloud-effort", default="high", help="Cloud backend effort level (default high)")
    group.add_argument("--cloud-max-output-tokens", type=int, default=16000,
                       help="Cloud backend output budget, including the model's thinking (default 16000)")


def from_arguments(args, model: str, options: dict, port: int = 11434):
    if args.backend == "replay":
        if not args.records:
            raise ValueError("--backend replay needs --records.")
        return ReplayBackend(args.records)
    if args.backend == "cloud":
        from scripts import laif_cloud_backend  # imported only on explicit opt-in
        live = laif_cloud_backend.CloudBackend(model, effort=args.cloud_effort,
                                               max_output_tokens=args.cloud_max_output_tokens,
                                               acknowledged=args.allow_external_ai)
        return RecordingBackend(live, args.records) if args.records else live
    if args.backend == "server":
        if not args.base_url:
            raise ValueError("--backend server needs --base-url.")
        live = LocalServerBackend(args.base_url, model, options=options, weights_sha256=args.weights_sha256)
    else:
        live = OllamaBackend(model, port, options, effort=getattr(args, "local_effort", None))
    return RecordingBackend(live, args.records) if args.records else live
