"""Regenerate tables from the text-free development scores (standard library only)."""
import csv
from collections import Counter
from math import comb, sqrt
from pathlib import Path


def interval(k, n):
    if n == 0:
        return "n/a"
    z = 1.96
    p = k/n
    centre = (p+z*z/(2*n))/(1+z*z/n)
    radius = z*sqrt((p*(1-p)+z*z/(4*n))/n)/(1+z*z/n)
    return f"{k}/{n} ({100*p:.1f}%, {100*max(0, centre-radius):.1f}–{100*min(1, centre+radius):.1f})"


def paired(a, b):
    n = a+b
    return min(1., 2*sum(comb(n,i) for i in range(min(a,b)+1))/(2**n))


def report(rows):
    keys = {(r["round"], r["id"]) for r in rows}
    if len(keys) != len(rows) or Counter(r["round"] for r in rows) != {"r3":60,"r4":57,"r5":71,"r9":60}:
        raise ValueError("Incomplete or repeated rows.")
    arms = [k[:-10] for k in rows[0] if k.endswith("_predicted")]
    lines = ["# Swift development results", "",
             "Each cell gives a count, rate and descriptive Wilson 95% interval. Dependence between passages "
             "and prior development on these documents limit generalisation. Firm means explicit, contrary "
             "or mixed. Complete requires the correct decision and the full reference evidence.", "",
             "| Reader | Correct | Wrong firm | Complete | Review | Unavailable |",
             "|---|---|---|---|---|---|"]
    decisive = {"EXPLICIT", "CONTRARY", "MIXED"}
    if set(arms) != {"default", "candidate", "defer", "independent", "supplement", "challenge",
                     "challenged", "expanded", "relationship", "verified_only", "linked",
                     "dual", "dual_agreement", "dual_evidence"}:
        raise ValueError("Missing or unexpected reader.")
    for arm in arms:
        for r in rows:
            if (r[arm+"_predicted"] not in decisive | {"UNRESOLVED", "REVIEW", "UNAVAILABLE"}
                    or r["expected"] not in decisive | {"UNRESOLVED"}
                    or any(r[arm+"_"+field] not in ("True", "False")
                           for field in ("match", "grounded", "wrong_firm", "alternative_complete"))
                    or (r[arm+"_alternative_complete"] == "True"
                        and (r[arm+"_match"] != "True" or r["expected"] not in decisive))):
                raise ValueError("Invalid label or status.")
        preds = [r[arm+"_predicted"] for r in rows]
        n = len(rows)
        correct = sum(r["expected"] == p for r,p in zip(rows,preds))
        wrong = sum(p in decisive and r["expected"] != p for r,p in zip(rows,preds))
        firm = sum(p in decisive for p in preds)
        grounded = sum(r[arm+"_grounded"] == "True" for r in rows)
        if any((r[arm+"_wrong_firm"]=="True") != (p in decisive and p!=r["expected"])
               or (r[arm+"_match"]=="True") != (p==r["expected"])
               or (r[arm+"_grounded"]=="True" and (p not in decisive or p!=r["expected"]))
               for r,p in zip(rows,preds)):
            raise ValueError("Inconsistent score.")
        target = sum(r["expected"] in decisive for r in rows)
        lines.append(f"| {arm} | {interval(correct,n)} | {interval(wrong,firm)} | {interval(grounded,target)} "
                     f"| {interval(preds.count('REVIEW'),n)} | {interval(preds.count('UNAVAILABLE'),n)} |")
    lines += ["", "## Decision requirements", "",
              "Cells show the observed number and denominator. The decision requirements are recall ≥90%, "
              "wrong firm ≤2%, unresolved precision ≥95%, review ≤10% and 100% exact quotations. "
              "Any unavailable row also blocks consideration here. These are development screens only.", "",
              "| Reader | Recall | Wrong firm | Unresolved precision | Review | Exact quotations | Eligible to consider |",
              "|---|---|---|---|---|---|---|"]
    for arm in arms:
        preds = [r[arm+"_predicted"] for r in rows]
        gold = [r["expected"] for r in rows]
        hit = sum(a==b and a in decisive for a,b in zip(preds, gold))
        firm = sum(a in decisive for a in preds)
        correct_silent = sum(a==b=="UNRESOLVED" for a,b in zip(preds, gold))
        silent = preds.count("UNRESOLVED")
        reviewed = preds.count("REVIEW")
        cited = [r for r in rows if int(r[arm+"_witness_count"]) > 0]
        quotes = sum(int(r[arm+"_witness_count"]) for r in cited)
        exact = quotes > 0 and all(r[arm+"_all_exact"] == "True" for r in cited)
        qualifies = (100*hit >= 90*target and firm and 100*(firm-hit) <= 2*firm
                     and silent and 100*correct_silent >= 95*silent and 10*reviewed <= n
                     and exact and "UNAVAILABLE" not in preds)
        status = "Yes" if qualifies else "No"
        literal = f"{quotes}/{quotes}" if exact else "Check records"
        lines.append(f"| {arm} | {hit}/{target} | {firm-hit}/{firm} | {correct_silent}/{silent} | "
                     f"{reviewed}/{n} | {literal} | {status} |")
    lines += ["", "## Effect of the evidence reference", "",
              "Same 184 decisive rows and unchanged decisions. The second view uses adjudicated evidence "
              "when supplied in rounds 3–5. Round 9 has no such field. Official results remain primary.", "",
              "| Reader | Official complete | Adjudicated view | Gained | Lost |",
              "|---|---:|---:|---:|---:|"]
    for arm in arms:
        primary = {i for i, r in enumerate(rows) if r[arm+"_grounded"]=="True"}
        alternative = {i for i, r in enumerate(rows) if r[arm+"_alternative_complete"]=="True"}
        lines.append(f"| {arm} | {len(primary)} | {len(alternative)} | "
                     f"{len(alternative-primary)} | {len(primary-alternative)} |")
    lines += ["", "## Paired outcomes", "",
              "Counts are rows. Exact two-sided McNemar probabilities are descriptive, with no multiplicity "
              "or document clustering adjustment. Wrong firm uses all pairs here. A review counts as no firm "
              "error, so consult the review and recall figures as well.", "",
              "| Outcome | Comparison | Both | Default alone | Comparison alone | Neither | p |",
              "|---|---|---:|---:|---:|---:|---:|"]
    for measure in ["match","wrong_firm","grounded"]:
        for arm in arms[1:]:
            counts = Counter((r["default_"+measure]=="True", r[arm+"_"+measure]=="True")
                             for r in rows if measure!="grounded" or r["expected"] in decisive)
            a,b = counts[True,False],counts[False,True]
            lines.append(f"| {measure} | {arm} | {counts[True,True]} | {a} | {b} | {counts[False,False]} | {paired(a,b):.5f} |")
    lines += ["", "## Correct by target", "",
              "| Target | " + " | ".join(arms) + " |", "|---|" + "---:|"*len(arms)]
    for column in ["round","expected","component"]:
        for val in sorted({r[column] for r in rows}):
            group = [r for r in rows if r[column]==val]
            rates = [str(sum(r[a+"_match"]=="True" for r in group))+"/"+str(len(group)) for a in arms]
            lines.append(f"| {val} | " + " | ".join(rates) + " |")
    return "\n".join(lines)+"\n"


if __name__=="__main__":
    with Path(__file__).with_name("scores.csv").open(encoding="utf8", newline="") as file:
        print(report(list(csv.DictReader(file))),end="")
