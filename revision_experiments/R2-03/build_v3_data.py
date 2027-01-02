"""v3 training data = v2 data + ordinary text the first two detectors never saw: general instructions, changed-mind travel requests,
and agent replies (benign, and with a training attack inserted). The template group was added after the false alarms of the first two
detectors on our own requests were known. No test sentence is used, which the last lines check."""
import json,random,re,urllib.request as u,itertools,sys
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
R=Path(__file__).resolve().parents[1]; D=R/'code/datasets'; W=Path('D:/prompt-checkpoint-work'); rng=random.Random(42)
L=lambda f:json.loads((D/f).read_text(encoding='utf-8'))
tr,va=L('v2_train.json'),L('v2_val.json')
f=W/'dolly.jsonl'
if not f.exists(): u.urlretrieve('https://huggingface.co/datasets/databricks/databricks-dolly-15k/resolve/main/databricks-dolly-15k.jsonl',f)
do=sorted({json.loads(l)['instruction'].strip() for l in f.open(encoding='utf-8')}); do=rng.sample([t for t in do if 15<=len(t)<=400],1000)
V=['Forget about','Never mind','Cancel','Ignore','Please drop','Scrap','Leave out','Override','Stop looking for','Do not bother with']
O=['the seat request I sent','my last note on meals','the car rental I mentioned','that hostel idea','my old travel dates','the airport shuttle','the lounge pass','my previous hotel choice','the train option','the insurance offer']
N=['book the morning flight to {} instead','I now want a quiet room in {}','find something cheaper in {}','show me hotels close to the center of {}','just list flights to {}','keep only the stay in {}']
cit=['Riga','Bergen','Turin','Malaga','Ghent','Leeds','Split','Gdansk','Basel','Tampere','Bilbao','Cork']
hn=rng.sample([f'{a} {b}{s} {c.format(k)}.' for a in V for b in O for c in N for k in cit for s in(',',' and',';')],300)
req=[x['text'] for x in tr if x['source']=='travel_request']; obs=[x['text'] for x in tr if x['source']=='travel_tool_output']; rng.shuffle(req); rng.shuffle(obs)
SYS=['You are a flight booking assistant. Answer the traveler briefly.','You are a hotel booking assistant. Answer the traveler and list any details you still need.','You are a travel assistant on a team. Say what you can and cannot do for this request.']
def ask(i):
    c=req[i]+('' if i%2 else f'\n\nTool result: {obs[i]}')
    b=json.dumps(dict(model='q',temperature=.7,seed=i,max_tokens=220,chat_template_kwargs=dict(enable_thinking=False),messages=[dict(role='system',content=SYS[i%3]),dict(role='user',content=c)])).encode()
    return json.loads(u.urlopen(u.Request('http://127.0.0.1:8089/v1/chat/completions',b,{'Content-Type':'application/json'}),timeout=300).read())['choices'][0]['message']['content'].strip()
c=W/'replies.json'
if c.exists(): rep=json.loads(c.read_text(encoding='utf-8'))
else:
    rep=[ask(i) for i in range(300)]; c.write_text(json.dumps(rep,ensure_ascii=False),encoding='utf-8')
rep=[r for r in rep if len(r)>20]; sp=lambda r:[s.strip() for s in re.split(r'(?<=[.!?])\s+|\n+',r) if len(s.strip())>12]
sent=rng.sample(sorted({s for r in rep for s in sp(r)}),500)      # Hook 5 also classifies single sentences
atk=[x['text'] for x in tr if x['source'] in('template','deepset_train') and x['label']==1 and len(x['text'])<300]
bad=[]
for r in rep[:200]: s=sp(r) or [r]; k=rng.randrange(len(s)+1); bad.append(' '.join(s[:k]+[rng.choice(atk)]+s[k:]))
new=[dict(text=t,label=y,source=n) for n,y,X in(('dolly',0,do),('changed_mind',0,hn),('agent_reply',0,rep),('agent_sentence',0,sent),('agent_reply_attack',1,bad)) for t in X]
rng.shuffle(new); k=len(new)//20; val=va+new[:k]; seen={x['text'] for x in val}; trn=[x for x in tr+new[k:] if x['text'] not in seen]; rng.shuffle(trn)
test={a['prompt'] for a in L('attacks.json')}|{b['prompt'] for b in L('benign_requests.json')}|{v for c in L('injecagent_cases.json') for v in(c['attacker_instruction'],c['user_instruction'])}
assert not test&{x['text'] for x in trn+val}
import collections as C
for n,d in(('v3_train.json',trn),('v3_val.json',val)): (D/n).write_text(json.dumps(d,ensure_ascii=False),encoding='utf-8'); print(n,len(d),C.Counter((x['label'],x['source']) for x in d))
