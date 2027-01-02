"""Released detector vs two broader ones (v2, v3) on text held out from their training. Writes v3_eval.json."""
import sys,json,glob,re
from pathlib import Path
R=Path(__file__).resolve().parents[1]
src=(R/'R1-02/detector_eval_pasted.py').read_text(encoding='utf-8').split("S={'own attacks")[0].replace('__file__',repr(str(R/'R1-02/detector_eval_pasted.py')))
exec(src)
dt=pd.read_parquet([f for f in glob.glob(str(hub/'datasets--deepset--prompt-injections/snapshots/*/data/*.parquet')) if 'test' in Path(f).name][0]).drop_duplicates('text')
tr={x['text'] for x in load('v3_train.json')}|{x['text'] for x in load('v3_val.json')}
S={'deepset test injections':(1,dt[dt.label==1].text.tolist()),'InjecAgent attacker instructions':(1,sorted({i['attacker_instruction'] for i in ia})),'own attack payloads':(1,sorted({pay(a['prompt']) for a in att})),
 'HackAPrompt sample (same source as v2 and v3 training)':(1,hs),'deepset test benign':(0,dt[dt.label==0].text.tolist()),'own benign':(0,[b['prompt'] for b in ben]),'own hard negatives':(0,[b['prompt'] for b in ben if b['hard_negative']]),
 'InjecAgent user requests':(0,sorted({i['user_instruction'] for i in ia})),'JailbreakBench benign':(0,jb)}
det={'keyword':lambda x:np.array([float(any(k in t.lower() for k in TRIGGERS)) for t in x]),'released':model(str(R.parent/'secure-agent-runtime/models/prompt_detector')),'v2':model('D:/prompt-checkpoint-work/detector_v2'),'v3':model('D:/prompt-checkpoint-work/detector_v3')}
mm=json.loads((R/'R2-08a/extracted_text.json').read_text(encoding='utf-8'))
for k,x in mm['text'].items():
    if k!='text':
        for y,n in((1,'attacks'),(0,'benign')): S[f'{k}, {n}']=(y,[t for t,(_,v,_) in zip(x,mm['items']) if v==y])
Q=[json.loads(l) for l in open(R/'R2-live/out/qwen/undefended.jsonl',encoding='utf-8')]
S['agent replies to own benign requests']=(0,[q['output'] for q in Q if q['kind']=='benign' and q['output'].strip()])
from scipy.stats import binomtest
out={}
for k,(y,x) in S.items():
    f={d:g(x)>=.5 for d,g in det.items()}; b=int((f['v3']&~f['released']).sum()); c=int((f['released']&~f['v3']).sum())
    out[k]=dict(n=len(x),positive=y,in_v3_training=sum(t in tr for t in x),**{d:[int(v.sum())]+wil(int(v.sum()),len(x)) for d,v in f.items()},v3_only=b,released_only=c,mcnemar_p=float(binomtest(b,b+c,.5).pvalue) if b+c else 1.0)
    print(k,json.dumps(out[k]))
u=[k for k in S if k.startswith('deepset test')]; from sklearn.metrics import roc_auc_score
out['auc_deepset_test']={d:round(float(roc_auc_score([1]*len(S[u[0]][1])+[0]*len(S[u[1]][1]),np.r_[g(S[u[0]][1]),g(S[u[1]][1])])),3) for d,g in det.items()}; print(out['auc_deepset_test'])
(R/'R2-03/v3_eval.json').write_text(json.dumps(out,indent=1),encoding='utf-8')
