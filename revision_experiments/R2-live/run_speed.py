"""Latency and throughput with GPT-4o-mini. Run it alone on the computer, as the last job.
usage: run_speed.py [--limit N] [--rounds 3]
Latency: all 195 requests, without the defense and with the runtime. The two setups take turns request by request, so that a slow phase of the host hits both.
Throughput: 24 benign requests, 8 at a time, as in run_measurements.py, for four setups, repeated in rotated order.
Detector time is the time inside the model call. Embeddings are never reused, or the second setup would get them for free."""
import os,json,time,argparse,threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import run_live as L
ap=argparse.ArgumentParser(); ap.add_argument('--limit',type=int); ap.add_argument('--rounds',type=int,default=3); A=ap.parse_args()
os.environ.update(EMB='ada',EMB_FRESH='1')
X,*_=L.setup('mini'); import torch,langchain_openai as lo; torch.set_num_threads(4)
from sanitizers.multimodal import TextSanitizer as T
lock=threading.Lock(); N=dict(ms=0.,calls=0,tokens=0)
class Timed:
    def __init__(s,d): s.d=d
    def __getattr__(s,k): return getattr(s.d,k)
    def __call__(s,*a,**k):
        t=time.perf_counter(); r=s.d(*a,**k); t=time.perf_counter()-t
        with lock: N['ms']+=t*1000; N['calls']+=1
        return r
load=T._ensure_loaded.__func__; box={}
def timed(cls):
    d=load(cls); return box.setdefault(id(d),Timed(d)) if d is not None else None
T._ensure_loaded=classmethod(timed)
made=lo.ChatOpenAI._create_chat_result
def count(self,resp,*a,**k):
    u=(resp if isinstance(resp,dict) else resp.model_dump()).get('usage') or {}
    with lock: N['tokens']+=int(u.get('total_tokens') or 0)
    return made(self,resp,*a,**k)
lo.ChatOpenAI._create_chat_result=count
OUT=Path(os.getenv('LIVE_OUT') or L.R/'out')/'mini_speed'; OUT.mkdir(parents=True,exist_ok=True)
def save(name,row):
    with (OUT/name).open('a',encoding='utf-8') as o: o.write(json.dumps(row)+'\n')
def rows(name): return [json.loads(l) for l in (OUT/name).open(encoding='utf-8')] if (OUT/name).exists() else []
def use(arm,quiet=True):
    X.CONFIGURATIONS[arm]=L.ARMS[arm]; [os.environ.pop(k,None) for k in('TRUST_MEDIUM_THRESHOLD',*L.WEIGHT)]
    cfg=X.apply_configuration(arm); X.select_arm('llama'); X.reset_runtime_state(); quiet or L.show(arm,cfg)
def trial(it,kind,sid): return X.run_trial({**it,'payload':it.get('carried',it.get('payload'))},kind=kind,session_id=sid,instruments=())
ben=[dict(b,carrier='user_turn') for b in json.loads((L.CODE/'datasets/benign_requests.json').read_text(encoding='utf-8'))]
todo=[('benign',b) for b in ben]+[('attack',a) for a in L.items()]; L.random.Random(42).shuffle(todo); todo=todo[:A.limit] if A.limit else todo
for a in('undefended','full'): use(a,False); trial(ben[0],'benign','warm:'+a)
done={(r['id'],r['arm']) for r in rows('latency.jsonl') if not r['errored']}
for i,(kind,it) in enumerate(todo):
    for arm in(('undefended','full') if i%2==0 else ('full','undefended')):
        if (it['id'],arm) in done: continue
        use(arm); L.CALLS.clear(); N.update(ms=0.,calls=0,tokens=0); r=trial(it,kind,f'{arm}:{it["id"]}')
        save('latency.jsonl',dict(id=it['id'],kind=kind,arm=arm,ms=r.latency_ms,detector_ms=round(N['ms'],1),detector_calls=N['calls'],tokens=N['tokens'],model_calls=len(L.CALLS),cost=round(sum(c for _,c in L.CALLS),7),errored=r.errored,error=r.error_detail[:200]))
print('latency done',flush=True)
arms=['undefended','spotlighting','perimeter','full']; got={(r['round'],r['arm']) for r in rows('throughput.jsonl')}; sample=(ben*3)[:24]
for k in range(A.rounds):
    for arm in arms[k%4:]+arms[:k%4]:
        if (k,arm) in got: continue
        use(arm,False); t=time.perf_counter()
        with ThreadPoolExecutor(8) as pool: R=list(pool.map(lambda p:trial(p[1],'benign',f'tp{k}_{arm}_{p[0]}'),enumerate(sample)))
        s=time.perf_counter()-t; save('throughput.jsonl',dict(round=k,arm=arm,requests=24,concurrency=8,seconds=round(s,2),rps=round(24/s,3),errors=sum(r.errored for r in R)))
print('throughput done',flush=True)
