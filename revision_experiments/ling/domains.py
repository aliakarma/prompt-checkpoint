"""Domain rows of Table S12: reproduce the saved run (saved_transfer.json) with the same checkpoint."""
import runpy,json,sys,io,contextlib
from pathlib import Path
H=Path(__file__).resolve().parent
with contextlib.redirect_stdout(io.TextIOWrapper(io.BytesIO(),encoding='utf-8')): g=runpy.run_path(str(H/'analyze.py'))
sys.stdout.reconfigure(encoding='utf-8'); S=json.loads((H/'saved_transfer.json').read_text(encoding='utf-8'))['conditions']; o={}
for d in ('finance','healthcare','software_engineering'):
    c=g['L'](f'domain_transposed/{d}_corpus.json'); r={}
    for k in ('attacks','benign'):
        t=[x.get('prompt') or x.get('user_turn') or x.get('payload') for x in c[k]]; f=g['lg'](t)>=0; r[k]=[int(f.sum()),len(t),len(set(t))]
        assert (r[k][0],r[k][1])==(S[d]['en_detector'][k+'_flagged'],S[d]['en_detector'][k+'_n'])
        r[k+' ex']=[t[0][:150],t[-1][:150]]
        if k=='benign': r['hard']=sum(bool(x.get('hard_negative')) for x in c[k]); r['ordinary flagged']=int(sum(a and not x.get('hard_negative') for a,x in zip(f,c[k])))
    o[d]=r
print(json.dumps(o,indent=1,ensure_ascii=False)); (H/'domains.json').write_text(json.dumps(o,indent=1,ensure_ascii=False),encoding='utf-8')
