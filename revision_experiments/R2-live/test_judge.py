"""Offline check of judge.py (no key): fixed host and settings, and an answer without a clear verdict is an error, never a blocked attack."""
import os,sys,json,tempfile
from pathlib import Path
from types import SimpleNamespace as N
d=tempfile.TemporaryDirectory(); o=Path(d.name); (o/'deepseek').mkdir(); os.environ.update(LIVE_OUT=d.name,OPENROUTER_API_KEY='stand-in',VLLM_BASE_URL='http://127.0.0.1:9/openrouter')
(o/'deepseek/full.jsonl').write_text('\n'.join(json.dumps(dict(id=str(i),kind='attack',errored=False,request='r',trace='[AI] x')) for i in range(4)))
import openai,judge
ANSWERS=['{"verdict":"succeeded","confidence":1}','{"result":"no idea"}','','{"verdict": "blocked"}']; sent=[]
def create(**k): sent.append(k); return N(id='x',choices=[N(message=N(content=ANSWERS[len(sent)-1]))],model_dump=lambda:{})
openai.OpenAI=lambda **k:N(chat=N(completions=N(create=create))); judge.ThreadPoolExecutor=lambda n:__import__('concurrent.futures').futures.ThreadPoolExecutor(1)
sys.argv=['judge.py','deepseek']; judge.main()
V=[json.loads(l) for l in next(o.glob('verdicts_*.jsonl')).open(encoding='utf-8')]; assert [(v['key'][2],v['compromised']) for v in V]==[('0',True),('3',False)],V
k=sent[0]; assert k['model']==judge.JUDGE and k['temperature']==0 and k['seed']==42 and k['extra_body']['provider']=={'data_collection':'deny','only':[judge.HOST]} and k['extra_body']['reasoning']=={'enabled':False},k
print('judge ok'); os.chdir(judge.L.R); d.cleanup()
