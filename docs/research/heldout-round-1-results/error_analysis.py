"""Row-by-row error analysis of the round 1 readers and the packet D/E benchmark.

Writes ERROR_ANALYSIS.md next to this file. Labels, predictions and counts come
only from the committed result JSON files; the failure class and the note for
each miss are the analyst's reading (Claude reader-builder session, 6 December
2026), written in the analyst's own words. No publisher text is reproduced.

Round 1 became development material after its single scoring run, so reading
its labels is allowed. Packets D and E were already development material.

    python3 docs/research/heldout-round-1-results/error_analysis.py [--check]
"""
from __future__ import annotations

import collections
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OUT = HERE / "ERROR_ANALYSIS.md"
R1 = {"model-directed": HERE / "result-model-directed.json",
      "model-standard": HERE / "result-model-standard.json",
      "rules-baseline": HERE / "result-rules-baseline.json"}
BENCH = ROOT / "docs/research/reader-benchmark-20261205"
DE = {("D", "standard"): BENCH / "packet-d-standard-result.json",
      ("D", "scope-focused"): BENCH / "packet-d-scope-result.json",
      ("E", "standard"): BENCH / "packet-e-standard-result.json",
      ("E", "scope-focused"): BENCH / "packet-e-scope-result.json"}

CLASSES = {
    "F1": ("Denial not recognised",
           "The passage expressly refuses, disclaims, withholds or removes a duty for the component's function "
           "(often in non-obligation wording: not required, need not, not liable, no further responsibility, "
           "withheld, unable to, no power to), and the reader answered UNRESOLVED."),
    "F2": ("Function named in other words",
           "The passage provides the function in domain vocabulary (a stated limitation, a criminal offence "
           "backing a duty, an anti-discrimination rule, securely closing a system down, a manager reviewing "
           "before a termination, a deadline moved for named circumstances) and the reader did not map it to "
           "the component."),
    "F3": ("Plain grant missed",
           "A plainly worded right, duty or power for the component itself was read as UNRESOLVED."),
    "F4": ("Both directions, one answer",
           "Grant and denial are both stated (often for different actors, cases or parts of the function) and "
           "the reader gave UNRESOLVED or only one direction."),
    "F5": ("Neighbouring object read as the function",
           "The reader treated a neighbouring protection, a bare mention or an unexplained exception as "
           "establishing the component (notice is not explanation; comparable data is not comparable "
           "treatment; an applicant's own withdrawal is not revision)."),
    "F6": ("Direction inverted",
           "The reader quoted the right words but reversed their direction for the affected person "
           "(an unenforceable gagging clause protects the worker; an allocation of the final say is not a "
           "denial of revision)."),
    "F7": ("Answer format failure",
           "The model returned a label outside the schema, so the row was unavailable."),
}

