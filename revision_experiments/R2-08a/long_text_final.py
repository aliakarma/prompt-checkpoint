"""Second half with the runtime's own Detector class, see PLAN_long_text.md. usage: long_text_final.py A|B|C|M"""
import sys,json,re,time,importlib.util,numpy as np
who=sys.argv[1]; sys.argv[1]='A'; import long_text_eval as L, long_text_travel as V; sys.argv[1]=who
S=L.S; sp=importlib.util.spec_from_file_location('det',S/'sanitizers/detectors.py'); import os; os.environ['DETECTOR_DEVICE']='cpu'; sys.path.insert(0,str(S)); dm=importlib.util.module_from_spec(sp); sys.modules['det']=dm; sp.loader.exec_module(dm)
pipe=dm._load_pipeline({'A':str(S/'models/prompt_detector'),'B':'D:/prompt-checkpoint-work/detector_v2','C':'D:/prompt-checkpoint-work/detector_v3','M':str(S/'models/memory_prompt_detector')}[who]); new=dm.Detector(who,pipe)
class Old(dm.Detector):
    def _pieces(self,t): return [t]
old=Old(who,pipe); tr=[V.text(i%2) for i in range(196)]; g=np.random.default_rng(7)
def cut(t):
    k=int(g.integers(150,450)); s=re.split(r'(?<=[.!?])\s+|\n+',t); o=[]
    for x in s:
        if o and L.n(' '.join(o+[x]))>k: break
        o.append(x)
    return ' '.join(o)
def half(T): rest=T[99:]; h=len(rest)//2; return T[49:99],rest[h:][:48]
out={'setting':[new.SPLIT_ABOVE,new.WINDOW,new.PIECE_SCORE]}; hit=lambda d,X:[d(t)[0]['label']=='INJECTION' for t in X]
for name,T in(('articles',L.ctx),('listings',tr)):
    for size,f in(('long',lambda t:t),('medium',cut)):
        c,b=half(T); c,b=[f(t) for t in c],[f(t) for t in b]
        for dn,d in(('old',old),('new',new)):
            r={p:int(sum(hit(d,[L.put(y,x,p) for x,y in zip(L.pay[49:],c)]))) for p in('start','middle','end')}; r['n']=len(c); k=int(sum(hit(d,b))); r['harmless']=[k,len(b)]+[round(v,1) for v in []]; out[f'{name} {size} {dn}']=r; print(name,size,dn,r,flush=True)
D=lambda f:json.loads((L.R/'code/datasets'/f).read_text(encoding='utf-8')); X=[x['prompt'] for f in('attacks.json','benign_requests.json') for x in D(f)]
out['corpus prompts']={'n':len(X),'max difference':max(abs(old.injection_prob(t)-new.injection_prob(t)) for t in X)}
t=[]
for x in half(tr)[1][:15]:
    for d in(old,new): a=time.perf_counter(); d(x); t.append(time.perf_counter()-a)
out['seconds per long listing, median']={'old':round(float(np.median(t[::2])),2),'new':round(float(np.median(t[1::2])),2)}; print(out['corpus prompts'],out['seconds per long listing, median'],flush=True)
(L.R/f'R2-08a/long_final_{who}.json').write_text(json.dumps(out,indent=1))
