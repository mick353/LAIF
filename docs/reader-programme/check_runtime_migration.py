"""Replay the original packet E archive; optionally compare 11 new llama.cpp readings."""
import argparse
import errno
import hashlib
import http.client
import json
import os
from pathlib import Path, PureWindowsPath
import socket
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
BENCH = ROOT / "scripts" / "laif_reader_benchmark.py"
MODEL = "qwen3.8-27b-q8_0"
WEIGHTS = "2bb22714289826d7b9e0ba376c3ce47d08bce39abe598745857c44d88c09bdbf"
ARCHIVE = {
    "eval-packet.json": "abb6ebee646076beee5f818724d7f44a6ff63155eb79d8b306545d27bb1464a2",
    "inputs.jsonl": "dbcb0d79edbb80eefecf14f5e7cabe1352ffe7de4bd89749c5a16d56671bcac7",
    "pred-standard.jsonl": "be5092e234e0ba257affb8c80eb9b981bcdbd9dc275f3518f51298bc6be69d14",
    "records-standard.jsonl": "b261fdeb21c17b63c957fb0a767aea0ef36b6c3969e8b82feb4d80e5c13bfabb",
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def rows(path):
    values = [json.loads(line) for line in path.read_bytes().splitlines()]
    require(len(values) == 11, "Expected all eleven archived packet E readings.")
    return values


def closed_port():
    checked = []
    addresses = ["127.0.0.1", "::1"] if socket.has_ipv6 else ["127.0.0.1"]
    for address in addresses:
        family = socket.AF_INET6 if address == "::1" else socket.AF_INET
        try:
            with socket.socket(family) as probe:
                # On Windows a timed connect_ex can return WSAEWOULDBLOCK
                # before the loopback stack reports the actual refusal.
                probe.setblocking(True)
                probe.connect((address, 11434))
        except ConnectionRefusedError:
            checked.append(address)
        except OSError as exc:
            if family == socket.AF_INET6 and exc.errno in (errno.EADDRNOTAVAIL, errno.EAFNOSUPPORT):
                continue
            raise ValueError(f"Cannot verify port 11434 at {address}: {exc}") from exc
        else:
            raise ValueError(f"Port 11434 at {address} is open.")
    return checked


def router_get(path):
    connection = http.client.HTTPConnection("127.0.0.1", 8080, timeout=10)
    try:
        connection.request("GET", path)
        reply = connection.getresponse()
        require(reply.status == 200, f"The local router returned HTTP {reply.status} for {path}.")
        data = reply.read(2_000_001)
        require(len(data) <= 2_000_000, "Router metadata exceeded its size limit.")
        return json.loads(data)
    finally:
        connection.close()


def preset_evidence(listing, model):
    entries = [entry for entry in listing["data"] if entry.get("id") == model]
    require(len(entries) == 1, "Expected one matching router preset.")
    args = entries[0]["status"]["args"]
    require(isinstance(args, list) and all(isinstance(x, str) for x in args),
            "The router must expose the model worker arguments.")
    keys = ("cache-type-k", "cache-type-v", "spec-type", "ctx-size", "parallel", "flash-attn",
            "n-gpu-layers", "spec-draft-n-max", "mmproj", "model", "alias")
    settings = {}
    for name in keys:
        flag = "--" + name
        if flag not in args and name in ("spec-draft-n-max", "mmproj"):
            settings[name] = None
            continue
        require(args.count(flag) == 1, f"Missing or repeated router flag {flag}.")
        i = args.index(flag) + 1
        require(i < len(args) and args[i] and not args[i].startswith("--"), f"No value for {flag}.")
        value = args[i]
        settings[name] = PureWindowsPath(value).name if name in ("mmproj", "model") else value
    require(settings["alias"] == model, "The model worker alias differs from the requested preset.")
    settings["mmproj-auto-disabled"] = "--no-mmproj-auto" in args
    encoded = json.dumps(settings, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return {"worker_flags": settings, "worker_flags_sha256": hashlib.sha256(encoded).hexdigest()}


def benchmark(archive, records, predictions, scratch, *, live=False, model=MODEL):
    command = [sys.executable, "-B", "-X", "utf8", str(BENCH), str(archive / "eval-packet.json"),
               str(archive / "inputs.jsonl"), "--expect-packet-sha256", ARCHIVE["eval-packet.json"],
               "--backend", "server" if live else "replay", "--model", model, "--reading-profile", "standard",
               "--records", str(records), "--predictions", str(predictions), "--no-score"]
    if live:
        command.extend(["--base-url", "http://127.0.0.1:8080/v1", "--weights-sha256", WEIGHTS, "--local-effort", "off"])
    env = dict(os.environ, TEMP=str(scratch), TMP=str(scratch), TMPDIR=str(scratch))
    result = subprocess.run(command, cwd=ROOT, env=env, capture_output=True, text=True, encoding="utf-8")
    require(result.returncode == 0, f"Benchmark exited with code {result.returncode}: {result.stderr.strip()}")
    status = json.loads(result.stdout)
    require(status["rows"] == 11, f"Benchmark returned {status['rows']} of eleven expected judgments.")
    if status["errors"]:
        failed = [row["id"] for row in rows(predictions) if "error" in row]
        raise ValueError(f"Benchmark rejected {status['errors']} judgments ({', '.join(failed)}). "
                         f"See {predictions.name} for local diagnostics.")
    return status["predictions_sha256"]


def compare(archive, output, model=MODEL):
    old_pred, new_pred = rows(archive / "pred-standard.jsonl"), rows(output / "server-pred.jsonl")
    old_rec, new_rec = rows(archive / "records-standard.jsonl"), rows(output / "server-records.jsonl")
    matches = {k: [] for k in ("raw_answer", "parsed_answer", "label", "quotations", "polarities", "spans", "all_witnesses")}
    for old, new, original, current in zip(old_pred, new_pred, old_rec, new_rec):
        row_id = old["id"]
        require(all(old[k] == new[k] for k in ("id", "component", "input_sha256")), "Packet rows differ.")
        first, second = original["request"], current["request"]
        require(all(first[k] == second[k] for k in ("prompt", "system", "schema", "max_tokens")),
                f"The exact prompt, schema or answer budget differs at {row_id}.")
        require(first["options"] == {"num_ctx": 8192, "seed": 42, "temperature": 0}
                and second["options"] == {**first["options"], "local_thinking": "off"},
                f"The requested decoding settings are incompatible at {row_id}.")
        old_id, new_id = original["identity"], current["identity"]
        for request, identity in ((first, old_id), (second, new_id)):
            require(all(request[k] == identity[k] for k in ("backend", "model", "model_digest", "options")),
                    f"Recorded request and model identity disagree at {row_id}.")
        require(old_id["backend"] == "ollama" and new_id["backend"] == "local-server" and new_id["runtime"] == "llama.cpp"
                and new_id["model"] == model and new_id["model_digest"] == WEIGHTS
                and new_id["context_length"] >= 8192, f"Unexpected runtime identity at {row_id}.")
        a, b = old["witnesses"], new["witnesses"]
        old_text, new_text = original["response"]["text"], current["response"]["text"]
        equal = {"raw_answer": old_text == new_text, "parsed_answer": json.loads(old_text) == json.loads(new_text),
                 "label": old["label"] == new["label"], "all_witnesses": a == b}
        for metric, fields in (("quotations", ("quote",)), ("polarities", ("polarity",)), ("spans", ("start", "end"))):
            equal[metric] = [[w[k] for k in fields] for w in a] == [[w[k] for k in fields] for w in b]
        for key, same in equal.items():
            if not same:
                matches[key].append(row_id)
    return {"rows": 11, "same_prompt_schema_budget_and_requested_decoding_settings": 11, "old_identity": old_rec[0]["identity"],
            "new_identity": new_rec[0]["identity"], "comparisons": {
                key: {"matching_rows": 11 - len(changed), "changed_row_ids": changed} for key, changed in matches.items()}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, help="Original packet E benchmark directory")
    parser.add_argument("output", type=Path, help="A new directory under the checkout's .local-evidence folder")
    parser.add_argument("--live", action="store_true", help="Also collect and replay eleven new llama.cpp readings")
    parser.add_argument("--model", default=MODEL, help="Exact llama.cpp preset ID; all presets must load the pinned 27B GGUF")
    args = parser.parse_args()
    archive, output = args.archive.resolve(strict=True), args.output.resolve()
    common = subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "--path-format=absolute",
                                      "--git-common-dir"], text=True).strip()
    evidence = (Path(common).parent / ".local-evidence").resolve()
    require(output != evidence and output.is_relative_to(evidence) and not output.is_relative_to(archive),
            "Choose a new .local-evidence folder outside the archive.")
    for name, digest in ARCHIVE.items():
        require(hashlib.sha256((archive / name).read_bytes()).hexdigest() == digest, f"Original file differs: {name}")
    output.mkdir(parents=True, exist_ok=False)
    summary = {"archive_verified": ARCHIVE, "live": "not run"}
    with tempfile.TemporaryDirectory(dir=output) as temp:
        scratch = Path(temp)
        prior = output / "original-replay.jsonl"
        benchmark(archive, archive / "records-standard.jsonl", prior, scratch)
        require(prior.read_bytes() == (archive / "pred-standard.jsonl").read_bytes(), "Original replay differs.")
        summary["original_predictions_replayed_byte_identically"] = 11
        if args.live:
            summary["port_11434_closed_before"] = closed_port()
            require(router_get("/health").get("status") == "ok", "The local router is not healthy.")
            before = preset_evidence(router_get("/v1/models"), args.model)
            summary["preset_before"] = before
            predictions, records = output / "server-pred.jsonl", output / "server-records.jsonl"
            summary["server_predictions_sha256"] = benchmark(archive, records, predictions, scratch, live=True, model=args.model)
            after = preset_evidence(router_get("/v1/models"), args.model)
            summary["preset_after"] = after
            require(before == after, "The effective router preset changed during the live readings.")
            summary["port_11434_closed_after"] = closed_port()
            replay = output / "server-replay.jsonl"
            benchmark(archive, records, replay, scratch, model=args.model)
            require(predictions.read_bytes() == replay.read_bytes(), "New server predictions did not replay exactly.")
            summary.update(compare(archive, output, args.model), live="completed", server_predictions_replayed_byte_identically=11)
    report = json.dumps(summary, indent=2, sort_keys=True)
    (output / "summary.json").write_text(report + "\n", encoding="utf-8")
    print(report)


if __name__ == "__main__":
    try:
        main()
    except (KeyError, OSError, ValueError, http.client.HTTPException) as exc:
        sys.exit(f"Migration acceptance incomplete: {exc}")
