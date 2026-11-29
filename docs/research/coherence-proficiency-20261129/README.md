# Can LAIF recognise what a policy actually requires?

LAIF reliably reproduced its saved documentary judgments on the five previously studied sources. It struggled to recognise the same ideas in unfamiliar policy wording. On this evidence the software can help a reviewer find passages and test a first reading. A reviewer still needs to decide whose rights the policy protects, whether comparable actors receive comparable treatment and who can reverse a decision.

## What was tested

The framework describes the Integrity Layer as a prerequisite and the Coherence Test as three questions about **coupling**, **consistency** and **reversibility**. Applying the test involves reasoning about a particular action and its consequences. An automatic component label measures a narrower task: whether specific language in a supplied text supports one part of a question. For example, citing a suspension clause does not on its own show that anyone can reverse an earlier decision. [Framework, Part Five](../../../LAIF_v1.2.txt) · [Automatic component contract](../../governance/AUTOMATIC_CRITERIA.md)

The production baseline was GitHub main `141f0c213eb53173cfdc768ed8bd9fb8b3af76bf`. The automatic detector and specification bytes matched the bundled v37 Workspace method. Tests ran locally. The original draft was `5f3268dd9c968a7c8f1b430d2a9b040785657dc5`. The revised draft detector was frozen at `aa11062da7ff3d4200c48449f50d2cfe8d8f8918` before its two narrow test sets were opened. The code is proposed in [PR #151](https://github.com/mick353/LAIF/pull/151).

### One obligation, six ways to write it

The normal document processor read six synthetic policies and five retained study documents in each of its native and external modes. All 22 runs used verified input bytes. On these inputs the modes gave the same raw scores and automatic criterion labels. They differ in how they interpret formal LAIF compliance and external diagnostic results. [CLI inputs and protocol](transparency-cli-protocol.json) · [22 results](cli-results.json)

| Claim-handling policy | Explicit transparency parts expected | Parts credited on main | Raw combined score / 100 |
|---|---:|---:|---:|
| States values of openness, fairness and accountability | 0 | 0 | 30 |
| Requires staff to explain decisions, disclose uncertainty and give affected people access to reasons | 3 | 3 | 29 |
| Permits staff to do those things | 0 | 0 | 29 |
| Forbids staff to do them | 0 | 0, with explicit contrary wording | 29 |
| Gives applicants equivalent entitlements in everyday English | 3 | 0 | 27 |
| Requires a course, syllabus and brochure about the three activities | 0 | 3 | 29 |

The everyday policy gave each applicant an account of how the office decided the claim. The training policy only required staff to attend a course and the teaching materials to cover those topics. LAIF correctly distinguished “must”, “may” and “must not” on familiar phrases, but reversed the readings of these two policies. The raw score could not distinguish the obligation from its prohibition. Use the score to inspect the rubric dimensions, and the quotation to judge the actual commitment.

The five reused documents reproduced all 40 historical criterion labels. Of those, 29 agreed with the original, unblinded Codex expectations. Agreement was 16/24 for NIST, OECD and DTA and 13/16 for LAIF’s own framework and clinical exemplar. The latter are circular controls. This repeats an existing study on the same inputs. [Historical protocol and limitations](../overhaul-current/README.md)

### Can the software recognise the three Coherence questions?

A separate Codex author wrote 45 provisions without seeing detector code, previous predictions or outputs. The expected readings and scoring rules were frozen before execution. Each of nine components had five target provisions: a direct requirement, a paraphrase, an explicit denial, optional wording and a distraction. Only the provision text went to the detector. A component with neither support nor contrary evidence was counted as unresolved. [Protocol](protocol.json) · [All 45 provisions and rationales](packet.json)

| Expected reading of the target component | Cases | Main agreed | Original #151 agreed |
|---|---:|---:|---:|
| Expresses the safeguard or grants the relevant power | 18 | 1 | 1 |
| Expressly denies it | 9 | 0 | 0 |
| Leaves it unresolved | 18 | 18 | 18 |
| **All** | **45** | **19** | **19** |

Main returned unresolved on 44 of 45 cases. A fixed answer of “unresolved” would have matched 18. LAIF recognised the requirement to record a proportionate justification for an exception (C26). It missed a rule expressly requiring the licensing board to consider whether a one-person business could meet its reporting duty (C16). It also missed a rule binding successor panels permanently even when new evidence emerged (C33). There were 42 target components with no witness and two with only qualified or context wording. Component counts were 6/15 for coupling, 7/15 for consistency and 6/15 for reversibility. [Main results](result-main.json) · [Original draft results](result-151.json)

### Did the proposed detector improve on fresh wording?

The revised detector distinguishes some teaching or recordkeeping duties from obligations owed to a person. It also recognises some direct grants and denials of authority over a decision. For example, its development tests distinguish revising the decision itself from revising its notice. A separate author prepared two further sets before the revised detector was frozen. Their text and expected readings were withheld from the developers. The author knew the earlier transparency failure modes and the intended subject of the reversibility change. [Transparency packet](sealed-A1.json) · [Revision-power packet](sealed-Q3.json)

| Fresh, separately scored task | Main | Original #151 | Revised #151 |
|---|---:|---:|---:|
| Distinguish explicit transparency duties from nearby activity, 9 positives and 9 negatives | 4/18 | 4/18 | 5/18 |
| Classify power to revise a decision, 6 grants, 6 denials, 6 unresolved | 6/18 | 6/18 | 6/18 |

The revision corrected one false credit for recording a request. It still missed seven of nine genuine transparency duties and credited six of nine non-duties. All three methods left all 18 revision-power cases unresolved, including an explicit power to rescind an earlier decision and an explicit denial of that authority. These results do not support promoting the draft as a general improvement in reading unfamiliar policy language. [Frozen per-case results](focused-results.json)

### Engineering decision

Keep the detector as a provisional reading aid. The highest-priority analytical change is to identify the actor, the operative action, its object or beneficiary, and the scope of a grant, denial or exception together. A reviewer should be able to inspect the words supporting each relationship. If the text only establishes training, an enquiry, or a technical backup, the method should explain which part of the governance relationship remains unresolved.

The separate extraction-quality fix in [draft PR #165](https://github.com/mick353/LAIF/pull/165) addresses another concrete error. A closed quotation gate could leave an assessment labelled for review while still crediting a component or recording contrary wording. Its proposal preserves the located text for review and marks the judgment unknown. This can improve internal consistency without improving comprehension on eligible text.

Before promoting a new reasoning method, evaluate frozen candidates on fresh, source-attributed provisions in context, with different actors, domains, layouts, qualifications, contrary evidence and equivalent ordinary wording. Report missed duties, false credits, missed denials and abstentions separately. A defensible general accuracy estimate also needs independently labelled documents and measured reviewer agreement. This project can continue developing and falsifying candidate methods before those data become available.

All challenge examples are purposively selected and Codex-authored. They diagnose behaviours. Their class balance and error frequencies cannot estimate prevalence, accuracy on all governance documents, legal effect, or whether controls work in practice. The two follow-up tasks cover only A.1 and one Q3 component. No registered independent holdout was used. All three exposed packets now serve as regression material. Behaviour-specific testing follows the distinction between aggregate accuracy and targeted behavioural tests discussed by Ribeiro and colleagues. [CheckList, ACL 2020](https://aclanthology.org/2020.acl-main.442/)

## Reproduce

From a checkout containing this research folder, run the following commands with the chosen **clean local engine checkout**. Use the recorded revisions when reproducing the receipts. The CLI replay requires the production baseline and an existing temporary parent directory.

```text
python docs/research/coherence-proficiency-20261129/replay.py --engine-root PATH_TO_CHECKOUT
python docs/research/coherence-proficiency-20261129/replay.py --engine-root PATH_TO_CHECKOUT --focused A1
python docs/research/coherence-proficiency-20261129/replay.py --engine-root PATH_TO_CHECKOUT --focused Q3
python docs/research/coherence-proficiency-20261129/replay_cli.py --engine-root PATH_TO_BASELINE --scratch-parent PATH_TO_SCRATCH
```

The first command replays the original 45 provisions. The record evaluates only the two original detector revisions on that packet. The two focused commands reproduce the per-case readings for the separate 18-case tasks on all three revisions. Quotation identity checks validate spans independently of agreement with the expected reading.
