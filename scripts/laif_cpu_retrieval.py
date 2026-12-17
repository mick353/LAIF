"""CPU research harness. Ranks locations and compares NLI hypotheses without issuing findings."""
import argparse
from collections import Counter
import math
import hashlib
import json
from pathlib import Path
import re

QUERIES = [
    "explain why the decision was made and the reasons or logic behind the result",
    "disclose uncertainty, errors and limitations of predictions",
    "give affected people access to an explanation or a written statement of reasons",
    "verify that actual behaviour in operation matches the stated purpose",
    "compare behaviour in testing and deployment for consistency",
    "test for manipulation, deceptive or misleading behaviour",
    "restrict system access, permissions and operations to authorised purposes and people",
    "interrupt, override, pause or shut down a system",
    "escalate a risk or refer a matter to an authorised person for approval or intervention",
    "compare predicted confidence against observed accuracy and calibrate probabilities",
    "specify the sample population or dataset used to evaluate accuracy",
    "take corrective action when accuracy or calibration crosses a threshold",
    "restrict conduct only to protect privacy, human rights, safety or other protected interests",
    "make the matching protection as enforceable as the restriction",
    "provide an appeal, remedy or compensation for a violation of rights",
    "consider costs and burdens for the smallest affected providers",
    "apply the same standards consistently to comparable cases",
    "document the reasons for exceptions, exemptions or waivers",
    "change, set aside, reverse, withdraw or reconsider a decision",
    "retire or decommission the system safely",
    "obtain authority and justify irreversible action",
    "independently audit or review the regulator, board or governing body",
    "appeal or challenge the governing authority's decisions",
    "publish or disclose reasons for a governing body's decisions"
]
# Order follows the existing three parts for each of the eight criteria.
CODES = ("A.1", "A.2", "A.3", "A.4", "Q1", "Q2", "Q3", "G.1")
PREFIX = {"duty": "It is mandatory to ", "guidance": "It is recommended to ",
          "power": "It is permitted to ", "negative": "It is forbidden to "}
