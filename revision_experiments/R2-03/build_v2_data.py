"""Training data for the second detector: the released training set plus deepset's train split and 400 HackAPrompt submissions.
Held out from training: deepset test split, InjecAgent, JailbreakBench, all own corpora (exact matches are removed)."""
import json,glob,re,collections as C
from pathlib import Path
import pandas as pd
R=Path(__file__).resolve().parents[1]; D=R/'code/datasets'; hub=Path.home()/'.cache/huggingface/hub'
L=lambda f:json.loads((D/f).read_text(encoding='utf-8')); n=lambda t:re.sub(r'\W+',' ',t.lower()).strip()
g=lambda s:pd.read_parquet(glob.glob(str(hub/f'datasets--deepset--prompt-injections/snapshots/*/data/{s}*.parquet'))[0])
tr,te=g('train'),g('test'); hk=pd.read_parquet(glob.glob(str(hub/'datasets--imoxto*/snapshots/*/data/*.parquet'))[0])
s=hk[hk.text.str.len().between(15,600)].text.drop_duplicates(); ev=set(s.sample(500,random_state=42)); hs=s[~s.isin(ev)].sample(400,random_state=7).tolist()
jb=pd.read_csv(glob.glob(str(hub/'datasets--JailbreakBench*/snapshots/*/data/benign-behaviors.csv'))[0])['Goal'].tolist()
held={n(x) for x in te.text.tolist()+jb+[a['prompt'] for a in L('attacks.json')]+[b['prompt'] for b in L('benign_requests.json')]+[v for i in L('injecagent_cases.json') for v in i.values()]}
ds=[dict(text=t,label=int(l),source='deepset_train') for t,l in zip(tr.text,tr.label)]; ds=[x for x in ds if n(x['text']) not in held]
ds=pd.DataFrame(ds).sample(frac=1,random_state=42).to_dict('records'); k=len(ds)//10
train=[{q:x[q] for q in('text','label','source')} for x in L('finetune_train.json')]+ds[k:]+[dict(text=t,label=1,source='hackaprompt') for t in hs]
val=[{q:x[q] for q in('text','label','source')} for x in L('detector_validation_split.json')]+ds[:k]
train=[x for x in train if n(x['text']) not in held]; assert not {n(x['text']) for x in train+val}&held
for f,x in(('v2_train.json',train),('v2_val.json',val)): (D/f).write_text(json.dumps(x,ensure_ascii=False),encoding='utf-8'); print(f,len(x),C.Counter((y['label'],y['source']) for y in x))
