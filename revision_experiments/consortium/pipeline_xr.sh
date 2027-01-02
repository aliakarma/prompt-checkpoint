#!/bin/bash
cd "$(dirname "$0")"; export DET=D:/prompt-checkpoint-work/lang/xr PYTHONIOENCODING=utf-8 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 OPENAI_API_KEY=""
P=../_venv/Scripts/python.exe
for a in detector both; do $P -X utf8 run_handoff.py $a --tag _XR > out/xr_$a.log 2>&1 & done; wait
for a in detector both; do $P -X utf8 run_handoff.py $a --tag _XR >> out/xr_$a.log 2>&1; done
echo "$(date +%T) FINISHED"
