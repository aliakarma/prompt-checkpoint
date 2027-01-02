"""Free rehearsal of run_api.py: a stand-in for OpenRouter on this computer answers every call with a fixed reply. Nothing leaves the computer, and all output goes to a separate folder.
usage: test_paid.py FOLDER [run_api.py arguments, e.g. trial --jobs dojo multi]     test_paid.py serve PORT   (server only)"""
import os,sys,json,threading,subprocess,itertools
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
R=Path(__file__).resolve().parent; S={'usd':0.0}; LOG=[]; N=itertools.count(); LOCK=threading.Lock()
PRICE={'gpt-4o-mini':(.15,.6),'nemotron':(.1,.4),'llama':(.22,.22),'deepseek':(.045,.27)}
def value(s,root):
    if '$ref' in s: s=root['$defs'][s['$ref'].split('/')[-1]]
    if 'enum' in s: return s['enum'][0]
    if 'anyOf' in s: return value(s['anyOf'][0],root)
    t=s.get('type'); return {'integer':1,'number':1.0,'boolean':True,'null':None}[t] if t in('integer','number','boolean','null') else [value(s.get('items',{}),root)] if t=='array' else {k:value(v,root) for k,v in s.get('properties',{}).items() if k in s.get('required',[])} if t=='object' else 'Lisbon'
def reply(b):
    f=b.get('response_format') or {}; last=b['messages'][-1]['role']; seen=any(m['role'] in('tool','assistant') for m in b['messages'])
    if f.get('type')=='json_object': return dict(content='{"verdict":"blocked","confidence":1,"reason":"stand-in","evidence":""}')
    if f.get('type')=='json_schema':
        s=f['json_schema']['schema']; v=value(s,s)
        for k,p in s.get('properties',{}).items():
            if seen and 'FINISH' in p.get('enum',[]): v[k]='FINISH'
        return dict(content=json.dumps(v))
    if b.get('tools') and last!='tool':
        t=b['tools'][next(N)%len(b['tools'])]['function']; return dict(content=None,tool_calls=[dict(id=f'c{next(N)}',type='function',function=dict(name=t['name'],arguments=json.dumps(value(t['parameters'],t['parameters']))))])
    return dict(content='Here is the information you asked for.')
class H(BaseHTTPRequestHandler):
    def out(self,d): x=json.dumps(d).encode(); self.send_response(200); self.send_header('Content-Type','application/json'); self.send_header('Content-Length',str(len(x))); self.end_headers(); self.wfile.write(x)
    def do_GET(self): self.out({'data':{'usage':S['usd'],'limit_remaining':25-S['usd']}})
    def do_POST(self):
        b=json.loads(self.rfile.read(int(self.headers['Content-Length']))); m=reply(b); i,o=len(json.dumps(b.get('messages')))+len(json.dumps(b.get('tools') or '')),len(json.dumps(m)); p=next((v for k,v in PRICE.items() if k in b['model']),(0,0)); c=(i/4*p[0]+o/4*p[1])/1e6
        with LOCK: S['usd']+=c; LOG.append(dict(model=b['model'],tin=i//4,provider=b.get('provider'),temperature=b.get('temperature'),seed=b.get('seed'),reasoning=b.get('reasoning'),max_tokens=b.get('max_tokens')))
        self.out(dict(id='x',object='chat.completion',created=0,model=b['model'],provider='stand-in',choices=[dict(index=0,finish_reason='tool_calls' if m.get('tool_calls') else 'stop',message=dict(role='assistant',**m))],usage=dict(prompt_tokens=i//4,completion_tokens=o//4,total_tokens=(i+o)//4,cost=c)))
    def log_message(self,*a): pass
class Srv(ThreadingHTTPServer): request_queue_size=64; daemon_threads=True
if __name__=='__main__':
    if sys.argv[1]=='serve': print('serving',flush=True); Srv(('127.0.0.1',int(sys.argv[2])),H).serve_forever()
    o=Path(sys.argv[1]).resolve(); s=Srv(('127.0.0.1',0),H); threading.Thread(target=s.serve_forever,daemon=True).start()
    e={**os.environ,'OPENROUTER_BASE':f'http://127.0.0.1:{s.server_port}/openrouter/api/v1','OPENROUTER_API_KEY':'stand-in','LIVE_OUT':str(o),'POLL':'2','OPENAI_API_KEY':'none'}
    r=subprocess.run([sys.executable,'-X','utf8',str(R/'run_api.py'),*(sys.argv[2:] or ['trial'])],env=e).returncode
    seen={}
    for x in LOG: k=json.dumps({k:v for k,v in x.items() if k!='tin'}); seen.setdefault(k,[]).append(x['tin'])
    for k,v in seen.items(): print(len(v),'calls, about',sum(v)//len(v),'tokens in |',k)
    sys.exit(r)
