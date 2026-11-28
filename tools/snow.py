import json,subprocess,urllib.parse,datetime,collections
A="https://wcc.sc.egov.usda.gov/awdbRestApi/services/v1"
import time
def J(u):
    for t in range(6):
        r=subprocess.run(["curl","-s","-m","240",u],capture_output=True)
        try: return json.loads(r.stdout)
        except Exception: time.sleep(3)
    raise SystemExit('fail '+u)
st=J(A+"/stations?stationTriplets=*:CO:SNTL")
st=[s for s in st if -109.2<s["longitude"]<-104.5 and s["beginDate"]<"2012" and s["endDate"]>"2026"]
print(len(st))
out={}
for i in range(0,len(st),12):
    trip=','.join(s['stationTriplet'] for s in st[i:i+12])
    p={"stationTriplets":trip,"elements":"SNWD","duration":"DAILY","beginDate":"2010-10-01","endDate":"2025-11-30","periodRef":"END"}
    d=J(A+"/data?"+urllib.parse.urlencode(p))
    for e in d:
        vals={}
        for dd in e['data']:
            for v in dd['values']:
                if v.get('value') is not None: vals[v['date'][:10]]=v['value']
        out[e['stationTriplet']]=vals
    print(i,len(out),flush=True)
res=[]
for s in st:
    v=out.get(s['stationTriplet'],{})
    yrs=[];d20=[];d01=[]
    for y in range(2010,2026):
        a=v.get(f"{y}-10-20");b=v.get(f"{y}-11-01")
        if a is None or b is None: continue
        yrs.append(y);d20.append(a);d01.append(b)
    if len(yrs)<6: continue
    n=len(yrs)
    res.append({'n':s['name'],'lat':s['latitude'],'lng':s['longitude'],'el':round(s['elevation']),'yrs':n,
      'p20':round(sum(x>=6 for x in d20)/n,2),'p01':round(sum(x>=6 for x in d01)/n,2),
      'm20':sorted(d20)[n//2],'m01':sorted(d01)[n//2],'x01':max(d01),'last':{str(y):[a,b] for y,a,b in zip(yrs,d20,d01) if y>=2021}})
json.dump(res,open('data/snow.json','w'));print(len(res),res[0])
