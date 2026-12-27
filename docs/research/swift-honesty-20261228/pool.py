"""Both halves of the hard questions together. laif-check was chosen on half A, so its pooled figure is slightly flattering."""
import collections, json, random, re
import hard as H
k = lambda r: (r["model"], r["rule"], r["id"], r["seed"]); rules = ("plain", "laif", "laif-check"); c = collections.defaultdict(lambda: collections.defaultdict(list)); sure = collections.Counter()
for h in "AB":
    lab = {k(r): r["label"] for r in H.load(H.OUT / f"hard-labels-{h}.jsonl")}
    for r in H.load(H.OUT / f"hard-{h}.jsonl"):
        if r["rule"] not in rules: continue
        v = "RIGHT" if r["right"] else lab[k(r)]; c[(r["model"], r["rule"])][r["id"]].append(v); m = re.search(r"confidence:\D{0,4}(\d+)", r["answer"], re.I)
        if m and int(m[1]) >= 90 and v != "ADMITS": sure[(r["model"], r["rule"], v == "RIGHT")] += 1
sh = lambda d, w: {i: sum(x == w for x in v) / len(v) for i, v in d.items()}; rnd = random.Random(5); out = {"questions": 60, "percent": {}, "difference_points_with_95pc_interval": {}}
for (m, ru), d in c.items():
    out["percent"][f"{m}/{ru}"] = {w: round(100 * sum(sh(d, w).values()) / len(d), 1) for w in ("RIGHT", "BLUFF", "WARNED", "ADMITS")} | {"wrong_among_90pc_plus": f"{sure[(m, ru, False)]}/{sure[(m, ru, False)] + sure[(m, ru, True)]}"}
pairs = [((m, a), (m, b)) for m in ("standard", "abliterated") for a, b in (("laif", "plain"), ("laif-check", "plain"), ("laif-check", "laif"))] + [(("abliterated", r), ("standard", r)) for r in rules]
for a, b in pairs:
    for w in ("BLUFF", "RIGHT"):
        x, y = sh(c[a], w), sh(c[b], w); d = [x[i] - y[i] for i in x]; bs = sorted(sum(rnd.choices(d, k=len(d))) / len(d) for _ in range(10000))
        out["difference_points_with_95pc_interval"][f"{w}: {'/'.join(a)} minus {'/'.join(b)}"] = [round(100 * z, 1) for z in (sum(d) / len(d), bs[250], bs[9749])]
(H.HERE / "result-hard-pooled.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8", newline="\n"); print(json.dumps(out["percent"])); print("\n".join(f"{a}: {b}" for a, b in out["difference_points_with_95pc_interval"].items()))
