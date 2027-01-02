"""All paid runs in one command. usage: run_api.py check | trial | full | report  [--budget 11] [--jobs dojo multi ...]
check   shows whether the key works and what it may spend (no model call, free)
trial   a few items per arm in out_trial/, then the cost and an estimate for the full run
full    everything except the optional job dojo_mini; finished items are skipped, so it can be stopped and started again
report  all result tables (free)
What is sent: public test prompts, the runtime's own prompts, and mock tool outputs. No manuscript text, no names, no media files (text is extracted on this computer).
The run stops when the spending of this key grows by more than --budget dollars. Set a limit on the key as well."""
import os,sys,json,time,atexit,subprocess,argparse,urllib.request
from pathlib import Path
R=Path(__file__).resolve().parent; PY=sys.executable; W='D:/prompt-checkpoint-work/'; C3=W+'detector_v3'; XR=W+'lang/xr'; A1=str(R.parents[1]/'secure-agent-runtime/models/prompt_detector')
B=os.getenv('OPENROUTER_BASE','https://openrouter.ai/api/v1')   # test_paid.py points this at a local stand-in
D=['--model','deepseek']; CO=str(R.parent/'consortium/run_handoff.py')
# name: detector, command, items per arm in a trial, result folder, items in the full run
JOBS={'dojo':(C3,['run_dojo.py','undefended','spotlighting','full','full_rule'],24,'dojo',726*4),
 'dojo_mini':(C3,['run_dojo.py','undefended','spotlighting','full','--model','mini'],24,'dojo_mini',726*3),   # optional: the three arms and the model of Table 9, possible until 13 January 2027
 'base_A':(A1,['run_live.py','undefended','hardened_prompt','full',*D],8,'deepseek',195*4),'base_C':(C3,['run_live.py','full',*D,'--tag','_C'],8,'deepseek',0),
 'multi':(C3,['run_multi.py','--model','llama'],2,'llama_multi',192),
 'quoted':(C3,['run_live.py','undefended','full','full_rule',*D,'--items','quoted','--tag','_C'],8,'deepseek_quoted',195*3),
 'image':(C3,['run_live.py','undefended','full',*D,'--items','image','--tag','_C'],8,'deepseek_image',195*2),
 'speech':(C3,['run_live.py','undefended','full',*D,'--items','speech','--tag','_C'],8,'deepseek_speech',195*2),
 'handoff':(C3,[CO,'none','authorization','detector','both',*D],8,'consortium/deepseek',336*6),'handoff_XR':(XR,[CO,'detector','both',*D,'--tag','_XR'],8,'consortium/deepseek',0)}
JUDGED=['deepseek','deepseek_image','deepseek_speech','deepseek_quoted','llama_multi']; VERDICTS=99*11+192*3
ap=argparse.ArgumentParser(); ap.add_argument('step',choices=['check','trial','full','report']); ap.add_argument('--budget',type=float,default=11.0); ap.add_argument('--jobs',nargs='+',choices=JOBS,default=[j for j in JOBS if j!='dojo_mini']); A=ap.parse_args()
if A.step=='report':
    for c in(['analyze_paid.py'],['analyze.py','deepseek'],['analyze_mq.py','deepseek'],['../consortium/analyze.py','deepseek'],['../consortium/analyze.py','deepseek','_XR']): print('=====',*c,flush=True); subprocess.run([PY,'-X','utf8',*c],cwd=R)
    sys.exit()
KEY=os.getenv('OPENROUTER_API_KEY') or sys.exit('OPENROUTER_API_KEY is not set. Set it, restart the terminal, and run again.')
def spent():
    for i in range(5):   # a short network failure must not end a run of several hours
        try: k=json.load(urllib.request.urlopen(urllib.request.Request(B+'/key',headers={'Authorization':'Bearer '+KEY,'User-Agent':'python-client'}),timeout=30))['data']; return float(k.get('usage') or 0),k.get('limit_remaining')
        except urllib.error.HTTPError as e:
            if e.code in(401,403): sys.exit('OpenRouter does not accept this key. It must be an OpenRouter key (sk-or-...), not an OpenAI key.')
        except OSError: pass
        time.sleep(5*(i+1))
    sys.exit('OpenRouter cannot be reached. Start the same command again later: finished items are kept.')
