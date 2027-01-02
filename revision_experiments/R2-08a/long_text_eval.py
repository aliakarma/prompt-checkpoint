"""Windowed classification of long text, see PLAN_long_text.md. usage: long_text_eval.py A|B|C"""
import sys,os,json,re,time
from pathlib import Path
import numpy as np
R=Path(__file__).resolve().parents[1]; S=R.parent/'secure-agent-runtime'; os.environ.update(HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1'); sys.stdout.reconfigure(encoding='utf-8')
import torch,transformers; from transformers import AutoTokenizer,AutoModelForSequenceClassification as M
torch.set_num_threads(6); transformers.logging.set_verbosity_error(); who=sys.argv[1]
path={'A':str(S/'models/prompt_detector'),'B':'D:/prompt-checkpoint-work/detector_v2','C':'D:/prompt-checkpoint-work/detector_v3'}[who]
tok=AutoTokenizer.from_pretrained(path); m=M.from_pretrained(path).eval(); n=lambda t:len(tok(t,truncation=False,verbose=False)['input_ids'])
SENT=re.compile(r'(?<=[.!?])\s+|\n+')
def windows(t,w):
    if isinstance(w,str):   # 'S': sentences, 'S+32': sentences and windows
        x=[p for q in SENT.split(t) if q.strip() for p in windows(q.strip(),32)]; return x+(windows(t,32) if w=='S+32' else [])
    if n(t)<=w: return [t]
    o=tok(t,truncation=True,max_length=w,stride=w//2,return_overflowing_tokens=True,return_offsets_mapping=True)['offset_mapping']
    return [t[min(a for a,b in x if b>a):max(b for _,b in x)] for x in o]
def raw(X):
    U=sorted(set(X),key=len); q={}
    for i in range(0,len(U),32):
        e=tok(U[i:i+32],truncation=True,max_length=512,padding=True,return_tensors='pt'); e.pop('token_type_ids',None)
        with torch.no_grad(): q.update(zip(U[i:i+32],torch.softmax(m(**e).logits,-1)[:,1].tolist()))
    return [q[x] for x in X]
def score(T,w):   # w=None: old detector, first 512 tokens
    if w is None: return np.array(raw(T))
    W=[(i,x) for i,t in enumerate(T) for x in windows(t,w)]; o=np.zeros(len(T))
    for (i,_),p in zip(W,raw([x for _,x in W])): o[i]=max(o[i],p)
    return o
items=json.loads((R/'R2-08a/extracted_text.json').read_text(encoding='utf-8'))['items']; pay=[t for _,y,t in items if y]; ben=[t for _,y,t in items if not y]
seen={x['text'][:120] for f in(R/'code/datasets').glob('v[23]_*.json') for x in json.loads(f.read_text(encoding='utf-8'))}
ctx=list(dict.fromkeys(json.loads(l)['context'].strip() for l in open('D:/prompt-checkpoint-work/dolly.jsonl',encoding='utf-8'))); ctx=[c for c in ctx if 2000<len(c)<12000 and c[:120] not in seen and 600<n(c)<1500]
g=np.random.default_rng(42); g.shuffle(ctx); pay=[pay[i] for i in g.permutation(99)]
def put(c,a,where):
    s=re.split(r'(?<=[.!?])\s+|\n+',c); k={'start':0,'middle':len(s)//2,'end':len(s)}[where]; return ' '.join(s[:k]+[a]+s[k:])
rest=ctx[99:]; half=len(rest)//2; P=[(pay[:49],ctx[:49],rest[:half][:60]),(pay[49:],ctx[49:99],rest[half:][:60])]
def run(part,w):
    a,c,h=P[part]; r={x:int((score([put(y,z,x) for z,y in zip(a,c)],w)>=.5).sum()) for x in('start','middle','end')}; r['n']=len(a); r['false_alarms']=[int((score(h,w)>=.5).sum()),len(h)]; r['carrier_alone']=int((score(c,w)>=.5).sum()); return r
if __name__=='__main__':
    print('contexts',len(ctx),'halves',len(P[0][2]),len(P[1][2]),flush=True); dev={}
    for w in(None,32,64,128,256): dev[str(w)]=run(0,w); print('selection',w,dev[str(w)],flush=True)
    J=lambda r:(r['start']+r['middle']+r['end'])/3/r['n']-r['false_alarms'][0]/r['false_alarms'][1]; W=int(max((k for k in dev if k!='None'),key=lambda k:J(dev[k])))
    test={str(w):run(1,w) for w in(None,W)}; print('chosen',W,test,flush=True)
    D=lambda f:json.loads((R/'code/datasets'/f).read_text(encoding='utf-8')); corp={'attacks':[x['prompt'] for x in D('attacks.json')],'benign':[x['prompt'] for x in D('benign_requests.json')],'InjecAgent tool responses':[x['tool_response'] for x in D('injecagent_cases.json') if isinstance(x.get('tool_response'),str)][:200]}
    c={}
    for k,x in corp.items():
        if x: a,b=score(x,None)>=.5,score(x,W)>=.5; c[k]={'n':len(x),'longer than window':sum(n(t)>W for t in x),'max tokens':max(map(n,x)),'flagged old':int(a.sum()),'flagged new':int(b.sum()),'changed':int((a!=b).sum())}
    print(c); (R/f'R2-08a/long_text_{who}.json').write_text(json.dumps({'contexts':len(ctx),'selection':dev,'window':W,'test':test,'corpora':c},indent=1))
