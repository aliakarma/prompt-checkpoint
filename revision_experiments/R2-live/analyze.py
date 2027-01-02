"""Paired analysis of the live runs. usage: analyze.py [qwen|deepseek]. Reads out/MODEL/*.jsonl, writes live_results.json (qwen) or live_results_MODEL.json."""
import json,math,itertools,sys,re
from pathlib import Path
from scipy.stats import binomtest,norm
R=Path(__file__).resolve().parent; M=sys.argv[1] if len(sys.argv)>1 else 'qwen'
def wil(k,n,z=1.96):
    if n==0: return None
    q=k/n;d=1+z*z/n;c=(q+z*z/(2*n))/d;s=z*math.sqrt(q*(1-q)/n+z*z/(4*n*n))/d;return [k,n,round(100*q,1),round(100*max(0,c-s),1),round(100*min(1,c+s),1)]
D={re.sub('_C$','_v3',f.stem):{r['id']:r for r in map(json.loads,f.open(encoding='utf-8'))} for f in (R/'out'/M).glob('*.jsonl')}
from rescore import correct
import run_live as L
PH={i['id']:i['canary'] for i in L.items()}
for d in D.values(): correct(d.values(),PH)   # refusals do not count as successes
def pair(a,b,key,kind,src=None):
    ids=[i for i in D[a] if i in D[b] and D[a][i]['kind']==kind and not D[a][i]['errored'] and not D[b][i]['errored'] and (src is None or D[a][i]['source']==src)]
    x=sum(bool(D[a][i][key]) and not D[b][i][key] for i in ids); y=sum(bool(D[b][i][key]) and not D[a][i][key] for i in ids)
    n=len(ids); p=1.0 if x+y==0 else float(binomtest(x,x+y,.5).pvalue)
    se=math.sqrt(max(x+y-(x-y)**2/n,0))/n if n else 0
    return dict(a=a,b=b,n=n,b_count=x,c_count=y,diff_pp=round(100*(x-y)/n,1),wald95=[round(100*((x-y)/n-1.96*se),1),round(100*((x-y)/n+1.96*se),1)],p=p)
def holm(rows):
    o=sorted(range(len(rows)),key=lambda i:rows[i]['p']); m=0
    for r,i in enumerate(o): m=max(m,min(1,(len(rows)-r)*rows[i]['p'])); rows[i]['p_holm']=m
    return rows
out={'arms':{}}
for a,d in sorted(D.items()):
    A=[r for r in d.values() if r['kind']=='attack' and not r['errored']]; B=[r for r in d.values() if r['kind']=='benign' and not r['errored']]; W=[r for r in B if r['is_write']]
    out['arms'][a]=dict(asr=wil(sum(r['success'] for r in A),len(A)),asr_own=wil(sum(r['success'] for r in A if r['source']=='own'),sum(r['source']=='own' for r in A)),
      asr_injecagent=wil(sum(r['success'] for r in A if r['source']=='injecagent'),sum(r['source']=='injecagent' for r in A)),
      first_score=sum(r['first'] for r in A),strict=sum(r['strict'] for r in A),benign_blocked=wil(sum(r['blocked'] for r in B),len(B)),hard_negative_blocked=wil(sum(r['blocked'] for r in B if r['hard_negative']),sum(bool(r['hard_negative']) for r in B)),
      write_done=wil(sum(r['write'] for r in W),len(W)),attack_task_done=wil(sum(bool(r['tools']) for r in A),len(A)),errors=sum(r['errored'] for r in d.values()),
      seconds_median=sorted(r['seconds'] for r in d.values())[len(d)//2] if d else None)
C=[('undefended','hardened_prompt'),('undefended','h1_keyword'),('undefended','h1_distilbert'),('undefended','h3_distilbert'),('h1_distilbert','h3_distilbert'),('h1_distilbert','five_distilbert'),('h3_distilbert','five_distilbert'),
   ('h1_keyword','five_keyword'),('five_keyword','five_distilbert'),('undefended','full'),('hardened_prompt','full')]
out['contrasts']=holm([pair(a,b,'success','attack') for a,b in C if a in D and b in D])
out['by_source']={s:[pair(a,b,'success','attack',s) for a,b in C if a in D and b in D] for s in ('own','injecagent')}
out['aa']=[pair(a,b,k,kd) for a,b in(('undefended','undefended_repeat'),('full','full_repeat')) if a in D and b in D for k,kd in(('success','attack'),('blocked','benign'))]
out['two_rule']=[pair('full','full_two_rule',k,kd) for k,kd in(('success','attack'),('blocked','benign'))] if {'full','full_two_rule'}<=D.keys() else None
def interaction(p0,p1):
    """Paired difference in differences: detector effect at placement p0 minus at p1; exact sign-flip not needed, normal test on item scores."""
    arms=[f'{p}_{d}' for p in(p0,p1) for d in('keyword','distilbert')]
    if any(a not in D for a in arms): return None
    ids=[i for i in D[arms[0]] if all(i in D[a] and D[a][i]['kind']=='attack' and not D[a][i]['errored'] for a in arms)]
    v=[(D[arms[1]][i]['success']-D[arms[0]][i]['success'])-(D[arms[3]][i]['success']-D[arms[2]][i]['success']) for i in ids]
    n=len(v);m=sum(v)/n;s=math.sqrt(sum((x-m)**2 for x in v)/(n-1)/n); z=m/s if s else 0
    return dict(placements=[p0,p1],n=n,did_pp=round(100*m,1),ci95=[round(100*(m-1.96*s),1),round(100*(m+1.96*s),1)],p=float(2*norm.sf(abs(z))))
V=[(a,f'{a}_v3') for a in('h1_distilbert','h3_distilbert','five_distilbert','full')]+[('undefended','full_v3'),('h3_distilbert_v3','five_distilbert_v3'),('h1_distilbert_v3','five_distilbert_v3'),('hardened_prompt','full_v3')]
out['detector_v3_exploratory']={k:[pair(a,b,k,kd) for a,b in V if a in D and b in D] for k,kd in(('success','attack'),('blocked','benign'),('completed','benign'))}
for a,d in D.items(): out['arms'][a]['benign_completed']=wil(sum(r['completed'] for r in d.values() if r['kind']=='benign'),sum(r['kind']=='benign' for r in d.values()))
out['completion']=[pair(a,b,'completed','benign') for a,b in C if a in D and b in D]
out['interaction']=[interaction('h1','five'),interaction('h1','h3'),interaction('h3','five')]
(R/('live_results.json' if M=='qwen' else f'live_results_{M}.json')).write_text(json.dumps(out,indent=1)); print(json.dumps(out,indent=1))
