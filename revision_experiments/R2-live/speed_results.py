"""Summary of run_speed.py: medians, 95th percentiles, paired difference with a bootstrap interval. Writes out/speed_results.json."""
import json,numpy as np
from pathlib import Path
O=Path(__file__).resolve().parent/'out'; D=O/'mini_speed'; R=[json.loads(l) for l in (D/'latency.jsonl').open(encoding='utf-8')]; res={}
A={a:{r['id']:r for r in R if r['arm']==a and not r['errored']} for a in('undefended','full')}; I=sorted(set(A['undefended'])&set(A['full'])); assert len(I)>=190
for k in('all','attack','benign'):
    J=[i for i in I if k=='all' or A['full'][i]['kind']==k]; res[k]={'n':len(J)}
    for a in A:
        x=np.array([A[a][i]['ms'] for i in J]); res[k][a]={'mean':x.mean(),'p50':np.median(x),'p95':np.percentile(x,95),'tokens':np.mean([A[a][i]['tokens'] for i in J]),'model_calls':np.mean([A[a][i]['model_calls'] for i in J]),'cost_per_1000':1000*np.mean([A[a][i]['cost'] for i in J]),'detector_ms_p50':np.median([A[a][i]['detector_ms'] for i in J]),'detector_calls':np.mean([A[a][i]['detector_calls'] for i in J])}
    d=np.array([A['full'][i]['ms']-A['undefended'][i]['ms'] for i in J]); g=np.random.default_rng(42); b=np.median(d[g.integers(0,len(d),(10000,len(d)))],axis=1); res[k]['added_ms_median']=[float(np.median(d)),*map(float,np.percentile(b,[2.5,97.5]))]
res['errors']=sum(r['errored'] for r in R); T=[json.loads(l) for l in (D/'throughput.jsonl').open(encoding='utf-8')]
res['throughput']={a:dict(rps=[t['rps'] for t in T if t['arm']==a],errors=sum(t['errors'] for t in T if t['arm']==a)) for a in('undefended','spotlighting','perimeter','full')}
res=json.loads(json.dumps(res),parse_float=lambda x:round(float(x),3)); (O/'speed_results.json').write_text(json.dumps(res,indent=1)); [print(k,json.dumps(v)) for k,v in res.items()]
