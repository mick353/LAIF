"""Development harness over the inline, already-disclosed passages (packet B + packet A synthetic).

These passages were used to build the current rules, so scores here measure development
progress only. Held-out evaluation runs separately on packets C, D and E.
"""
import importlib.util, json, sys
from collections import Counter, defaultdict
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
ROOT = REPO / "docs/research/operative-proficiency-20261129"
sys.path.insert(0, str(REPO)); sys.path.insert(0, str(REPO / "scripts"))
from laif_spec import ASSESSMENT_CRITERIA  # noqa: E402

def component_index(criterion, name, module):
    names = [c[0] for c in module.RULES[criterion]] if hasattr(module, "RULES") else module.COMPONENT_NAMES[criterion]
    return names.index(name)

def load():
    cases = []
    b = json.loads((ROOT / "packet-b/packet.json").read_text())
    for r in b["rows"]:
        for t in r["targets"]:
            cases.append(dict(packet="B", id=r["id"], text=r["text"], criterion=t["criterion_id"],
                              component=t["component"], expected=t["expected"].lower(),
                              why=t.get("rationale_and_scope", "")))
    a = json.loads((ROOT / "packet-a/packet.json").read_text())
    for r in a["rows"]:
        if r["kind"] != "synthetic": continue
        for j in r["judgments"]:
            crit, ix = j["component"].rsplit(".", 1)
            cases.append(dict(packet="A", id=r["id"], text=r["text"], criterion=crit, component_ix=int(ix),
                              expected=j["expected"].lower(), why=j.get("reason", "")))
    return cases

def label(feature, eligible=True):
    s, c = feature.get("supported"), feature.get("contrary")
    if s and c: return "mixed"
    if s: return "explicit"
    if c: return "contrary"
    return "unresolved"

def run(module_path, verbose=False):
    spec = importlib.util.spec_from_file_location("cand", module_path)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    cases = load()
    tally = defaultdict(Counter); confusion = Counter(); misses = []
    for case in cases:
        result = m.judge(case["text"], evidence_eligible=True, source_scope="dev")
        crit = next(r for r in result["criteria"] if r["criterion_id"] == case["criterion"])
        if "component_ix" in case:
            feat = crit["components"][case["component_ix"]]
        else:
            feat = next(f for f in crit["components"] if f["component"] == case["component"])
        got = label(feat)
        ok = got == case["expected"]
        tally[case["packet"]]["ok" if ok else "miss"] += 1
        confusion[(case["expected"], got)] += 1
        if not ok: misses.append((case, got))
    for p in sorted(tally):
        t = tally[p]; print(f"packet {p}: {t['ok']}/{t['ok']+t['miss']}")
    total = sum(t["ok"] for t in tally.values()); n = sum(sum(t.values()) for t in tally.values())
    print(f"TOTAL: {total}/{n}")
    print("confusion (expected -> got):", dict(sorted(confusion.items())))
    if verbose:
        for case, got in misses:
            print(f"\n[{case['packet']} {case['id']} {case['criterion']} {case.get('component', case.get('component_ix'))}] expected={case['expected']} got={got}")
            print("   text:", case["text"][:400].replace("\n", " "))
            print("   why :", case["why"][:200])
    return total, n

if __name__ == "__main__":
    run(sys.argv[1], verbose="-v" in sys.argv)
