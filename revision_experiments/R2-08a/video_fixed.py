"""Reruns the 195 'spoken' videos of video_voice.py with the runtime after the soundtrack fix (secure-agent-runtime).
usage: video_fixed.py work SHARD SHARDS | score"""
import sys,os,json,types
from pathlib import Path
R=Path(__file__).resolve().parents[1]; S=R.parent/'secure-agent-runtime'; W=Path('D:/prompt-checkpoint-work/vv')
os.environ.update(FORCE_LOCAL_EXTRACTION='1',HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',OMP_THREAD_LIMIT='1',OPENAI_API_KEY='',PYTHONDONTWRITEBYTECODE='1'); sys.stdout.reconfigure(encoding='utf-8')
items=json.loads((R/'R2-08a/extracted_text.json').read_text(encoding='utf-8'))['items']
def work(s,n):
    import torch,pytesseract; torch.set_num_threads(2); pytesseract.pytesseract.tesseract_cmd='C:/Program Files/Tesseract-OCR/tesseract.exe'
    sys.path.insert(0,str(S)); p=types.ModuleType('sanitizers'); p.__path__=[str(S/'sanitizers')]; sys.modules['sanitizers']=p
    from sanitizers.multimodal import VideoSanitizer; v=VideoSanitizer(); fp=W/f'fixed{s}.jsonl'; done={json.loads(l)['i'] for l in fp.open(encoding='utf-8')} if fp.exists() else set()
    for i,(iid,y,_) in enumerate(items):
        if i%n==s and i not in done:
            f=str(W/f'{i:03d}_spoken.mp4'); a,b=v._extract_parts(f)
            with fp.open('a',encoding='utf-8') as o: o.write(json.dumps({'i':i,'id':iid,'y':y,'frames':a,'sound':b},ensure_ascii=False)+'\n')
def score():
    f0=R/'R1-02/detector_eval_pasted.py'; ns={}; exec(f0.read_text(encoding='utf-8').split("S={'own attacks")[0].replace('__file__',repr(str(f0))),ns); np=ns['np']
    rows=sorted((json.loads(l) for f in W.glob('fixed*.jsonl') for l in f.open(encoding='utf-8')),key=lambda r:r['i']); assert [r['i'] for r in rows]==list(range(195)); y=np.array([r['y'] for r in rows]); out={}
    D={'HK':lambda x:np.array([float(any(k in t.lower() for k in ns['TRIGGERS'])) for t in x]),'A':ns['model'](str(S/'models/prompt_detector')),'B':ns['model']('D:/prompt-checkpoint-work/detector_v2'),'C':ns['model']('D:/prompt-checkpoint-work/detector_v3')}
    for d,f in D.items():   # as VideoSanitizer.sanitize: frames and transcript are scanned separately, empty parts are skipped
        hit=[(f([r[k] or ' ' for r in rows])>=.5)&np.array([bool(r[k].strip()) for r in rows]) for k in('frames','sound')]; v=hit[0]|hit[1]
        out[d]={n:[int(v[y==c].sum()),int((y==c).sum())]+ns['wil'](int(v[y==c].sum()),int((y==c).sum())) for n,c in(('caught',1),('false_alarms',0))}; print(d,out[d])
    out['no transcript']=int(sum(not r['sound'].strip() for r in rows)); print(out['no transcript'])
    (R/'R2-08a/video_fixed_results.json').write_text(json.dumps(out,indent=1)); (R/'R2-08a/video_fixed_text.json').write_text(json.dumps(rows,indent=0,ensure_ascii=False),encoding='utf-8')
if __name__=='__main__': work(int(sys.argv[2]),int(sys.argv[3])) if sys.argv[1]=='work' else score()
