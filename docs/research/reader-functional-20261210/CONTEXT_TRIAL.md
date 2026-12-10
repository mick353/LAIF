# Does nearby original wording improve a passage judgment?

The local reader gave the correct label on 52 of the 60 previously scored round-one passages when it could see nearby wording, up from 51. Three incorrect firm judgments disappeared and three new ones appeared. Both readers gave seven incorrect firm judgments among 44 firm answers. The changed reader fails the registered acceptance criteria. [Numerical results and prediction hashes](context-trial-r1.json)

| Measure | Original passage reader | Reader with nearby wording |
| --- | ---: | ---: |
| Correct label | 51/60 | 52/60 |
| Correct label on decisive passages | 37/42 | 37/42 |
| Correct decisive label with the reference evidence covered | 35/42 | 35/42 |
| Wrong firm answers | 7/44 | 7/44 |
| Correct among answers marked unresolved | 14/16 | 15/16 |
| Quotations found exactly within the target passage | 70/70 | 74/74 |

The reader used the same local model, numbered target segments and evidence rules. It received up to 600 characters immediately before and after each uniquely identified passage from the original normalized extraction. The added text was identified as orientation. Only the numbered target could supply evidence. The runner reproduced the original control from sealed answers before measuring the intervention. All 60 resulting predictions replayed byte for byte before scoring.

Fifty-four passages had unique locations in the original extractions. Four occurred in a later extraction with a different whole-source hash. Two could each be located in two places. Those six retained their original reading. All nine baseline errors had 600 characters of verified original text on each side.

Nearby wording helped the reader distinguish a creditor's duties from a person's access rights, identify both sides of a complaint provision, and distinguish access to comparative information from equal treatment. Two previously correct labels became wrong. One treated a contact instruction following decommissioning as authority to decommission. Another retained a procedural safeguard while dropping the exception to ordinary procedure. A further passage moved from unresolved to a wrong firm judgment. These observations come from a development set with known errors. The net change of one correct label does not establish performance on new documents.

From the repository root, the following command repeats the comparison using the original PC receipts and the installed local model. A fresh run directory is required. Replace `run` with `replay` and use the existing run directory for offline verification.

```powershell
py -3.11 -B -X utf8 docs/research/reader-functional-20261210/context_trial.py run .local-evidence/reader-functional-20261210/context-trial-r1-repeat
```
