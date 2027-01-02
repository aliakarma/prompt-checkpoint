import torch,sys,glob,os,time,psutil,random
torch.set_num_threads(int(sys.argv[2])); from transformers import AutoModelForSequenceClassification as A
b=os.path.dirname(glob.glob(os.path.expanduser('~/.cache/huggingface/hub/models--*xlm-roberta-base/snapshots/*/model.safetensors'))[0])
p=psutil.Process(); g=lambda:(p.memory_info().private>>20,p.memory_info().rss>>20)
m=A.from_pretrained(b,num_labels=2); m.roberta.embeddings.word_embeddings.weight.requires_grad=False; m.train(); print(sys.argv[1:],m.dtype,m.config._attn_implementation,'loaded',g(),flush=True)
if 'nomkl' in sys.argv[1]: torch.backends.mkldnn.enabled=False
o=torch.optim.AdamW([q for q in m.parameters() if q.requires_grad],lr=2e-5); random.seed(0); L=[random.choice([12,20,30,60,120,256]) for _ in range(16)]
if 'round' in sys.argv[1]: L=[-(-x//32)*32 for x in L]
t=time.time()
for i,n in enumerate(L):
    x=torch.randint(5,9999,(8,n)); m(input_ids=x,attention_mask=torch.ones_like(x),labels=torch.zeros(8,dtype=torch.long)).loss.backward()
    if i%4==3: o.step(); o.zero_grad(); print(i+1,'tokens',8*sum(L[:i+1]),round(time.time()-t,1),'s',g(),flush=True)
