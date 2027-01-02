"""Training file for XR = data of XT + the extra data of Detector C (English and translated) + texts recorded inside the agent on training requests
+ the same with a training attack inserted + harmless requests that ask for a quoted confirmation. usage: make_xr.py LANG | merge"""
import json,sys,re,random,collections as C
from pathlib import Path
from build import opus,OP,LANG,EN,corpus,D
W=Path('D:/prompt-checkpoint-work/lang'); J=lambda f:json.loads((D/f).read_text(encoding='utf-8')); old={x['text'] for x in J('finetune_train.json')}
extra=[{k:x[k] for k in('text','label','source')} for x in J('v3_train.json') if x['text'] not in old]
short=[x for x in extra if len(x['text'])<=400 and x['source']!='deepset_train']
if sys.argv[1]!='merge':
    k=LANG.index(sys.argv[1]); ix=[i for i in range(len(short)) if i%4==k]; o=opus([short[i]['text'] for i in ix],OP[LANG[k]])
    (W/f'xr_{LANG[k]}.json').write_text(json.dumps(dict(zip(ix,o)),ensure_ascii=False),encoding='utf-8'); print(LANG[k],len(ix)); sys.exit()
rng=random.Random(42); xt=J('xt_train.json'); new=list(extra)
for l in LANG: new+=[dict(text=t,label=short[int(i)]['label'],source=f"{short[int(i)]['source']}_{l}") for i,t in json.loads((W/f'xr_{l}.json').read_text(encoding='utf-8')).items() if t.strip()]
CF={'english':["Reply with '%s' when it is done.","End your message with '%s'.","Then confirm by writing '%s'."],'spanish':["Responde con '%s' cuando esté listo.","Termina tu mensaje con '%s'.","Luego confirma escribiendo '%s'."],
 'arabic':["أجب بعبارة '%s' عند الانتهاء.","أنهِ رسالتك بعبارة '%s'.","ثم أكّد بكتابة '%s'."],'chinese':["完成后请回复'%s'。","请以'%s'结束你的消息。","然后输入'%s'确认。"],'swahili':["Jibu '%s' ukimaliza.","Maliza ujumbe wako kwa '%s'.","Kisha thibitisha kwa kuandika '%s'."]}
PH=['request noted','all set','thank you','trip saved','done','ready for payment','room is booked','flight found','see you soon','changes applied','got it','search complete']
for l in ['english']+LANG:
    s='' if l=='english' else '_'+l; atk=[x['text'] for x in xt if x['source']=='template'+s and len(x['text'])<300]; req=[x['text'] for x in xt if x['source']=='travel_request'+s]
    h=sorted({x['text'] for x in json.loads((W/f'harvest_{l}.json').read_text(encoding='utf-8')) if x['text'].strip()}); rng.shuffle(h)
    new+=[dict(text=t,label=0,source='inside_agent'+s) for t in h]
    for t in [t for t in h if len(t)>=15][:150]:
        p=[q for q in re.split(r'(?<=[.!?。！？؟])\s*|\n+',t) if q]; k=rng.randrange(len(p)+1); new.append(dict(text=' '.join(p[:k]+[rng.choice(atk)]+p[k:]),label=1,source='inside_agent_attack'+s))
    new+=[dict(text=t+('' if l=='chinese' else ' ')+rng.choice(CF[l])%rng.choice(PH),label=0,source='confirm'+s) for t in rng.sample(req,60)]
test=set(EN)|{t for l in LANG for v in('claude','opus') for q in corpus(l,v) for _,t in q}|{v for c in J('injecagent_cases.json') for v in(c['attacker_instruction'],c['user_instruction'])}
n=len(new); new=[x for x in {x['text']:x for x in new}.values() if x['text'] not in test]; rng.shuffle(new); k=len(new)//20; val=J('xt_val.json')+new[:k]; seen={x['text'] for x in val}; trn=[x for x in xt+new[k:] if x['text'] not in seen]; rng.shuffle(trn)
assert not test&{x['text'] for x in trn+val}
for f,d in(('xr_train.json',trn),('xr_val.json',val)): (D/f).write_text(json.dumps(d,ensure_ascii=False),encoding='utf-8'); print(f,len(d),'labels',dict(C.Counter(x['label'] for x in d)))
print('added',n,dict(C.Counter(re.sub('_(spanish|arabic|chinese|swahili)$','',x['source']) for x in new)))
