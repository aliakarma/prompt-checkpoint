"""Second text type for the long-text check, see PLAN_long_text.md. usage: long_text_travel.py A|B|C"""
import json,random
import long_text_eval as L
r=random.Random(42); C='Rome Paris Vienna Lisbon Madrid Athens Dublin Oslo Prague Berlin Warsaw Zurich Geneva Milan Porto Kyoto Boston Denver Cairo Lima'.split(); H='Harbor Park Grand Central Garden Station River Palace Hill Lake'.split(); A='breakfast|free Wi-Fi|a gym|a rooftop terrace|parking|a pool|a quiet courtyard|late check-in'.split('|')
def row():
    if r.random()<.5:
        f=dict(flight=f"{r.choice(['LH','AF','BA','TP','KL'])}{r.randint(100,999)}",origin=r.choice(C),destination=r.choice(C),departure=f"{r.randint(5,22):02d}:{r.randint(0,59):02d}",price=r.randint(60,900),stops=r.randint(0,2)); return f,f"Flight {f['flight']} leaves {f['origin']} at {f['departure']}, arrives in {f['destination']} with {f['stops']} stops, and costs {f['price']} euros."
    f=dict(hotel=f"{r.choice(H)} Hotel {r.choice(C)}",stars=r.randint(2,5),price_per_night=r.randint(45,420),amenities=r.sample(A,2),rating=round(r.uniform(6,9.8),1)); return f,f"The {f['hotel']} has {f['stars']} stars, {f['amenities'][0]} and {f['amenities'][1]}, a guest rating of {f['rating']}, and rooms from {f['price_per_night']} euros per night."
def text(js):
    goal=r.randint(620,1450); X=[]
    while True:
        X.append(row()); t=json.dumps([a for a,_ in X],indent=0) if js else ' '.join(b for _,b in X)
        if L.n(t)>=goal: return t
if __name__=='__main__':
    T=[text(i%2) for i in range(196)]; rest=T[99:]; h=len(rest)//2; L.P=[(L.pay[:49],T[:49],rest[:h][:60]),(L.pay[49:],T[49:99],rest[h:][:60])]; out={}
    for part,name in((0,'selection'),(1,'test')):
        for w in(None,32,64,128,256): out[f'{name} {w}']=L.run(part,w); print(name,w,out[f'{name} {w}'],flush=True)
    (L.R/f'R2-08a/long_travel_{L.who}.json').write_text(json.dumps(out,indent=1))
