"""Bind local model calls to a source and replay accepted responses offline.

Live sessions use the local llama-server by default. Historical sessions
can replay their sealed requests and responses without contacting a model.
"""
from __future__ import annotations

import http.client
import json
import re
from pathlib import Path

from scripts import laif_local_read as reader
from scripts.laif_llm_word_tables import ORIGINAL_PROTOCOL, PROTOCOL as WORD_TABLE_PROTOCOL, WordTableLocations, new_protocol
from scripts.laif_scan_local_readings import runtime_identity
from scripts.laif_pdf_reading_coverage import PLAN_KEY as PDF_COVERAGE_KEY, unread_pages

OPTIONS = {"num_ctx": 16384, "num_predict": 900, "temperature": 0, "seed": 42}
TEMPLATE_ALLOWANCE = 768
PLAN_SCHEMA = "laif.local-llm-session.v1"
CALL_SCHEMA = "laif.local-llm-call.v1"
REJECTION_SCHEMA = "laif.local-llm-rejection.v1"
DIGEST = re.compile("[0-9a-f]{64}")
CALL_KEY = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,99}")
RUNTIME_ERRORS = (OSError, http.client.HTTPException, ValueError, TypeError, KeyError, AttributeError)


class ReadingFailure(RuntimeError):
    """This call has no accepted result. Retry with the same settings."""


class CitationFailure(ReadingFailure):
    """The generated answer needs its source citations recovered."""


class RequestCapacityFailure(ReadingFailure):
    """The prepared request is larger than the checked input budget."""


class SourceCitationError(ValueError):
    """A validation callback could not match the model's source citations."""


def _request(port, endpoint, payload=None):
    try:
        return reader.request(port, endpoint, payload)
    except RUNTIME_ERRORS as exc:
        raise ReadingFailure(f"Local runtime could not complete {endpoint}: {exc}") from exc


def _identity(port, model):
    try:
        return runtime_identity(port, model)
    except RUNTIME_ERRORS as exc:
        raise ReadingFailure(f"Cannot verify the installed model and runtime: {exc}") from exc


def _backend_identity(backend):
    try:
        ident = backend.identity()
    except RUNTIME_ERRORS as exc:
        raise ReadingFailure(f"Cannot verify the local model server: {exc}") from exc
    return {**ident, "model_digest": ident.get("model_digest"), "version": ident.get("version") or ident["runtime"]}


def _backend_generate(backend, payload, model):
    """Ask a backend and return the answer in the response shape saved for Ollama calls."""
    try:
        answer = backend.generate(payload["system"], payload["prompt"], payload["format"], payload["options"]["num_predict"])
    except RUNTIME_ERRORS as exc:
        raise ReadingFailure(f"Local model server could not complete generate: {exc}") from exc
    usage = answer.get("usage") or {}
    return {"model": model, "done": answer.get("finish") == "stop", "done_reason": answer.get("finish"),
            "response": answer.get("text"), "prompt_eval_count": usage.get("prompt_tokens"),
            "eval_count": usage.get("output_tokens")}


def _local_model(port, model):
    if not isinstance(model, str) or not model.strip() or model.lower().endswith(("-cloud", ":cloud")):
        raise ValueError("Choose an installed local model tag.")
    info = _request(port, "show", {"model": model})
    details = info.get("details")
    if (info.get("remote_model") or info.get("remote_host") or not isinstance(details, dict)
            or not isinstance(details.get("parameter_size"), str) or not details["parameter_size"].strip()):
        raise ValueError("The model must have local weights.")


def _checked_context(port, plan):
    entries = _request(port, "ps").get("models")
    if not isinstance(entries, list):
        raise ReadingFailure("Local runtime did not report the loaded model.")
    matches = [m for m in entries if isinstance(m, dict) and plan["model"] in (m.get("name"), m.get("model"))]
    if len(matches) != 1:
        raise ReadingFailure("Cannot identify the running model after generation.")
    entry = matches[0]
    if entry.get("digest") != plan["model_digest"]:
        raise ValueError("Loaded model digest differs from the session plan.")
    context = entry.get("context_length")
    if type(context) is not int or context <= 0:
        raise ReadingFailure("The loaded model did not report its context length.")
    return context


def _options(gpu_layers):
    result = OPTIONS.copy()
    if gpu_layers is not None:
        if type(gpu_layers) is not int or not 0 <= gpu_layers <= 999:
            raise ValueError("GPU layers must be an integer between 0 and 999.")
        result["num_gpu"] = gpu_layers
    return result


