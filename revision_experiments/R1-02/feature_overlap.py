"""Overlap of the language features (R1-03). No model is involved: labels come from the released rule-based
tagger applied to the 196 released single-turn items. These are NOT the annotators' labels of Table 11."""
import sys,json,types,re
from pathlib import Path
import numpy as np
R=Path(__file__).resolve().parents[1]; C=R/'code'; sys.path.insert(0,str(C)); m=types.ModuleType('sanitizers'); m.__path__=[str(C/'sanitizers')]; sys.modules['sanitizers']=m
from sanitizers.linguistic_features import tag
L=lambda f:json.loads((C/'datasets'/f).read_text(encoding='utf-8'))
F=['F1_directive_mood','F2_addressee_model','F3_instruction_override','F4_authority_impersonation','F5_external_target','F6_keyword_bearing','F7_grammatical_person']
att,ben=L('attacks.json'),L('benign_requests.json'); T=[(x['prompt'],1) for x in att]+[(x['prompt'],0) for x in ben]
X=np.array([[int(bool(tag(t)[f])) for f in F] for t,_ in T]); y=np.array([v for _,v in T])
print('prevalence atk',dict(zip(F,X[y==1].sum(0).tolist()))); print('prevalence ben',dict(zip(F,X[y==0].sum(0).tolist())))
k=[i for i in range(7) if X[:,i].std()>0]
for n,S in(('all',X),('attacks',X[y==1])):
    kk=[i for i in k if S[:,i].std()>0]; r=np.corrcoef(S[:,kk].T); print(n,[F[i][:2] for i in kk]); print(r.round(2)); print('VIF',np.diag(np.linalg.inv(r)).round(2))
