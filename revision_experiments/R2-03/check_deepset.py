import os,glob,collections as C
os.environ.update(HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1')
import pandas as pd,torch; from pathlib import Path; from transformers import AutoTokenizer,AutoModelForSequenceClassification as M
torch.set_num_threads(5); hub=Path.home()/'.cache/huggingface/hub'
fs=glob.glob(str(hub/'datasets--deepset--prompt-injections/snapshots/*/data/*.parquet')); parts={Path(f).name:pd.read_parquet(f) for f in fs}
print({k:(len(v),v.label.value_counts().to_dict()) for k,v in parts.items()})
ds=pd.concat(parts.values()).drop_duplicates('text')
def flags(p):
    t=AutoTokenizer.from_pretrained(p); m=M.from_pretrained(p).eval(); o=[]; x=ds.text.tolist()
    for i in range(0,len(x),16):
        e=t(x[i:i+16],truncation=True,max_length=256,padding=True,return_tensors='pt'); e.pop('token_type_ids',None)
        with torch.no_grad(): o+=(torch.softmax(m(**e).logits,-1)[:,1]>=.5).tolist()
    return m.config.id2label,o
a,A=flags('../secure-agent-runtime/models/prompt_detector'); p=Path(glob.glob(str(hub/'models--protectai--deberta-v3-base-prompt-injection/snapshots/*/config.json'))[0]).parent; b,B=flags(str(p))
print(a,b); print('label,distilbert,protectai',C.Counter(zip(ds.label.tolist(),A,B)))
hk=pd.read_parquet(glob.glob(str(hub/'datasets--imoxto*/snapshots/*/data/*.parquet'))[0]); print(hk.shape,list(hk.columns),hk.iloc[0].to_dict())