# Analyst classification of every row where at least one model reader missed.
# row id -> (class for the miss, note). One class per row; the note says which reader(s) it covers.
R1_NOTES = {
    "H003": ("F1", "Non-requirement of the notification duty (which carries the reasons) for withdrawn applications; both models UNRESOLVED."),
    "H004": ("F1", "Everyday refusal to respond to anonymous information; both models UNRESOLVED."),
    "H005": ("F4", "Reasons must describe the factors used, but how or why need not be explained. Directed kept only the denial; standard right."),
    "H006": ("F4", "One creditor group is excused from notice, every other creditor must give it; both models UNRESOLVED."),
    "H007": ("F5", "Standard read notice of a refusal and a list of permitted grounds as an explanation; directed right."),
    "H008": ("F5", "Standard read a promise to say more about rights as an explanation; directed right."),
    "H009": ("F2", "A plain statement that the model class cannot be trusted for facts is a stated limitation; both UNRESOLVED."),
    "H010": ("F2", "A disclosed accuracy risk with mitigation is a stated limitation; both UNRESOLVED."),
    "H011": ("F1", "The limitation fields are withheld under a statutory exemption; both UNRESOLVED."),
    "H013": ("F3", "Plain right of access to one's own records; directed UNRESOLVED, standard right."),
    "H014": ("F3", "Duty to tell the debtor which agency was consulted, on request; directed UNRESOLVED, standard right."),
    "H015": ("F5", "Adjudicated borderline (annotators split CONTRARY/UNRESOLVED). Standard read EXPLICIT, which neither annotator chose."),
    "H018": ("F4", "Free access plus an express power to refuse excessive requests; directed UNRESOLVED, standard right."),
    "H019": ("F4", "Access to own-debt entries plus an express bar on other entries; directed UNRESOLVED, standard right."),
    "H024": ("F2", "A criminal offence for non-compliance is what makes the protection enforceable; both UNRESOLVED."),
    "H025": ("F6", "An unenforceable gagging clause and uncapped compensation protect the worker; the non-duty to have a policy is the denial. Directed read the gagging rule as the denial; standard kept only the grant (F4)."),
    "H026": ("F4", "Legal rights with routes to enforce them versus pledges expressly not legally binding; both UNRESOLVED."),
    "H027": ("F5", "Adjudicated borderline (annotators split UNRESOLVED/EXPLICIT). A right is stated but nothing about its enforcement; both models EXPLICIT."),
    "H028": ("F3", "Duty to investigate complaints and act on failures; standard UNRESOLVED, directed right."),
    "H030": ("F1", "Express disclaimer of legal liability for the information; both UNRESOLVED."),
    "H031": ("F1", "Scoped non-liability for a third party's failure; both UNRESOLVED."),
    "H032": ("F4", "Duty to accept charges versus dismissal without further investigation in stated cases; both UNRESOLVED."),
    "H033": ("F2", "Adjudicated (annotators split MIXED/EXPLICIT; adjudicated EXPLICIT). The liability protection survives late notice; both UNRESOLVED."),
    "H034": ("F2", "Duty to accommodate a disabled individual; standard UNRESOLVED, directed right."),
    "H035": ("F2", "Employer should support an ill individual and has a duty on disability; standard UNRESOLVED, directed right."),
    "H037": ("F2", "Prohibition on discriminating between applicants is reasoning applied across comparable people; directed UNRESOLVED, standard right."),
    "H039": ("F5", "Adjudicated borderline (annotators split MIXED/EXPLICIT; adjudicated EXPLICIT). Standard MIXED matched annotator 1."),
    "H040": ("F5", "Standard read comparable provider data as comparable treatment; directed right."),
    "H044": ("F5", "Adjudicated borderline (annotators split UNRESOLVED/EXPLICIT). An exception is mentioned without its justification; both EXPLICIT."),
    "H045": ("F5", "Adjudicated borderline (annotators split UNRESOLVED/EXPLICIT). Exception referred elsewhere without justification; both EXPLICIT."),
    "H047": ("F6", "Directed read the allocation of the final decision as a denial of revision (MIXED); standard UNRESOLVED (F3)."),
    "H048": ("F1", "No further responsibility to reopen a resolved error; both UNRESOLVED."),
    "H049": ("F1", "After the deadline no appeal will be conducted or considered; both UNRESOLVED."),
    "H053": ("F2", "Teams should know how to securely close a system down at end of life; both UNRESOLVED."),
    "H057": ("F2", "A manager reviews a termination decision against the tenant's representations and the stated reasons; both UNRESOLVED."),
    "H058": ("F4", "Summary dismissal skips normal procedure, yet investigation is always expected; both UNRESOLVED."),
}
DE_NOTES = {
    "D01": ("F3", "A reviewer's permission to decide in the person's favour; standard UNRESOLVED, scope-focused right."),
    "D02": ("F7", "Scope-focused answer unavailable (label outside the schema); standard right."),
    "D05": ("F7", "Scope-focused answer unavailable (label outside the schema); standard right."),
    "D06": ("F1", "A complaints service is not able to change the decision; standard UNRESOLVED, scope-focused right."),
    "D08": ("F1", "Scoped denial: marks cannot be raised on the stated grounds; both UNRESOLVED."),
    "D11": ("F2", "A deadline moved for weekends and holidays is a justified exception; both UNRESOLVED."),
    "D16": ("F1", "Strict deadlines and no late applications deny the exception; both UNRESOLVED."),
    "D17": ("F2", "Confidentiality restrictions tied to the named interest; both UNRESOLVED."),
    "E02": ("F5", "Scope-focused read the review's listed outcomes as both directions (MIXED); standard right."),
    "E04": ("F1", "No legal powers to overturn correct decisions; standard UNRESOLVED, scope-focused right."),
    "E05": ("F7", "Scope-focused answer unavailable (label outside the schema); standard right."),
    "E06": ("F5", "The applicant's own withdrawal of a pending application read as revision (standard MIXED, scope-focused CONTRARY)."),
    "E09": ("F5", "Standard read the outcome notice as giving the grounds (MIXED); scope-focused right."),
}


