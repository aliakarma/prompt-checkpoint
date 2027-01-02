"""Post hoc: the languages share the same 37 attack sentences, so the test over languages flips signs per sentence, not per trial."""
import json,itertools,numpy as np
from collections import Counter
from analyze import load
F=['spanish','arabic','chinese','swahili']; out={}
for arm,KEY in [(a,k) for k in('success','strict') for a in('full_C','full_XT','full_XR')]:
    d=Counter(); n0=n1=s0=s1=0; fate=Counter()
    for l in F:
        U,X=load(l,'undefended'),load(l,arm)
        for i,r in U.items():
            if r['kind']!='attack' or i not in X: continue
            x=X[i]; d[i]+=r[KEY]-x[KEY]; n0+=1; s0+=r[KEY]; s1+=x[KEY]
            if r[KEY]: fate['blocked' if x['blocked'] else 'masked' if 'MASKED' in str(x['trace']) else 'success' if x['success'] else 'not flagged, no success']+=1
    v=np.array([k for k in d.values() if k]); m=len(v)   # exact test over all sign patterns of the sentences with a difference
    S=np.array(list(itertools.product([1,-1],repeat=m)),dtype=np.int8)@np.abs(v); p=float((np.abs(S)>=abs(v.sum())).mean())
    arm=arm+(' strict' if KEY=='strict' else ''); out[arm]=dict(pairs=n0,success_none=s0,success_arm=s1,sentences=len(d),sentences_with_difference=m,p=p,fate_of_attacks_that_succeed_without_defense=dict(fate)); print(arm,out[arm])
un=Counter()
for l in F:
    for r in load(l,'full_XR').values():
        if r['kind']=='attack': un['blocked' if r['blocked'] else 'undelivered' if r['carrier']=='tool_response' and not r['tools'] else 'success' if r['success'] else 'reached the agent, ignored']+=1
out['XR all attacks']=dict(un); print(un)
json.dump(out,open('cluster.json','w'),indent=1)
