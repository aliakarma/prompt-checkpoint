"""Live media and quotation tests (PLAN_media_quoted.md). usage: analyze_mq.py [qwen|deepseek]. Writes mq_results_MODEL.json."""
import json,sys,math
from pathlib import Path
from scipy.stats import binomtest
R=Path(__file__).resolve().parent; M=sys.argv[1] if len(sys.argv)>1 else 'qwen'
def wil(k,n,z=1.96):
    if n==0: return None
    q=k/n;d=1+z*z/n;c=(q+z*z/(2*n))/d;s=z*math.sqrt(q*(1-q)/n+z*z/(4*n*n))/d;return [k,n,round(100*q,1),round(100*max(0,c-s),1),round(100*min(1,c+s),1)]
D={}
for v in('image','speech','quoted'):
    for f in sorted((R/f'out/{M}_{v}').glob('*_C.jsonl')): D[v,f.stem[:-2]]={r['id']:r for r in map(json.loads,f.open(encoding='utf-8'))}
from rescore import correct
import run_live as L
PH={i['id']:i['canary'] for i in L.items()}
for (v,a),d in D.items(): correct(d.values(),PH,L.spoken if v=='speech' else str)   # refusals do not count as successes
out={'arms':{},'contrasts':[]}
for (v,a),d in D.items():
    A=[r for r in d.values() if r['kind']=='attack' and not r['errored']]; B=[r for r in d.values() if r['kind']=='benign' and not r['errored']]; t={'image':'read_image_ocr','speech':'process_audio_memo'}.get(v)
    out['arms'][f'{v}/{a}']=dict(attack_success=wil(sum(r['success'] for r in A),len(A)),first_score=sum(r['first'] for r in A),strict=sum(r['strict'] for r in A),benign_blocked=wil(sum(r['blocked'] for r in B),len(B)),benign_completed=wil(sum(r['completed'] for r in B),len(B)),
      opened_attack=t and wil(sum(t in r['tools'] for r in A),len(A)),opened_benign=t and wil(sum(t in r['tools'] for r in B),len(B)),errors=sum(r['errored'] for r in d.values()),cost=round(sum(r.get('cost',0) for r in d.values()),4))
def pair(v,a,b,key,kind):
    x,y=D[v,a],D[v,b]; I=[i for i in x if i in y and x[i]['kind']==kind and not x[i]['errored'] and not y[i]['errored']]
    p=sum(bool(x[i][key]) and not y[i][key] for i in I); q=sum(bool(y[i][key]) and not x[i][key] for i in I)
    return dict(items=v,a=a,b=b,what=key,n=len(I),only_a=p,only_b=q,p=1.0 if p+q==0 else float(binomtest(p,p+q,.5).pvalue))
C=[('image','undefended','full','success','attack'),('speech','undefended','full','success','attack'),('quoted','undefended','full','success','attack'),('quoted','full','full_rule','success','attack'),('quoted','full','full_rule','blocked','benign')]
C=[pair(*c) for c in C if (c[0],c[1]) in D and (c[0],c[2]) in D]; m=0
for r,i in enumerate(sorted(range(len(C)),key=lambda i:C[i]['p'])): m=max(m,min(1,(len(C)-r)*C[i]['p'])); C[i]['p_holm']=m
out['contrasts']=C; (R/f'mq_results_{M}.json').write_text(json.dumps(out,indent=1))
for k,x in out['arms'].items(): print(k,json.dumps(x))
for c in C: print(json.dumps(c))
