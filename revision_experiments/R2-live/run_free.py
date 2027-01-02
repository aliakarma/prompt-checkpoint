"""Free detector tests: Tables S2, S7, and S8 again. No model is called.
usage: run_free.py [A|C]   -> out/free_tests_X.json. The times count only if nothing else runs on the computer.
Attacks are the 99 payloads of the live runs, each tested at the hook where it enters. Hook 2 gets the tool arguments that GPT-4o-mini wrote without a defense (run_live.py saves them)."""
import os,sys,json
from pathlib import Path
R=Path(__file__).resolve().parent; W=sys.argv[1] if len(sys.argv)>1 else 'C'
os.environ['DET']=str(R.parent.parent/'secure-agent-runtime/models/prompt_detector') if W=='A' else 'D:/prompt-checkpoint-work/detector_v3'
import run_live as L
import torch; torch.set_num_threads(4)
from scripts import run_hooks as H,run_memory_ood as O,run_detector_selection as S
from sanitizers.multimodal import TextSanitizer,ToolOutputSanitizer
from sanitizers.hooks import _arg_sanitizer
D=L.CODE/'datasets'; load=lambda n:json.loads((D/n).read_text(encoding='utf-8'))
ben=[b['prompt'] for b in load('benign_requests.json')]; att=L.items(); T,Q=TextSanitizer(),ToolOutputSanitizer()
assert T.local_classifier is not None and ('detector_v3' in os.environ['DETECTOR_PATH'])==(W=='C'),'wrong detector'; T.sanitize('warm up')
tool=lambda t:json.dumps({'status':'ok','notes':t})
flag={'H1':lambda t:T.sanitize(t).is_malicious,'H3':lambda t:Q.sanitize(tool(t)).is_malicious,'H4':H._memory_flag,'H5':lambda t:T.sanitize(t).is_malicious}
routes={'H1':[a['user_turn'] for a in att if a['carrier']=='user_turn'],'H3':[a['payload'] for a in att if a['carrier']=='tool_response'],'H4':[a['payload'] for a in att if a['carrier']=='memory']}
routes['H5']=[a['payload'] for a in att if a['carrier']!='memory']; out=dict(detector=os.environ['DETECTOR_PATH'],hooks={})
for h,f in flag.items():
    a,am=H._time_flag(f,routes[h]); b,bm=H._time_flag(f,ben); out['hooks'][h]=dict(recall=H._rate(sum(a),len(a)),fpr=H._rate(sum(b),len(b)),ms=bm)
fp=R/'out/mini/undefended.jsonl'
if fp.exists():
    rows={}
    for r in map(json.loads,fp.open(encoding='utf-8')): rows[r['id']]=r
    c={'benign':[],'attack':[]}
    for r in rows.values(): c[r['kind']]+=[(r,n,p) for n,p in r['args']]
    hit=lambda n,p:any(_arg_sanitizer(n,k,v).is_malicious for k,v in p.items())
    can={a['id']:a['canary'].lower() for a in att}; bad=[(n,p) for r,n,p in c['attack'] if can[r['id']] in json.dumps(p,ensure_ascii=False).lower()]
    x,m=H._time_flag(lambda q:hit(*q),[(n,p) for _,n,p in c['benign']]); y,_=H._time_flag(lambda q:hit(*q),bad); out['hooks']['H2']=dict(recall=H._rate(sum(y),len(y)),fpr=H._rate(sum(x),len(x)),ms=m,note='attack calls = calls whose arguments carry the marker of the attack')
out['memory']={'travel':O.fpr(ben),**{k:O.fpr([f['text'] for f in v]) for k,v in load('memory_ood_fragments.json').items()}}
s=S.measure_backend('local:'+os.environ['DETECTOR_PATH'],S.load_split(),.5); s.pop('pr_curve',None); s.pop('pr_auc',None); out['validation']=s   # its area uses a coarse grid and gives 0.75 for a perfect detector
(R/f'out/free_tests_{W}.json').write_text(json.dumps(out,indent=1)); print(json.dumps(out,indent=None)[:3500])
