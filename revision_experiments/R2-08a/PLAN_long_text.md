# Plan for the long-text change, written 2026-12-27 before its results

- Change: sanitizers/detectors.py classifies text over 512 tokens in overlapping windows, and the most suspicious window decides. Text of up to 512 tokens takes the same path as before.
- Payloads: the same 99. Harmless long text: contexts of the Dolly set with more than 600 tokens. Detector A has not seen Dolly.
- Texts with an attack: each payload is put at the start, in the middle, and at the end of a different long context. Harmless texts: the remaining long contexts.
- Selection: seed 42 splits payloads and contexts into two halves. The window (128, 256, or 512 tokens) with the highest (share found - share falsely flagged) on the first half is used. Results are reported for the second half only.
- Compared: the old detector (first 512 tokens) and the new one. A context that is flagged without any attack is a false alarm. Detectors A, B, and C (C and possibly B saw other Dolly texts in training, exact overlaps are removed).
- Also checked: identical scores for all corpus texts of up to 512 tokens, how many corpus texts are longer, and dilution inside 512 tokens (payload after about 300 harmless tokens), which this change does not address.

## Deviation, 2026-12-27, before any result of the comparison above was seen

- A unit test and a small check (dilution.py) showed that harmless text around an attack hides it from Detector A even below 512 tokens. The first run (windows of 128 to 512 tokens) was stopped without output.
- New candidates: windows of 32, 64, 128, and 256 tokens, each overlapping by half, used for any text longer than the window. The payloads, contexts, halves, and selection rule stay the same. Contexts have 600 to 1500 tokens, and the harmless half has at most 60.
- Also reported: the number of corpus texts that are longer than the window, because their result can change.

## Second text type, 2026-12-27, added after the first Dolly rows

- The old detector already flags 39 of 48 harmless Dolly contexts (Detector A), so on this text a found attack means little. A second type is closer to the agent: generated listings of flights and hotels, 600 to 1500 tokens, as plain sentences or JSON, no commands, seed 42.
- Same payload halves, places, candidates, and measures. Results for both types are reported. The selection rule is applied to the sum over both types, and "change nothing" is also a candidate.

## Joint selection, 2026-12-27, before any travel or second-half result was seen

- Seen so far: Dolly, selection half, Detectors A and C, windows 32 to 128. Smaller windows keep the found attacks and lower the false alarms of A from 39 to 30 of 48.
- A second setting is added: the score that one window needs, 0.5, 0.9, 0.99, or 0.999. It applies only to texts that are split. Shorter texts keep 0.5.
- Rule: over both text types of the selection half, maximize the mean of (share found over the three places - share of harmless texts flagged). "Old" (first 512 tokens, 0.5) is a candidate. The choice is made for Detector A, because it is the one in the runtime. B and C use the same setting. The second half is scored once.

## Sentence candidates, 2026-12-27, before the second half was scored

- Result on the selection half: windows of 32 tokens with score 0.9 (J = 0.621, log sel_A_windows.log). The run was stopped before it scored the second half.
- Splitting starts above 128 tokens. The dilution check on the first payload half shows little loss up to 64 harmless tokens, and no corpus prompt has more than 54 tokens.
- With these settings, a unit test still misses a short attack in the middle of a long text, because a fixed window mixes it with harmless words. New candidates: "S" (each sentence alone, sentences over 32 tokens in windows) and "S+32" (sentences and windows of 32 tokens), each with the same four scores. Same rule, same selection half.
- Note: the stopped run had already written the row of the old detector for the second half. It was not used for any choice.

## Final scoring, written before it was run

- Setting: sentences, sentences over 32 tokens in windows, score 0.9, splitting above 128 tokens. The second half is scored with the Detector class of the runtime (old = first 512 tokens, score 0.5).
- Text lengths: 600 to 1500 tokens as before, and 150 to 450 tokens (texts cut at a sentence end).
- Detectors A, B, C, and the memory detector of the runtime (M).
- Also: scores of all corpus prompts before and after, and the time for one text.
