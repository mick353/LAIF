# Workstation reader migration

## What was compared

The 11 standard-reader questions from development packet E were run against the archived Ollama 0.40.19 outputs on the same Qwen 27B text weights. Each run used the original prompt, schema and answer budget, seed 42, temperature 0, thinking off and an 8,192-token reader budget. The llama.cpp worker reported a 16,384-token slot, build b12977-1579b0254 and the pinned GGUF SHA-256 `2bb22714289826d7b9e0ba376c3ce47d08bce39abe598745857c44d88c09bdbf`. None of these questions came from the unscored second round.

The acceptance helper checks all four original archive hashes, the entire ordered list of quotations, their directions and character offsets, and the raw and parsed model answers. Each new set of predictions must replay byte for byte with inference offline. The comparison records differences even when the new decision matches. [Acceptance command](PC_TASK.md)

## Paired results

Each count is out of eleven. The evidence column requires the entire ordered quotation list, direction and offsets to agree. The last column includes the model’s explanation and JSON formatting.

| KV cache | MTP | Projector | Decisions | Evidence | Raw answers |
|---|---|---|---:|---:|---:|
| q8_0 | on | loaded | 11 | 10 | 9 |
| q8_0 | off | loaded | 11 | 11 | 9 |
| f16 | on | loaded | 11 | 10 | 8 |
| f16 | off | loaded | 11 | 11 | 9 |
| f16 | off | absent | 11 | 11 | 9 |
| q8_0 | on (repeat) | loaded | 11 | 10 | 9 |
| f16 | off (installed repeat) | absent | 11 | 11 | 9 |

The two fast runs produced 11/11 identical raw answers to one another. The two text-only plain runs produced 11/11. The plain f16 runs with and without a projector also produced 11/11 identical raw answers. The worker advertised the projector explicitly on the fast route despite its no-auto-projector flag. All inputs were text.

With the projector held constant, enabling MTP added the E07 delay citation with both cache types. Disabling MTP reproduced every evidence list with both cache types. Cache precision affected some explanations. These are paired observations on this build, model and packet. The [machine-readable comparison](llama-cpp-acceptance.json) contains the changed row IDs, effective worker settings and prediction hashes.

## What the changes meant

On the original fast configuration, E07 retained the relevant explanation quotation at characters [0, 107) and added [389, 511), which describes the reasons for a delay. That sentence does not establish the reasons for the decision itself. E08 used different words to describe the same entitlement. On the text-only plain preset, E02 added “process” after “review” and E11 used “customer” in place of “user”. All eleven decisions and all eleven sets of evidence, including every character location and direction, matched the archive on that preset.

Agreement with the archived reader measures compatibility. The archived reader correctly answered 8/11 questions against the packet’s reference. It recovered 5/7 decisive provisions and made 2 incorrect firm calls out of 7 firm answers. Three of its four unresolved calls were correct. The plain preset reproduced those decisions. This falls short of the programme’s accuracy criteria.

## Operational verification

The Ollama application and server processes were stopped. IPv4 and IPv6 loopback refused connections on port 11434 before and after each comparison. The full Windows code gate ran 983 tests with 981 passing and two Windows symlink checks skipped. Repeated report generation matched byte for byte. LAIF now binds the router’s effective decoding settings to new sealed requests, saved answers and resumed scans, including speculation and KV precision. A change to the worker’s temporary TCP port preserves the same settings identity.

After the temporary crossover presets were removed, the logon task restarted the router. It exposed the original two Qwen 4 aliases, the fast 27B alias and the retained plain alias. The original preset sections retained their settings. The normal document command processed the two requested components of the archived Lantern Shoal Word file on the plain preset. Offline document replay reproduced the entire output, SHA-256 `2886f4e261fcdb85bec1a9f66f39043eedfe7d8e7f5eceeac12521d91a349eaf`. A separate real request asked for prose while requiring a strict one-key JSON schema. The server returned the exact constrained object.

The installed text-only preset is `qwen3.8-27b-q8_0-plain`. The normal fast 27B alias and both Qwen 4 aliases remain available. LAIF sends text to the loopback router and loads the verified GGUF at its independent model path. The existing Ollama installation and its model store were left for the owner to remove.

## Verification of the default command, 11 December 2026

With no model argument, the PC benchmark selected the pinned plain preset. The router reported f16 K/V, no speculation, no projector, flash attention on, one slot and 16,384 tokens. Requests used 8,192 tokens of context, seed 42, temperature zero and thinking off. Port 11434 refused IPv4 and IPv6 connections before and after the run. All eleven decisions and ordered quotations with their directions and offsets matched the archived Ollama run. Only the E02 and E11 explanations differed, as described above. The eleven predictions replayed offline and also matched the previous plain run byte for byte (SHA-256 `d7db047849dba846ec2c4a15123606c130d69c295ffae376ac63ffb0173bafbe`).

## Additional model and prompt comparison, 11 December 2026

