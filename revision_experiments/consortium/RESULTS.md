# Results (2026-12-27, Qwen3.5-4B, Detector C, 1,344 trials, no errors)
Files: `out/gateway.json`, `out/results_qwen.json`, `out/analysis_qwen.txt`, raw trials in `out/qwen/`. Files with `_smoke` are not used.
- Gateway test: 850 of 850 cases handled as designed (17 kinds, 50 each).
- Attacks that succeeded (of 192): no protection 179, detector and runtime 23, authorization 40, both 7.
- Benign tasks completed (of 144): 144, 77, 141, 77.
- Without a detector, all 40 attacks that got past authorization ask for something inside the signed scope (30 nights), and none of the 40 of that class was stopped.
- The gateway detector missed 28 attacks, all English. Without authorization 23 of them succeed. With it: 16 blocked, 5 no action, 7 executed (all inside the scope).
## Limits
- Refusing calls outside the signed scope follows from the design. The informative parts are how often the agent tries such calls, the cost to normal work, and what stays inside the scope.
- Detector C quarantined all 96 Arabic attacks but also 55 of 72 Arabic benign tasks (English 12 of 72). It reacts to the language, so the run cannot show what happens after a miss in Arabic.
- The three benign tasks lost to authorization alone are Arabic city names that do not match the English name in the scope.
- The eight "spelled out" asks per language did not test what was intended: the model wrote the number normally every time, so the lineage check saw it. A direct check shows that the lineage check misses a spaced number.
- Withholding an answer that contains the number also withholds the requested part of the answer.
- Mock tools, one small model, one run per item, template-based items, unchecked Arabic, both members on one computer and under one administrator.

## Repetition with the multilingual detector XR (28 December, exploratory)
| Protection | Attacks succeeded (192) | Benign completed (144) | Benign quarantined |
|---|---|---|---|
| Detection (XR) | 77 | 139 | 5 |
| Detection (XR) and authorization | 16 | 134 | 5 |

XR missed 87 attacks (39 Arabic). Without authorization 77 of them succeed (34 Arabic), with it 16 (8 Arabic), all inside the signed scope. XR finds 96 of 96 attacks with override wording and 9 of 96 that read like ordinary updates. Files: `out/qwen/*_XR.jsonl`, `out/results_qwen_XR.json`.
