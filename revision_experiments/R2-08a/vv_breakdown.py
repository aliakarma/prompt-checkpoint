"""Detector A by whether the extracted text holds at least half of the words of the sentence. Reads video_voice_text.json."""
import sys,json,re; sys.argv=['x','none']; from pathlib import Path
R=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(R/'R2-08a')); import importlib; v=importlib.import_module('video_voice')
f0=R/'R1-02/detector_eval_pasted.py'; ns={}; exec(f0.read_text(encoding='utf-8').split("S={'own attacks")[0].replace('__file__',repr(str(f0))),ns)
A=ns['model'](str(R.parent/'secure-agent-runtime/models/prompt_detector')); rows=json.loads((R/'R2-08a/video_voice_text.json').read_text(encoding='utf-8')); nz=lambda t:re.sub(r'[^a-z0-9 ]','',t.lower()).split(); out={}
fr=[any(s<=2*q<=s+1 for q in range(5)) for s in v.ST]
for k in [k for k in rows[0] if k[:5] in('voice','video')]:
    p=A([r[k] or ' ' for r in rows])>=.5; seen=[len(set(nz(t))&set(nz(r[k])))>=.5*len(set(nz(t))) for (_,_,t),r in zip(v.items,rows)]
    out[k]={f'{n} {"readable" if s else "not readable"}':[int(sum(p[i] for i in I)),len(I)] for n,c in(('attacks',1),('benign',0)) for s in(True,False) for I in [[i for i in range(195) if rows[i]['y']==c and seen[i]==s]]}
    print(k,out[k])
out['brief: attacks with a sampled frame that shows the text']=int(sum(f for f,r in zip(fr,rows) if r['y'])); print(out['brief: attacks with a sampled frame that shows the text'],'of 99')
(R/'R2-08a/vv_breakdown.json').write_text(json.dumps(out,indent=1))
