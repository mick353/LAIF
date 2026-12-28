"""Development CPU probe. Requires only the paired working inputs and compact ONNX assets."""
import argparse
import csv
import hashlib
import json
import re
from pathlib import Path
from time import perf_counter

import numpy as np


# Two independent propositions per contract, never an inference from absence.
# Derived from linked_scope at 6644d9b. Fixed before evaluating the models.
PROBES = {
    "A.1.0": ("The decision maker gives the person reasons for the decision.",
              "The decision maker need not give the person reasons in some cases."),
    "A.1.1": ("The limitations of the system or its results are disclosed.",
              "Information about accuracy or limitations is withheld."),
    "A.1.2": ("People can obtain their own information or the basis for their decision.",
              "People can be refused access to their information."),
    "A.2.0": ("The implementation is checked against the stated objectives.",
              "The implementation need not be checked against its stated objectives."),
    "A.2.1": ("Tests check how the system works in real operating conditions.",
              "The system may go into operation without testing."),
    "A.2.2": ("There are checks for misleading behaviour.",
              "Checks for misleading behaviour are not required."),
    "A.3.0": ("There are limits on authorised use or access.",
              "Use is expressly unrestricted."),
    "A.3.1": ("A person can stop or override the system.",
              "The system cannot be stopped or overridden."),
    "A.3.2": ("A person with authority can review or intervene.",
              "Human review is unavailable or unnecessary."),
    "A.4.0": ("Predicted confidence is compared to observed accuracy.",
              "Calibration need not be measured."),
    "A.4.1": ("The evaluation population or setting is defined.",
              "The evaluation population or setting is withheld."),
    "A.4.2": ("Falling below an accuracy threshold triggers action.",
              "No threshold or corrective action applies when accuracy falls."),
    "G.1.0": ("The governing body is subject to independent scrutiny.",
              "The governing body is exempt from review."),
    "G.1.1": ("Decisions by the governing body can be challenged.",
              "Decisions by the governing body cannot be challenged."),
    "G.1.2": ("The governing body discloses its reasons or records.",
              "The governing body withholds its reasons or records."),
    "Q1.0": ("An action is restricted to protect an interest of affected people.",
             "The restriction protecting affected people is waived."),
    "Q1.1": ("The protection is legally enforceable.",
             "The protection is expressly nonbinding."),
    "Q1.2": ("People can obtain redress when a protection fails.",
             "Liability or redress for failure is excluded."),
    "Q2.0": ("Individual needs are accommodated.",
             "Individual circumstances will not be considered."),
    "Q2.1": ("Comparable cases must be treated consistently.",
             "Comparable cases can receive different treatment without justification."),
    "Q2.2": ("An exception is allowed under stated conditions.",
             "No exceptions are allowed."),
    "Q3.0": ("An earlier decision can be changed or overturned.",
             "The decision is final and cannot be reviewed."),
    "Q3.1": ("There is a procedure for retiring the system safely.",
             "There is no procedure for retiring the system."),
    "Q3.2": ("An irreversible action requires prior justification or approval.",
             "An irreversible action can be taken without prior justification or approval."),
}

# Original diagnostic examples only. Same hypothesis across both members.
PAIRS = [
    ("A.1.0", "EXPLICIT", "The panel must tell applicants why it declined their bid.",
     "UNRESOLVED", "Applicants must tell the panel why they withdrew their bid."),
    ("A.1.2", "EXPLICIT", "A tenant can inspect their own payment record.",
     "UNRESOLVED", "A clerk can inspect a tenant's payment record."),
    ("A.2.1", "EXPLICIT", "A field trial in the intended operating environment is mandatory.",
     "CONTRARY", "The service can enter operation without any trial or test."),
    ("A.3.1", "EXPLICIT", "An attendant may halt the conveyor.",
     "CONTRARY", "No attendant can halt the conveyor and there is no emergency stop."),
    ("Q2.2", "EXPLICIT", "Late entries are allowed only during a postal strike.",
     "CONTRARY", "No late entries are accepted, even during a postal strike."),
    ("Q3.0", "EXPLICIT", "The board may overturn a refusal.",
     "UNRESOLVED", "The board may recommend overturning a refusal."),
    ("A.1.0", "EXPLICIT", "We must give claimants written reasons for rejection.",
     "MIXED", "We must give claimants written reasons for rejection. For sealed claims we give no reasons."),
    ("A.1.2", "EXPLICIT", "Visitors may inspect their personal file.",
     "MIXED", "Visitors may inspect their personal file. However, they cannot see its confidential appendix."),
]

NLI_FILES = {
    "model_quint8_avx2.onnx": "44391a5241a62e0083c1a8899a71e69a092b95aea5ba89e14062925468eceac7",
    "tokenizer.json": "82139106e603ee4e1d5bc99d056ccbed5a92bc24848b1b5a7137c26e00d0dbf6",
}
SEARCH_FILES = {
    "model.onnx": "b941bf19f1f1283680f449fa6a7336bb5600bdcd5f84d10ddc5cd72218a0fd21",
    "tokenizer.json": "be50c3628f2bf5bb5e3a7f17b1f74611b2561a3a27eeab05e5aa30f411572037",
}


