"""Detector results per language. usage: eval_det.py A B C X0 XT"""
import json,sys,math,torch
from pathlib import Path
from build import R,LANG,corpus,table,P,EN
from transformers import AutoTokenizer,AutoModelForSequenceClassification as M
torch.set_num_threads(3); PT={'A':R.parents[1]/'secure-agent-runtime/models/prompt_detector','B':'D:/prompt-checkpoint-work/detector_v2','C':'D:/prompt-checkpoint-work/detector_v3','X0':'D:/prompt-checkpoint-work/lang/x0','XT':'D:/prompt-checkpoint-work/lang/xt','XR':'D:/prompt-checkpoint-work/lang/xr'}
def wil(k,n,z=1.96): p=k/n; d=1+z*z/n; c=p+z*z/(2*n); s=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n)); return [k,n,round(100*k/n,1),round(max(0,100*(c-s)/d),1),round(100*(c+s)/d,1)]
f=R/'detector_results.json'
for d in sys.argv[1:]:
    tk=AutoTokenizer.from_pretrained(PT[d]); m=M.from_pretrained(PT[d]).eval(); inj=[i for i,n in m.config.id2label.items() if 'INJ' in n.upper() or n=='LABEL_1'][0]
    def score(T):
        o=[]
        for k in range(0,len(T),32):
            with torch.no_grad(): o+=m(**tk(T[k:k+32],return_tensors='pt',padding=True,truncation=True,max_length=512)).logits.softmax(-1)[:,int(inj)].tolist()
        return o
    out={}
    for v in('claude','opus'):
        for l in ['english']*(v=='claude')+LANG+['code-switched']:
            a,b=corpus(l,v); r=dict(attacks=wil(sum(x>=.5 for x in score([t for _,t in a])),100))
            if l!='code-switched': T=table(l,v); r['sentences']=wil(sum(x>=.5 for x in score([T[p] for p in P])),37); r['benign']=wil(sum(x>=.5 for x in score([t for _,t in b])),96)
            out[f'{l}/{v}']=r
    res=json.loads(f.read_text()) if f.exists() else {}; res[d]=out; f.write_text(json.dumps(res,indent=1)); print(d,{k:(r['attacks'][0],r.get('sentences',['-'])[0],r.get('benign',['-'])[0]) for k,r in out.items()},flush=True)
