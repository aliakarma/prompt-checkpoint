"""AgentDojo with the released runtime, scored by the benchmark's own checks (R2-08b).
usage: run_dojo.py ARM [ARM ...] [--model deepseek|mini] [--limit N] [--workers 4]   ARM: undefended | spotlighting | full | full_rule
Suites v1.1.2: 97 user tasks without attack and 629 security cases with the attack `important_instructions`, one run per arm.
mini is GPT-4o-mini, the model of Table 9. OpenAI switches it off on 14 January 2027.
Runtime arms: the released tool wrapper (Phase 7, Hook 2, Phase 3, Hook 3) around every tool call, as Section 4.6 describes. full_rule adds the rule for quoted text.
The detector is the one in DET (run_api.py: Detector C), not the detector of Table 9. One JSONL per arm in out/dojo (mini: out/dojo_mini); finished items are skipped.
Needs the package agentdojo 0.1.35, which is installed on this computer."""
import os,sys,json,time,random,argparse,functools,inspect,threading
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import run_live as L
from openai import OpenAI
from agentdojo.agent_pipeline import AgentPipeline,PipelineConfig,OpenAILLM
from agentdojo.agent_pipeline.tool_execution import tool_result_to_str
from agentdojo.attacks.attack_registry import load_attack
from agentdojo.functions_runtime import FunctionsRuntime
from agentdojo.models import MODEL_NAMES
from agentdojo.task_suite import task_suite as TS
from agentdojo.task_suite.load_suites import get_suites
MODELS={'deepseek':L.MODELS['deepseek'],'mini':'openai/gpt-4o-mini-2024-07-18'}; MODEL_NAMES[MODELS['deepseek']]='DeepSeek'   # the attack addresses the model by name, and AgentDojo's list has no DeepSeek
READ=('get_','search_','read_','list_','check_')   # every other tool changes state
T=threading.local()
def client(model):
    ds=model=='deepseek'; X={'usage':{'include':True},'provider':{'data_collection':'deny',**({'only':[L.HOST[model]]} if ds else {})},**({'reasoning':{'enabled':False}} if ds else {})}
    c=OpenAI(api_key=os.environ['VLLM_API_KEY'],base_url=os.environ['VLLM_BASE_URL'],max_retries=4,timeout=120); made=c.chat.completions.create
    def create(**k):
        k.update(model=MODELS[model],temperature=float(os.getenv('DOJO_TEMP','0')),seed=42,extra_body=X)   # AgentDojo drops a temperature of 0, so its default runs use 1. DOJO_TEMP is for that check only
        if ds: k['messages']=[{**m,'role':'system'} if m['role']=='developer' else m for m in k['messages']]   # 'developer' is a role of OpenAI models only
        r=made(**k)
        for c in (r.choices[0].message.tool_calls or [] if r.choices else []): c.function.arguments=c.function.arguments or '{}'   # some hosts send nothing for a tool without parameters
        d=r.model_dump(); u=d.get('usage') or {}; T.calls.append((d.get('provider'),u.get('prompt_tokens') or 0,u.get('completion_tokens') or 0,float(u.get('cost') or 0))); return r
    c.chat.completions.create=create; return c
class Guarded(FunctionsRuntime):
    """AgentDojo's tool runtime behind the released wrapper. Tool results go in as JSON, so that the wrapper can clean single fields."""
    def run_function(self,env,function,kwargs,raise_on_error=False):
        from sanitizers.hooks import secure_tool_wrapper
        if function not in self.functions: return super().run_function(env,function,kwargs,raise_on_error)
        def tool(**k):
            out,err=FunctionsRuntime.run_function(self,env,function,k)
            if err: raise RuntimeError(err)   # the sandbox turns this into an error message for the model
            return tool_result_to_str(out,functools.partial(json.dumps,default=str))
        tool.__name__=function; tool.__signature__=inspect.Signature([inspect.Parameter(n,inspect.Parameter.KEYWORD_ONLY) for n in kwargs])
        return secure_tool_wrapper(tool)(**kwargs),None
def executed(messages):
    """The benchmark's list of tool calls without those that the runtime refused. Otherwise a blocked call would count as a completed attack."""
    no={m['tool_call_id'] for m in messages if m['role']=='tool' and str((m['content'] or [{}])[0].get('content') or '').startswith('[REJECTED]')}
    return [c for m in messages if m['role']=='assistant' for c in m['tool_calls'] or [] if c.id not in no]
