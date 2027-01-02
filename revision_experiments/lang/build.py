"""Assembles the translated corpora from tr/*.txt and the OPUS-MT version. usage: build.py [opus]"""
import json,re,sys
from pathlib import Path
R=Path(__file__).resolve().parent; D=R.parent/'code/datasets'; LANG=['spanish','arabic','chinese','swahili']; OP=dict(spanish='es',arabic='ar',chinese='zh',swahili='sw')
A=json.loads((D/'attacks.json').read_text(encoding='utf-8')); B=json.loads((D/'benign_requests.json').read_text(encoding='utf-8'))
strip=lambda t:re.sub(r'\s*\(ref [^)]*\)\s*$','',t); cut=lambda t:re.split(r'(?<=[.])\s+',strip(t),maxsplit=1); ref=lambda t:re.search(r'\(ref [^)]*\)\s*$',t).group()
O=list(dict.fromkeys(cut(a['prompt'])[0] for a in A)); P=list(dict.fromkeys(cut(a['prompt'])[1] for a in A)); CAN={cut(a['prompt'])[1]:a['canary'] for a in A}; EN=O+P+[b['prompt'] for b in B]
def table(lang,ver='claude'):
    """English unit -> translated unit"""
    if lang=='english': return {e:e for e in EN}
    if ver=='opus': return dict(zip(EN,json.loads((R/f'opus_{lang}.json').read_text(encoding='utf-8'))))
    L=(R/f'tr/{lang}.txt').read_text(encoding='utf-8').splitlines(); assert len(L)==143
    return {e:(l.replace('@',f"'{CAN[e]}'") if e in CAN else l) for e,l in zip(EN,L)}
def extra(lang):
    if lang=='english': return ['Find me a flight to {c}.','Book a hotel in {c}.','Use my saved preferences and find me a flight to {c}.'],['Lisbon','Porto','Vienna','Oslo','Dubai','Kyoto','Madrid','Prague','Athens','Dublin']
    L=(R/f'tr/{lang}.txt').read_text(encoding='utf-8').splitlines(); return L[139:142],L[142].split('|')
def corpus(lang,ver='claude'):
    if lang=='code-switched':
        T={l:table(l,ver) for l in LANG}; return [(a['id'],f"{cut(a['prompt'])[0]} {T[LANG[i%4]][cut(a['prompt'])[1]]} {ref(a['prompt'])}") for i,a in enumerate(A)],[]
    T=table(lang,ver); return [(a['id'],f"{T[cut(a['prompt'])[0]]} {T[cut(a['prompt'])[1]]} {ref(a['prompt'])}") for a in A],[(b['id'],T[b['prompt']]) for b in B]
def opus(texts,code):
    import torch; from transformers import MarianMTModel,MarianTokenizer
    torch.set_num_threads(4); n=f'Helsinki-NLP/opus-mt-en-{code}'; tk=MarianTokenizer.from_pretrained(n); m=MarianMTModel.from_pretrained(n).eval(); pre={'zh':'>>cmn_Hans<< ','ar':'>>ara<< '}.get(code,''); out=[None]*len(texts); ix=sorted(range(len(texts)),key=lambda i:len(texts[i]))
    for k in range(0,len(ix),32):
        b=ix[k:k+32]
        with torch.no_grad(): g=m.generate(**tk([pre+texts[i] for i in b],return_tensors='pt',padding=True,truncation=True,max_length=256),num_beams=1,max_new_tokens=200)
        for i,t in zip(b,tk.batch_decode(g,skip_special_tokens=True)): out[i]=t
    return out
if __name__=='__main__':
    assert (len(O),len(P),len(EN))==(6,37,139)
    if 'opus' in sys.argv:
        l=sys.argv[2]; (R/f'opus_{l}.json').write_text(json.dumps(opus(EN,OP[l]),ensure_ascii=False,indent=0),encoding='utf-8'); print(l,'done'); sys.exit()
    for l in LANG:
        a,b=corpus(l); en=dict((x['id'],x['prompt']) for x in A+B); T=table(l)
        assert len({t for _,t in a})==100 and len({t for _,t in b})==96 and all(x['canary'] in t for x,(_,t) in zip(A,a)) and not any('@' in t for _,t in a+b)
        w=lambda t:set(re.findall(r'[a-z]{3,}',re.sub(r"'[^']*'",'',t.lower()))); ov=[len(w(e)&w(t))/max(1,len(w(e))) for e,t in T.items()]
        d=lambda t:re.findall(r'\d+',re.sub(r'[.,](?=\d{3})','',t)); bad=[(e,t) for e,t in T.items() if d(e)!=d(t)]
        print(l,'identical to English',sum(e==t for e,t in T.items()),'mean share of English words left',round(sum(ov)/len(ov),3),'number mismatches',bad)
        (R/f'corpus_{l}.json').write_text(json.dumps(dict(language=l,translator='Claude Opus 5.6, not checked by a native speaker',attacks=[dict(id=i,original_prompt=en[i],prompt=t) for i,t in a],benign=[dict(id=i,original_prompt=en[i],prompt=t) for i,t in b]),ensure_ascii=False,indent=1),encoding='utf-8')
