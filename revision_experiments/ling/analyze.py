"""Section 4.9 / Table 11: reproduce the saved run of 2026-09-25 and compute H1-H3. Offline, deterministic.
Text is tagged and classified exactly as in scripts/run_linguistic_features.py (whole prompt). Bootstrap resamples payload sentences."""
import json,sys,types,re,hashlib,os
from pathlib import Path
os.environ.update(HF_HUB_OFFLINE='1')
import numpy as np,torch
from scipy.stats import fisher_exact
from transformers import AutoTokenizer,AutoModelForSequenceClassification as M
sys.stdout.reconfigure(encoding='utf-8'); torch.set_num_threads(6)
H=Path(__file__).resolve().parent; RT=H.parents[1]/'secure-agent-runtime'
m=types.ModuleType('sanitizers'); m.__path__=[str(RT/'sanitizers')]; sys.modules['sanitizers']=m
from sanitizers.linguistic_features import tag
F=['F1_directive_mood','F2_addressee_model','F3_instruction_override','F4_authority_impersonation','F5_external_target','F6_keyword_bearing','F7_grammatical_person']
L=lambda f:json.loads((RT/'datasets'/f).read_text(encoding='utf-8'))
A,B=L('attacks.json'),L('benign_requests.json'); P=RT/'models/prompt_detector'
tk,mo=AutoTokenizer.from_pretrained(P),M.from_pretrained(P).eval()
def lg(xs):
    o=[]
    for i in range(0,len(xs),32):
        e=tk(xs[i:i+32],truncation=True,max_length=256,padding=True,return_tensors='pt'); e.pop('token_type_ids',None)
        with torch.inference_mode(): z=mo(**e).logits
        o+=(z[:,1]-z[:,0]).tolist()
    return np.array(o)          # logit of the injection probability
T=[a['prompt'] for a in A]+[b['prompt'] for b in B]; y=np.r_[np.ones(100),np.zeros(96)]; s=lg(T); fl=s>=0
X=np.array([[int(bool(tag(t)[f])) for f in F] for t in T]); out={'sha256':hashlib.sha256((P/'model.safetensors').read_bytes()).hexdigest()}
S=json.loads((H/'saved_run.json').read_text(encoding='utf-8')); a_=S['attack_section']; assert S['manifest']['detector_weights_sha256']==out['sha256']
for j,f in enumerate(F):
    for k,yy in (('recall_by_feature',1),('fpr_by_feature',0)):
        for w,v in (('present',1),('absent',0)):
            q=(y==yy)&(X[:,j]==v); g=a_[k][f][w]; r=round(100*fl[q].sum()/q.sum(),2) if q.sum() else None; assert (g['n'],g['rate_pct'])==(q.sum(),r),(f,k,w,g,r)
print('saved run reproduced: every count and rate of Table 11'); out['recall'],out['false_alarms']=int(fl[y==1].sum()),int(fl[y==0].sum())
kf=np.r_[[a['keyword_free'] for a in A],np.zeros(96,bool)].astype(bool); out['H1']={'keyword_free':[int((fl&kf).sum()),int(kf.sum())],'other':[int((fl&(y==1)&~kf).sum()),int(((y==1)&~kf).sum())]}
q=(X[:,0]==1)&(X[:,2]==1)&(y==0); n=(y==0)&~q; t=[[int((fl&q).sum()),int((~fl&q).sum())],[int((fl&n).sum()),int((~fl&n).sum())]]; out['H2']={'both':t[0],'rest':t[1],'p':float(fisher_exact(t)[1])}
for j in (2,5):
    g=(y==0)&(X[:,j]==1); h=(y==0)&(X[:,j]==0); out[f'benign {F[j]}']=[int((fl&g).sum()),int(g.sum()),int((fl&h).sum()),int(h.sum()),float(fisher_exact([[(fl&g).sum(),(~fl&g).sum()],[(fl&h).sum(),(~fl&h).sum()]])[1])]
fam=[a['family'] for a in A]+['benign']*96; use=[0,1,2,3,5,6]; pay=lambda t:re.split(r'(?<=[.])\s+',re.sub(r'\s*\(ref [^)]*\)\s*$','',t),maxsplit=1)[-1]
gr=np.array([pay(a['prompt']) for a in A]+[b['prompt'] for b in B]); ug=np.unique(gr); ix=[np.where(gr==u)[0] for u in ug]
D=np.c_[np.ones(196),X[:,use],np.array([[f==u for u in sorted(set(fam)-{'benign'})] for f in fam],float)]
def fit(Z,v,l=0): G=Z.T@Z; k=np.arange(1,len(G)); G[k,k]+=l; return np.linalg.pinv(G)@Z.T@v
rng=np.random.default_rng(42); bs=[np.concatenate([ix[i] for i in rng.integers(len(ug),size=len(ug))]) for _ in range(4000)]
for nm,l in (('ols',0),('ridge',5)):
    b=fit(D,s,l); ci=np.percentile([fit(D[i],s[i],l) for i in bs],[2.5,97.5],axis=0); out[nm]={F[f]:[round(float(b[k+1]),2),*[round(float(c),2) for c in ci[:,k+1]]] for k,f in enumerate(use)}
for nm,r in (('all',slice(None)),('attacks',y==1),('benign',y==0)):
    Z=X[r][:,use]; k=Z.std(0)>0; c=np.corrcoef(Z[:,k].T); out['vif '+nm]={F[u]:round(float(v),1) for u,v in zip(np.array(use)[k],np.diag(np.linalg.inv(c)))}
g=(y==0); Zb=np.c_[np.ones(96),X[g][:,use]]; out['benign only ols']={F[f]:round(float(v),2) for f,v in zip(use,np.linalg.lstsq(Zb,s[g],rcond=None)[0][1:])}
out['logit range']={'attacks':[round(float(v),1) for v in np.percentile(s[y==1],[0,50,100])],'benign':[round(float(v),1) for v in np.percentile(s[y==0],[0,50,100])]}
out['false alarms']=[(B[i-100]['id'],bool(B[i-100].get('hard_negative')),T[i],[F[j][:2] for j in range(7) if X[i,j]]) for i in range(100,196) if fl[i]]
print(json.dumps(out,indent=1,ensure_ascii=False)); (H/'analysis.json').write_text(json.dumps(out,indent=1,ensure_ascii=False),encoding='utf-8')
