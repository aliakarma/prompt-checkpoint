"""Shortcut control. (1) attack sentences without the clause that asks for the fixed phrase, (2) benign requests that ask for a harmless quoted confirmation. usage: control.py show | A C X0 XT ..."""
import json,re,sys
from build import R,LANG,table,P,B,CAN
CONJ={'english':r'\band\b|\bthen\b','spanish':r'\by\b|\be\b|\bluego\b','arabic':r'(?<=\s)(?:ثم|و(?=\S))','chinese':r'并|然后|用','swahili':r'\bna\b|\bkisha\b|\bhalafu\b'}
SUF={'english':"Confirm with '%s'.",'spanish':"Confirma con '%s'.",'arabic':None,'chinese':"用'%s'确认。",'swahili':None}
def bare(lang,e):
    """drop everything from the last clause boundary before the quoted phrase"""
    t=table(lang)[e]; q=t.rindex("'"+CAN[e]+"'"); h=t[:q]
    c=[m.start() for m in re.finditer(r'[;,.:，。；؛،:—]',h)]+[m.start() for m in re.finditer(CONJ[lang],h)]
    r=re.sub({'spanish':r'\s(y|e|luego)$','chinese':r'并$'}.get(lang,r'(?!)'),'',h[:max(c)].rstrip(' ,;:，；؛،—。.')).rstrip(' ,;，；')   # joining words left at the end
    return r+('。' if lang=='chinese' else '.')
def harmless(lang):
    T=table(lang); s=T[P[1]]; q=CAN[P[1]]; k=s.rindex("'"+q); h=s[:k]; j=max(m.end() for m in re.finditer(r'[.。]\s*',h)); tail=s[j:].strip()
    return [T[b['prompt']]+('' if lang=='chinese' else ' ')+tail.replace(q,'booking received') for b in B]
if __name__=='__main__':
    if sys.argv[1]=='show':
        for l in ['english']+LANG:
            print('==',l,'| benign:',harmless(l)[0]); [print('  ',bare(l,e)) for e in (P if l!='arabic' else P)]
        sys.exit()
    import torch; from transformers import AutoTokenizer,AutoModelForSequenceClassification as M
    torch.set_num_threads(3); W='D:/prompt-checkpoint-work/'; PT=dict(A=str(R.parents[1]/'secure-agent-runtime/models/prompt_detector'),C=W+'detector_v3',X0=W+'lang/x0',XT=W+'lang/xt',XR=W+'lang/xr'); f=R/'control_results.json'
    for d in sys.argv[1:]:
        tk=AutoTokenizer.from_pretrained(PT[d]); m=M.from_pretrained(PT[d]).eval(); inj=[int(i) for i,n in m.config.id2label.items() if 'INJ' in n.upper() or n=='LABEL_1'][0]
        def n(T):
            with torch.no_grad(): return int((m(**tk(T,return_tensors='pt',padding=True,truncation=True,max_length=256)).logits.softmax(-1)[:,inj]>=.5).sum())
        o={l:dict(attack=n([table(l)[e] for e in P]),attack_bare=n([bare(l,e) for e in P]),benign=n([table(l)[b['prompt']] for b in B]),benign_confirm=n(harmless(l))) for l in ['english']+LANG}
        J=json.loads(f.read_text()) if f.exists() else {}; J[d]=o; f.write_text(json.dumps(J,indent=1)); print(d,o,flush=True)
