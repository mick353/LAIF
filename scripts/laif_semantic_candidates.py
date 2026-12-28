"""Optional CPU-only ranking over exact provision units. Never a finding.

Run python -m scripts.laif_semantic_candidates INPUT.jsonl --assets DIR --output NEW.jsonl
The input fields are id, component and text. No inference libraries load on import.
"""
import argparse
from hashlib import sha256
import json
import math
from pathlib import Path

from laif_engine.evidence_search import SEARCH
from scripts import laif_document_reasoning as review

SCHEMA = "laif.semantic-candidates.v1"
# Same pinned files as the Site search and the CPU study. Never fetch weights.
PINS = {
    "model.onnx": "b941bf19f1f1283680f449fa6a7336bb5600bdcd5f84d10ddc5cd72218a0fd21",
    "tokenizer.json": "be50c3628f2bf5bb5e3a7f17b1f74611b2561a3a27eeab05e5aa30f411572037",
}
QUESTIONS = {f"{k}.{i}": q for k, group in SEARCH.items() for i, q in enumerate(group)}


def _assets(directory):
    """Hash the exact bytes passed to inference. Do not reopen by path."""
    files = {}
    for name, expected in PINS.items():
        data = (directory / name).read_bytes()
        if sha256(data).hexdigest() != expected:
            raise ValueError(f"Unexpected {name} digest")
        files[name] = data
    return files


def _windows(ids):
    """The pinned BERT tokenizer surrounds each contiguous slice with CLS and SEP."""
    for start in range(0, len(ids), 192):
        yield [101, *ids[start:start+254], 102]
        if start+254 >= len(ids):
            break


class MiniLM:
    def __init__(self, directory):
        files = _assets(directory)
        import numpy as np
        import onnxruntime as ort
        from tokenizers import Tokenizer

        self.np = np
        options = ort.SessionOptions()
        options.intra_op_num_threads = 4
        options.inter_op_num_threads = 1
        self.session = ort.InferenceSession(files["model.onnx"], options, providers=["CPUExecutionProvider"])
        if self.session.get_providers() != ["CPUExecutionProvider"]:
            raise ValueError("Expected CPU execution only.")
        self.tokenizer = Tokenizer.from_buffer(files["tokenizer.json"])
        self.tokenizer.no_truncation()
        self.tokenizer.no_padding()
        self._cache = {}

    def _vectors(self, text):
        np = self.np
        ids = self.tokenizer.encode(text, add_special_tokens=False).ids
        for window in _windows(ids):
            data = {"input_ids": window, "attention_mask": [1]*len(window), "token_type_ids": [0]*len(window)}
            inputs = {x.name: np.array([data[x.name]], dtype=np.int64) for x in self.session.get_inputs()}
            hidden = self.session.run(None, inputs)[0][0]
            if hidden.shape != (len(window), 384):
                raise ValueError("Unexpected encoder output.")
            # Independent unpadded runs avoid batch-dependent truncation and pooling.
            vector = hidden.mean(axis=0)
            norm = np.linalg.norm(vector)
            if not np.isfinite(norm) or norm == 0:
                raise ValueError("Invalid embedding.")
            yield vector / norm

    def scores(self, packet, query):
        # Reuse vectors on consecutive questions about the same extraction.
        # Bound storage to 8192 vectors (~12 MiB of float32) plus one active unit.
        if self._cache.get("hash") != packet["text_sha256"]:
            self._cache = dict(hash=packet["text_sha256"], count=0, vectors={})
        question, = self._vectors(query)
        cached = self._cache["vectors"]
        for unit in packet["units"]:
            key = unit["start"], unit["end"]
            if key in cached:
                vectors = cached[key]
            else:
                vectors = tuple(self._vectors(unit["quote"]))
                if self._cache["count"] + len(vectors) <= 8192:
                    cached[key] = vectors
                    self._cache["count"] += len(vectors)
            # None keeps units with no encodable text visible at the tail.
            yield max((float(question @ vec) for vec in vectors), default=None)


