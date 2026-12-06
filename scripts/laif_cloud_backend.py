"""Opt-in bring-your-own cloud AI backend (decision D2): Anthropic Messages API.

This is the only module in the repository allowed to call an external AI
service. It is off by default and is never used by the release gate, tests
(which use a loopback stub) or report regeneration. It is loaded only when a
user chooses ``--backend cloud`` and passes ``--allow-external-ai``.

Rules (PROGRESS.md decision D2):

* The user's own key, read only from the ``ANTHROPIC_API_KEY`` environment
  variable. It is sent only to api.anthropic.com over TLS and is never written
  to a record, receipt or log.
* Every run prints an explicit notice that passage text leaves this machine,
  and refuses to start without ``--allow-external-ai``.
* Answers go through ``laif_model_backend.RecordingBackend`` like every other
  backend, so a run is sealed and replays byte for byte offline. The hosted
  model cannot be pinned by digest and sampling options are not accepted by
  current models, so reruns may differ; the sealed records, not reruns, are
  the source of reproducibility.
* Each provider and model must be scored against the sealed pass marks before
  it is called supported. Nothing here is supported yet.

Standard library only (``http.client`` and ``ssl``). An ``HTTPS_PROXY`` is
honoured with a CONNECT tunnel, and ``SSL_CERT_FILE`` with the default context.
"""
from __future__ import annotations

import http.client
import json
import os
import ssl
import sys
import time
import urllib.parse

PROVIDER = "anthropic"
HOST = "api.anthropic.com"
API_VERSION = "2026-10-21"
DEFAULT_MODEL = "claude-opus-5-5"
DEFAULT_EFFORT = "high"
EFFORTS = ("low", "medium", "high", "xhigh", "max")
DEFAULT_MAX_OUTPUT_TOKENS = 16000
KEY_VARIABLE = "ANTHROPIC_API_KEY"
MAX_RESPONSE_BYTES = 4_000_000
RETRY_STATUSES = {429, 500, 502, 503, 504, 529}


class CloudError(ValueError):
    """The cloud backend could not produce a complete, trustworthy answer."""


def notice(model: str) -> str:
    return (f"NOTICE: --backend cloud sends each passage, the reading instructions and the component guide to "
            f"{HOST} ({PROVIDER} Messages API, model {model}) using your own {KEY_VARIABLE}. The text leaves this "
            "machine and is handled under your agreement with that provider. Do not use it for documents you may "
            "not share. Every answer is sealed in the records file so the run can be replayed offline.")


class CloudBackend:
    kind = "cloud"

    def __init__(self, model: str = DEFAULT_MODEL, *, effort: str = DEFAULT_EFFORT,
                 max_output_tokens: int = DEFAULT_MAX_OUTPUT_TOKENS, acknowledged: bool = False,
                 endpoint: tuple | None = None, stream=sys.stderr, environ=None):
        if not acknowledged:
            raise ValueError("The cloud backend sends passage text off this machine. Pass --allow-external-ai to confirm.")
        if not isinstance(model, str) or not model or any(c.isspace() for c in model):
            raise ValueError("Give the exact hosted model id.")
        if effort not in EFFORTS:
            raise ValueError(f"Effort must be one of {', '.join(EFFORTS)}.")
        if isinstance(max_output_tokens, bool) or not isinstance(max_output_tokens, int) or not 1024 <= max_output_tokens <= 64000:
            raise ValueError("max_output_tokens must be between 1024 and 64000.")
        env = os.environ if environ is None else environ
        key = env.get(KEY_VARIABLE, "")
        if not key.strip():
            raise ValueError(f"Set {KEY_VARIABLE} to your own key to use the cloud backend.")
        self._key = key.strip()
        self.model, self.effort, self.max_output_tokens = model, effort, max_output_tokens
        # endpoint = (scheme, host, port) is for tests against a loopback stub only.
        self._endpoint = endpoint or ("https", HOST, 443)
        self._proxy = None if endpoint else (env.get("HTTPS_PROXY") or env.get("https_proxy") or None)
        print(notice(model), file=stream, flush=True)

    def identity(self) -> dict:
        return {"backend": self.kind, "runtime": f"{PROVIDER} Messages API", "version": API_VERSION,
                "model": self.model, "model_digest": None,
                "identity_basis": "provider-reported model id (hosted weights cannot be pinned by digest)",
                "location": f"external: {HOST}",
                "options": {"effort": self.effort, "max_output_tokens": self.max_output_tokens}}

    def _connection(self):
        scheme, host, port = self._endpoint
        if scheme == "http":
            return http.client.HTTPConnection(host, port, timeout=600)
        context = ssl.create_default_context()
        if self._proxy:
            proxy = urllib.parse.urlsplit(self._proxy)
            conn = http.client.HTTPSConnection(proxy.hostname, proxy.port or 80, timeout=600, context=context)
            conn.set_tunnel(host, port)
            return conn
        return http.client.HTTPSConnection(host, port, timeout=600, context=context)

    def _post(self, body: dict) -> dict:
        raw_body = json.dumps(body, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
        headers = {"content-type": "application/json", "x-api-key": self._key, "anthropic-version": API_VERSION}
        delay = 5.0
        for attempt in range(5):
            conn = self._connection()
            try:
                conn.request("POST", "/v1/messages", body=raw_body, headers=headers)
                response = conn.getresponse()
                raw = response.read(MAX_RESPONSE_BYTES + 1)
                status, retry_after = response.status, response.getheader("retry-after")
            except (OSError, http.client.HTTPException) as exc:
                status, raw, retry_after = None, str(exc).encode(), None
            finally:
                conn.close()
            if status == 200:
                if len(raw) > MAX_RESPONSE_BYTES:
                    raise CloudError("The cloud response exceeded the size limit.")
                value = json.loads(raw)
                if not isinstance(value, dict):
                    raise CloudError("Expected a JSON object from the cloud API.")
                return value
            if (status is None or status in RETRY_STATUSES) and attempt < 4:
                wait = float(retry_after) if retry_after and retry_after.replace(".", "", 1).isdigit() else delay
                time.sleep(min(wait, 120.0))
                delay *= 2
                continue
            detail = ""
            try:
                detail = json.loads(raw).get("error", {}).get("message", "")
            except (ValueError, AttributeError):
                pass
            raise CloudError(f"Cloud API request failed ({status or 'connection error'}){': ' + detail[:300] if detail else ''}.")
        raise CloudError("Cloud API request failed after retries.")

    def generate(self, system: str, prompt: str, schema: dict, max_tokens: int) -> dict:
        body = {"model": self.model, "max_tokens": max(max_tokens, self.max_output_tokens), "system": system,
                "messages": [{"role": "user", "content": prompt}],
                "output_config": {"effort": self.effort, "format": {"type": "json_schema", "schema": schema}}}
        response = self._post(body)
        if response.get("model") != self.model:
            raise CloudError("The cloud API answered with a different model than requested.")
        stop = response.get("stop_reason")
        texts = [b.get("text") for b in response.get("content") or [] if isinstance(b, dict) and b.get("type") == "text"]
        usage = response.get("usage") or {}
        usage = {"prompt_tokens": usage.get("input_tokens"), "output_tokens": usage.get("output_tokens")}
        if stop != "end_turn" or len(texts) != 1 or not isinstance(texts[0], str):
            # Refusals, truncation and unexpected shapes are reported as unfinished, never guessed.
            return {"text": None, "finish": stop if isinstance(stop, str) else "unknown", "usage": usage}
        return {"text": texts[0], "finish": "stop", "usage": usage}
