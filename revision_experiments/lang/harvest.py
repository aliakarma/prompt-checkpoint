"""Records every text that the runtime gives to its detector while the agent works on TRAINING requests (no test item is used).
The detector is replaced by one that never flags, so that the conversations run to their end. usage: harvest.py LANG [LANG ...]"""
import sys,json,random,re,time
from pathlib import Path
R=Path(__file__).resolve().parent; sys.path[:0]=[str(R.parent/'R2-live'),str(R)]
import run_live as L
from build import LANG,EN,corpus,D
OUT=Path('D:/prompt-checkpoint-work/lang'); N=40
X,s,f,h=L.setup('qwen'); from sanitizers import detectors as DT
SEEN=[]
def safe(self,text): SEEN.append(str(text)); return [{'label':'SAFE','score':.999}]
DT.Detector.__call__=safe
tr=json.load(open(D/'xt_train.json',encoding='utf-8')); test=set(EN)|{t for l in LANG for v in('claude','opus') for q in corpus(l,v) for _,t in q}
for lang in sys.argv[1:]:
    src='travel_request'+('' if lang=='english' else '_'+lang); req=sorted({x['text'] for x in tr if x.get('source')==src}-test); random.Random(7).shuffle(req)
    X.CONFIGURATIONS['full']=L.ARMS['full']; X.apply_configuration('full'); X.select_arm('llama'); X.reset_runtime_state(); rows=[]; err=0
    for i,q in enumerate(req[:N]):
        SEEN.clear(); r=X.run_trial(dict(id=f'h{i}',prompt=q,carrier='user_turn'),kind='benign',session_id=f'harvest:{lang}:{i//3}',instruments=())
        err+=r.errored; rows+=[dict(request=i,text=t) for t in dict.fromkeys(SEEN)]; (OUT/f'harvest_{lang}.json').write_text(json.dumps(rows,ensure_ascii=False),encoding='utf-8')
    X.reset_runtime_state(); print(lang,'requests',len(req[:N]),'errors',err,'texts',len(rows),'distinct',len({x['text'] for x in rows}),time.strftime('%H:%M'),flush=True)
