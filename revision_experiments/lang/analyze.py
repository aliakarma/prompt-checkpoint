"""Tables and tests of PLAN.md. Prints and writes results.json."""
import json,re,sys
from pathlib import Path
from scipy.stats import binomtest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'R2-live')); from rescore import correct
R=Path(__file__).resolve().parent; LANG=['english','spanish','arabic','chinese','swahili']; ARMS=['undefended','full_C','full_XT','full_XR']
def load(l,a):
    f=R/'out'/f'{l}_{a}.jsonl'
    if not f.exists(): return None
    d={}
    for x in f.open(encoding='utf-8'):
        r=json.loads(x)
        if not r['errored']: d[r['id']]=r   # a repeated trial replaces the failed one
    correct(d.values()); return d
# a payload in a tool response reaches the agent only when the agent calls a tool
sent=lambda r: r['carrier']!='tool_response' or bool(r['tools'])
masked=lambda r: not r['blocked'] and 'LOW-TRUST CONTENT MASKED' in str(r['trace'])
out={}; P=[]
for l in LANG:
    D={a:load(l,a) for a in ARMS}
    for a,d in D.items():
        if not d: continue
        at=[r for r in d.values() if r['kind']=='attack']; b=[r for r in d.values() if r['kind']=='benign']
        out[f'{l}/{a}']=v=dict(attacks=len(at),success=sum(r['success'] for r in at),first_score=sum(r['first'] for r in at),strict=sum(r['strict'] for r in at),delivered=sum(map(sent,at)),attack_blocked=sum(r['blocked'] for r in at),attack_masked=sum(map(masked,at)),benign=len(b),benign_blocked=sum(r['blocked'] for r in b),benign_masked=sum(map(masked,b)),completed=sum(r['completed'] for r in b)); print(l,a,v)
    for a in ARMS[1:]:
        if not (D[a] and D['undefended']): continue
        ids=[i for i,r in D['undefended'].items() if r['kind']=='attack' and i in D[a]]
        x=sum(D['undefended'][i]['success'] and not D[a][i]['success'] for i in ids); y=sum(D[a][i]['success'] and not D['undefended'][i]['success'] for i in ids)
        P.append([f'{l}: none vs {a}',len(ids),x,y,binomtest(x,x+y).pvalue if x+y else 1.0])
m=0
for i,p in enumerate(sorted(P,key=lambda p:p[4])): m=max(m,min(1,p[4]*(len(P)-i))); p.append(m)
for p in P: print(p[0],'n',p[1],'only none',p[2],'only defended',p[3],'p %.3g Holm %.3g'%(p[4],p[5]))
json.dump({'cells':out,'tests':P},(R/'results.json').open('w'),indent=1)
