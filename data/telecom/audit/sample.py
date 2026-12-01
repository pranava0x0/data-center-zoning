import json,random,collections
import pathlib; R=str(pathlib.Path(__file__).resolve().parents[3])+'/'  # repo root
p=json.load(open(R+'data/telecom/provisions.json'))
v=[x for x in p if x['publication_status']=='published' and x['state']=='VA']
auth=collections.defaultdict(list)
for x in v:
    key=(x['jurisdiction'],x['issuer']) if x['jurisdiction_type']=='state' else (x['jurisdiction'],)
    auth[(x['jurisdiction_type'],key)].append(x)
random.seed(20261130)
strata={'state':4,'county':6,'city':12,'town':8}
pools={t:sorted(k for k in auth if k[0]==t) for t in strata}
print({t:len(pools[t]) for t in pools})
chosen={}
for t,n in strata.items():
    chosen[t]=random.sample(pools[t],min(n,len(pools[t])))
short=30-sum(len(c) for c in chosen.values())
rest=[k for k in pools['city'] if k not in chosen['city']]
extra=random.sample(rest,short) if short>0 else []
out=[]
for t in chosen:
    for k in chosen[t]+(extra if t=='city' else []):
        pr=random.choice(auth[k])
        out.append({'stratum':t+('(fill)' if k in extra else ''),'authority':' / '.join(k[1]),'provision_id':pr['id'],'n_published_for_authority':len(auth[k])})
json.dump(out,open('sample.json','w'),indent=1)
print(len(out),short)
for o in out:print(o)
