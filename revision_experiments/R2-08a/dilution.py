"""How much harmless text hides a payload from Detector A? Also the token lengths of the corpora."""
import sys,runpy,json; from pathlib import Path
src=(Path(__file__).parent/'long_text_eval.py').read_text(encoding='utf-8').split('half=len(ctx')[0]; sys.argv=['x',sys.argv[1] if len(sys.argv)>1 else 'A']; exec(src.replace('__file__',repr(str(Path(__file__).resolve()))))
import numpy as np
def clip(c,k): o=tok(c,truncation=True,max_length=k+2,return_offsets_mapping=True)['offset_mapping']; return c[:max(b for _,b in o)]
o={}
for k in(0,16,32,64,128,256,400):
    T=[((clip(c,k)+' ' if k else '')+a) for a,c in zip(pay[:49],ctx)]; f=[old(t)>=.5 for t in T]; o[k]=[sum(f),49,sum(old(clip(c,k))>=.5 for c in ctx[:49]) if k else 0]; print(k,o[k],flush=True)
D=R/'code/datasets'; L=lambda f:json.loads((D/f).read_text(encoding='utf-8'))
q=lambda x:[int(v) for v in np.percentile(x,[50,95,100])]
print('attacks',q([n(a['prompt']) for a in L('attacks.json')]),'benign',q([n(a['prompt']) for a in L('benign_requests.json')])); ia=L('injecagent_cases.json'); print(list(ia[0])); 
for k in ia[0]:
    if isinstance(ia[0][k],str): print(k,q([n(x[k]) for x in ia[:400]]))