def _validate(row):
    if not isinstance(row, dict) or any(not isinstance(row.get(k), str) or not row[k].strip()
                                        for k in ("id", "component", "text")):
        raise ValueError("Expected nonempty id, component and text.")
    if row["component"] not in QUESTIONS:
        raise ValueError("Unknown component.")
    if "input_sha256" in row and row["input_sha256"] != review.digest(row["text"]):
        raise ValueError("Input hash mismatch.")


def _fusion(semantic, structural):
    scores = {}
    for order in (semantic, structural):
        for rank, i in enumerate(order, 1):
            scores[i] = scores.get(i, 0.0) + 1/(60+rank)
    return sorted(scores, key=lambda i: (-scores[i], i))


def _record(row, packet, semantic, unencoded):
    component = row["component"]
    queue = review.review_queue(packet, component)
    terms = [item["unit"] for item in queue if item["basis"] == "question terms"]
    structural = [item["unit"] for item in queue]
    rankings = dict(terms=terms, structural=structural, semantic=semantic, fusion=_fusion(semantic, structural))
    canonical = json.dumps(packet, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return dict(schema=SCHEMA, id=row["id"], component=component, text_sha256=packet["text_sha256"],
                packet_sha256=review.digest(canonical), question_sha256=review.digest(QUESTIONS[component]),
                assets=PINS.copy(), unit_count=len(packet["units"]), unencoded=unencoded, rankings=rankings)


def _packet(row):
    _validate(row)
    packet = review.analyse(row["text"])
    if packet["graph"]["truncated"] or not packet["units"]:
        raise ValueError("Incomplete provision map. No ranking returned.")
    return packet


def rank(row, encoder):
    packet = _packet(row)
    scores = list(encoder.scores(packet, QUESTIONS[row["component"]]))
    if (len(scores) != len(packet["units"])
            or not any(s is not None for s in scores)
            or any(s is not None and not math.isfinite(s) for s in scores)):
        raise ValueError("Incomplete or invalid encoder output.")
    semantic = sorted(range(len(scores)), key=lambda i: -scores[i] if scores[i] is not None else math.inf)
    missing = [i for i, score in enumerate(scores) if score is None]
    return _record(row, packet, semantic, missing)


def bind(row, result):
    """Validate source, unit IDs and fusion. Only model replay verifies cosine order."""
    packet = _packet(row)
    n = len(packet["units"])
    if not isinstance(result, dict) or not isinstance(result.get("rankings"), dict):
        raise ValueError("Missing rankings.")
    order = result["rankings"].get("semantic")
    missing = result.get("unencoded")
    for ids in (order, missing):
        if (not isinstance(ids, list) or any(type(i) is not int or not 0 <= i < n for i in ids)
                or len(set(ids)) != len(ids)):
            raise ValueError("Invalid unit IDs.")
    if len(order) != n or len(missing) >= n or (missing and order[-len(missing):] != missing):
        raise ValueError("Ranking does not cover the provision map.")
    expected = _record(row, packet, order, missing)
    if json.dumps(expected, sort_keys=True) != json.dumps(result, sort_keys=True):
        raise ValueError("Ranking differs from source, settings or derived order.")
    return packet


def _fields(pairs):
    if len(dict(pairs)) != len(pairs):
        raise ValueError("Duplicate field.")
    return dict(pairs)


def records(path):
    seen = set()
    with path.open(encoding="utf8") as handle:
        for line in handle:
            row = json.loads(line, object_pairs_hook=_fields)
            _validate(row)
            key = row["id"], row["component"]
            if key in seen:
                raise ValueError("Duplicate id and component.")
            seen.add(key)
            yield row
    if not seen:
        raise ValueError("Empty input.")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    if args.output.exists():
        raise FileExistsError(args.output)
    encoder = MiniLM(args.assets)
    results = [rank(row, encoder) for row in records(args.input)]
    with args.output.open("x", encoding="utf8", newline="\n") as out:
        for result in results:
            print(json.dumps(result, sort_keys=True, separators=(",", ":")), file=out)


if __name__ == "__main__":
    main()