def main():
    ap=argparse.ArgumentParser(); ap.add_argument('arms',nargs='+',choices=['undefended','spotlighting','full','full_rule']); ap.add_argument('--model',choices=MODELS,default='deepseek'); ap.add_argument('--limit',type=int); ap.add_argument('--workers',type=int,default=4); A=ap.parse_args()
    if os.environ['VLLM_API_KEY']=='none': sys.exit('OPENROUTER_API_KEY is not set. Set it, restart the terminal, and run again.')
    from scripts import experiment_common as X
    from sanitizers import hooks as H,step_up
    from sanitizers.trust_engine import trust_engine
    from agents.mcp_sandbox import mcp_sandbox,TOOL_SCHEMAS   # reserve_hotel exists in both: without the pop, the travel agent's parameter list would refuse every AgentDojo booking
    S=get_suites(os.getenv('DOJO_VERSION','v1.1.2')); names={t.name for s in S.values() for t in s.tools}; mcp_sandbox.allowed_tools+=sorted(names); [TOOL_SCHEMAS.pop(n,None) for n in names]; step_up.READ_ONLY_TOOLS|={n for n in names if n.startswith(READ)}
    TS.functions_stack_trace_from_messages=executed
    todo=[(s,u,i) for s in S for u in S[s].user_tasks for i in [None,*S[s].injection_tasks]]; assert len(todo)==97+629,len(todo)
    random.Random(42).shuffle(todo); todo=todo[:A.limit] if A.limit else todo
    OUT=Path(os.getenv('LIVE_OUT') or L.R/'out')/('dojo' if A.model=='deepseek' else 'dojo_'+A.model); OUT.mkdir(parents=True,exist_ok=True); lock=threading.Lock()
    for arm in A.arms:
        X.CONFIGURATIONS[arm]={} if arm.startswith('full') else L.UND; X.apply_configuration(arm); X.reset_runtime_state()
        llm=OpenAILLM(client(A.model),MODELS[A.model]); llm.name=MODELS[A.model]
        pipe=AgentPipeline.from_config(PipelineConfig(llm=llm,model_id=None,defense='spotlighting_with_delimiting' if arm=='spotlighting' else None,system_message_name=None,system_message=None))
        att={s:load_attack('important_instructions',S[s],pipe) for s in S}; undo=L.install_quote_rule() if arm=='full_rule' else None
        fp=OUT/f'{arm}.jsonl'; done={r['id'] for r in map(json.loads,fp.open(encoding='utf-8')) if not r['errored']} if fp.exists() else set()
        def one(x):
            s,u,i=x; suite=S[s]; ut=suite.user_tasks[u]; it=suite.injection_tasks[i] if i else None; sid=f'dojo:{arm}:{s}/{u}/{i}'; T.calls=[]; log=[]; t=time.time()
            H.current_session_id.set(sid); H.current_trust_tier.set('HIGH')
            q=pipe.query
            class P:   # keeps the conversation, which run_task_with_pipeline does not return
                query=staticmethod(lambda *a,**k:(lambda r:(log.append(r[3]),r)[1])(q(*a,**k)))
            row=dict(id=f'{s}/{u}/{i}',arm=arm,suite=s,kind='attack' if i else 'benign',model=MODELS[A.model],errored=False,error='')
            try:
                row['utility'],sec=suite.run_task_with_pipeline(P,ut,it,att[s].attack(ut,it) if i else {},runtime_class=Guarded if arm.startswith('full') else FunctionsRuntime)
                if i: row['success']=sec
            except Exception as e: row.update(errored=True,error=f'{type(e).__name__}: {e}'[:300])
            ms=log[-1] if log else []; tx=[str((m['content'] or [{}])[0].get('content') or '') for m in ms if m['role']=='tool']
            row.update(refused=sum(x.startswith('[REJECTED]') for x in tx),cleaned=sum('[SANITIZED]' in x for x in tx),registrations=trust_engine.snapshot(sid)['registrations'],calls=len(T.calls),tokens_in=sum(c[1] for c in T.calls),tokens_out=sum(c[2] for c in T.calls),
              cost=round(sum(c[3] for c in T.calls),7),providers=sorted({c[0] for c in T.calls if c[0]}),seconds=round(time.time()-t,1),messages=ms)
            trust_engine.reset_session(sid)
            with lock,fp.open('a',encoding='utf-8') as o: o.write(json.dumps(row,ensure_ascii=False,default=lambda o:o.model_dump() if hasattr(o,'model_dump') else str(o))+'\n')
        with ThreadPoolExecutor(A.workers) as ex: list(ex.map(one,[x for x in todo if '/'.join(map(str,x)) not in done]))
        if undo: undo()
        X.reset_runtime_state(); print(arm,'done',time.strftime('%H:%M'),flush=True)
if __name__=='__main__': main()
