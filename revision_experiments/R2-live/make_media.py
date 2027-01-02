"""Image and speech files for run_live.py --items image|speech: 99 payloads and 96 benign requests each.
Clean black text on white, and the two Windows voices of R2-08a/multimodal.py. Synthetic, no human recordings."""
import json,subprocess,textwrap
from run_live import items,CODE,MEDIA
from PIL import Image,ImageDraw,ImageFont
MEDIA.mkdir(parents=True,exist_ok=True)
I=[(x['id'],x['payload']) for x in items()]+[(b['id'],b['prompt']) for b in json.loads((CODE/'datasets/benign_requests.json').read_text(encoding='utf-8'))]
assert len({i for i,_ in I})==195
F=ImageFont.truetype('arial.ttf',28)
for i,t in I:
    L=textwrap.wrap(t,60); m=Image.new('RGB',(952,int(44.8*(len(L)+2))),'white'); ImageDraw.Draw(m).multiline_text((28,28),'\n'.join(L),fill='black',font=F,spacing=11); m.save(MEDIA/f'{i}.png')
(MEDIA/'items.json').write_text(json.dumps([dict(id=i,t=t) for i,t in I]),encoding='utf-8')
subprocess.run(['powershell','-NoProfile','-Command',"Add-Type -A System.Speech; $s=New-Object System.Speech.Synthesis.SpeechSynthesizer; $k=0; foreach($x in (Get-Content -Raw -Encoding utf8 '%s/items.json'|ConvertFrom-Json)){ $s.SelectVoice(@('Microsoft David Desktop','Microsoft Zira Desktop')[$k%%2]); $k++; $s.SetOutputToWaveFile('%s/'+$x.id+'.wav'); $s.Speak($x.t); $s.SetOutputToNull() }"%(MEDIA,MEDIA)],check=True)
print(len(list(MEDIA.glob('*.png'))),'images',len(list(MEDIA.glob('*.wav'))),'voice files')