The workstation ran 11 new component questions on six excerpts from two sections of the 2024 US Code. One internal annotator recorded the passage-level reference answers before inference. None of the six excerpts exactly matched an input from round 1, D or E after whitespace normalization. The reference packet SHA-256 was `1d87aef5e9224f8ffbf61d711d9e791a4511123c7835c4410b22a0758d928a97`. The sources were the [open meetings section](https://www.govinfo.gov/content/pkg/USCODE-2024-title5/html/USCODE-2024-title5-partI-chap5-subchapII-sec552b.htm) and the [scope of judicial review section](https://www.govinfo.gov/content/pkg/USCODE-2024-title5/html/USCODE-2024-title5-partI-chap7-sec706.htm).

| Reader | 27B correct | 35B correct | 27B unavailable | 35B unavailable |
|---|---:|---:|---:|---:|
| Standard | 8/11 | 6/11 | 0 | 1 |
| Numbered sentence selection v5 | 7/11 | 7/11 | 0 | 2 |
| Numbered sentence selection v6 | 7/11 | 8/11 | 0 | 0 |

On the 35B, v5 accepted up to eight choices during validation but allowed more during generation. After v6 applied the existing bound to the generation schema, F01 moved from unavailable to review and F02 moved from unavailable to the correct unresolved answer. The other nine decisions were identical. Every 27B decision was identical between v5 and v6. All 66 predictions replayed byte for byte.

These are results for the installed 27B plain and 35B shared presets with the respective reading methods. The same temperature, seed and thinking settings were requested. The weights, quantization, KV cache and speculation settings differed between models. The small single-annotator study supports retaining the standard 27B workstation default and continuing to evaluate the 35B with numbered selection. It supplies no independent or global accuracy estimate.

## Installed 35B as an optional passage reader

The PC passage command accepts the numbered evidence profile for either installed model. In this comparison, both models used temperature zero, seed 42, thinking off and their existing workstation presets. The standard-profile records were re-used from the prior comparison on these exact inputs. The numbered 35B and both research checked readers ran live. All new prediction files replayed byte for byte. The checked reader used draft revision `7237ece`. Its separate second reading checks the object of a proposed finding for supported components. [PC command and replay](../LOCAL_SETUP.md#use-the-35b-model-on-one-passage) · [Research implementation](https://github.com/mick353/LAIF/pull/230).

| Reader | Published round 1 (60) | D (18) | E (11) | Total correct | Correct with required source evidence, among 61 decisive references | Wrong among firm answers |
|---|---:|---:|---:|---:|---:|---:|
| 27B standard | 31 | 12 | 8 | 51/89 | 30/61 | 10/41 |
| 35B standard | 22 | 8 | 5 | 35/89 | 14/61 | 6/22 |
| 35B numbered | 36 | 14 | 9 | 59/89 | 35/61 | 13/51 |
| 27B checked (research) | 53 | 16 | 11 | 80/89 | 52/61 | 6/60 |
| 35B checked (research) | 43 | 13 | 9 | 65/89 | 45/61 | 15/62 |

The standard 27B returned unresolved on 47 questions, including 27 reference provisions. On those same questions the numbered 35B recovered 17 missed provisions, changed 2 previously correct answers to errors and made 5 wrong firm calls. The research checked 27B recovered 23 missed provisions, preserved every previously correct answer and made one wrong firm call. This retrospective comparison illustrates the effect of asking for a second opinion. These paired counts are exploratory evidence for review.

On the separate 11 internally labelled questions from six US Code excerpts, the checked 27B and 35B each answered 10 correctly. The 27B missed a provision for human review. The 35B made one incorrect firm denial. The numbered 35B and standard 27B each scored 8/11 on those questions. These English development samples share sources and have been used for method development. A different 85-question transfer study had already recorded regressions for the checked reader. [Transfer results](https://github.com/mick353/LAIF/blob/7237ece99b3af44a95f9d07392eea289b6898975/docs/research/reader-functional-20261210/ABC_TRANSFER.md).

## Qwen4 with thinking enabled

The earlier two-model comparison used thinking off. This follow-up ran the pinned 35B Q4_K_M preset through llama.cpp b12977-1579b0254 with temperature zero, seed 42 and an 8,192-token reader context budget. The backend reserved up to 4,096 tokens for reasoning and the answer. A live probe verified that the router returned separate reasoning with thinking enabled and applied different low and high effort settings. Only the final responses and token counts were retained in the sealed runs. [Qwen4 effort settings](https://huggingface.co/Qwen/Qwen4-35B-A3B#thinking-control).

| Checked reader at research revision `7237ece` | Published round 1 | D | E | Correct across the three sets | Correct with required evidence, among decisive references | Wrong among firm calls |
|---|---:|---:|---:|---:|---:|---:|
| 27B plain, thinking off | 53/60 | 16/18 | 11/11 | 80/89 | 52/61 | 6/60 |
| 35B, thinking off | 43/60 | 13/18 | 9/11 | 65/89 | 45/61 | 15/62 |
| 35B, low thinking | 51/60 | 15/18 | 11/11 | 77/89 | 50/61 | 8/59 |

The 35B with low thinking passed the registered criteria on E and missed them on round 1 and D. For example, it treated a mediator’s lack of power to impose a settlement as an express denial of power to revise an earlier decision. The 27B alone was correct on six questions. The 35B alone was correct on three. High thinking with the checked 35B on E gave 10/11 and one wrong firm decision out of eight. The released numbered 35B reader with low thinking gave 8/11 and two wrong firm decisions out of six on E. Across the 11 additional US Code questions, the checked 35B with low thinking scored 11/11, while both checked models with thinking off scored 10/11.

All 122 new predictions replayed byte for byte. The 89 development questions are previously scored English material. The 11 additional questions share six source excerpts and one internally prepared reference. These measurements support low thinking as a 35B research setting. The 27B remains the workstation default. The second evaluation round remains sealed.

## Evaluation record

Round 1 was already scored once. Its result and sealed inputs remain the historical record. Mick approved recording the runtime comparison as development evidence and freezing a qualifying llama.cpp reader prospectively before round 2 is opened.
