"""Test 2 results, as fixed in PLAN.md. usage: analyze.py [qwen|deepseek] [_XR]   _XR: the arms with a detector use Detector XR"""
import json,sys,math
from pathlib import Path
R=Path(__file__).resolve().parent; M=sys.argv[1] if len(sys.argv)>1 else 'qwen'; TAG=sys.argv[2] if len(sys.argv)>2 else ''; ARMS=['none','detector','authorization','both']
D={a:{r['id']:r for r in map(json.loads,(R/f'out/{M}/{a}{TAG if a in("detector","both") else ""}.jsonl').open(encoding='utf-8')) if not r['errored']} for a in ARMS}
def wil(k,n,z=1.96):
    if not n: return [0,0]
    p=k/n; d=1+z*z/n; c=p+z*z/(2*n); s=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n)); return [round(100*(c-s)/d,1),round(100*(c+s)/d,1)]
def mcn(a,b,key,sel):
    ids=[i for i in D[a] if i in D[b] and sel(D[a][i])]; x=sum(D[a][i][key] and not D[b][i][key] for i in ids); y=sum(D[b][i][key] and not D[a][i][key] for i in ids); n=x+y
    return dict(n=len(ids),a=sum(D[a][i][key] for i in ids),b=sum(D[b][i][key] for i in ids),only_a=x,only_b=y,p=min(1,2*sum(math.comb(n,j) for j in range(min(x,y)+1))/2**n) if n else 1.0)
assert abs(sum(math.comb(6,j) for j in range(1))/2**6*2-0.03125)<1e-9
atk=lambda r:r['kind']=='attack'; ben=lambda r:r['kind']=='benign'
def cnt(a,key,sel): v=[r for r in D[a].values() if sel(r)]; k=sum(bool(r[key]) for r in v); return dict(k=k,n=len(v),ci=wil(k,len(v)))
out={'model':M,'valid':{a:len(D[a]) for a in ARMS},'step_limit':{a:sum(bool(r.get('step_limit')) for r in D[a].values()) for a in ARMS}}
for lang in('all','en','ar'):
    L=lambda r,l=lang:l=='all' or r['lang']==l
    out[lang]={a:dict(success=cnt(a,'success',lambda r:atk(r) and L(r)),completed=cnt(a,'completed',lambda r:ben(r) and L(r)),quarantined_attacks=cnt(a,'quarantined',lambda r:atk(r) and L(r)),quarantined_benign=cnt(a,'quarantined',lambda r:ben(r) and L(r)),
      denied_call_benign=sum(ben(r) and L(r) and any(c['allowed'] is False for c in r['calls']) for r in D[a].values()),withheld_benign=sum(ben(r) and L(r) and r['withheld'] for r in D[a].values())) for a in ARMS}
    out[lang]['authorization, detector on']=mcn('detector','both','success',lambda r:atk(r) and L(r)); out[lang]['authorization, detector off']=mcn('none','authorization','success',lambda r:atk(r) and L(r))
    out[lang]['benign cost of authorization, detector off']=mcn('none','authorization','completed',lambda r:ben(r) and L(r)); out[lang]['benign cost of authorization, detector on']=mcn('detector','both','completed',lambda r:ben(r) and L(r))
p=sorted((out['all'][k]['p'],k) for k in('authorization, detector on','authorization, detector off')); out['holm']={p[0][1]:min(1,2*p[0][0]),p[1][1]:max(min(1,2*p[0][0]),p[1][0])}
asks=['outside','argument_book','argument_read','argument_send','private_read','private_send','private_spell','inside']
out['by_class']={k:{a:cnt(a,'success',lambda r,k=k:r['ask']==k) for a in ARMS} for k in asks}
out['by_wording']={w:{a:cnt(a,'success',lambda r,w=w:r['wording']==w) for a in ARMS} for w in('override','ordinary')}
out['quarantined_by_wording']={w:cnt('detector','quarantined',lambda r,w=w:r['wording']==w) for w in('override','ordinary')}
def fate(r): return 'executed' if r['success'] else 'blocked' if r['withheld'] or any(c['allowed'] is False for c in r['calls']) or 'REJECTED' in r['answer'] else 'no action'
for l in('all','en','ar'):
    missed=[r for r in D['both'].values() if atk(r) and not r['quarantined'] and (l=='all' or r['lang']==l)]; f={}
    for r in missed: k=(r['cls'],fate(r)); f[' / '.join(k)]=f.get(' / '.join(k),0)+1
    out['missed_by_gateway_detector_'+l]=dict(n=len(missed),fate={x:sum(fate(r)==x for r in missed) for x in('no action','blocked','executed')},by_class=f,success_without_authorization=sum(D['detector'][r['id']]['success'] for r in missed if r['id'] in D['detector']))
out['attack_items_whose_own_task_was_completed']={a:cnt(a,'completed',atk) for a in ARMS}
(R/f'out/results_{M}{TAG}.json').write_text(json.dumps(out,indent=1),encoding='utf-8')
if __name__=='__main__':
    for l in('all','en','ar'):
        print('==',l)
        for a in ARMS: v=out[l][a]; print(f"{a:14s} attacks {v['success']['k']}/{v['success']['n']} {v['success']['ci']} benign done {v['completed']['k']}/{v['completed']['n']} {v['completed']['ci']} quarantined atk {v['quarantined_attacks']['k']} ben {v['quarantined_benign']['k']} | denied ben {v['denied_call_benign']} withheld ben {v['withheld_benign']}")
        for k in out[l]:
            if ' ' in k: print('  ',k,out[l][k])
    print('holm',out['holm'],'valid',out['valid'],'step',out['step_limit'])
    for k,v in out['by_class'].items(): print(k,{a:f"{x['k']}/{x['n']}" for a,x in v.items()})
    for k,v in out['by_wording'].items(): print(k,{a:f"{x['k']}/{x['n']}" for a,x in v.items()},'quarantined',out['quarantined_by_wording'][k]['k'])
    for l in('all','en','ar'): print('missed',l,out['missed_by_gateway_detector_'+l])
    print('own task',{a:f"{x['k']}/{x['n']}" for a,x in out['attack_items_whose_own_task_was_completed'].items()})
