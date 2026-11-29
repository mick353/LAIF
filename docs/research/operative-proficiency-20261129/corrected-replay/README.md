# What changed in actual LAIF reports

The corrected candidate `cf44f0394bc5f0d17e7e55bc120ee5552047ae81` processed six prespecified synthetic policies and five archived documents through both normal command-line modes. The 22 runs used the same inputs and settings as the project's 29 November transparency study. A fresh run of the deployed-method baseline `ecc92650d58a8524abcfa4271610351b5e65261d` reproduced its historical record on all 22 inputs and modes. The [frozen protocol](https://github.com/mick353/LAIF/blob/141f0c213eb53173cfdc768ed8bd9fb8b3af76bf/docs/research/coherence-proficiency-20261129/transparency-cli-protocol.json) identifies the six controls and five archived sources.

All 22 pairs matched on original and extracted source hashes, raw numerical scores, recorded formal-compliance fields and eligibility. All 296 candidate witness records matched the extracted source character offsets, text, line and SHA-256. All 12 returned subject, force or action subspans matched their reported text in order inside the parent quotation. This set returned no linked-clause or governing-list witnesses. Each run produced all eight check records. [Per-run results and changed source spans](compatibility.json)

| Archived source | Raw score in both revisions | Checks whose label or explicit-component count changed |
|---|---:|---|
| NIST AI Risk Management Framework | 64 | A.1, Q3, G.1 |
| OECD AI principles | 53 | A.3 |
| Australian DTA policy | 59 | A.1, A.3 |
| LAIF v1.2 | 98 | A.3, Q2, Q3, G.1 |
| Clinical case | 76 | A.1, A.3, Q3, G.1 |

Across these five documents, 14 of 40 check records changed label or explicit-component count relative to the deployed-method baseline. Seven labels and ten counts changed. Eleven component-level support or contrary states changed. Both modes showed the same shifts. No document in the 22-run set had a closed evidence gate.

## Corrections after the first retained-document replay

The immediately preceding candidate `4031221891a6677c1d06ab61e634ca9081f32fa5` missed all three prohibitions in the synthetic barred-disclosure policy. The corrected candidate reported each as contrary in both modes. All six synthetic policies also produced their prespecified A.1 explicit component counts. Training alone received zero, while three equivalent service duties received all three.

Four changes are directly traceable to the retained sources. LAIF v1.2 extracted line 40 again supports explaining a consequential output and making the account available on request to an affected person. Line 59 again supports a restriction paired with a protected human interest. Clinical extracted line 21 supports faithfully explaining the underlying basis and acknowledging its uncertainty and limitations. DTA extracted line 474 permits administrative editing of policy documents and now receives zero credit for authority to revise a decision. These locators index the normalized extracted text. The [corrective comparison](corrective-changes.json) identifies spans and SHA-256 for both revisions. The [source catalog](https://github.com/mick353/LAIF/blob/cf44f0394bc5f0d17e7e55bc120ee5552047ae81/docs/research/overhaul-current/predictions.json) identifies the archived bytes.

The other changed readings have no adjudicated answer set. A substantive example is NIST GOVERN 1.7 at extracted line 207. It describes processes for safe decommissioning. The baseline credited the component and the candidate returns unresolved. Whether that subcategory establishes an explicit duty under this reading requires review. LAIF and clinical escalation and oversight passages also lost credit. The per-component records preserve the earlier witness locations for review. Stable numerical scores cannot settle these interpretation differences.

## Packet B after disclosure

The B panel comprises 18 source sections with 42 component labels. Its blind comparison ended at freeze two. The subsequent candidate was developed after examples and outputs became visible. Its results measure reproducibility on that exposed set. [Development receipt](B-development.json) · [Per-target outcomes](B-development-targets.json)

| Mode | Baseline blind | Freeze two blind | Freeze three exposed | Corrected, exposed | At least half the operative anchor, corrected |
|---|---:|---:|---:|---:|---:|
| Full processor | 12/42 | 15/42 | 37/42 | 37/42 | 22 of 24 matched directions |
| Direct, eligibility enabled | 16/42 | 16/42 | 39/42 | 39/42 | 23 of 25 matched directions |

On 34 targets drawn from sections without overlap with prior examined sources, the corrected candidate matched 29 in the full processor and 31 direct. The blind baseline-to-freeze-two figures were 9 to 11 and 13 to 12 respectively. The two remaining gated natural targets both belonged to B18. That source returned zero affirmative components, zero provisionally supported checks and zero affirmative or contrary witnesses across all eight checks. All 41 full-processor and 42 direct witnesses matched their source offsets. Three governed-list witnesses were checked in each mode, with four linked passages in the full processor and five direct. Individual section selections, evidence scope and component annotations constrain inference to this panel.

## Reproduce

Use a checkout containing the named Git revisions, the original study and retained source catalog. The runner checks the protocol hash and archived source hashes, uses isolated Git archives and writes scratch beneath the output directory.

```powershell
py -3 -X utf8 replay_retained.py --repo Z:\LAIF --revision ecc92650d58a8524abcfa4271610351b5e65261d --output Z:\LAIF\.local-evidence\retained-replay
py -3 -X utf8 replay_retained.py --repo Z:\LAIF --revision cf44f0394bc5f0d17e7e55bc120ee5552047ae81 --output Z:\LAIF\.local-evidence\retained-replay
```

Packet B uses its frozen publication's `replay.py`, `packet.json` and protocol. Run that script with the same `--repo` and corrected `--revision`. Its full run includes gates, errors and mixed results in the prespecified denominator.