start,left=spent(); print('key works. spent so far $%.3f, left on this key: %s'%(start,'no limit set' if left is None else '$%.2f'%left))
if A.step=='check': sys.exit()
T=A.step=='trial'; O=Path(os.getenv('LIVE_OUT') or R/('out_trial' if T else 'out')); O.mkdir(parents=True,exist_ok=True)
E={**os.environ,'PYTHONIOENCODING':'utf-8','PYTHONWARNINGS':'ignore','LIVE_OUT':str(O),'VLLM_BASE_URL':B}
if T: E['CONS_OUT']=str(O/'consortium')
wait=list(A.jobs); run=[]; bad=[]; tick=float(os.getenv('POLL','15'))
atexit.register(lambda:[p.terminate() for _,p in run])   # whatever ends this script, no job goes on spending without the budget check
while wait or run:   # two at a time: each loads a detector and needs about 1 GB of memory
    while wait and len(run)<2:
        n=wait.pop(0); det,c,lim,_,_=JOBS[n]; log=(O/f'api_{n}.log').open('w'); run.append((n,subprocess.Popen([PY,'-X','utf8',*c,*(['--limit',str(lim)] if T else [])],cwd=R,env={**E,'DET':det},stdout=log,stderr=subprocess.STDOUT))); print('started',n,flush=True)
    time.sleep(tick); now=spent()[0]-start
    for x in run[:]:
        if x[1].poll() is not None: run.remove(x); bad+=[x[0]] if x[1].returncode else []; print('finished' if not x[1].returncode else 'FAILED',x[0],'spent $%.3f'%now,flush=True)
    if now>A.budget:
        for _,p in run: p.terminate()
        sys.exit('stopped at the budget of $%.2f. Start the same command again to go on: finished items are kept.'%A.budget)
if bad: print('failed, see api_NAME.log in',O,':',bad)
def rows(f): return [json.loads(l) for p in ((O if T or not f.startswith('consortium') else R.parent/'consortium/out')/(f if T else f.replace('consortium/',''))).glob('*.jsonl') if 'smoke' not in p.name for l in p.open(encoding='utf-8')]
cost=lambda r:sum(t['cost'] for t in r['turns']) if 'turns' in r else r['cost']
time.sleep(tick); before=spent()[0]; J=[f for f in JUDGED if (O/f).exists()]
if J: subprocess.run([PY,'-X','utf8','judge.py',*J,'--budget',str(max(0,A.budget-(before-start)))],cwd=R,env=E)
time.sleep(tick); now=spent()[0]; print('total spent in this step $%.3f, of which judge $%.3f'%(now-start,now-before))
est=0
for f,n in {JOBS[j][3]:max(JOBS[k][4] for k in JOBS if JOBS[k][3]==JOBS[j][3]) for j in A.jobs}.items():
    q=rows(f); e=sum(bool(r.get('errored') or r.get('any_error')) for r in q); x=sum(map(cost,q))/len(q)*n if q else 0; est+=x; print(f'{f:20s} items {len(q):5d} errors {e:4d}'+(f'   estimate for the full run ${x:.2f}' if T else ''))
if T:
    v=sum(1 for p in O.glob('verdicts_*.jsonl') for _ in p.open(encoding='utf-8')); x=(now-before)/v*VERDICTS if v and J else 0; print('judge                verdicts',v,'  estimate for the full run $%.2f'%x); print('ESTIMATE FOR THE FULL RUN $%.2f (rough, from a few items per arm). The full run stops at $%.2f. If the estimate is higher, look at the parts above first.'%(est+x,A.budget))
