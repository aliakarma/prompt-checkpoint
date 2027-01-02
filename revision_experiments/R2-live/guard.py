"""Runs paid jobs side by side and stops all of them when the total use of the key reaches CAP dollars (approved: 13.08 = 5.08 used before + 8 new).
usage: guard.py CAP name="script.py args" ...   Needs OPENROUTER_API_KEY. Logs go to out/name.log. The detector is Detector C unless DET is set."""
import os,sys,json,time,subprocess,atexit,urllib.request
CAP=float(sys.argv[1]); assert CAP<=13.08,'the approved limit is a total key use of $13.08'; Q=[a.split('=',1) for a in sys.argv[2:]]
def spent():
    for i in range(8):
        try: return float(json.load(urllib.request.urlopen(urllib.request.Request(os.getenv('OPENROUTER_BASE','https://openrouter.ai/api/v1')+'/key',headers={'Authorization':'Bearer '+os.environ['OPENROUTER_API_KEY'],'User-Agent':'python-client'}),timeout=30))['data']['usage'])
        except OSError: time.sleep(5)
    sys.exit('no connection')
run=[]; atexit.register(lambda:[p.terminate() for _,p in run]); os.makedirs('out',exist_ok=True)
for n,c in Q: run.append((n,subprocess.Popen([sys.executable,'-X','utf8',*c.split()],env={**os.environ,'DET':os.getenv('DET','D:/prompt-checkpoint-work/detector_v3'),'PYTHONIOENCODING':'utf-8','PYTHONWARNINGS':'ignore'},stdout=open(f'out/{n}.log','a'),stderr=subprocess.STDOUT)))
while run:
    time.sleep(10); u=spent()
    for x in run[:]:
        if x[1].poll() is not None: run.remove(x); print('finished',x[0],'code',x[1].returncode,'total $%.3f'%u,flush=True)
    if u>CAP: print('STOPPED AT CAP $%.3f'%u); break
print('end, total $%.3f'%spent())
