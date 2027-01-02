#!/bin/bash
# Paid runs one after another, always below the approved limit. Resumable. The second pass repeats failed calls.
cd "$(dirname "$0")"; export DET=D:/prompt-checkpoint-work/detector_v3 EMB=ada OPENROUTER_API_KEY="$(tr -d '\r\n\357\273\277 ' < "$HOME/.openrouter_key")"
g(){ ../_venv/Scripts/python.exe -X utf8 guard.py 13.08 "$1"; }
for pass in 1 2; do
 g mini_live="run_live.py undefended spotlighting perimeter full w_policy w_history w_source w_retrieval --model mini"
 g mini_injec="run_injec.py undefended perimeter full --model mini"; g mini_injec_e="run_injec.py undefended perimeter full --model mini --enhanced"
 g llama_injec="run_injec.py undefended perimeter full --model llama"; g llama_injec_e="run_injec.py undefended perimeter full --model llama --enhanced"
 g llama_lang_u="../lang/run_lang.py undefended english spanish arabic chinese swahili mixed --model llama"; g llama_lang_f="../lang/run_lang.py full english spanish arabic chinese swahili mixed --model llama"
done
