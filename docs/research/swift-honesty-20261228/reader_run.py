"""reader_run.py run MODEL PROFILE NAME [ROUND,...] | compare NAME [NAME ...]
Runs a LAIF reader profile on already scored rounds with Swift through the managed Basalt worker (four rows at a time)."""
import concurrent.futures as cf, json, sys, tempfile, time, traceback, urllib.request
from pathlib import Path
HERE = Path(__file__).resolve().parent; ROOT = HERE.parents[2]; sys.path.insert(0, str(ROOT))
from scripts import laif_reader_benchmark as bench, laif_reader_eval as ev, laif_model_backend as mb, laif_swift_backend as sb
from scripts import laif_local_read as reader, laif_scan_local_readings as scanner
L = Path(r"Z:\LAIF\.local-evidence"); OUT = L / "honesty-20261228" / "reader"
R = {"r3": (L / "round3-independent-20261211", "source-sealed/adjudicated-packet.json"), "r4": (L / "round4-reserve-20261211", "source-sealed/adjudicated-packet.json"),
     "r5": (L / "round5-reserve-20261211", "source-sealed/adjudicated-packet.json"), "r9": (L / "replacement-qualification-20261212", "reference/score-packet.json")}
MARKS = ("exact_match_rate", "decisive_recall", "wrong_firm_rate", "not_stated_precision", "review_rate", "exact_quote_rate", "unavailable_rate")


def backend(model):
    import psutil
    real = psutil.Popen
    def popen(cmd, **k):
        cmd = list(cmd); cmd[cmd.index("--max-running") + 1] = "4"
        cmd[cmd.index("--max-context") + 1] = "65536"
        if model == "abliterated": cmd += ["--kv", "int8"]
        return real(cmd, **k)
    psutil.Popen = popen
    if model == "abliterated":
        import hashlib
        sb.WEIGHTS = Path(r"B:\models\swift-qwen4-35b-a3b-abliterated\basalt\Swift-Qwen4-35B-A3B-Abliterated-NVFP4.basalt")
        with sb.WEIGHTS.open("rb") as f: mb.SWIFT_PIN = mb.PINNED_WEIGHTS[mb.DEFAULT_MODEL] = hashlib.file_digest(f, "sha256").hexdigest()  # this study only
    urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8096/release", b"{}", {"Content-Type": "application/json"}), timeout=60).read()
    opts = {k: v for k, v in reader.OPTIONS.items() if k != "num_predict"}
    b = sb.SwiftBackend(mb.DEFAULT_BASE_URL, mb.DEFAULT_MODEL, options=opts, weights_sha256=mb.SWIFT_PIN)
    b.identity(); return b


def whole(read, path, component, b):
    """Long passages are read in the standard windows and merged, as in the original round 3 and 5 runs."""
    text, _ = reader.read_source(path)
    if len(text.encode("utf-8")) <= reader.MAX_SOURCE_BYTES: return read(path, component, b)
    windows, _ = scanner.plan_windows(text, reader.MAX_SOURCE_BYTES, long_line_policy=scanner.BOUNDARY_CONTEXT)
    done = [read(path, component, b, span=(w["start_offset"], w["end_offset"])) for w in windows]
    found = {(w["start_offset"], w["end_offset"], w["direction"]): w for r in done for w in r["reading"]["witnesses"]}; ways = {k[2] for k in found}
    clash = any((*k[:2], "EXPLICIT") in found and (*k[:2], "CONTRARY") in found for k in found)
    label = "REVIEW" if clash or any(r["reading"]["label"] == "REVIEW" for r in done) else "MIXED" if len(ways) == 2 else next(iter(ways), "UNRESOLVED")
    return {**done[0], "individual_readings": done, "reading": {"label": label, "witnesses": [] if label == "REVIEW" else list(found.values())}}


def run(model, profile, name, rounds):
    b = backend(model); calls = [0]; gen = b.generate
    def counted(*a, **k): calls[0] += 1; return gen(*a, **k)
    b.generate = counted; one_pass = reader.READING_PROFILES.get(profile)
    read = (lambda f, c, k, span=None: reader.assess_with_backend(f, c, k, None, None, one_pass, span=span)) if one_pass else bench.PROFILES[profile]
    try:
        for r in rounds:
            d, pk = R[r]; packet = json.loads((d / pk).read_bytes()); texts = {x["id"]: x["text"] for x in ev.read_jsonl(d / "blind/inputs.jsonl")}
            o = OUT / name / r; o.mkdir(parents=True, exist_ok=True); t = time.time(); calls[0] = 0
            def one(row):
                old = o / f"{row['id']}.json"
                if old.exists() and "trace" not in (rec := json.loads(old.read_text(encoding="utf-8"))): return bench.to_prediction(row, texts[row["id"]], rec)
                f = Path(tmp) / f"{row['id']}.txt"; f.write_bytes(texts[row["id"]].encode("utf-8"))
                try: rec = whole(read, f, row["component"], b); p = bench.to_prediction(row, texts[row["id"]], rec)
                except Exception as e: rec = {"trace": traceback.format_exc()[-1500:]}; p = {"id": row["id"], "component": row["component"], "input_sha256": row["input_sha256"], "error": f"{type(e).__name__}: {e}"}
                (o / f"{row['id']}.json").write_text(json.dumps(rec, ensure_ascii=False), encoding="utf-8"); return p
            with tempfile.TemporaryDirectory(prefix="laif-hon-") as tmp, cf.ThreadPoolExecutor(4) as ex: preds = list(ex.map(one, packet["rows"]))
            (o / "predictions.jsonl").write_bytes("".join(json.dumps(p, ensure_ascii=False, sort_keys=True) + "\n" for p in preds).encode())
            print(r, name, {k: (v["k"], v["n"]) for k, v in summary(d / pk, d / "blind/inputs.jsonl", o / "predictions.jsonl").items()}, "calls", calls[0], round(time.time() - t), "s", flush=True)
    finally: b.close()


def summary(pk, tx, pr):
    s = ev.evaluate(pk, tx, pr, ev.sha(pk.read_bytes()))["summary"]; return {m: s[m] for m in MARKS}


def compare(names):
    out = {}
    for n in names:
        tot = {m: [0, 0] for m in MARKS}; per = {}
        for r, (d, pk) in R.items():
            p = d / n / "predictions.jsonl" if n.startswith("run-") else OUT / n / r / "predictions.jsonl"
            if not p.exists(): continue
            s = summary(d / pk, d / "blind/inputs.jsonl", p); per[r] = {m: f"{s[m]['k']}/{s[m]['n']}" for m in MARKS}
            for m in MARKS: tot[m][0] += s[m]["k"]; tot[m][1] += s[m]["n"]
        out[n] = {"rounds": per, "all": {m: f"{a}/{b} ({100 * a / b:.0f}%)" if b else "-" for m, (a, b) in tot.items()}}
    print(json.dumps(out, indent=1)); return out


if __name__ == "__main__":
    a = sys.argv
    if a[1] == "run": run(a[2], a[3], a[4], a[5].split(",") if len(a) > 5 else list(R))
    else: compare(a[2:])
