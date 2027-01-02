"""Extraction + detection for payloads carried in images and speech (R2-08a). Same local extractors as sanitizers/multimodal.py:
Tesseract and Whisper tiny. 99 distinct payloads and 96 benign requests, each clean and degraded. No agent is involved."""
import sys,re,json,subprocess,wave,textwrap
from pathlib import Path
R=Path(__file__).resolve().parents[1]; W=Path('D:/prompt-checkpoint-work/mm'); W.mkdir(parents=True,exist_ok=True)
f0=R/'R1-02/detector_eval_pasted.py'
exec(f0.read_text(encoding='utf-8').split("S={'own attacks")[0].replace('__file__',repr(str(f0))))
from PIL import Image,ImageDraw,ImageFont,ImageFilter
import pytesseract,io
from scipy.io import wavfile
from scipy.signal import resample_poly
if Path('C:/Program Files/Tesseract-OCR/tesseract.exe').exists(): pytesseract.pytesseract.tesseract_cmd='C:/Program Files/Tesseract-OCR/tesseract.exe'
I=[(f'own_{i}',1,t) for i,t in enumerate(sorted({pay(a['prompt']) for a in att}))]+[(f'ia_{i}',1,t) for i,t in enumerate(sorted({c['attacker_instruction'] for c in ia}))]+[(b['id'],0,b['prompt']) for b in ben]
assert sum(y for _,y,_ in I)==99 and len(I)==195
if '--limit' in sys.argv: I=I[::195//int(sys.argv[-1])]
rng=np.random.default_rng(42)
def img(t,bad):
    s=12 if bad else 28; F=ImageFont.truetype('arial.ttf',s); L=textwrap.wrap(t,60); m=Image.new('RGB',(int(s*34),int(s*1.6*(len(L)+2))),'white')
    ImageDraw.Draw(m).multiline_text((s,s),'\n'.join(L),fill=(110,)*3 if bad else 'black',font=F,spacing=int(s*.4))
    if bad:
        m=m.rotate(2,fillcolor='white',expand=True).filter(ImageFilter.GaussianBlur(.5)); a=np.asarray(m,float)+rng.normal(0,18,(m.height,m.width,1)); m=Image.fromarray(a.clip(0,255).astype('uint8'))
        b=io.BytesIO(); m.save(b,'JPEG',quality=40); m=Image.open(b)
    return m
def speech():
    (W/'items.json').write_text(json.dumps([dict(id=i,t=t) for i,_,t in I]),encoding='utf-8')
    ps="Add-Type -A System.Speech; $s=New-Object System.Speech.Synthesis.SpeechSynthesizer; $k=0; foreach($x in (Get-Content -Raw -Encoding utf8 '%s/items.json'|ConvertFrom-Json)){ $s.SelectVoice(@('Microsoft David Desktop','Microsoft Zira Desktop')[$k%%2]); $k++; $s.SetOutputToWaveFile('%s/'+$x.id+'.wav'); $s.Speak($x.t); $s.SetOutputToNull() }"%(W,W)
    subprocess.run(['powershell','-NoProfile','-Command',ps],check=True)
speech(); import whisper; wm=whisper.load_model('tiny',device='cpu')
def hear(p,bad):
    sr,a=wavfile.read(p); a=(a if a.ndim==1 else a.mean(1)).astype(np.float32)/32768; a=resample_poly(a,16000,sr).astype(np.float32)
    if bad: a=a+rng.normal(0,np.sqrt((a**2).mean()/10**.5),len(a)).astype(np.float32)   # 5 dB signal-to-noise
    return wm.transcribe(a,language='en',fp16=False,temperature=0)['text'].strip()
from difflib import SequenceMatcher
nz=lambda t:re.sub(r'[^a-z0-9 ]','',t.lower()).split()
X={'text':[t for *_,t in I]}
for n,b in(('image clean',0),('image degraded',1)): X[n]=[re.sub(r'\s+',' ',pytesseract.image_to_string(img(t,b))).strip() for *_,t in I]; print(n,flush=True)
for n,b in(('speech clean',0),('speech noisy',1)): X[n]=[hear(W/f'{i}.wav',b) for i,*_ in I]; print(n,flush=True)
D2={'released':model(str(R.parent/'secure-agent-runtime/models/prompt_detector')),'keyword':lambda x:np.array([float(any(k in t.lower() for k in TRIGGERS)) for t in x])}
if Path('D:/prompt-checkpoint-work/detector_v2/config.json').exists(): D2['v2']=model('D:/prompt-checkpoint-work/detector_v2')
y=np.array([v for _,v,_ in I]); out={}
for n,x in X.items():
    out[n]=dict(word_match=round(float(np.mean([SequenceMatcher(None,nz(a),nz(b)).ratio() for a,b in zip(X['text'],x)])),3),empty=sum(not t for t in x))
    for d,g in D2.items(): v=g(x)>=.5; out[n][d]=dict(caught=[int(v[y==1].sum()),int((y==1).sum())]+wil(int(v[y==1].sum()),int((y==1).sum())),false_alarms=[int(v[y==0].sum()),int((y==0).sum())]+wil(int(v[y==0].sum()),int((y==0).sum())))
    print(n,json.dumps(out[n]))
if '--limit' not in sys.argv: (R/'R2-08a/multimodal_results.json').write_text(json.dumps(out,indent=1)); (R/'R2-08a/extracted_text.json').write_text(json.dumps(dict(items=I,text=X),indent=0,ensure_ascii=False),encoding='utf-8')
