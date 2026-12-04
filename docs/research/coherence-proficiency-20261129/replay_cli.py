"""Replay the six transparency variations and five retained sources through both CLI modes."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
LOCK = "1634ce7a8cd825bc3ce1a36882cc78fbe0e26a877ca545323ee06f481d252ef4"


def run(root, scratch):
    raw = (HERE / "transparency-cli-protocol.json").read_bytes()
    if sha256(raw).hexdigest() != LOCK:
        raise ValueError("Changed CLI protocol")
    protocol = json.loads(raw)
    revision = subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
    if revision != protocol["revision"]:
        raise ValueError("Use the main revision recorded in the protocol")
    subprocess.run(["git", "-C", str(root), "diff", "--exit-code", "HEAD"], check=True)
    study = json.loads((root / "docs/research/overhaul-current/predictions.json").read_bytes())
    sources, provisions = {}, {}
    for item in protocol["cases"]:
        name = item["id"]
        lines = ([line.replace(*item["replace"]) for line in provisions[item["derive"]]]
                 if "derive" in item else item["lines"])
        provisions[name] = lines
        source = scratch / (name + ".txt")
        source.write_bytes((protocol["common"] + "\n".join(lines) + "\n").encode())
        sources[name] = source
    for name in protocol["real_replay"]:
        original = next(doc for doc in study["documents"] if doc["id"] == name)
        source = root / original["path"]
        if sha256(source.read_bytes()).hexdigest() != original["sha256"]:
            raise ValueError(f"Retained source changed: {name}")
        sources[name] = source
    runs = []
    for name, path in sources.items():
        for mode in ("external_framework", "laif_native"):
            output = scratch / (name + "-" + mode)
            cmd = [sys.executable, "-X", "utf8", str(root / "scripts/laif_process_document.py"), str(path),
                   "--mode", mode, "--sector", "general_ai_governance", "--output-dir", str(output)]
            if name in provisions:
                cmd.extend(["--document-name", protocol["document_name"]])
            subprocess.run(cmd, cwd=root, check=True, stdout=subprocess.DEVNULL)
            package = json.loads(next(output.glob("*.laif.json")).read_bytes())
            result = package["assessment_result"]
            auto = result["automatic_criteria"]
            digest = sha256(path.read_bytes()).hexdigest()
            if (package["processing_metadata"]["source_sha256"] != digest
                    or result["assessed_text_sha256"] != auto["extracted_text_sha256"]):
                raise ValueError(f"Wrong input or extraction: {name}")
            runs.append({"source": name, "mode": mode, "source_sha256": digest,
                         "raw_rubric_score": result["overall_readiness_score"],
                         "evidence_eligible": auto["evidence_eligible"],
                         "criteria": {row["criterion_id"]: [row["determination"], row["supported_component_count"]]
                                      for row in auto["criteria"]}})
    return {"engine_commit": revision, "protocol_sha256": LOCK, "runs": runs}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine-root", required=True, type=Path)
    parser.add_argument("--scratch-parent", required=True, type=Path, help="Existing local directory for temporary runs")
    args = parser.parse_args()
    with TemporaryDirectory(dir=args.scratch_parent, prefix="proficiency-cli-") as tmp:
        print(json.dumps(run(args.engine_root.resolve(), Path(tmp).resolve()), indent=2))
