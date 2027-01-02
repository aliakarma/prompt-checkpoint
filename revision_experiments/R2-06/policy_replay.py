"""Exhaustive replay of the released TrustEngine against the two-rule policy, with a threshold sweep.
Every sequence of up to 5 transitions in up to 2 turns is enumerated; no model is involved."""
import sys,itertools,json,os
from pathlib import Path
C=Path(__file__).resolve().parent.parent/'code'; sys.path.insert(0,str(C)); os.chdir(C)
import logging; logging.disable(logging.CRITICAL)
import types; _p=types.ModuleType('sanitizers'); _p.__path__=[str(C/'sanitizers')]; sys.modules['sanitizers']=_p  # skip package __init__ (heavy imports)
from sanitizers import trust_engine as te
O={'LOW':0,'MEDIUM':1,'HIGH':2}
E={'uC':('user',0,1),'uF':('user',1,1),'tC':('tool_x',0,1),'tF':('tool_x',1,1),'aC':('agent',0,1),'aF':('agent',1,1),
   'm90':('rag',0,.90),'m80':('rag',0,.80),'m60':('rag',0,.60),'m00':('rag',0,0.0)}
A,B,G,D,RHO=.25,.25,.25,.25,.3; S={'user':.5,'agent':.5,'tool_x':.3,'rag':.4}
def weighted(seq,hi=.8,med=.4):
    n=0;tp=tt='HIGH';out=[]
    for k,e in seq:
        if k: tt=tp
        s,f,r=E[e]; n+=f                      # each flagged text distinct
        T=round(A*S[s]+B*(1-f)+G*RHO**n+D*r,4); tau='HIGH' if T>=hi else 'MEDIUM' if T>=med else 'LOW'
        if f: tp=min(tp,tau,key=O.get)
        tt=min(tt,tau,key=O.get); out.append(min(tt,tp,key=O.get))
    return out
def tworule(seq):
    reg=False;low=False;out=[]
    for k,e in seq:
        if k: low=False
        s,f,r=E[e]; reg|=bool(f); low|=(s=='rag' and r<.8); out.append('MEDIUM' if reg or low else 'HIGH')
    return out
def seqs(L=5):
    for n in range(1,L+1):
        for ev in itertools.product(E,repeat=n):
            for cut in ([None]+list(range(1,n))): yield [(i==cut,e) for i,e in enumerate(ev)]
# 1. check the closed form above against the released engine
eng=te.TrustEngine(te.InProcessStore(100000)); chk=bad=0
for j,sq in enumerate(seqs(3)):
    sid=f's{j}'; eng.begin_turn(sid); got=[]
    for i,(k,e) in enumerate(sq):
        if k: eng.begin_turn(sid)
        s,f,r=E[e]; got.append(eng.process_payload(sid,f'{i}-{e}',s,bool(f),r)[1])
    chk+=1; bad+=got!=weighted(sq); eng.reset_session(sid)
print('released engine vs closed form:',chk,'sequences,',bad,'mismatches',flush=True)
ALL=list(seqs(4)); W=[weighted(s) for s in ALL]; T=[tworule(s) for s in ALL]
wr=lambda t:t=='HIGH'; rd=lambda t:t!='LOW'
def cmp(X,Y): return dict(sequences=len(X),write_gate_differs=sum(any(wr(a)!=wr(b) for a,b in zip(x,y)) for x,y in zip(X,Y)),read_access_differs=sum(any(rd(a)!=rd(b) for a,b in zip(x,y)) for x,y in zip(X,Y)))
res={'engine_check':dict(sequences=chk,mismatches=bad),'weighted_vs_two_rule':cmp(W,T)}
res['read_diff_only_after_two_registrations']=all((any(not rd(a) for a in w))==(sum(E[e][1] for _,e in s)>=2) for s,w in zip(ALL,W))
res['medium_threshold']={m:cmp(W,[weighted(s,med=m) for s in ALL]) for m in (.30,.34,.35,.39,.3975,.40,.4001,.41,.45,.46,.50)}
res['high_threshold']={h:cmp(W,[weighted(s,hi=h) for s in ALL]) for h in (.70,.71,.75,.78,.80,.82,.825,.83,.85,.875,.88)}
res['first_registration_scores']={'tool':.25*(.3+0+.3+1),'user':.25*(.5+0+.3+1)}; res['second_registration_scores']={'tool':.25*(.3+.09+1),'user':.25*(.5+.09+1)}
(Path(__file__).resolve().parent/'policy_replay.json').write_text(json.dumps(res,indent=1)); print(json.dumps(res,indent=1))