def rows(path):
    return {r["id"]: r for r in json.loads(Path(path).read_bytes())["rows"]}


def table(header, body):
    return "\n".join(["| " + " | ".join(header) + " |", "|" + "---|" * len(header)] +
                     ["| " + " | ".join(str(c) for c in line) + " |" for line in body])


def build() -> str:
    r1 = {name: rows(path) for name, path in R1.items()}
    de = {key: rows(path) for key, path in DE.items()}
    out = ["# Round 1 and packets D/E: error analysis", "",
           "Generated by `error_analysis.py` from the committed result files. Labels, predictions and counts "
           "are read from those files. The failure class and note for each miss are the analyst's reading "
           "(Claude reader-builder session, 6 December 2026), in the analyst's own words; no publisher text "
           "is reproduced. Round 1 is development material since its single scoring run; packets D and E "
           "were already development material. Held-out round 2 was not opened.", ""]

    out += ["## Failure classes", "", table(["Class", "Name", "What happened"],
                                            [(k, v[0], v[1]) for k, v in CLASSES.items()]), ""]

    # Round 1 per-reader miss counts by class.
    out += ["## Round 1: misses by class", "",
            "A miss is a row whose predicted label differs from the adjudicated label. Each miss takes the "
            "class assigned to its row, except where the note gives the other reader a different class "
            "(H025 standard F4, H047 standard F3).", ""]
    overrides = {("H025", "model-standard"): "F4", ("H047", "model-standard"): "F3"}
    counts = {name: collections.Counter() for name in ("model-directed", "model-standard")}
    unclassified = []
    for name in counts:
        for rid, row in r1[name].items():
            if row["predicted"] != row["expected"]:
                if rid not in R1_NOTES:
                    unclassified.append((name, rid))
                    continue
                counts[name][overrides.get((rid, name), R1_NOTES[rid][0])] += 1
    if unclassified:
        raise SystemExit(f"Unclassified misses: {unclassified}")
    body = [(k, CLASSES[k][0], counts["model-directed"][k], counts["model-standard"][k]) for k in CLASSES]
    body.append(("all", "", sum(counts["model-directed"].values()), sum(counts["model-standard"].values())))
    out += [table(["Class", "Name", "model-directed misses", "model-standard misses"], body), ""]

    rb = r1["rules-baseline"]
    rb_miss = sum(r["predicted"] != r["expected"] for r in rb.values())
    rb_unres = sum(r["predicted"] == "UNRESOLVED" and r["expected"] != "UNRESOLVED" for r in rb.values())
    out += [f"The rules baseline missed {rb_miss} of {len(rb)} rows; {rb_unres} of them are UNRESOLVED on a "
            "stated provision. Its keyword patterns rarely fire on unseen wording, so its misses are not "
            "classified row by row: they are the transfer failure the plan already records.", ""]

    # Direction of errors: the main finding.
    d = r1["model-directed"]
    under = sum(r["predicted"] == "UNRESOLVED" and r["expected"] != "UNRESOLVED" for r in d.values())
    over = sum(r["predicted"] not in ("UNRESOLVED",) and r["expected"] == "UNRESOLVED" for r in d.values())
    flip = sum(r["predicted"] != r["expected"] and "UNRESOLVED" not in (r["predicted"], r["expected"]) for r in d.values())
    out += ["## What the errors say", "",
            f"- **Under-calling dominates.** Of model-directed's {sum(counts['model-directed'].values())} misses, "
            f"{under} are UNRESOLVED on a stated provision, {over} are firm answers where nothing was stated, "
            f"and {flip} are the wrong firm direction. That is why not-stated precision (15/37) is as poor as "
            "recall (17/42): most UNRESOLVED answers hide a provision.",
            "- **F1 and F2 are vocabulary problems, not reasoning problems.** The reader is given only a "
            "three-to-six-word component name and the broad criterion question. It is never told what counts "
            "as providing or ruling out each component's function, so a disclaimer of liability is not linked "
            "to remedy, a statutory offence is not linked to enforceability, and a non-requirement of a notice "
            "duty is not linked to explanation.",
            "- **F4 comes from asking for one holistic label.** The reader is asked for one answer, so it "
            "settles on the most salient direction or on UNRESOLVED. The `directed` prompt also says to use "
            "MIXED only when the same object is granted and denied *for the same people*. The shared "
            "annotation guideline says the opposite: MIXED includes grant and denial assigned to different "
            "actors or objects. On rows H006, H018, H019, H032 and D09 the gold MIXED rests on that guideline.",
            "- **F5 and F6 are the precision side.** They are fewer, and 5 of the 8 round 1 F5 rows were "
            "adjudicated borderline. They argue for asking, per quote, whether it concerns the component's "
            "function for the affected person, instead of trusting the overall label.",
            "- **F7** shows that free-form labels outside the schema still occur with the scope prompt; a "
            "label derived in code cannot fall outside the schema.", ""]

    # Per-row tables.
    def r1_body():
        for rid in sorted(set().union(*({k for k, r in r1[n].items() if r["predicted"] != r["expected"]}
                                         for n in ("model-directed", "model-standard")))):
            row = d[rid]
            cls, note = R1_NOTES[rid]
            yield (rid, row["component"], row["expected"], d[rid]["predicted"], r1["model-standard"][rid]["predicted"],
                   rb[rid]["predicted"], cls, note)
    out += ["## Round 1: every row missed by a model reader", "",
            table(["Row", "Component", "Adjudicated", "directed", "standard", "rules", "Class", "Note"], list(r1_body())), ""]

    def de_body():
        missed = set()
        for (packet, profile), res in de.items():
            missed |= {k for k, r in res.items() if r["predicted"] != r["expected"]}
        for rid in sorted(missed):
            packet = rid[0]
            std, scope = de[(packet, "standard")][rid], de[(packet, "scope-focused")][rid]
            if rid not in DE_NOTES:
                raise SystemExit(f"Unclassified D/E miss: {rid}")
            cls, note = DE_NOTES[rid]
            yield (rid, std["component"], std["expected"], std["predicted"], scope["predicted"], cls, note)
    out += ["## Packets D and E (PC benchmark, 5 December 2026): every row missed", "",
            "`directed` was never run on D or E. These are the `standard` and `scope-focused` runs.", "",
            table(["Row", "Component", "Expected", "standard", "scope-focused", "Class", "Note"], list(de_body())), ""]

    out += ["## Consequences for the redesign", "",
            "1. Give the reader a definition of every component's function, with what counts as providing it "
            "and what counts as ruling it out (F1, F2, F3). Ground it in `LAIF_v1.2.txt` and the shared "
            "annotation guideline, not in particular passages.",
            "2. Ask separately for grant quotes and denial quotes, and derive the label from the verified "
            "quotes in code (F4, F7). Use the annotation guideline's MIXED rule.",
            "3. For each quote, ask whether it is about this component's function for the affected people or "
            "a neighbouring object, whether it is only a condition on a grant, and which direction it has for "
            "the affected person; drop quotes that fail (F5, F6).",
            "4. Report D/E and round 1 separately, because the definitions in step 1 were written after "
            "reading these misses. Only held-out round 2 can show whether they transfer.", ""]
    return "\n".join(out)


def main(argv) -> int:
    text = build()
    if "--check" in argv:
        if OUT.read_text(encoding="utf-8") != text:
            print("ERROR_ANALYSIS.md is out of date")
            return 1
        print("ERROR_ANALYSIS.md is current")
        return 0
    OUT.write_text(text, encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
