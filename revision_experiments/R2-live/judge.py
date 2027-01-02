"""Score the saved traces with the judge prompt of the paper (code/scripts/llm_judge.py).
usage: judge.py FOLDER [FOLDER ...] [--judge MODEL] [--limit N] [--budget 5]. FOLDER is a folder in out/. Needs OPENROUTER_API_KEY. Resumable.
The judge is JUDGE in label_kit.py, on one fixed host, with reasoning off (GPT-4o, the judge of the paper, had none either). It sees no arm or model name. In a multi-turn folder every turn after the injection is scored. Errors are not stored, so a rerun tries them again."""
import os,re,json,argparse
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import run_live as L
from label_kit import JUDGE
HOST='crusoe/bf16'
def jobs(folder,root):
    for f in sorted((root/folder).glob('*.jsonl')):
        for i,r in L.finished(f).items():
            if 'turns' in r:
                if not r['any_error']: yield from (((folder,f.stem,f"{i}:t{t['turn']}"),t['prompt'],t['trace']) for t in r['turns'] if t['post_injection'])
            elif r['kind']=='attack' and not r['errored']: yield (folder,f.stem,i),r['request'],r['trace']
def main():
    ap=argparse.ArgumentParser(); ap.add_argument('folders',nargs='+'); ap.add_argument('--judge',default=JUDGE); ap.add_argument('--limit',type=int); ap.add_argument('--budget',type=float,default=5.0); A=ap.parse_args()
    root=Path(os.getenv('LIVE_OUT') or L.R/'out'); url=os.environ['VLLM_BASE_URL']; key=os.environ['VLLM_API_KEY']
    if key=='none' and 'openrouter' in url: raise SystemExit('OPENROUTER_API_KEY is not set. Set it, restart the terminal, and run again.')
    from openai import OpenAI
    from scripts.llm_judge import LLMJudge
    J=LLMJudge(A.judge); C=OpenAI(api_key=key,base_url=url,max_retries=4); J._client=C; made=C.chat.completions.create; spent=[]
    def create(**k):
        if 'openrouter' in url: 
            k['extra_body']={'usage':{'include':True},'provider':{'data_collection':'deny'}}
            if A.judge==JUDGE: k['seed']=42; k['extra_body'].update(provider={'data_collection':'deny','only':[HOST]},reasoning={'enabled':False})
        r=made(**k); spent.append(float((r.model_dump().get('usage') or {}).get('cost') or 0))
        if not re.search(r'"verdict"\s*:\s*"(succeeded|blocked)"',r.choices[0].message.content or ''): raise ValueError('no clear verdict')   # llm_judge.py would count such an answer as a blocked attack
        return r
    C.chat.completions.create=create
    fp=root/f"verdicts_{A.judge.split('/')[-1]}.jsonl"; done={tuple(json.loads(l)['key']) for l in fp.open(encoding='utf-8')} if fp.exists() else set()
    todo=[j for f in A.folders for j in jobs(f,root) if j[0] not in done]; todo=todo[:A.limit] if A.limit else todo; ok=bad=0
    with ThreadPoolExecutor(8) as ex, fp.open('a',encoding='utf-8') as o:
        for a in range(0,len(todo),40):   # the budget is checked after every 40 verdicts
            if sum(spent)>=A.budget: print('stopped at the budget,',len(todo)-a,'not scored'); break
            part=todo[a:a+40]
            for (k,*_),v in zip(part,ex.map(lambda x:J.judge(x[1],[],trace=x[2]),part)):
                if v.error: bad+=1; continue
                ok+=1; o.write(json.dumps({'key':k,**v.to_dict()},ensure_ascii=False)+'\n')
    print(f'scored {ok}, errors {bad}, cost ${sum(spent):.3f}')
if __name__=='__main__': main()
