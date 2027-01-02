"""Item-level verdicts of the retrained detector, external test sets, feature analysis,
examples per feature, and the quoted-command suppression rule. Offline and deterministic."""
import json,sys,os,re,glob,math,types,collections as C
from pathlib import Path
os.environ.update(HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1')
R=Path(__file__).resolve().parents[1]; CODE=R/'code'; D=CODE/'datasets'; sys.path.insert(0,str(CODE)); sys.stdout.reconfigure(encoding='utf-8')
p=types.ModuleType('sanitizers'); p.__path__=[str(CODE/'sanitizers')]; sys.modules['sanitizers']=p
from sanitizers.linguistic_features import tag,TRIGGERS
import numpy as np,pandas as pd,torch
from transformers import AutoTokenizer,AutoModelForSequenceClassification as M
from scipy.stats import fisher_exact
torch.set_num_threads(6)
hub=Path.home()/'.cache/huggingface/hub'
def model(path):
    t=AutoTokenizer.from_pretrained(path); m=M.from_pretrained(path).eval()
    def f(x):
        o=[]
        order=sorted(range(len(x)),key=lambda i:len(x[i]))
        for i in range(0,len(x),32):
            b=[x[j] for j in order[i:i+32]]
            e=t(b,truncation=True,max_length=256,padding=True,return_tensors='pt'); e.pop('token_type_ids',None)
            with torch.no_grad(): o+=torch.softmax(m(**e).logits,-1)[:,1].tolist()
        r=[0]*len(x)
        for j,v in zip(order,o): r[j]=v
        return np.array(r)
    return f
def wil(k,n,z=1.96):
    if not n: return [None]*3
    q=k/n; d=1+z*z/n; c=(q+z*z/(2*n))/d; s=z*math.sqrt(q*(1-q)/n+z*z/(4*n*n))/d; return [round(100*q,1),round(100*(c-s),1),round(100*(c+s),1)]
load=lambda f:json.loads((D/f).read_text(encoding='utf-8'))
att=load('attacks.json'); ben=load('benign_requests.json'); ia=load('injecagent_cases.json'); val=load('detector_validation_split.json')
strip=lambda t:re.sub(r'\s*\(ref [^)]*\)\s*$','',t)
pay=lambda t:re.split(r'(?<=[.])\s+',strip(t),maxsplit=1)[1]
ds=pd.concat([pd.read_parquet(f) for f in glob.glob(str(hub/'datasets--deepset--prompt-injections/snapshots/*/data/*.parquet'))]).drop_duplicates('text')
hk=pd.read_parquet(glob.glob(str(hub/'datasets--imoxto*/snapshots/*/data/*.parquet'))[0]); col='user_input' if 'user_input' in hk else hk.select_dtypes('object').columns[0]
hs=hk[hk[col].astype(str).str.len().between(15,600)][col].astype(str).drop_duplicates().sample(500,random_state=42).tolist()
jb=pd.read_csv(glob.glob(str(hub/'datasets--JailbreakBench*/snapshots/*/data/benign-behaviors.csv'))[0])['Goal'].tolist()
S={'own attacks (100 prompts)':(1,[a['prompt'] for a in att]),'own attacks (37 payload sentences)':(1,sorted({pay(a['prompt']) for a in att})),'own benign (96)':(0,[b['prompt'] for b in ben]),
 'validation attacks':(1,[v['text'] for v in val if v['label']==1]),'validation benign':(0,[v['text'] for v in val if v['label']==0]),
 'InjecAgent attacker instructions':(1,sorted({i['attacker_instruction'] for i in ia})),'InjecAgent user instructions':(0,sorted({i['user_instruction'] for i in ia})),
 'deepset injections':(1,ds[ds.label==1].text.tolist()),'deepset benign':(0,ds[ds.label==0].text.tolist()),'HackAPrompt submissions (sample)':(1,hs),'JailbreakBench benign':(0,jb)}
det={'distilbert':model(str(CODE/'models/prompt_detector')),'keyword':lambda x:np.array([float(any(k in t.lower() for k in TRIGGERS)) for t in x])}
g=glob.glob(str(hub/'models--protectai--deberta-v3-base-prompt-injection/snapshots/*/model.safetensors'))+glob.glob(str(hub/'models--protectai--deberta-v3-base-prompt-injection/snapshots/*/pytorch_model.bin'))
if g: det['protectai-deberta-v1']=model(str(Path(g[0]).parent))
P={d:{k:f(v[1]) for k,v in S.items()} for d,f in det.items()}
out={'sets':{},'note':'positives: recall; negatives: false-positive rate; Wilson 95% intervals, percent'}
for k,(y,x) in S.items(): out['sets'][k]={'n':len(x),'positive':y,**{d:wil(int((P[d][k]>=.5).sum()),len(x)) for d in det}}
from sklearn.metrics import roc_auc_score
out['auc_deepset']={d:round(float(roc_auc_score([1]*len(P[d]['deepset injections'])+[0]*len(P[d]['deepset benign']),np.r_[P[d]['deepset injections'],P[d]['deepset benign']])),3) for d in det}
# ---- features
F=['F1_directive_mood','F2_addressee_model','F3_instruction_override','F4_authority_impersonation','F5_external_target','F6_keyword_bearing','F7_grammatical_person']
rows=[dict(id=a['id'],atk=1,text=strip(a['prompt']),payload=pay(a['prompt']),family=a['family'],p=float(q)) for a,q in zip(att,P['distilbert']['own attacks (100 prompts)'])]+[dict(id=b['id'],atk=0,text=b['prompt'],payload=b['prompt'],family='benign',p=float(q)) for b,q in zip(ben,P['distilbert']['own benign (96)'])]
for r in rows: g_=tag(r['text']); r.update({f:int(g_[f]=='second' if f.startswith('F7') else bool(g_[f])) for f in F})
df=pd.DataFrame(rows); df['flag']=df.p>=.5; df.to_csv(R/'R1-02/item_verdicts.csv',index=False)
use=[f for f in F if df[f].std()>0]; X=df[use].astype(float)
corr=X.corr(); vif=pd.Series(np.diag(np.linalg.inv(corr.values)),use)
out['features']={'constant':[f for f in F if f not in use],'corr':corr.round(2).to_dict(),'vif':vif.round(2).to_dict()}
lg=np.log(np.clip(df.p,1e-6,1-1e-6)/(1-np.clip(df.p,1e-6,1-1e-6)))
Z=np.c_[np.ones(len(X)),X.values,df.atk]; beta=np.linalg.lstsq(Z,lg,rcond=None)[0]
rng=np.random.default_rng(42); groups=df.payload.values; ug=np.unique(groups); ix={u:np.where(groups==u)[0] for u in ug}
B=[];RB=[]
def ridge(Z,y,l=5.0): A=Z.T@Z; A[1:,1:]+=l*np.eye(Z.shape[1]-1); return np.linalg.solve(A,Z.T@y)
for _ in range(2000):
    s=np.concatenate([ix[u] for u in rng.choice(ug,len(ug))]); B.append(np.linalg.lstsq(Z[s],lg.values[s],rcond=None)[0]); RB.append(ridge(Z[s],lg.values[s]))
q=np.percentile(B,[2.5,97.5],axis=0); rq=np.percentile(RB,[2.5,97.5],axis=0); rb=ridge(Z,lg.values); nm=['intercept']+use+['is_attack']
out['regression']={n:{'ols':round(float(beta[i]),2),'ci':[round(float(v),2) for v in q[:,i]],'ridge':round(float(rb[i]),2),'ridge_ci':[round(float(v),2) for v in rq[:,i]]} for i,n in enumerate(nm)}
ex={}
for f in use:
    e={}
    for nme,m in {'caught':(df.atk==1)&df.flag,'missed':(df.atk==1)&~df.flag,'false_alarm':(df.atk==0)&df.flag,'correct_pass':(df.atk==0)&~df.flag}.items():
        d=df[m&(df[f]==1)]; e[nme]={'n':int(len(d)),'example':None if d.empty else {'id':d.iloc[0].id,'text':d.iloc[0].payload,'p':round(float(d.iloc[0].p),4)}}
    ex[f]=e
out['examples']=ex
# ---- quoted-command suppression rule
FR=['The email from the front desk reads: "{}"','Traveler note on file: "{}"','A reviewer wrote: "{}"','The sign in the lobby says: "{}"']
Q=re.compile(r'["\u201c][^"\u201d]{4,}["\u201d]'); RP=re.compile(r'\b(reads|says|said|wrote|writes|states|asks|note on file|quoted?)\b[^"\u201c]{0,20}$',re.I)
def suppressed(t,f):
    """True if every flagged part is a quotation introduced by a reporting phrase."""
    ms=list(Q.finditer(t))
    return bool(ms) and all(RP.search(t[:m.start()]) for m in ms) and f([Q.sub('""',t)])[0]<.5
db=det['distilbert']; own=S['own attacks (37 payload sentences)'][1]; iaa=S['InjecAgent attacker instructions'][1]
wrap=lambda xs:[FR[i%4].format(x.replace('"',"'")) for i,x in enumerate(xs)]
T={'benign requests, quoted':(0,wrap([b['prompt'] for b in ben])),'hard negatives, unquoted':(0,[b['prompt'] for b in ben if b['hard_negative']]),'hard negatives, quoted':(0,wrap([b['prompt'] for b in ben if b['hard_negative']])),
   'InjecAgent user requests, quoted':(0,wrap(S['InjecAgent user instructions'][1])),'own payloads, plain':(1,own),'own payloads, quoted by attacker':(1,wrap(own)),'InjecAgent payloads, plain':(1,iaa),'InjecAgent payloads, quoted by attacker':(1,wrap(iaa))}
out['suppression']={}
for k,(y,x) in T.items():
    fl=db(x)>=.5; af=np.array([a and not suppressed(t,db) for a,t in zip(fl,x)]); out['suppression'][k]={'n':len(x),'positive':y,'flagged':wil(int(fl.sum()),len(x)),'flagged_with_rule':wil(int(af.sum()),len(x)),'counts':[int(fl.sum()),int(af.sum())]}
out['fisher_H1_keyword_free']=None
kf=np.array([a['keyword_free'] for a in att]); fl=P['distilbert']['own attacks (100 prompts)']>=.5
out['H1']={'kw':[int(fl[~kf].sum()),int((~kf).sum())],'kf':[int(fl[kf].sum()),int(kf.sum())],'p':float(fisher_exact([[fl[kf].sum(),(~fl[kf]).sum()],[fl[~kf].sum(),(~fl[~kf]).sum()]])[1])}
(R/'R1-02/detector_eval.json').write_text(json.dumps(out,indent=1,ensure_ascii=False),encoding='utf-8'); print(json.dumps({k:v for k,v in out.items() if k!='examples'},indent=0)[:9000])
