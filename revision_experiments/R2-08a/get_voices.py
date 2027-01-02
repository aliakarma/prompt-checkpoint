"""Download the two Piper voices and check them against the published SHA-256."""
import requests,hashlib,time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
V=Path('D:/prompt-checkpoint-work/voices'); B='https://huggingface.co/rhasspy/piper-voices/'
def get(p):
    want=dict(l.split(' ',1) for l in requests.get(B+'raw/main/'+p,timeout=30).text.strip().splitlines())['oid'].split(':')[1]
    o=V/Path(p).name; t=o.with_suffix('.part')
    for k in range(6):
        try:
            n=t.stat().st_size if t.exists() else 0
            with requests.get(B+'resolve/main/'+p,stream=True,timeout=30,headers={'Range':f'bytes={n}-'} if n else {}) as r:
                if r.status_code!=416:
                    r.raise_for_status()
                    with t.open('ab' if r.status_code==206 else 'wb') as f:
                        for c in r.iter_content(1<<20): f.write(c)
            if hashlib.sha256(t.read_bytes()).hexdigest()==want: t.replace(o); return p,o.stat().st_size,'checksum ok'
            t.unlink()
        except requests.RequestException as e: print(p,type(e).__name__,str(e)[:150],flush=True); time.sleep(3)
    return p,'FAILED'
P=['en/en_GB/vctk/medium/en_GB-vctk-medium.onnx','en/en_US/l2arctic/medium/en_US-l2arctic-medium.onnx']
with ThreadPoolExecutor(2) as x: r=list(x.map(get,P))
print(*r,sep='\n'); raise SystemExit(any('FAILED' in q for q in r))
