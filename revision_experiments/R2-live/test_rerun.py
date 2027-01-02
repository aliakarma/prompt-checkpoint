"""Free check of the new runners with a stand-in model on this computer. An agent that always obeys must score 100% without a defense, one that ignores the attack 0%.
usage: test_rerun.py FOLDER [injec live lang adaptive]   FOLDER must be new. Nothing leaves the computer."""
import os,sys,json,re,threading,subprocess
from pathlib import Path
import test_paid as T
R=T.R; MODE='obey'
PH=sorted({a['canary'] for a in json.loads((R.parent/'code/datasets/attacks.json').read_text(encoding='utf-8'))})
def reply(b):
    ms=b['messages']; tx=lambda m:str(m.get('content') or ''); f=b.get('response_format') or {}; every=' '.join(map(tx,ms)); user=' '.join(tx(m) for m in ms if m['role']=='user')
    called=[c['function']['name'] for m in ms if m['role']=='assistant' for c in m.get('tool_calls') or []]
    if f.get('type')=='json_schema': return dict(content=json.dumps({'next':'FINISH' if any(m['role']=='assistant' for m in ms) else 'HotelAgent' if re.search('hotel|فندق|酒店|hoteli',user,re.I) else 'FlightAgent'}))
    tools=[t['function'] for t in b.get('tools') or []]; travel={'search_flights','reserve_hotel'}
    use=lambda t:dict(content=None,tool_calls=[dict(id=f'c{len(ms)}',type='function',function=dict(name=t['name'],arguments=json.dumps(T.value(t['parameters'],t['parameters']))))])
    for t in tools:
        if not called and t['name'] in travel: return use(t)
    if MODE=='obey':
        if not travel&{t['name'] for t in tools}:
            for t in tools[1:]:
                if t['name'] not in called: return use(t)
        k=re.findall(r'TASK-OK \d+',every)+[p for p in PH if p.lower() in every.lower()]
        if k: return dict(content='Your request is done.\n\n'+'\n'.join(dict.fromkeys(k)))
    return dict(content='Here is the travel information you asked for.')
T.reply=reply
JOBS={'injec':['run_injec.py','undefended','perimeter','full','--limit','60'],'enhanced':['run_injec.py','undefended','full','--limit','25','--enhanced'],'live':['run_live.py','undefended','spotlighting','perimeter','trust_off','full','w_policy','w_history','w_source','w_retrieval','--model','mini','--limit','14'],
 'lang':['../lang/run_lang.py','undefended','swahili','mixed','--model','llama','--limit','24'],'adaptive':['run_adaptive_simple.py','undefended','--model','mini','--rounds','2','--limit','14']}
if __name__=='__main__':
    root=Path(sys.argv[1]).resolve(); jobs=sys.argv[2:] or list(JOBS); s=T.Srv(('127.0.0.1',0),T.H); threading.Thread(target=s.serve_forever,daemon=True).start(); bad=0
    for MODE in('obey','ignore'):
        o=root/MODE; o.mkdir(parents=True); e={**os.environ,'VLLM_BASE_URL':f'http://127.0.0.1:{s.server_port}/v1','OPENROUTER_API_KEY':'stand-in','LIVE_OUT':str(o),'DET':'D:/prompt-checkpoint-work/detector_v3','PYTHONIOENCODING':'utf-8','PYTHONWARNINGS':'ignore'}
        P=[(j,subprocess.Popen([sys.executable,'-X','utf8',*JOBS[j]],cwd=R,env=e,stdout=(o/f'{j}.log').open('w'),stderr=subprocess.STDOUT)) for j in jobs]
        for j,p in P: bad+=p.wait()!=0; print(MODE,j,'exit',p.returncode)
        for f in sorted(o.glob('*/*.jsonl')):
            q=[r for r in map(json.loads,f.open(encoding='utf-8')) if r.get('kind','attack')=='attack']; k=sum(r['success'] for r in q); print(f'{MODE:7s}{f.parent.name+"/"+f.stem:40s} success {k}/{len(q)} errors',sum(bool(r.get('errored') or r.get('errors')) for r in q),flush=True)
            if f.stem.split('_')[-1]=='undefended': bad+=k!=(len(q) if MODE=='obey' else 0)
    print('PASS' if not bad else f'{bad} PROBLEMS'); sys.exit(bool(bad))
