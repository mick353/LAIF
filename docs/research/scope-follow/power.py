"""Secondary audit of role evidence, independent of decision and procedure labels."""
from pathlib import Path
import sys
from measure import check_lock, trial, load, records, write, mb, HERE


def audit(root):
    work = root/"scope-follow"
    check_lock(work, "blind")
    path = work/"fresh/private/power.jsonl"
    if mb.sha(path.read_bytes()) != (HERE/"power.sha256").read_text().strip():
        raise ValueError("Reference changed")
    refs = records(path)
    cases = trial.cases(root, "blind")
    if refs.keys() != {uid for uid, _, _ in cases}:
        raise ValueError("Missing judgments")
    for uid, component, text in cases:
        ref = refs[uid]
        if type(ref["established"]) is not bool or ref["established"] != bool(ref["basis"]):
            raise ValueError("Invalid role evidence")
        required = set()
        for w in ref["basis"]:
            a, b = w["start"], w["end"]
            if (type(a) is not int or type(b) is not int or not 0 <= a < b <= len(text)
                    or not text[a:b].strip()):
                raise ValueError("Invalid role anchor")
            required.update(i for i in range(a, b) if not text[i].isspace())
        units = trial.roles.source(text)["units"]
        for method in ("default", "decision", "roles", "frames", "named"):
            record = load(work/"blind/blind"/uid/method/"prediction.json")
            selected = {i for w in record["witnesses"] for i in range(w["start"], w["end"])}
            raw = record.get("raw", {})
            ids = set(raw.get("a_relation", {}).get("basis", []))
            for case in raw.get("cases", []):
                if case["b_power"] not in ("ordinary_activity", "not_shown"):
                    ids.update(case["e_basis"])
            basis = {i for j in ids for i in range(units[j-1]["start"], units[j-1]["end"])}
            chosen = bool(selected)
            yield dict(id=uid, component=component, method=method, established=int(bool(required)),
                       firm=int(chosen), unsupported=int(chosen and not required),
                       cited=int(bool(required) and required <= selected),
                       in_basis=int(bool(required) and required <= basis)
                       if method not in ("default", "decision") else "")


if __name__ == "__main__":
    rows = list(audit(Path(sys.argv[1])))
    write(Path(sys.argv[2]), rows)
    for k in dict.fromkeys(r["method"] for r in rows):
        print(k, {key: sum(r[key] or 0 for r in rows if r["method"] == k)
                  for key in ("established", "firm", "unsupported", "cited", "in_basis")})
