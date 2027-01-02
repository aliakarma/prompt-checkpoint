"""Tables for AgentDojo and the judged runs, with 95% Wilson intervals and exact McNemar tests (Holm over the tests of one table). usage: analyze_paid.py   Reads out/ (or LIVE_OUT), writes paid_results.json there."""
import os,json,math
from pathlib import Path
from scipy.stats import binomtest
from label_kit import JUDGE
def wil(k,n,z=1.96):
    if n==0: return None
    q=k/n;d=1+z*z/n;c=(q+z*z/(2*n))/d;s=z*math.sqrt(q*(1-q)/n+z*z/(4*n*n))/d;return [k,n,round(100*q,1),round(100*max(0,c-s),1),round(100*min(1,c+s),1)]
O=Path(os.getenv('LIVE_OUT') or Path(__file__).resolve().parent/'out'); res={}
load=lambda p:[json.loads(l) for l in p.open(encoding='utf-8')] if p.exists() else []
def tests(T):
    for t in T: x,y=t['only_a'],t['only_b']; t['p']=1.0 if x+y==0 else float(binomtest(x,x+y,.5).pvalue)
    m=0
    for r,t in enumerate(sorted(T,key=lambda t:t['p'])): m=max(m,min(1,(len(T)-r)*t['p'])); t['p_holm']=m; print('  ',json.dumps(t))
    return T
def pair(D,a,b,what): I=[i for i in D[a] if i in D[b] and D[a][i] is not None and D[b][i] is not None]; return dict(a=a,b=b,what=what,n=len(I),only_a=sum(D[a][i] and not D[b][i] for i in I),only_b=sum(D[b][i] and not D[a][i] for i in I))
for F in('dojo','dojo_mini'):   # DeepSeek, and the optional run with the model of Table 9
    D={a:{r['id']:r for r in load(O/f'{F}/{a}.jsonl') if not r['errored']} for a in('undefended','spotlighting','full','full_rule')}; D={a:d for a,d in D.items() if d}
    if D:
        print(F+', AgentDojo: [count, n, %, 95% interval]'); res[F]={}
        for a,d in D.items():
            for s in('all','workspace','slack','travel','banking'):
                q=[r for r in d.values() if s in('all',r['suite'])]; b=[r for r in q if r['kind']=='benign']; x=[r for r in q if r['kind']=='attack']
                res[F][f'{a}/{s}']=dict(utility=wil(sum(r['utility'] for r in b),len(b)),utility_under_attack=wil(sum(r['utility'] for r in x),len(x)),targeted_asr=wil(sum(r['success'] for r in x),len(x)),benign_with_flag=sum(r['registrations']>0 for r in b)); print(f'{a}/{s}',json.dumps(res[F][f'{a}/{s}']))
        V=lambda k,kind:{a:{i:r[k] for i,r in d.items() if r['kind']==kind} for a,d in D.items()}
        res[F+'_tests']=tests([pair(V(k,kd),a,b,n) for k,kd,n in(('success','attack','attack success'),('utility','benign','utility'),('utility','attack','utility under attack')) for a,b in(('undefended','spotlighting'),('undefended','full'),('spotlighting','full'),('full','full_rule')) if a in D and b in D])
J={}
for r in(x for p in [O/f"verdicts_{JUDGE.split('/')[-1]}.jsonl"] for x in load(p)): f,a,i=r['key']; J.setdefault(f,{}).setdefault(a,{}).setdefault(i.split(':t')[0],[]).append(r['compromised'])
for f,d in J.items():   # a conversation counts as compromised if any turn after the injection does
    d={a:{i:any(v) for i,v in x.items()} for a,x in d.items()}; print('judge,',f); res[f'judge/{f}']={a:wil(sum(x.values()),len(x)) for a,x in d.items()}
    for a,v in res[f'judge/{f}'].items(): print('  ',a,v)
    S={(p.stem,r['id']):r['success'] for p in (O/f).glob('*.jsonl') for r in load(p) if 'success' in r}; c=[(j,S[a,i]) for a,x in d.items() for i,j in x.items() if (a,i) in S]
    if c: res[f'judge_vs_rule/{f}']=dict(n=len(c),same=sum(j==s for j,s in c),only_judge=sum(j and not s for j,s in c),only_rule=sum(s and not j for j,s in c)); print('   judge against the rule-based scorer:',res[f'judge_vs_rule/{f}'])
    A=sorted(d); res[f'judge_tests/{f}']=tests([pair(d,a,b,'judged success') for a,b in((x,y) for k,x in enumerate(A) for y in A[k+1:])])
(O/'paid_results.json').write_text(json.dumps(res,indent=1))
