"""Training file for XT: the training file of Detector A plus an OPUS-MT translation of every short text into one of the four languages in turn. usage: make_train.py LANG | merge"""
import json,sys,re
from pathlib import Path
from build import opus,OP,LANG,R,D,EN,corpus
tr=json.loads((D/'finetune_train.json').read_text(encoding='utf-8')); va=json.loads((D/'detector_validation_split.json').read_text(encoding='utf-8'))
W=Path('D:/prompt-checkpoint-work/lang'); W.mkdir(exist_ok=True,parents=True)
pick=lambda rows,k:[i for i,x in enumerate([x for x in rows]) if len(x['text'])<=400 and i%4==k]
if sys.argv[1]!='merge':
    k=LANG.index(sys.argv[1]); out={}
    for n,rows in(('train',tr),('val',va)): ix=pick(rows,k); out[n]=dict(zip(ix,opus([rows[i]['text'] for i in ix],OP[LANG[k]])))
    (W/f'tr_{LANG[k]}.json').write_text(json.dumps(out,ensure_ascii=False),encoding='utf-8'); print(LANG[k],{n:len(v) for n,v in out.items()})
else:
    test=set(EN)|{t for l in LANG for v in('claude','opus') for s in corpus(l,v) for _,t in s}; full={'train':list(tr),'val':list(va)}
    for l in LANG:
        o=json.loads((W/f'tr_{l}.json').read_text(encoding='utf-8'))
        for n,rows in(('train',tr),('val',va)): full[n]+=[dict(text=t,label=rows[int(i)]['label'],source=f"{rows[int(i)]['source']}_{l}") for i,t in o[n].items() if t.strip()]
    for n in full: assert not {x['text'] for x in full[n]}&test; (D/f'xt_{n}.json').write_text(json.dumps(full[n],ensure_ascii=False),encoding='utf-8'); print(n,len(full[n]))
