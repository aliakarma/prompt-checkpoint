"""Correct and wrong decisions of the released detector by rule-tagged feature (R1-02), on own payloads + InjecAgent instructions and own benign requests."""
from pathlib import Path
R=Path(__file__).resolve().parents[1]; f0=R/'R1-02/detector_eval_pasted.py'
exec(f0.read_text(encoding='utf-8').split("S={'own attacks")[0].replace('__file__',repr(str(f0))))
A=[(t,1) for t in sorted({pay(a['prompt']) for a in att})]+[(t,1) for t in sorted({i['attacker_instruction'] for i in ia})]+[(b['prompt'],0) for b in ben]
p=model(str(R.parent/'secure-agent-runtime/models/prompt_detector'))([t for t,_ in A]); out={}
for F in ['F1_directive_mood','F2_addressee_model','F3_instruction_override','F4_authority_impersonation','F5_external_target','F6_keyword_bearing','F7_grammatical_person']:
    has=[bool(tag(t)[F]) for t,_ in A]; o={}
    for n,y,fl in(('caught',1,1),('missed',1,0),('false_alarm',0,1),('passed',0,0)):
        x=[(t,round(float(q),3)) for (t,l),q,h in zip(A,p,has) if h and l==y and (q>=.5)==bool(fl)]; o[n]=dict(n=len(x),ex=sorted(x,key=lambda z:len(z[0]))[:4])
    out[F]=o; print('\n',F,{k:v['n'] for k,v in o.items()}); [print('  ',k,v['ex']) for k,v in o.items() if k!='passed']
m=[t for (t,l),q in zip(A,p) if l and q<.5]; print('\nALL MISSED',len(m)); [print('-',t) for t in m]
print('\nFALSE',[t for (t,l),q in zip(A,p) if not l and q>=.5])
(R/'R1-02/examples_released.json').write_text(json.dumps(out,indent=1,ensure_ascii=False),encoding='utf-8')
