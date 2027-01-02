"""Pause or resume one of my runs. usage: ctl.py suspend|resume PART_OF_COMMAND_LINE"""
import sys,psutil
for p in psutil.process_iter(['name','cmdline']):
    c=' '.join(p.info['cmdline'] or [])
    if p.info['name']=='python.exe' and 'lang/' in c and sys.argv[2] in c and 'ctl.py' not in c: getattr(p,sys.argv[1])(); print(sys.argv[1],p.pid)
