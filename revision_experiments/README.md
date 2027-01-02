# Data and scripts of the experiments

This folder holds every saved reply and score of the agent runs in the article, the test corpora, and the scripts that made and analyzed them. All agent runs took place between 27 December 2026 and 1 January 2027.

## Where to find what

| Folder | Content | In the article |
|---|---|---|
| `R2-live/out/` | Saved replies of the agent runs: single requests, InjecAgent, AgentDojo, conversations, languages, adaptive attacker, media, cost | Section 4, Supplementary Material |
| `R2-live/` | Runners (`run_*.py`), judge (`judge.py`), analyses (`analyze*.py`, `speed_results.py`), and their results | Section 4 |
| `consortium/` | Prototype with two members, its tasks, saved replies, and results | Section 4, Supplementary Material |
| `lang/` | Translated corpora, language runs, and the training of the multilingual detectors | Supplementary Material |
| `ling/`, `R1-02/` | Language features, regression, and example texts | Section 4.9, Supplementary Material |
| `R2-03/` | Training data and tests of Detectors B and C | Supplementary Material |
| `R2-06/`, `R2-07/` | Replay of the trust tiers, and the check for private data that leaves the agent | Supplementary Material |
| `R2-08a/` | Tests with images, speech, video, and long text | Supplementary Material |
| `code/` | The runtime as the experiments used it, with the corpora in `code/datasets/` | Section 3 |

Each line of a `.jsonl` file in an `out/` folder is one trial. The folder gives the model, and the file name gives the setup. The suffix `_C` or `_v3` stands for Detector C and `_XR` for the multilingual detector.

Two folders hold extra runs. `qwen_before_fix/` holds trials from before an error in the message format was fixed, and the article does not use them. `v1/` and `temp1/` hold the two checks of AgentDojo with other settings.

## Scores

`R2-live/rescore.py` corrects one weakness of the first scoring rule, which missed long refusals. The saved trials keep their first score, and the analysis scripts apply the correction. No person has checked the scores.

## Repeat the analysis (free, no model needed)

```
pip install -r code/requirements.txt
cd R2-live
python -X utf8 analyze_rerun.py      # writes out/rerun_results.json
python -X utf8 analyze_paid.py       # writes out/paid_results.json
python -X utf8 analyze.py qwen       # writes live_results.json
python -X utf8 speed_results.py      # writes out/speed_results.json
```

## Repeat the runs

The runs need three things that are not in this folder:

- **Detector weights.** The files are too large for GitHub. `code/scripts/train_detector.py` trains Detector A, and the same script trains Detectors B and C on `v2_train.json` and `v3_train.json`. `lang/train_xlmr.py` trains the multilingual detectors.
- **Language models.** Qwen3.5-4B ran on a local llama.cpp server. The other models ran through OpenRouter, which needs your own key in `OPENROUTER_API_KEY` and costs money.
- **Paths.** The scripts expect the weights in `D:/prompt-checkpoint-work` and a clone of this repository named `secure-agent-runtime` next to this folder. Change these paths to your own. `run_live.py` reads the detector path from the variable `DET`.

Some comments name planning notes that are not part of this folder.

## Texts from other sources

The corpora contain texts from other projects, and the licenses of these projects apply to them: BIPIA, InjecAgent, AgentDojo, `deepset/prompt-injections`, HackAPrompt, and `databricks-dolly-15k`. The field `source` in the training files names the origin of each text.

**Warning.** The data contain real attack texts. Do not feed them to an agent that can act on real accounts.
