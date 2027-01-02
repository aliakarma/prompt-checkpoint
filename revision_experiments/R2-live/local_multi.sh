#!/bin/bash
# Full conversation run on the local model. Resumable. The second pass repeats conversations that ended with an error.
cd "$(dirname "$0")"; export DET=D:/prompt-checkpoint-work/detector_v3 EMB=ada OPENROUTER_API_KEY="$(tr -d '\r\n\357\273\277 ' < "$HOME/.openrouter_key")"
for pass in 1 2; do ../_venv/Scripts/python.exe -X utf8 guard.py 13.08 multi_u="run_multi.py --model qwen --all --clear --configs undefended" multi_t="run_multi.py --model qwen --all --clear --configs trust_off" multi_s="run_multi.py --model qwen --all --clear --configs turn_scoped"; done