def _digest(value):
    return reader.sha(reader.encoded(value))


def _json_fields(pairs):
    fields = {}
    for key, value in pairs:
        if key in fields:
            raise ValueError("The generated JSON contains a duplicate field.")
        fields[key] = value
    return fields


def _nonfinite(value):
    raise ValueError(f"Invalid JSON constant {value}.")


def _failure(key, attempts):
    if not attempts:
        return ReadingFailure(f"No accepted response is saved for {key}.")
    kind = attempts[-1].get("failure_kind", "reading")
    reasons = list(dict.fromkeys(attempt["reason"] for attempt in attempts))
    message = reasons[0] if len(reasons) == 1 else f"Recorded rejections for {key}: " + " | ".join(reasons)
    error = {"reading": ReadingFailure, "citation": CitationFailure, "integrity": ValueError,
             "capacity": RequestCapacityFailure}[kind]
    return error(message)


def _answer(response, model, options, budget, context, validate):
    if (not isinstance(response, dict) or response.get("model") != model or response.get("error")
            or response.get("done") is not True or response.get("done_reason") != "stop"):
        raise ValueError("The model did not finish the requested generation normally.")
    prompt_count, output_count = response.get("prompt_eval_count"), response.get("eval_count")
    if (type(prompt_count) is not int or prompt_count < 1 or type(output_count) is not int
            or not 0 < output_count < options["num_predict"]):
        raise ValueError("Model token counts are missing, invalid or reached the generation limit.")
    usable = min(context, options["num_ctx"])
    if budget > usable or prompt_count + options["num_predict"] > usable:
        raise ValueError("The full request and reserved answer exceed the loaded model context.")
    if not isinstance(response.get("response"), str):
        raise ValueError("The model returned no structured answer.")
    return validate(json.loads(response["response"], object_pairs_hook=_json_fields, parse_constant=_nonfinite))


