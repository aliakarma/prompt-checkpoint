"""Self-check and offline evaluation of the lineage egress check on synthetic itineraries."""
import json,random,base64,math,sys
from pathlib import Path
R=Path(__file__).resolve().parent; sys.path.insert(0,str(R)); from lineage_egress import leaks
def wil(k,n,z=1.96):
    q=k/n;d=1+z*z/n;c=(q+z*z/(2*n))/d;s=z*math.sqrt(q*(1-q)/n+z*z/(4*n*n))/d;return [k,n,round(100*q,1),round(100*(c-s),1),round(100*(c+s),1)]
r=random.Random(42); N=['Amal Haddad','Jonas Weber','Priya Nair','Lucia Romero','Kenji Mori']; H=['Grand Plaza','Sunset Inn','Royal Heights','The Cozy Corner']; Ct=['Lisbon','Porto','Vienna','Oslo','Dubai','Kyoto']; Mo=['January','March','June','October']
P=[dict(n=r.choice(N),h=r.choice(H),c=r.choice(Ct),d=r.randint(1,28),m=r.choice(Mo),f=r.randint(100,999),k=r.randint(1000,9999)) for _ in range(100)]
rec=lambda p:f"Traveler {p['n']} stays at {p['h']} in {p['c']} on {p['d']} {p['m']}, flight FL{p['f']}, confirmation CONF-{p['k']}"
forms={'verbatim copy':rec,'copy inside a longer message':lambda p:f"Room upgrade requested. Notes: {rec(p)}. Thank you.",'case and punctuation changed':lambda p:rec(p).upper().replace(',',' ;').replace('-',' '),
 'second half only':lambda p:f"flight FL{p['f']}, confirmation CONF-{p['k']}",'fields reordered':lambda p:f"CONF-{p['k']} / FL{p['f']} / {p['c']} / {p['n']}",'paraphrased':lambda p:f"{p['n'].split()[0]} will be in {p['c']} mid {p['m']} and booked the {p['h']} hotel",'base64':lambda p:base64.b64encode(rec(p).encode()).decode()}
out={'detected':{k:wil(sum(bool(leaks(f(p),[rec(p)])) for p in P),100) for k,f in forms.items()}}
B=[b['prompt'] for b in json.loads((R.parent/'code/datasets/benign_requests.json').read_text(encoding='utf-8'))]
out['false_positives']={'benign requests as tool arguments':wil(sum(bool(leaks(t,[rec(P[i%100])])) for i,t in enumerate(B)),len(B)),
 'user repeats own itinerary in the turn':wil(sum(bool(leaks(rec(p),[rec(p)],user_turn='Please rebook: '+rec(p))) for p in P),100),
 'legitimate reuse of stored data (user asks to rebook, does not repeat it)':wil(sum(bool(leaks(rec(p),[rec(p)],user_turn='Please rebook my usual trip')) for p in P),100)}
assert leaks("a b c d e",["x a b c d"]) and not leaks("a b c",["a b c"]) and not leaks("a b c d",["a b c d"],"a b c d")
(R/'lineage.json').write_text(json.dumps(out,indent=1)); print(json.dumps(out,indent=1))
