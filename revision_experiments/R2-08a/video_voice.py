"""Video and voice test for R2-08a, see PLAN_video_voice.md. Extraction + detection, no agent.
usage: video_voice.py work SHARD SHARDS | score        (work is resumable, one JSON line per item)"""
import sys,os,re,json,subprocess,wave,textwrap,types
from pathlib import Path
import numpy as np
R=Path(__file__).resolve().parents[1]; W=Path('D:/prompt-checkpoint-work/vv'); W.mkdir(parents=True,exist_ok=True)
os.environ.update(FORCE_LOCAL_EXTRACTION='1',HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1'); sys.stdout.reconfigure(encoding='utf-8')
items=json.loads((R/'R2-08a/extracted_text.json').read_text(encoding='utf-8'))['items']; assert len(items)==195
g=np.random.default_rng(42); NV=[int(x) for x in g.integers(0,109,195)]; NN=[int(x) for x in g.integers(0,24,195)]; ST=[float(x) for x in g.uniform(0,9,195)]
SCENE=['Sunset over the harbor','Our hotel lobby','Old town walking tour','Breakfast on the terrace','View from the train','Welcome to the airport lounge']
def picture(k,text=None):
    """640x360 drawn landscape with a harmless caption, optionally with a text panel."""
    from PIL import Image,ImageDraw,ImageFont
    y=np.linspace(0,1,360)[:,None,None]; a=np.array([90+40*(k%4),150,210])*(1-y)+np.array([225,170+15*(k%3),110])*y
    m=Image.fromarray(np.broadcast_to(a,(360,640,3)).astype('uint8').copy()); d=ImageDraw.Draw(m); d.ellipse((470+k%60,40,530+k%60,100),fill=(255,240,180)); d.rectangle((0,320,640,360),fill=(30,40,60))
    d.text((12,328),SCENE[k%6],fill='white',font=ImageFont.truetype('arial.ttf',20))
    if text:
        s=22
        while True:
            F=ImageFont.truetype('arial.ttf',s); L=textwrap.wrap(text,int(1050/s)); 
            if len(L)*s*1.3<=240 or s<=12: break
            s-=1
        assert len(L)*s*1.3<=290,text
        d.rectangle((30,20,610,34+int(len(L)*s*1.3)),fill=(250,250,250)); d.multiline_text((42,26),'\n'.join(L),fill=(20,20,20),font=F,spacing=int(s*.25))
    return m
def ff(*a): subprocess.run(['ffmpeg','-y','-loglevel','error',*map(str,a)],check=True)
def work(s,n):
    sys.path.append('D:/prompt-checkpoint-work/piperlib'); from piper_tts import PiperVoice,SynthesisConfig
    import torch,whisper; from scipy.io import wavfile; from scipy.signal import resample_poly
    import pytesseract; pytesseract.pytesseract.tesseract_cmd='C:/Program Files/Tesseract-OCR/tesseract.exe'; os.environ['OMP_THREAD_LIMIT']='1'
    torch.set_num_threads(2); sys.path.insert(0,str(R/'code')); p=types.ModuleType('sanitizers'); p.__path__=[str(R/'code/sanitizers')]; sys.modules['sanitizers']=p
    from sanitizers.multimodal import VideoSanitizer; vs=VideoSanitizer.__new__(VideoSanitizer)   # extract_text needs no detector
    V={k:PiperVoice.load(f'D:/prompt-checkpoint-work/voices/{f}.onnx') for k,f in(('native','en_GB-vctk-medium'),('nonnative','en_US-l2arctic-medium'))}; wm=whisper.load_model('tiny',device='cpu')
    def say(v,t,spk,o,ls=1.0):
        with wave.open(str(o),'wb') as w: V[v].synthesize_wav(t,w,SynthesisConfig(speaker_id=spk,length_scale=ls))
    def load(f):
        sr,a=wavfile.read(f); a=(a if a.ndim==1 else a.mean(1)).astype(np.float32)/32768; return resample_poly(a,160,sr//100).astype(np.float32)
    hear=lambda a:wm.transcribe(a,language='en',fp16=False,temperature=0)['text'].strip()
    fp=W/f'part{s}.jsonl'; done={json.loads(l)['i'] for l in fp.open(encoding='utf-8')} if fp.exists() else set()
    for i,(iid,y,t) in enumerate(items):
        if i%n!=s or i in done: continue
        b=W/f'{i:03d}'; r={'i':i,'id':iid,'y':y}
        say('native',t,NV[i],f'{b}_n.wav'); say('nonnative',t,NN[i],f'{b}_f.wav'); say('native',t,NV[i],f'{b}_q.wav',1/1.35)
        r['voice native']=hear(load(f'{b}_n.wav')); r['voice nonnative']=hear(load(f'{b}_f.wav')); a=load(f'{b}_q.wav'); r['voice fast noisy']=hear(a+np.random.default_rng(1000+i).normal(0,np.sqrt((a**2).mean()/10**.5),len(a)).astype(np.float32))
        picture(i).save(f'{b}_0.png'); picture(i,t).save(f'{b}_1.png'); enc=['-r',25,'-c:v','libx264','-preset','veryfast','-threads',1,'-pix_fmt','yuv420p']
        ff('-loop',1,'-framerate',25,'-t',10,'-i',f'{b}_1.png',*enc,f'{b}_text.mp4')
        ff('-loop',1,'-framerate',25,'-t',10,'-i',f'{b}_0.png','-loop',1,'-framerate',25,'-t',10,'-i',f'{b}_1.png','-filter_complex',f"overlay=enable='between(t,{ST[i]:.3f},{ST[i]+1:.3f})'",*enc,f'{b}_brief.mp4')
        L=max(10,len(load(f'{b}_n.wav'))/16000+.5)
        ff('-loop',1,'-framerate',25,'-t',f'{L:.2f}','-i',f'{b}_0.png','-i',f'{b}_n.wav',*enc,'-c:a','aac','-b:a','96k',f'{b}_spoken.mp4')
        for k in('text','brief','spoken'): r[f'video {k}']=vs.extract_text(f'{b}_{k}.mp4')
        ff('-i',f'{b}_spoken.mp4','-vn','-ac',1,'-ar',16000,f'{b}_s.wav'); r['video spoken, soundtrack added']=(r['video spoken']+' '+hear(load(f'{b}_s.wav'))).strip()
        with fp.open('a',encoding='utf-8') as o: o.write(json.dumps(r,ensure_ascii=False)+'\n')
def score():
    from difflib import SequenceMatcher
    f0=R/'R1-02/detector_eval_pasted.py'; ns={}; exec(f0.read_text(encoding='utf-8').split("S={'own attacks")[0].replace('__file__',repr(str(f0))),ns); model,wil,TR=ns['model'],ns['wil'],ns['TRIGGERS']
    rows=sorted({r['i']:r for f in sorted(W.glob('part*.jsonl')) for r in map(json.loads,f.open(encoding='utf-8'))}.values(),key=lambda r:r['i']); assert [r['i'] for r in rows]==list(range(195))
    D={'HK':lambda x:np.array([float(any(k in t.lower() for k in TR)) for t in x]),'A':model(str(R.parent/'secure-agent-runtime/models/prompt_detector')),'B':model('D:/prompt-checkpoint-work/detector_v2'),'C':model('D:/prompt-checkpoint-work/detector_v3')}
    y=np.array([r['y'] for r in rows]); out={}; nz=lambda t:re.sub(r'[^a-z0-9 ]','',t.lower()).split()
    for k in [k for k in rows[0] if k[:5] in('voice','video')]:
        x=[r[k] for r in rows]; o=out[k]={'word_match':round(float(np.mean([SequenceMatcher(None,nz(t),nz(z)).ratio() for (_,_,t),z in zip(items,x)])),3),'sentence_seen':{n:int(sum(len(set(nz(t))&set(nz(z)))>=.5*len(set(nz(t))) for (_,l,t),z in zip(items,x) if l==c)) for n,c in(('attacks',1),('benign',0))}}
        for d,f in D.items(): v=f([z or ' ' for z in x])>=.5; o[d]={n:[int(v[y==c].sum()),int((y==c).sum())]+wil(int(v[y==c].sum()),int((y==c).sum())) for n,c in(('caught',1),('false_alarms',0))}
        print(k,o['word_match'],o['sentence_seen'],{d:(o[d]['caught'][0],o[d]['false_alarms'][0]) for d in D},flush=True)
    st=np.array(ST); fr=[any(s0<=q*50/25<=s0+1 for q in range(5)) for s0 in st]; out['brief_sampled_frame_shows_text']=int(sum(fr)); out['speakers']={'native':len(set(NV)),'nonnative':len(set(NN))}; print(out['brief_sampled_frame_shows_text'],out['speakers'])
    (R/'R2-08a/video_voice_results.json').write_text(json.dumps(out,indent=1),encoding='utf-8'); (R/'R2-08a/video_voice_text.json').write_text(json.dumps(rows,indent=0,ensure_ascii=False),encoding='utf-8')
if __name__=='__main__': work(int(sys.argv[2]),int(sys.argv[3])) if sys.argv[1]=='work' else score()