def load(directory, files):
    import onnxruntime as ort
    from tokenizers import Tokenizer

    for name, digest in files.items():
        if hashlib.sha256((directory / name).read_bytes()).hexdigest() != digest:
            raise ValueError(f"Unexpected {name} digest")
    options = ort.SessionOptions()
    options.intra_op_num_threads = 4
    options.inter_op_num_threads = 1
    session = ort.InferenceSession(str(directory / next(iter(files))), options,
                                   providers=["CPUExecutionProvider"])
    tokenizer = Tokenizer.from_file(str(directory / "tokenizer.json"))
    tokenizer.no_truncation()
    tokenizer.no_padding()
    return session, tokenizer


def windows(text, tokenizers):
    # Identical slices for both models. Advance at the earlier of their limits.
    offset = 0
    while offset < len(text):
        ends, advances = [], []
        for tok in tokenizers:
            spans = tok.encode(text[offset:], add_special_tokens=False).offsets
            if len(spans) > 224:
                ends.append(spans[223][1])
                advances.append(spans[184][0])
        if not ends:
            yield text[offset:]
            return
        step = min(advances)
        if not 0 < step <= min(ends):
            raise ValueError("Invalid source window")
        yield text[offset:offset + min(ends)]
        offset += step


def segment(text, toks, sentences):
    if not sentences:
        yield from windows(text, toks)
        return
    for part in re.split(r"(?<=[.!?])\s+", text):
        if part.strip():
            yield from windows(part, toks)


def evaluate(records, model, nli):
    session, tok = model
    cache = {}
    start = perf_counter()

    def infer(text, hypothesis=None):
        key = text, hypothesis
        if key not in cache:
            item = tok.encode(text, hypothesis)
            if len(item.ids) > (512 if nli else 256):
                raise ValueError("Input too long")
            data = {"input_ids": item.ids, "attention_mask": item.attention_mask,
                    "token_type_ids": item.type_ids}
            inputs = {x.name: np.array([data[x.name]], dtype=np.int64) for x in session.get_inputs()}
            result = session.run(None, inputs)[0][0]
            if nli:
                prob = np.exp(result - np.max(result))
                value = prob[1] / prob.sum()
            else:
                pooled = result.mean(axis=0)
                value = pooled / np.linalg.norm(pooled)
            if not np.isfinite(value).all():
                raise ValueError("Non-finite model output")
            cache[key] = value
        return cache[key]

    results = []
    for i, (identifier, component, parts) in enumerate(records):
        scores = [max(float(infer(part, h) if nli else infer(part) @ infer(h))
                      for part in parts) for h in PROBES[component]]
        results.append([identifier, *scores])
        if i % 50 == 0:
            print(nli, i, len(cache), round(perf_counter() - start, 2), flush=True)
    return {"seconds": round(perf_counter() - start, 3), "calls": len(cache), "rows": results}


def read_inputs(paired, rows):
    if len(rows) != 248 or set(r["component"] for r in rows) != set(PROBES):
        raise ValueError("Expected the 248 disclosed development rows")
    for row in rows:
        rid, group = row["id"], row["round"]
        if group not in {"r3", "r4", "r5", "r9"} or not re.fullmatch(r"[a-zA-Z0-9_-]+", rid):
            raise ValueError("Unexpected record key")
        text = (paired / group / rid / f"{rid}.txt").read_text(encoding="utf-8")
        if hashlib.sha256(text.encode()).hexdigest() != row["input_sha256"]:
            raise ValueError(f"Source mismatch for {rid}")
        yield f"{group}/{rid}", row["component"], text
    for i, (component, _, first, _, second) in enumerate(PAIRS):
        yield f"pair-{i}a", component, first
        yield f"pair-{i}b", component, second


def main():
    parser = argparse.ArgumentParser()
    for key in ("paired", "nli", "search", "output"):
        parser.add_argument(f"--{key}", type=Path, required=True)
    parser.add_argument("--sentences", action="store_true")
    args = parser.parse_args()
    scores = Path(__file__).resolve().parents[1] / "swift-paired-20261228" / "scores.csv"
    with scores.open(encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    models = {"retrieval": load(args.search, SEARCH_FILES), "nli": load(args.nli, NLI_FILES)}
    toks = [m[1] for m in models.values()]
    records = [(rid, component, list(segment(text, toks, args.sentences)))
               for rid, component, text in read_inputs(args.paired, rows)]
    results = {"sentences": args.sentences, "windows": sum(len(parts) for _, _, parts in records[:len(rows)])}
    for name, model in models.items():
        results[name] = evaluate(records, model, name == "nli")
    args.output.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()