#!/bin/bash
# XR: build the data, train alone, score, run the shortcut control, then the agent tests.
cd "$(dirname "$0")/.."; export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 PYTHONIOENCODING=utf-8 PYTHONDONTWRITEBYTECODE=1
P=_venv/Scripts/python.exe; T=D:/prompt-checkpoint-work/lang; say(){ echo "$(date +%T) $*"; }
up(){ curl -s -m 3 http://127.0.0.1:8089/health | grep -q ok; }
$P -X utf8 lang/make_xr.py merge || { say FAILED data; exit 1; }
$P -c "
import psutil
for p in psutil.process_iter(['name','cmdline']):
    if p.info['name']=='llama-server.exe' and '8089' in (p.info['cmdline'] or []): p.kill(); print('server stopped')"
THREADS=8 $P lang/train_xlmr.py xr > lang/train_xr.log 2>&1; [ -f $T/xr/model.safetensors ] && say xr trained || { say FAILED training; tail -c 500 lang/train_xr.log; exit 1; }
$P -X utf8 lang/eval_det.py XR 2>&1 | grep -E "^X|Error"; $P -X utf8 lang/control.py XR 2>&1 | grep -E "^X|Error"; say scored
(exec bash llm/serve.sh > llm/server3.log 2>&1) & until up; do sleep 2; done; say server up
export DET=$T/xr
$P lang/run_lang.py full english spanish --tag _XR > lang/run_XR1.log 2>&1 & a=$!
$P lang/run_lang.py full arabic --tag _XR > lang/run_XR2.log 2>&1 & b=$!
$P lang/run_lang.py full swahili chinese --tag _XR > lang/run_XR3.log 2>&1 & c=$!
wait $a $b $c; $P lang/run_lang.py full english spanish arabic chinese swahili --tag _XR > lang/retry_XR.log 2>&1; say XR runs ended
$P -X utf8 lang/analyze.py > lang/analysis.txt; cat lang/analysis.txt; say FINISHED
