"""Bind local Ollama calls to a source and replay accepted responses offline."""
from __future__ import annotations

import http.client
import json
import re
from pathlib import Path

from scripts import laif_local_read as reader
from scripts.laif_scan_local_readings import runtime_identity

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
    def __init__(self, folder, manifest, model, port, gpu_layers, components, *, offline=False, passage_bytes=10500):
        self.folder = Path(folder)
        self.offline = offline
        self.port = port
        pointer = self.folder / "session-plan.sha256"
        saved = self._load(pointer) if pointer.exists() else None
        source_id = _digest(manifest)
        if saved is not None and (saved.get("schema") != PLAN_SCHEMA or saved.get("manifest_sha256") != source_id):
            raise ValueError("Original source or extraction manifest differs from the saved session plan.")
        if offline:
            if saved is None:
                raise ValueError("The saved session plan is missing.")
            self.plan = saved
        else:
            options = _options(gpu_layers)
            if type(port) is not int or not 1 <= port <= 65535:
                raise ValueError("Use a local TCP port between 1 and 65535.")
            if not components or len(set(components)) != len(components) or any(c not in reader.COMPONENTS for c in components):
                raise ValueError("Select a nonempty set of distinct LAIF components.")
            if type(passage_bytes) is not int or not 1 <= passage_bytes <= OPTIONS["num_ctx"]:
                raise ValueError("Choose a positive passage byte budget within the model context.")
            _local_model(port, model)
            identity = _identity(port, model)
            self.plan = {"schema": PLAN_SCHEMA, "manifest_sha256": source_id, "model": model,
                         "model_digest": identity["model_digest"], "runtime_version": identity["version"],
                         "options": options, "components": list(components), "passage_bytes": passage_bytes}
            if saved is None:
                if (self.folder / "session-calls").exists() or (self.folder / "session-rejections").exists():
                    raise ValueError("Call records exist without their original session plan.")
                saved = self._publish(pointer, self.plan)
            if saved != self.plan:
                raise ValueError("Requested method, model identity or scope differs from the saved session plan.")
        self.model = self.plan["model"]
        self.options = self.plan["options"].copy()
        self.plan_sha256 = _digest(self.plan)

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
        if (saved.get("schema") != schema or saved.get("key") != key
                or saved.get("plan_sha256") != self.plan_sha256 or saved.get("request_sha256") != request_digest
                or _digest(saved.get("request")) != request_digest
                or _digest(saved.get("response")) != saved.get("response_sha256")):
            raise ValueError(f"Saved request or response identity differs for {key}.")

    def _rejections(self, key, request_digest):
        directory = self.folder / "session-rejections" / key
        reasons = []
        for pointer in sorted(directory.glob("*.sha256")):
            saved = self._load(pointer)
            self._verify_call(saved, REJECTION_SCHEMA, key, request_digest)
            if _digest(saved) != pointer.stem or not isinstance(saved.get("reason"), str):
                raise ValueError(f"Invalid saved rejection for {key}.")
            if saved["reason"] not in reasons:
                reasons.append(saved["reason"])
        return reasons

    def ask(self, key, payload, validate):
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
            saved = self._load(pointer)
        else:
            reasons = self._rejections(key, request_digest)
            if self.offline:
                detail = " Recorded rejections: " + " | ".join(reasons) if reasons else ""
                raise ReadingFailure(f"No accepted response is saved for {key}.{detail}")
            if budget > self.options["num_ctx"] or len(reader.encoded(payload["format"])) > 65536:
                raise ReadingFailure("The request exceeds the conservative input or structured-format budget.")
            self._check_identity()
            response = _request(self.port, "generate", payload)
            record = {"key": key, "plan_sha256": self.plan_sha256, "request": payload,
                      "request_sha256": request_digest, "response": response, "response_sha256": _digest(response)}
            try:
                context = _checked_context(self.port, self.plan)
                record["context_length"] = context
                self._check_identity()
                try:
                    result = _answer(response, self.model, self.options, budget, context, validate)
                except (ValueError, TypeError, KeyError, IndexError) as exc:
                    raise ReadingFailure(f"No accepted reading for {key}: {exc}") from exc
            except (ReadingFailure, ValueError) as exc:
                rejection = {**record, "schema": REJECTION_SCHEMA, "reason": str(exc)}
                ref = self.folder / "session-rejections" / key / (_digest(rejection) + ".sha256")
                self._publish(ref, rejection)
                raise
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
        identity = _identity(self.port, self.model)
        if identity != {"model_digest": self.plan["model_digest"], "version": self.plan["runtime_version"]}:
            raise ValueError("Model digest or runtime version changed during the session.")
