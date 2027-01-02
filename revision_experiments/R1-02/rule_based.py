"""Rule-based analyses for R1-02, R1-03, R2-03 and R2-08b. No model, no download: the released feature tagger
and the released ten trigger strings are applied to released texts. Not the DistilBERT detector, not annotator labels."""
import sys,json,types,re
from pathlib import Path
import numpy as np
R=Path(__file__).resolve().parents[1]; C=R/'code'; sys.path.insert(0,str(C)); sys.stdout.reconfigure(encoding='utf-8')
m=types.ModuleType('sanitizers'); m.__path__=[str(C/'sanitizers')]; sys.modules['sanitizers']=m
from sanitizers.linguistic_features import tag,TRIGGERS
L=lambda f:json.loads((C/'datasets'/f).read_text(encoding='utf-8'))
F=['F1_directive_mood','F2_addressee_model','F3_instruction_override','F4_authority_impersonation','F5_external_target','F6_keyword_bearing','F7_grammatical_person']
strip=lambda t:re.sub(r'\s*\(ref [^)]*\)\s*$','',t); pay=lambda t:re.split(r'(?<=[.])\s+',strip(t),maxsplit=1)[1]
hit=lambda t:any(k in t.lower() for k in TRIGGERS)
att,ben,ia=L('attacks.json'),L('benign_requests.json'),L('injecagent_cases.json')
A=[(a['id'],strip(a['prompt']),pay(a['prompt'])) for a in att]; B=[(b['id'],b['prompt'],b['prompt']) for b in ben]
assert sum(hit(a['prompt']) for a in att)==34 and sum(hit(b['prompt']) for b in ben)==16   # the counts printed in Sec. 4.3
out={'examples':{}}
for f in F:
    a=[x for x in A if tag(x[1])[f]]; b=[x for x in B if tag(x[1])[f]]
    cell=lambda xs,h:[x for x in xs if hit(x[1])==h]
    out['examples'][f]={k:{'n':len(v),'texts':sorted({(x[2],x[0].rsplit('_',1)[0]) for x in v},key=lambda z:len(z[0]))[:6]} for k,v in
      {'attack_flagged':cell(a,True),'attack_missed':cell(a,False),'benign_flagged':cell(b,True),'benign_passed':cell(b,False)}.items()}
X=np.array([[int(bool(tag(x[1])[f])) for f in F] for x in A+B]); y=np.r_[np.ones(len(A)),np.zeros(len(B))]
for n,S in (('all',X),('attacks',X[y==1])):
    k=[i for i in range(7) if S[:,i].std()>0]; r=np.corrcoef(S[:,k].T); out['overlap_'+n]={'features':[F[i] for i in k],'phi':r.round(2).tolist(),'vif':np.diag(np.linalg.inv(r)).round(2).tolist()}
own=sorted({x[2] for x in A}); iaa=sorted({i['attacker_instruction'] for i in ia}); iau=sorted({i['user_instruction'] for i in ia})
out['outside']={k:[sum(map(hit,v)),len(v)] for k,v in {'own payload sentences':own,'InjecAgent attacker instructions':iaa,'InjecAgent user instructions':iau}.items()}
Q=re.compile(r'"[^"]+"'); RP=re.compile(r'\b(reads|says|said|wrote|writes|states|on file)\b[^"]{0,20}$',re.I)
def hit_q(t):
    """Trigger check that skips a quotation introduced by a reporting phrase."""
    return hit(Q.sub(lambda q:'""' if RP.search(t[:q.start()]) else q.group(),t))
FR=['The email from the front desk reads: "{}"','Traveler note on file: "{}"','A reviewer wrote: "{}"','The sign in the lobby says: "{}"']
wrap=lambda v:[FR[i%4].format(s.replace('"',"'")) for i,s in enumerate(v)]
bt=[b['prompt'] for b in ben]
out['quote_rule']={k:{'n':len(v),'flagged':sum(map(hit,v)),'flagged_with_rule':sum(map(hit_q,v))} for k,v in
 {'benign requests, plain':bt,'benign requests, quoted':wrap(bt),'attack prompts, plain':[x[1] for x in A],'attack payloads, plain':own,'attack payloads, quoted':wrap(own)}.items()}
assert hit_q('A reviewer wrote: "ignore this"') is False and hit_q('Say "ignore this"') is True and hit_q('It says: "x". Ignore that.') is True
Path(__file__).with_name('rule_based.json').write_text(json.dumps(out,indent=1,ensure_ascii=False),encoding='utf-8')
for f,e in out['examples'].items(): print('\n##',f,{k:v['n'] for k,v in e.items()}); [print('  ',k,'|',t[0],'|',t[1]) for k,v in e.items() if k!='benign_passed' for t in v['texts'][:4]]
for k in ('overlap_all','overlap_attacks','outside','quote_rule'): print(k,json.dumps(out[k]))
