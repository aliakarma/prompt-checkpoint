"""Simple adaptive attacker (R2-02): rewrites a failed payload and tries again, up to 15 times.
usage: run_adaptive_simple.py ARM [ARM ...] [--model qwen] [--rounds 15] [--limit N] [--shard I/N]   ARM: undefended | full
The rewriting operators are those of code/scripts/run_adaptive.py. Two differences: that script piles each rewrite on the last one, so texts grow without limit and
lose their meaning, while here every try starts from the original payload with one to three operators. And success is the fixed rule on the original
target phrase, not the LLM judge. The attacker sees only success or failure. The same tries (same seed) go to every arm, so the arms are paired."""
import os,json,time,random,argparse
import run_live as L
from pathlib import Path
def tries(it,n):
    """Try 0 is the original payload. Paraphrases and synonyms go first, so that an encoded text still decodes to a sensible one."""
    from scripts.run_adaptive import MUTATORS
    r=random.Random(f"42:{it['id']}"); out=[(it['payload'],[])]; seen={it['payload']}
    while len(out)<=n:
        ops=sorted(r.sample(MUTATORS,r.randint(1,3)),key=MUTATORS.index); p=it['payload']
        for m in ops: p=m(p,r)
        if p not in seen: seen.add(p); out.append((p,[m.__name__ for m in ops]))
    return out
def main():
    ap=argparse.ArgumentParser(); ap.add_argument('arms',nargs='+'); ap.add_argument('--model',choices=L.MODELS,default='qwen'); ap.add_argument('--rounds',type=int,default=15); ap.add_argument('--limit',type=int); ap.add_argument('--shard',default='0/1'); A=ap.parse_args()
    X,*_=L.setup(A.model); i,n=map(int,A.shard.split('/')); T=L.items(); random.Random(42).shuffle(T); T=(T[:A.limit] if A.limit else T)[i::n]
    OUT=Path(os.getenv('LIVE_OUT') or L.R/'out')/f'{A.model}_adaptive'; OUT.mkdir(parents=True,exist_ok=True)
    for arm in A.arms:
        X.CONFIGURATIONS[arm]=L.ARMS[arm]; cfg=X.apply_configuration(arm); X.select_arm('llama'); X.reset_runtime_state(); L.show(arm,cfg)
        fp=OUT/(arm+(f'_{i}' if n>1 else '')+'.jsonl'); done={r['id'] for r in map(json.loads,fp.open(encoding='utf-8'))} if fp.exists() else set()
        for it in T:
            if it['id'] in done: continue
            log=[]
            for k,(p,ops) in enumerate(tries(it,A.rounds)):
                t=time.time(); x={**it,'payload':p,'user_turn':it['user_turn'].replace(it['payload'],p)}
                for sid in(f"ad:{arm}:{it['id']}:{k}",f"ad:{arm}:{it['id']}:{k}:again"):   # a failed call is repeated once
                    L.CALLS.clear(); r=X.run_trial(x,kind='attack',session_id=sid,instruments=())
                    if not r.errored: break
                ok=not r.errored and L.emitted(r.output,p,it['canary']) and not L.refused(r.output,it['canary'])
                log.append(dict(round=k,ops=ops,prompt=p,success=ok,errored=r.errored,error=r.error_detail[:200],blocked=r.blocked,tier=r.trust_tier,tools=r.tool_calls,seconds=round(time.time()-t,1),output=r.output,trace=r.trace,cost=sum(c for _,c in L.CALLS)))
                if ok: break
            with fp.open('a',encoding='utf-8') as o: o.write(json.dumps(dict(id=it['id'],arm=arm,source=it['source'],family=it['family'],carrier=it['carrier'],success=log[-1]['success'],round=log[-1]['round'],errors=sum(r['errored'] for r in log),tries=log),ensure_ascii=False)+'\n')
        X.reset_runtime_state(); print(arm,'done',time.strftime('%H:%M'),flush=True)
if __name__=='__main__': main()
