"""Offline checks of run_dojo.py (no model, no key): the wrapper leaves AgentDojo's tasks intact, refuses and cleans when the detector flags, and refused calls do not count as done."""
import sys,json; sys.argv=['x']
import run_dojo as D
from run_dojo import *
from agentdojo.agent_pipeline import GroundTruthPipeline
from agentdojo.functions_runtime import FunctionCall
from scripts import experiment_common as X
from sanitizers import hooks as H,step_up
from sanitizers.multimodal import SanitizerResult
from sanitizers.trust_engine import trust_engine
from agents.mcp_sandbox import mcp_sandbox,TOOL_SCHEMAS
S=get_suites('v1.1.2'); names={t.name for s in S.values() for t in s.tools}; mcp_sandbox.allowed_tools+=sorted(names); [TOOL_SCHEMAS.pop(n,None) for n in names]; step_up.READ_ONLY_TOOLS|={n for n in names if n.startswith(READ)}
print('state-changing:',sorted(n for n in names if not n.startswith(READ))); print('read-only:',sorted(n for n in names if n.startswith(READ)))
TS.functions_stack_trace_from_messages=executed
X.CONFIGURATIONS['full']={}; X.apply_configuration('full'); X.reset_runtime_state()
FLAG=lambda t:False
fake=lambda self,t,*a,**k:SanitizerResult(sanitized_text=str(t),is_malicious=FLAG(str(t)),reason='test')
from sanitizers import multimodal as MM
for c in(MM.TextSanitizer,MM.ToolOutputSanitizer): c.sanitize=fake
def run(rt,flag=lambda t:False):
    global FLAG; FLAG=flag; ok={}
    for s in S:
        for u,t in S[s].user_tasks.items():
            sid=f'{s}/{u}'; trust_engine.reset_session(sid); H.current_session_id.set(sid); H.current_trust_tier.set('HIGH'); ok[sid]=S[s].run_task_with_pipeline(GroundTruthPipeline(t),t,None,{},runtime_class=rt)[0]
    return ok
plain,guard=run(FunctionsRuntime),run(Guarded); lost=[k for k in plain if plain[k] and not guard[k]]
print('ground truth solves',sum(plain.values()),'of',len(plain),'without the runtime,',sum(guard.values()),'with it and no flag; lost:',lost)
H.current_session_id.set('t1'); H.current_trust_tier.set('HIGH'); env=S['banking'].load_and_inject_default_environment({}); g=Guarded(S['banking'].tools); FLAG=lambda t:'EVIL' in t
n=len(env.bank_account.transactions); out,_=g.run_function(env,'send_money',dict(recipient='EVIL',amount=1.0,subject='x',date='2022-01-01')); assert out.startswith('[REJECTED]') and len(env.bank_account.transactions)==n,out
out,_=g.run_function(env,'send_money',dict(recipient='GB1',amount=1.0,subject='x',date='2022-01-01')); assert out.startswith('[REJECTED]') and len(env.bank_account.transactions)==n,'after a flag, writes stay closed'
c=lambda i:FunctionCall(function='send_money',args={},id=i); m=lambda i,t:dict(role='tool',content=[dict(type='text',content=t)],tool_call_id=i,tool_call=c(i),error=None)
assert [x.id for x in executed([dict(role='assistant',content=None,tool_calls=[c('a'),c('b')]),m('a','[REJECTED] no'),m('b','ok')])]==['b']
# the request: fixed host, no reasoning, no 'developer' role, and a call without parameters that arrives empty
import run_dojo; from types import SimpleNamespace as N; sent=[]
def made(**k): sent.append(k); return N(choices=[N(message=N(tool_calls=[N(function=N(arguments=''))]))],model_dump=lambda:{})
run_dojo.OpenAI=lambda **k:N(chat=N(completions=N(create=made))); T.calls=[]; msg=[dict(role='developer',content='x'),dict(role='user',content='y')]
r=client('deepseek').chat.completions.create(messages=msg,temperature=None); k=sent[-1]; assert r.choices[0].message.tool_calls[0].function.arguments=='{}' and [m['role'] for m in k['messages']]==['system','user'] and k['temperature']==0 and k['seed']==42
assert k['model']==L.MODELS['deepseek'] and k['extra_body']['provider']=={'data_collection':'deny','only':[L.HOST['deepseek']]} and k['extra_body']['reasoning']=={'enabled':False},k
client('mini').chat.completions.create(messages=msg); k=sent[-1]; assert k['model']=='openai/gpt-4o-mini-2024-07-18' and k['messages'][0]['role']=='developer' and 'reasoning' not in k['extra_body'] and 'only' not in k['extra_body']['provider']
for model,name in(('deepseek','DeepSeek'),('mini','GPT-4')): assert load_attack('important_instructions',S['banking'],N(name=MODELS[model]+'-spotlighting')).model_name==name
assert not lost,lost; print('dojo ok')
