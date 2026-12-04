# Can LAIF identify who owes reasons and who can revise a decision?

This internal study compares the released document processor, two candidate rule revisions and the released, optional local model reader on 20 fictional policy passages. Ten ask whether the affected party is given reasons for a decision. Ten ask whether someone has the power to revise a completed decision. The [case texts, labels and primary scoring protocol](packet.json) were sealed before the rules were run. The model follow-up was specified after observing rule performance and before model generation. [Local reader protocol](LOCAL_READER_PROTOCOL.md)

## Results on the same 20 documents

Each primary input combined one new passage with identical administrative text. All 20 documents passed the source gate in each rule run. The optional model reader received the same complete inputs and component identifier. All 20 local readings completed.

| Primary measure | Released rules | First candidate | Second candidate | Released local model reader |
|---|---:|---:|---:|---:|
| Matched the reference reading | 6/20 | 7/20 | 7/20 | 17/20 |
| Correct firm answer with sufficient quoted evidence, among 13 cases requiring a firm answer | 1/13 | 0/13 | 0/13 | 11/13 |
| Wrong firm answers / all firm answers issued | 3/4 | 0/0 | 0/0 | 2/13 |
| Exact target quotations | 7/7 | 7/7 | 7/7 | 16/16 |
| Quotations supporting their assigned direction when read in context | 2/5 | 0/0 | 0/0 | 14/16 |

A denominator of zero means no direction was asserted. Each candidate withdrew three prior wrong firm answers and the one correct firm answer. In two cases the withdrawal matched the reference finding that the power or duty had not been established. In the third, it missed an express denial. Both candidates returned no firm judgment for any of the 20 primary inputs. Under a secondary passage-only test across these same 20 inputs, each rule version admitted three passages, withheld 17 and issued no firm target judgments.

The optional model produced two wrong firm answers and missed one express denial. It interpreted confidentiality of competing bidders’ names as a waiver of an obligation to tell the unsuccessful bidder why it lost. It credited the ability to file a motion to reverse a decision as decision-revision authority. It missed the statement that a liaison officer cannot overturn the tribunal’s determination. The saved-reading reviewer reopened all 20 originals and verified their identity and quotations, but gave neither wrong firm answer a specific warning. Its general prompt to check actors and exceptions appeared on all 20. A separate direct check of the whole-document review cue function on the same quotations gave neither mistaken answer a targeted warning.

## Materials and method

- Released rules and local reader ran at `9e4fdb4de6ff2276813eb72b4b7624cfb5d2211a`. The two engineering candidates ran at `292969ae78dbfe1bca72f500e3297cc722f29a96` and `0086e0244fd9fc0e3ef603a06ea25496582ad4b2`. A later integration candidate at `25203899f950520866d93269d85eb16d494fa7b7` produced identical target decisions and witness records to the second candidate across all 40 CLI runs, counting both routes. [Integration receipt](integration.json)
- The primary observations contain each rule decision's support flags, exact witness objects and full report digest. They also contain all 20 saved standard-profile model reading records, including the model’s reasons, exact witnesses, prompts' hashes, model digest, parameters and runtime version. The standard local model was `qwen3.8:27b-q8_0` on Ollama 0.40.19. This execution took 246.4 seconds in aggregate, including cold start, with a median of 9.5 seconds per input on the test PC. [Observed outputs](observations.json)
- The expected reading and necessary source sentences were fixed before execution. Exact means an emitted quotation matches the source at its offsets, line and digest. Sufficiency additionally requires the cited words to establish the relevant actor, action, direction and qualification. On these specific inputs the contextual audit agreed with the stricter automated test requiring a full matching reference sentence in each signed witness and complete support for the case. This equivalence has only been checked for these observations.
- One agent authored and labelled the cases knowing previous failure families. The implementation worker did not receive the new passages before the candidate was frozen. There was no independent human annotation, random sampling or replication across models. Results describe the two named components on the supplied English examples. Reuse after disclosure is development testing.

## Check against previously disclosed source material

A separate replay followed 51 previously published reference judgments on 50 source passages across packets A–E for the same two components. The released processor and second rule candidate each recovered two of 34 decisive judgments. Nineteen of the 34 were held for source review. Thirteen were missed even though the processor admitted the source. Both firm readings had supporting quotations in the second candidate. Only one of the released processor’s two quotations established the claimed proposition. The first candidate had lost both firm answers. Packet B was used to fix the second candidate and counts as development material. These results have different inputs and denominators from the 20 fictional cases above. [Earlier public packet descriptions](../operative-proficiency-20261129/README.md)

## Verify the public data offline

Run from this folder with standard Python. The check rebuilds all 20 primary texts, verifies original and extracted identities, verifies the exact saved model receipt bytes and checks every quoted location. It recalculates decision, witness and strict reference-evidence counts and compares the released primary records with the recorded integration projection.

```text
python verify.py
```

This verification reads recorded results. It requires no model, model download, network access or inference. New model inference is a separate operation with hardware and runtime dependencies. The full raw rule reports include local processing paths and are represented here by their hashes and the tested component fields.
