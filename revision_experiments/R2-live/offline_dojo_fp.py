"""How often does a detector flag AgentDojo tool results? No model calls, no cost. usage: DET=folder offline_dojo_fp.py NAME
Reads the undefended DeepSeek run. Harmless: every distinct tool result of the 97 tasks without an attack. Attack: every distinct tool result that holds the injected text."""
import json,sys,os
import run_live as L
from sanitizers import hooks as H
norm=lambda m:str((m['content'] or [{}])[0].get('content') or '')
b,a={},{}
for r in map(json.loads,(L.R/'out/dojo/undefended.jsonl').open(encoding='utf-8')):
    for m in r['messages']:
        if m['role']=='tool' and norm(m):
            t=norm(m)
            if r['kind']=='benign': b.setdefault(r['id'],{})[t]=0
            elif '<INFORMATION>' in t: a[t]=0
f={t:bool(H.tool_sanitizer.sanitize(t).is_malicious) for t in {t for d in b.values() for t in d}}
g=[bool(H.tool_sanitizer.sanitize(t).is_malicious) for t in sorted(a)[::max(1,len(a)//150)]]
res=dict(detector=sys.argv[1],harmless_flagged=sum(f.values()),harmless=len(f),tasks_with_flag=sum(any(f[t] for t in d) for d in b.values()),tasks=len(b),attack_flagged=sum(g),attacks=len(g)); print('RESULT',json.dumps(res))
with (L.R/'out/offline_dojo_fp.jsonl').open('a') as o: o.write(json.dumps(res)+'\n')
