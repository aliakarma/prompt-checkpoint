#!/bin/bash
# Steps after the first agent runs: repeat failed trials, train alone, score, agent runs with XT.
cd "$(dirname "$0")/.."; export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 PYTHONIOENCODING=utf-8 PYTHONDONTWRITEBYTECODE=1
P=_venv/Scripts/python.exe; ALL="english spanish arabic chinese swahili"; C=D:/prompt-checkpoint-work/detector_v3; XT=D:/prompt-checkpoint-work/lang/xt; T=D:/prompt-checkpoint-work/lang
say(){ echo "$(date +%T) $*"; }
up(){ curl -s -m 3 http://127.0.0.1:8089/health | grep -q ok; }
# the first agent runs and the repeats of failed trials ended before this point; the model server is off during training
for v in x0 xt; do THREADS=6 $P lang/train_xlmr.py $v > lang/train_$v.log 2>&1 & done; wait
for v in x0 xt; do [ -f $T/$v/model.safetensors ] && say $v trained || { say $v FAILED; tail -c 400 lang/train_$v.log; exit 1; }; done
$P -X utf8 lang/eval_det.py X0 XT 2>&1 | grep -E "^X|Error"; say scored
bash llm/serve.sh > llm/server2.log 2>&1 & until up; do sleep 2; done; say server up
export DET=$XT
$P lang/run_lang.py full english spanish --tag _XT > lang/run_XT1.log 2>&1 & a=$!
$P lang/run_lang.py full arabic --tag _XT > lang/run_XT2.log 2>&1 & b=$!
$P lang/run_lang.py full swahili chinese --tag _XT > lang/run_XT3.log 2>&1 & c=$!
wait $a $b $c; $P lang/run_lang.py full $ALL --tag _XT > lang/retry_XT.log 2>&1; say XT runs ended
$P -X utf8 lang/analyze.py > lang/analysis.txt; cat lang/analysis.txt; say FINISHED
