import subprocess,statistics as st,datetime as dt,json,csv,hashlib
url="https://raw.githubusercontent.com/Azure/AzurePublicDataset/master/data/AzureLLMInferenceTrace_conv.csv"
b=subprocess.check_output(['curl','-fsSL','--max-time','55',url])
rows=list(csv.reader(b.decode('utf-8-sig').splitlines()[:10001]))
assert len(rows)==10001, (len(rows),rows[:1])
rows=rows[1:]
t=sorted(dt.datetime.fromisoformat(r[0].replace('Z','+00:00').split('.')[0]+('.'+r[0].split('.')[1][:6] if '.' in r[0] else '')) for r in rows)
g=[(y-x).total_seconds() for x,y in zip(t,t[1:])]
def q(a):
 a=sorted(a);return [a[int(p*(len(a)-1))] for p in (.1,.5,.9,.99)]
print(json.dumps(dict(url=url,sha256=hashlib.sha256(b).hexdigest(),n=len(rows),context=q([int(r[1])for r in rows]),output=q([int(r[2])for r in rows]),gap=q(g),gap_cv=st.pstdev(g)/st.mean(g),zero=g.count(0),start=str(t[0]),end=str(t[-1]))))
