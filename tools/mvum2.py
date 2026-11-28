import json,re,collections
raw=json.load(open('data/mvum_raw.json'))
def openon(v,dates,md=(10,20)):
    if v is None or str(v).lower()!='open': return False
    if not dates: return True
    ok=False
    for a,b in re.findall(r'(\d\d/\d\d)\s*-\s*(\d\d/\d\d)',dates):
        a=tuple(map(int,a.split('/')));b=tuple(map(int,b.split('/')))
        ok |= (a<=md<=b) if a<=b else (md>=a or md<=b)
    return ok if re.search(r'\d\d/\d\d',dates) else True
def g(a,k): return a.get(k)
cls=collections.Counter();lines=[];names=[]
for L,fs in raw.items():
    for f in fs:
        a=f['attributes'];geo=f.get('geometry')
        if not geo: continue
        hl=openon(g(a,'passengervehicle'),g(a,'passengervehicle_datesopen')) or openon(g(a,'highclearancevehicle'),g(a,'highclearancevehicle_datesopen'))
        sx=openon(g(a,'other_ohv_gt50inches'),g(a,'other_ohv_gt50_datesopen')) or openon(g(a,'fourwd_gt50inches'),g(a,'fourwd_gt50_datesopen'))
        at=openon(g(a,'atv'),g(a,'atv_datesopen')) or openon(g(a,'other_ohv_lt50inches'),g(a,'other_ohv_lt50_datesopen'))
        mo=openon(g(a,'motorcycle'),g(a,'motorcycle_datesopen'))
        anyv=hl or sx or at or mo or any(openon(v,None) for k,v in a.items() if k.endswith(('vehicle','inches','atv','motorcycle','ohv','truck')) and False)
        if L=='1':
            c=1 if (hl and sx) else 0 if hl else 1 if sx else 3 if (at or mo) else 5
        else:
            c=2 if sx else 3 if at else 4 if mo else 5
        # c: 0 road highway-legal only, 1 road open to side-by-sides, 2 trail open to side-by-sides, 3 trail/road ATV <=50in, 4 motorcycle only, 5 closed to motor vehicles on Oct 20
        sxd=g(a,'other_ohv_gt50_datesopen') or g(a,'fourwd_gt50_datesopen') or ''
        hld=g(a,'highclearancevehicle_datesopen') or g(a,'passengervehicle_datesopen') or ''
        cls[c]+=1
        nm=(a.get('name') or '').strip(); rid=(a.get('id') or '').strip()
        lab=(f"{'FSR' if L=='1' else 'Trail'} {rid}"+(f" {nm.title()}" if nm and nm.upper()!=rid.upper() else '')).strip()
        info=lab+'|'+(hld if L=='1' else '')+'|'+(sxd if sx or L=='2' else '')+'|'+(g(a,'atv_datesopen') or '')
        for path in geo['paths']:
            lines.append((c,info,path))
print(cls,len(lines),sum(len(p) for _,_,p in lines))
# encode: string table for info, delta-encoded 1e-4 ints
tab={};enc=[]
for c,info,p in lines:
    i=tab.setdefault(info,len(tab))
    x0=round((p[0][0]+109.1)*1e4);y0=round((41.05-p[0][1])*1e4);s=[f"{c},{i},{x0},{y0}"];px,py=x0,y0
    for x,y in p[1:]:
        X=round((x+109.1)*1e4);Y=round((41.05-y)*1e4)
        if X==px and Y==py: continue
        s.append(f"{X-px},{Y-py}");px,py=X,Y
    enc.append(' '.join(s))
json.dump({'info':list(tab.keys()),'ln':'\n'.join(enc)},open('app/roads.json','w'),separators=(',',':'))
import os;print(os.path.getsize('app/roads.json'))
