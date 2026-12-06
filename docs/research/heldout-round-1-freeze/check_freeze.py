"""Check that this checkout and the local runtime match the frozen round-1 reader configuration.

python3 docs/research/heldout-round-1-freeze/check_freeze.py                  # code, prompts, packet
python3 docs/research/heldout-round-1-freeze/check_freeze.py --ollama         # also the installed model and runtime
python3 docs/research/heldout-round-1-freeze/check_freeze.py --predictions PROFILE FILE   # after a run

Standard library only. It never reads packet labels, never runs a reader and never scores.
Exit status 0 means every check passed; anything else is a stop.
"""
from __future__ import annotations

import argparse
import hashlib
import http.client
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def computed() -> dict:
    """Values derived from the checkout, in the same shape as the FREEZE.json fields they check."""
    sys.path.insert(0, str(ROOT))
    from scripts import laif_auto_criteria as rules
    from scripts import laif_local_read as reader
    from scripts.laif_model_backend import canonical
    prompts = {}
    for name, protocol in reader.READING_PROFILES.items():
        prompts[name] = {"reading_protocol": protocol,
                         "system_prompt_sha256": sha(reader.instruction_for(protocol).encode("utf-8"))}
    return {"response_schema_sha256": sha(canonical(reader.SCHEMA)),
            "component_scope_sha256": sha(canonical(reader.COMPONENT_SCOPE)),
            "options": dict(reader.OPTIONS),
            "rules_sha256": sha(Path(rules.__file__).read_bytes()),
            "profiles": prompts}


def check(name: str, ok: bool, detail: str = "") -> bool:
    print(("PASS " if ok else "FAIL ") + name + (f": {detail}" if detail and not ok else ""))
    return ok


def check_checkout(freeze: dict) -> bool:
    ok = True
    for path, digest in sorted(freeze["reader_files"].items()):
        actual = sha((ROOT / path).read_bytes()) if (ROOT / path).is_file() else "missing"
        ok &= check(f"file {path}", actual == digest, actual)
    packet = freeze["packet"]
    for key in ("path", "seal_path"):
        target = ROOT / packet[key]
        digest = packet["sha256" if key == "path" else "seal_file_sha256"]
        ok &= check(f"packet file {packet[key]}", target.is_file() and sha(target.read_bytes()) == digest)
    seal = json.loads((ROOT / packet["seal_path"]).read_bytes())
    ok &= check("seal digest field", seal.get("eval_packet_adjudicated_sha256") == packet["sha256"])
    values = computed()
    ok &= check("rules sha256", values["rules_sha256"] == freeze["profiles"]["rules-baseline"]["rules_sha256"])
    for pid, profile in freeze["profiles"].items():
        if profile["kind"] != "local-model":
            continue
        mine = values["profiles"][profile["reading_profile"]]
        ok &= check(f"{pid} protocol", mine["reading_protocol"] == profile["reading_protocol"])
        ok &= check(f"{pid} system prompt sha256", mine["system_prompt_sha256"] == profile["system_prompt_sha256"],
                    mine["system_prompt_sha256"])
        ok &= check(f"{pid} response schema sha256", values["response_schema_sha256"] == profile["response_schema_sha256"])
        ok &= check(f"{pid} component scope sha256", values["component_scope_sha256"] == profile["component_scope_sha256"])
        expected = dict(profile["options"], num_predict=profile["num_predict"])
        ok &= check(f"{pid} options", values["options"] == expected, json.dumps(values["options"]))
    try:
        base = freeze["reader_code_commit"]
        ancestor = subprocess.run(["git", "merge-base", "--is-ancestor", base, "HEAD"], cwd=ROOT).returncode == 0
        ok &= check(f"HEAD contains reader commit {base[:12]}", ancestor)
        changed = subprocess.run(["git", "diff", "--quiet", base, "HEAD", "--", *freeze["reader_files"]], cwd=ROOT).returncode == 0
        ok &= check("reader files unchanged since the reader commit", changed)
    except OSError as exc:
        ok &= check("git available", False, str(exc))
    return ok


def ollama(endpoint: str, port: int) -> dict:
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=30)
    try:
        conn.request("GET", "/api/" + endpoint)
        response = conn.getresponse()
        if response.status != 200:
            raise ValueError(f"HTTP {response.status}")
        return json.loads(response.read(2_000_000))
    finally:
        conn.close()


def check_runtime(freeze: dict) -> bool:
    runtime = freeze["runtime"]
    try:
        tags = ollama("tags", runtime["port"]).get("models", [])
        version = ollama("version", runtime["port"]).get("version")
    except (OSError, ValueError) as exc:
        return check("Ollama reachable on loopback", False, str(exc))
    digest = next((m.get("digest") for m in tags if m.get("name") == runtime["model"]), None)
    ok = check(f"model {runtime['model']} installed with the frozen digest", digest == runtime["model_digest"], str(digest))
    ok &= check(f"Ollama version {runtime['version']}", version == runtime["version"], str(version))
    return ok


def check_predictions(freeze: dict, pid: str, path: Path) -> bool:
    profile = freeze["profiles"][pid]
    rows = [json.loads(line) for line in path.read_bytes().decode("utf-8").splitlines() if line.strip()]
    count_ok = check(f"{pid}: {freeze['packet']['rows']} predictions", len(rows) == freeze["packet"]["rows"], str(len(rows)))
    ok = True
    errors = sum("error" in r for r in rows)
    print(f"INFO {pid}: {errors} rows carry a reader error (scored as unavailable, not rerun)")
    for r in rows:
        if "error" in r:
            continue
        m = r.get("method", {})
        if profile["kind"] == "keyword-rules":
            good = m.get("rules_sha256") == profile["rules_sha256"] and m.get("route") == profile["route"]
        else:
            runtime = freeze["runtime"]
            good = (m.get("model") == runtime["model"] and m.get("model_digest") == runtime["model_digest"]
                    and m.get("runtime") == "Ollama" and m.get("reading_protocol") == profile["reading_protocol"]
                    and m.get("backend") == runtime["backend"])
        if not good:
            ok &= check(f"{pid}: method of {r.get('id')}", False, json.dumps(m, sort_keys=True))
    return check(f"{pid}: every prediction carries the frozen method", ok) and count_ok


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--freeze", type=Path, default=HERE / "FREEZE.json")
    ap.add_argument("--ollama", action="store_true", help="Also check the installed model digest and runtime version")
    ap.add_argument("--predictions", nargs=2, metavar=("PROFILE", "FILE"), action="append", default=[])
    ap.add_argument("--print-computed", action="store_true", help="Print the values derived from this checkout and stop")
    args = ap.parse_args(argv)
    if args.print_computed:
        print(json.dumps(computed(), indent=2, sort_keys=True))
        return 0
    freeze = json.loads(args.freeze.read_bytes())
    ok = check_checkout(freeze)
    if args.ollama:
        ok &= check_runtime(freeze)
    for pid, path in args.predictions:
        ok &= check_predictions(freeze, pid, Path(path))
    print("FREEZE CHECK:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
