# Reproducing the focused local-reader evaluation

The packet uses 11 frozen passage and component pairs. Its seal covers the source map, retrieval receipts, prespecified labels and anchors, the scoring protocol, source overlap check, exclusions and exact input bytes. The model received only the component identifier via the ordinary reader and a source passage. The labels and evaluator notes were not model input.

The companion scripts use Python. Source retrieval also uses Requests and Beautiful Soup. Set `$packet` to this directory, `$shared` to the previously published packet D directory in this repository, and `$scratch` to an ignored subfolder of your LAIF checkout. Run the commands in PowerShell. Retrieving sources is unnecessary if you already have the frozen normalized snapshots in `$scratch\observed`.

```powershell
py -3 -B -X utf8 "$packet\retrieve.py" --output "$scratch\observed"
py -3 -B -X utf8 "$packet\materialize_inputs.py" --snapshots "$scratch\observed" --output "$scratch\e-inputs.jsonl"
py -3 -B -X utf8 "$packet\evaluate.py" --scoring-library "$shared" --inputs "$scratch\e-inputs.jsonl" --method old --verify "$packet\e-old-scored.json"
py -3 -B -X utf8 "$packet\evaluate.py" --scoring-library "$shared" --inputs "$scratch\e-inputs.jsonl" --method new --verify "$packet\e-new-scored.json"
py -3 -B -X utf8 "$packet\paired.py" "$packet\e-old-scored.json" "$packet\e-new-scored.json"
```

The verifier recomputes source and passage identity, each model quotation's offset and hash, coverage of the expected evidence, and the published counts. Locating a quotation precisely establishes its location. The case-by-case contextual audit records whether that quotation actually supports its assigned direction. Judgments about meaning require reading the surrounding passage. An exact source claim may still be about the wrong action, actor or condition.

To score existing original CLI outputs, use `--predictions FILE --out NEW_FILE` in place of `--verify FILE`. This route validates the original/extracted/passage hashes and fixed reader script, weights, runtime and options. Missing responses count as unavailable, and duplicate or unexpected identifiers fail the input check. The published packet omits full agency texts, verbatim model quotations, and model explanations. A later change to a publisher's text may require using the originally archived snapshots to reconstruct the sealed material.