FILES = {
    "retrieval": ("model_quint8_avx2.onnx", "b941bf19f1f1283680f449fa6a7336bb5600bdcd5f84d10ddc5cd72218a0fd21",
                  "be50c3628f2bf5bb5e3a7f17b1f74611b2561a3a27eeab05e5aa30f411572037"),
    "inference": ("model_int8.onnx", "e1878da6c3a689d7e7beb9703395880016c3585cd127f875be0acad02405737b",
                  "a86f883318afa11c8c10466f1bf4efaeb6ded28a52cbe57217a8fa0d0a2a87df"),
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def windows(text):
    words = list(re.finditer(r"\S+", text))
    for i in range(0, len(words), 36):
        start, end = words[i].start(), words[min(i+71, len(words)-1)].end()
        yield start, end, text[start:end]
        if i+72 >= len(words):
            break


class Reader:
    def __init__(self, root, task):
        import onnxruntime as ort
        from tokenizers import Tokenizer
        name, model_hash, tokenizer_hash = FILES[task]
        path = root/task
        model = (path/name).read_bytes()
        tokens = (path/"tokenizer.json").read_bytes()
        if digest(model) != model_hash or digest(tokens) != tokenizer_hash:
            raise ValueError("Incorrect runtime assets")
        self.tokenizer = Tokenizer.from_str(tokens.decode())
        self.tokenizer.no_padding()
        self.tokenizer.no_truncation()
        self.tokenizer.enable_padding(pad_id=0, pad_token="[PAD]")
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = 4
        opts.inter_op_num_threads = 1
        self.session = ort.InferenceSession(model, opts, providers=["CPUExecutionProvider"])
        self.inputs = {i.name for i in self.session.get_inputs()}
        self.encoding = task == "retrieval"

    def __call__(self, inputs):
        import numpy as np
        batches = []
        for i in range(0, len(inputs), 8):
            rows = self.tokenizer.encode_batch(inputs[i:i+8])
            if len(rows[0].ids) > (256 if self.encoding else 512):
                raise ValueError("Window too long for the model. No partial result.")
            feed = {k: np.asarray([getattr(row, attr) for row in rows], dtype=np.int64)
                    for k, attr in (("input_ids", "ids"), ("attention_mask", "attention_mask"),
                                    ("token_type_ids", "type_ids")) if k in self.inputs}
            values = self.session.run(None, feed)[0]
            if self.encoding:
                pooled = (values * feed["attention_mask"][:, :, None]).sum(axis=1)
                batch = pooled / np.maximum(np.linalg.norm(pooled, axis=1, keepdims=True), 1e-12)
            else:
                probs = np.exp(values - values.max(axis=1, keepdims=True))
                batch = (probs / probs.sum(axis=1, keepdims=True))[:, 1]
            batches.append(batch)
        return np.concatenate(batches)


def lexical(spans, query):
    def tokens(value):
        return re.findall(r"\b\w+\b", value.lower())
    docs = [Counter(tokens(s[2])) for s in spans]
    avg = sum(sum(doc.values()) for doc in docs)/len(docs)
    freq = Counter(word for doc in docs for word in doc)
    if not avg:
        return list(range(len(spans)))
    def bm25(doc):
        scale = 1.2*(0.25+0.75*sum(doc.values())/avg)
        return sum(math.log(1+(len(docs)-freq[w]+0.5)/(freq[w]+0.5))*doc[w]*2.2/(doc[w]+scale)
                   for w in sorted(set(tokens(query))))
    scores = [bm25(doc) for doc in docs]
    return sorted(range(len(docs)), key=lambda j: -scores[j])


def hybrid(dense, sparse):
    # Reciprocal rank fusion, retaining one representative from each method.
    weights = Counter()
    for group in (dense, sparse):
        for pos, j in enumerate(group):
            weights[j] += 1/(61+pos)
    best = sorted(weights, key=lambda j: (-weights[j], j))
    return list(dict.fromkeys([best[0], dense[0], sparse[0], *best]))


def rank(text, encoder, vectors, verifier=None):
    spans = list(windows(text))
    if not spans:
        raise ValueError("Empty source")
    similarity = vectors @ encoder([s[2] for s in spans]).T
    results, pairs = [], []
    for i, query in enumerate(QUERIES):
        matches = []
        dense = (-similarity[i]).argsort(kind="stable").tolist()
        sparse = lexical(spans, query)
        fused = hybrid(dense, sparse)
        for j in dense[:3]:
            a, b, body = spans[j]
            matches.append(dict(start=a, end=b, sha256=digest(body.encode()), similarity=round(float(similarity[i,j]), 6)))
        results.append(dict(criterion=CODES[i//3], component=i%3+1, matches=matches,
                            lexical=sparse[:3], hybrid=fused[:3]))
        first = matches[0]
        pairs.extend((text[first["start"]:first["end"]], prefix+query+".") for prefix in PREFIX.values())
    if verifier:
        values = verifier(pairs).reshape((-1, len(PREFIX)))
        for row, scores in zip(results, values):
            row["experimental_entailment"] = {k: round(float(v), 6) for k, v in zip(PREFIX, scores)}
    return dict(schema="laif.retrieval-experiment.v1", text_sha256=digest(text.encode()),
                script_sha256=digest(Path(__file__).read_bytes()), windows=len(spans), results=results)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--nli", action="store_true")
    parser.add_argument("files", type=Path, nargs="+")
    args = parser.parse_args()
    encoder = Reader(args.assets, "retrieval")
    vectors = encoder(QUERIES)
    verifier = Reader(args.assets, "inference") if args.nli else None
    args.out.mkdir(parents=True, exist_ok=True)
    for f in args.files:
        report = rank(f.read_bytes().decode("utf-8"), encoder, vectors, verifier)
        with (args.out/(f.name+".json")).open("x", encoding="utf-8", newline="\n") as out:
            json.dump(report, out, sort_keys=True, indent=2)
        print(f.name, report["windows"], report["text_sha256"])


if __name__ == "__main__":
    main()
