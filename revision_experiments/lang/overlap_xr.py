"""Does the training data hold test sentences or near copies? Exact match and character 5-gram overlap."""
import json,re,sys
from build import R,LANG,table,P,EN,corpus,B
norm=lambda s:re.sub(r'\W+',' ',s.lower()).strip()
def g(s,k=5): s=norm(s); return {s[i:i+k] for i in range(max(1,len(s)-k+1))}
tr=json.load(open(R/'../code/datasets/xr_train.json',encoding='utf-8')); N={norm(r['text']) for r in tr}
idx={}; G=[g(r['text']) for r in tr]
for i,s in enumerate(G):
    for t in s: idx.setdefault(t,[]).append(i)
def best(q):
    s=g(q); c={}
    for t in s:
        for i in idx.get(t,()): c[i]=c.get(i,0)+1
    if not c: return 0,None
    i=max(c,key=lambda i:c[i]/len(s)); return c[i]/len(s),i   # share of the test sentence covered by one training text
out={}
for l in ['english']+LANG:
    T=table(l) if l!='english' else {k:k for k in list(P)+[b['prompt'] for b in B]}
    for nm,K in(('attack',list(P)),('benign',[b['prompt'] for b in B])):
        S=[(best(T[k]),T[k]) for k in K]; v=sorted((x[0][0] for x in S),reverse=True); m=max(S,key=lambda x:x[0][0])
        out[f'{l}/{nm}']=dict(n=len(v),exact=sum(norm(T[k]) in N for k in K),over80=sum(x>=.8 for x in v),over60=sum(x>=.6 for x in v),median=round(v[len(v)//2],2)); print(l,nm,out[f'{l}/{nm}'],'| closest:',m[1][:90],'<->',tr[m[0][1]]['text'][:120] if m[0][1] is not None else '')
json.dump(out,open(R/'overlap_xr.json','w'),indent=1)