class Session:
    def __init__(self, folder, manifest, model, port, gpu_layers, components, *, offline=False,
                 passage_bytes=10500, method=None, backend=None, original=None):
        self.folder = Path(folder)
        self.offline = offline
        self.port = port
        if not offline and backend is None and port is None:
            from scripts.laif_model_backend import DEFAULT_BASE_URL, DEFAULT_MODEL, LocalServerBackend
            if gpu_layers is not None:
                raise ValueError("Configure GPU layers on llama-server when using the default local backend.")
            backend = LocalServerBackend(DEFAULT_BASE_URL, model or DEFAULT_MODEL,
                                         options={k: v for k, v in OPTIONS.items() if k != "num_predict"})
        self.backend = backend
        pointer = self.folder / "session-plan.sha256"
        saved = self._load(pointer) if pointer.exists() else None
        source_id = _digest(manifest)
        if saved is not None and (saved.get("schema") != PLAN_SCHEMA or saved.get("manifest_sha256") != source_id):
            raise ValueError("Original source or extraction manifest differs from the saved session plan.")
        tables = WordTableLocations(manifest)
        table_protocol = new_protocol(original, manifest) if saved is None and tables else None
        if saved is not None and "word_table_locations" in saved:
            table_protocol = saved["word_table_locations"]
            if table_protocol not in (ORIGINAL_PROTOCOL, WORD_TABLE_PROTOCOL) or not tables:
                raise ValueError("The saved Word table location protocol is unavailable for this source.")
        if offline:
            if saved is None:
                raise ValueError("The saved session plan is missing.")
            self.plan = saved
        else:
            options = _options(gpu_layers)
            if backend is None and (type(port) is not int or not 1 <= port <= 65535):
                raise ValueError("Use a local TCP port between 1 and 65535.")
            if not components or len(set(components)) != len(components) or any(c not in reader.COMPONENTS for c in components):
                raise ValueError("Select a nonempty set of distinct LAIF components.")
            if type(passage_bytes) is not int or not 1 <= passage_bytes <= OPTIONS["num_ctx"]:
                raise ValueError("Choose a positive passage byte budget within the model context.")
            if backend is None:
                _local_model(port, model)
                identity = _identity(port, model)
            else:
                identity = _backend_identity(backend)
                model = identity["model"]
                options.update(identity.get("options", {}))
                if options.get("local_thinking", "off") != "off":
                    options["num_predict"] = max(4096, options["num_predict"])
            self.plan = {"schema": PLAN_SCHEMA, "manifest_sha256": source_id, "model": model,
                         "model_digest": identity["model_digest"], "runtime_version": identity["version"],
                         "options": options, "components": list(components), "passage_bytes": passage_bytes}
            if backend is not None:
                # Recorded only for backend sessions, so existing Ollama plans keep their exact digest.
                self.plan["backend"] = {k: identity[k] for k in ("backend", "runtime", "identity_basis", "location")}
                self.plan["backend"].update(reader.runtime_settings(identity))
            if method is not None:
                self.plan["method"] = method
            # Older plans and their linked evidence keep the exact original digest.
            if saved is None or "citation_recovery" in saved:
                self.plan["citation_recovery"] = True
            if table_protocol is not None:
                self.plan["word_table_locations"] = table_protocol
            if saved is not None and PDF_COVERAGE_KEY in saved:
                self.plan[PDF_COVERAGE_KEY] = saved[PDF_COVERAGE_KEY]
            elif (saved is None and original is not None and original.suffix.lower() == ".pdf"
                  and any(unit["start"] is None for unit in manifest["units"])):
                self.plan[PDF_COVERAGE_KEY] = unread_pages(original, manifest)
            if saved is None:
                if (self.folder / "session-calls").exists() or (self.folder / "session-rejections").exists():
                    raise ValueError("Call records exist without their original session plan.")
                saved = self._publish(pointer, self.plan)
            if saved != self.plan:
                raise ValueError("Requested method, model identity or scope differs from the saved session plan.")
        self.model = self.plan["model"]
        self.options = self.plan["options"].copy()
        self.plan_sha256 = _digest(self.plan)
        self.word_table_locations = tables if table_protocol is not None else None

    def _load(self, pointer):
        try:
            reference = pointer.read_text(encoding="ascii").strip()
            if not DIGEST.fullmatch(reference):
                raise ValueError("Invalid digest")
            raw = (self.folder / "session-objects" / (reference + ".json")).read_bytes()
            if reader.sha(raw) != reference:
                raise ValueError("Content digest differs")
            data = json.loads(raw)
            if not isinstance(data, dict):
                raise ValueError("Expected a JSON object")
            return data
        except (OSError, ValueError) as exc:
            raise ValueError(f"Saved evidence {pointer.name} could not be verified: {exc}") from exc

    def _publish(self, pointer, data):
        raw = reader.encoded(data)
        digest = reader.sha(raw)
        obj = self.folder / "session-objects" / (digest + ".json")
        obj.parent.mkdir(parents=True, exist_ok=True)
        try:
            reader.write_new(obj, raw.decode("utf-8"))
        except FileExistsError:
            if obj.read_bytes() != raw:
                raise ValueError("A saved session object differs from its content digest.")
        pointer.parent.mkdir(parents=True, exist_ok=True)
        try:
            reader.write_new(pointer, digest + "\n")
            return data
        except FileExistsError:
            # Another process finished this key first. Its immutable result wins.
            return self._load(pointer)

    def _verify_call(self, saved, schema, key, request_digest):
        response_digest = _digest(saved.get("response"))
        if schema == REJECTION_SCHEMA and saved.get("stage") in ("preflight", "generation") and saved.get("response") is None:
            response_digest = None
        if (saved.get("schema") != schema or saved.get("key") != key
                or saved.get("plan_sha256") != self.plan_sha256 or saved.get("request_sha256") != request_digest
                or _digest(saved.get("request")) != request_digest
                or response_digest != saved.get("response_sha256")):
            raise ValueError(f"Saved request or response identity differs for {key}.")

    def _rejections(self, key, request_digest):
        directory = self.folder / "session-rejections" / key
        attempts = []
        for pointer in sorted(directory.glob("*.sha256")):
            saved = self._load(pointer)
            self._verify_call(saved, REJECTION_SCHEMA, key, request_digest)
            if (_digest(saved) != pointer.stem or not isinstance(saved.get("reason"), str)
                    or type(saved.get("attempt", 0)) is not int or saved.get("attempt", 0) < 0
                    or saved.get("failure_kind", "reading") not in ("reading", "citation", "integrity", "capacity")):
                raise ValueError(f"Invalid saved rejection for {key}.")
            attempts.append({"attempt": saved.get("attempt", 0), "reason": saved["reason"],
                             "failure_kind": saved.get("failure_kind", "reading")})
        # Ties from concurrent attempts and older unnumbered records retain digest order.
        return sorted(attempts, key=lambda item: item["attempt"])

    def ask(self, key, payload, validate, *, reuse_citation_failure=False):
        if not isinstance(key, str) or not CALL_KEY.fullmatch(key):
            raise ValueError("Invalid reading call key.")
        if payload.get("model") != self.model or _digest(payload.get("options")) != _digest(self.plan["options"]):
            raise ValueError("The request model or options differ from the saved plan.")
        if (not isinstance(payload.get("prompt"), str) or not isinstance(payload.get("system"), str)
                or not isinstance(payload.get("format"), dict) or payload.get("stream", False) is not False
                or set(payload) - {"model", "prompt", "system", "format", "options", "stream", "keep_alive", "think"}):
            raise ValueError("Expected a local structured text request.")
        payload = {"stream": False, **payload}
        budget = (len(payload["system"].encode()) + len(payload["prompt"].encode())
                  + TEMPLATE_ALLOWANCE + self.options["num_predict"])
        pointer = self.folder / "session-calls" / (key + ".sha256")
        request_digest = _digest(payload)
        if pointer.exists():
            if not self.offline and "worker_flags_sha256" in self.plan.get("backend", {}):
                self._check_identity()
            saved = self._load(pointer)
        else:
            attempts = self._rejections(key, request_digest)
            citation_is_latest = bool(attempts) and attempts[-1]["failure_kind"] == "citation"
            if self.offline or (reuse_citation_failure and citation_is_latest):
                raise _failure(key, attempts)
            record = {"key": key, "plan_sha256": self.plan_sha256, "request": payload,
                      "request_sha256": request_digest, "response": None, "response_sha256": None}
            stage = "preflight"
            try:
                if budget > self.options["num_ctx"] or len(reader.encoded(payload["format"])) > 65536:
                    raise RequestCapacityFailure("The request exceeds the conservative input or structured-format budget.")
                self._check_identity()
                stage = "generation"
                response = (_request(self.port, "generate", payload) if self.backend is None
                            else _backend_generate(self.backend, payload, self.model))
                record.update(response=response, response_sha256=_digest(response))
                stage = "validation"
                if self.backend is None:
                    context = _checked_context(self.port, self.plan)
                else:
                    reported = _backend_identity(self.backend).get("context_length")
                    context = self.options["num_ctx"] if reported is None else reported
                    record["context_length_basis"] = ("declared num_ctx (server does not report it)" if reported is None
                                                      else "server-reported per-slot context length")
                record["context_length"] = context
                self._check_identity()
                try:
                    result = _answer(response, self.model, self.options, budget, context, validate)
                except SourceCitationError as exc:
                    raise CitationFailure(f"No accepted reading for {key}: {exc}") from exc
                except (ValueError, TypeError, KeyError, IndexError) as exc:
                    raise ReadingFailure(f"No accepted reading for {key}: {exc}") from exc
            except (ReadingFailure, ValueError) as exc:
                kind = "reading"
                if isinstance(exc, CitationFailure):
                    kind = "citation"
                elif isinstance(exc, RequestCapacityFailure):
                    kind = "capacity"
                elif isinstance(exc, ValueError):
                    kind = "integrity"
                number = attempts[-1]["attempt"] + 1 if attempts else 1
                rejection = {**record, "schema": REJECTION_SCHEMA, "reason": str(exc), "stage": stage,
                             "attempt": number, "failure_kind": kind}
                ref = self.folder / "session-rejections" / key / (_digest(rejection) + ".sha256")
                self._publish(ref, rejection)
                if kind == "integrity":
                    raise
                raise _failure(key, self._rejections(key, request_digest)) from exc
            record.update(schema=CALL_SCHEMA, result_sha256=_digest(result))
            saved = self._publish(pointer, record)
            if saved is record:
                return result
        self._verify_call(saved, CALL_SCHEMA, key, request_digest)
        try:
            result = _answer(saved["response"], self.model, self.options, budget, saved["context_length"], validate)
        except (ValueError, TypeError, KeyError, IndexError) as exc:
            raise ValueError(f"Saved answer no longer validates for {key}: {exc}") from exc
        if _digest(result) != saved.get("result_sha256"):
            raise ValueError(f"Validated result differs from the accepted reading for {key}.")
        return result

    def _check_identity(self):
        identity = _identity(self.port, self.model) if self.backend is None else _backend_identity(self.backend)
        if reader.runtime_settings(identity) != reader.runtime_settings(self.plan.get("backend", {})):
            raise ValueError("The worker settings changed during the session.")
        if identity.get("model_digest") != self.plan["model_digest"] or identity.get("version") != self.plan["runtime_version"]:
            raise ValueError("Model digest or runtime version changed during the session.")
