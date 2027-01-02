"""XLM-R base with the settings of Detector A (code/scripts/train_detector.py). The word embeddings stay frozen, because the laptop has too little memory otherwise. usage: train_xlmr.py x0 xt xr"""
import sys,os,glob,runpy
from pathlib import Path
R=Path(__file__).resolve().parents[1]; C=R/'code'; os.chdir(C); sys.path.insert(0,str(C)); W=Path('D:/prompt-checkpoint-work/lang')
import torch; torch.set_num_threads(int(os.environ.get("THREADS","9")))
import transformers
base=[os.path.dirname(x) for x in glob.glob(os.path.expanduser('~/.cache/huggingface/hub/models--*xlm-roberta-base/snapshots/*/model.safetensors'))][0]
A=transformers.AutoModelForSequenceClassification; old=A.from_pretrained
def fp(*a,**k):
    m=old(*a,**k); m.roberta.embeddings.word_embeddings.weight.requires_grad=False; return m
A.from_pretrained=fp
# four parts of 8 per update give the effective batch of 32 with less memory
TA=transformers.TrainingArguments; init=TA.__init__
def small(self,**k): init(self,**{**k,'per_device_train_batch_size':8,'gradient_accumulation_steps':4,'per_device_eval_batch_size':16})
TA.__init__=small
# same 32 texts per update, sorted by length inside the batch, so that the parts of 8 carry less padding
class Sorted32(torch.utils.data.Sampler):
    def __init__(s,ds): s.n=[len(x) for x in ds['input_ids']]
    def __len__(s): return len(s.n)
    def __iter__(s):
        o=torch.randperm(len(s.n)).tolist(); return iter([j for i in range(0,len(o),32) for j in sorted(o[i:i+32],key=s.n.__getitem__)])
def sampler(self,ds=None):
    assert (self.args.per_device_train_batch_size,self.args.gradient_accumulation_steps)==(8,4),'batch split is not active'
    return Sorted32(self.train_dataset)
transformers.Trainer._get_train_sampler=sampler
D=C/'datasets'
for v in sys.argv[1:]:
    if (W/v/'model.safetensors').exists(): continue
    t,l=(D/'finetune_train.json',D/'detector_validation_split.json') if v=='x0' else (D/f'{v}_train.json',D/f'{v}_val.json')
    sys.argv=['train_detector.py','--base',base,'--out',str(W/v),'--train',str(t),'--validation',str(l)]
    runpy.run_path(str(C/'scripts/train_detector.py'),run_name='__main__'); print(v,'TRAINED',flush=True)
