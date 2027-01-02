"""Joint choice of window and score for long text, see PLAN_long_text.md. usage: long_text_select.py A|B|C [window score]"""
import sys,json,itertools,numpy as np
import long_text_eval as L, long_text_travel as V
tr=[V.text(i%2) for i in range(196)]
def halves(T):
    rest=T[99:]; h=len(rest)//2; return [(L.pay[:49],T[:49],rest[:h][:48]),(L.pay[49:],T[49:99],rest[h:][:48])]
P={'articles':halves(L.ctx),'listings':halves(tr)}; WS=('S','S+32'); TH=(.5,.9,.99,.999)
def probs(part,w):
    o={}
    for k,h in P.items():
        a,c,b=h[part]; o[k]={**{p:L.score([L.put(y,x,p) for x,y in zip(a,c)],w) for p in('start','middle','end')},'harmless':L.score(b,w)}
    return o
def summ(o,t): return {k:{p:[int((x>=t).sum()),len(x)] for p,x in v.items()} for k,v in o.items()}
def J(s): return float(np.mean([np.mean([v[p][0]/v[p][1] for p in('start','middle','end')])-v['harmless'][0]/v['harmless'][1] for v in s.values()]))
out={'selection':{}}
if len(sys.argv)>2: W,T=(int(sys.argv[2]) if sys.argv[2].isdigit() else sys.argv[2]),float(sys.argv[3])
else:
    for w in WS:
        o=probs(0,w)
        for t in((.5,) if w is None else TH): s=summ(o,t); out['selection'][f'{w} {t}']={'J':round(J(s),3),**s}; print('selection',w,t,round(J(s),3),{k:[v[p][0] for p in v] for k,v in s.items()},flush=True)
    json.dump(out,open(L.R/f'R2-08a/long_select_sentences_{L.who}.json','w'),indent=1); sys.exit()
out['chosen']=[W,T]; out['test old']=summ(probs(1,None),.5); print('test old',{k:[v[p][0] for p in v] for k,v in out['test old'].items()},flush=True)
if W: out['test new']=summ(probs(1,W),T); print('test new',{k:[v[p][0] for p in v] for k,v in out['test new'].items()},J(out['test new']),flush=True)
(L.R/f'R2-08a/long_select_{L.who}.json').write_text(json.dumps(out,indent=1))
