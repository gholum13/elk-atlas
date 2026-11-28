import json,re,collections
exec(open('mvum2.py').read().split("print(cls")[0].replace("raw=json.load(open('data/mvum_raw.json'))","raw=json.load(open('data/mvum_raw.json'))"))
# lines: (c,info,path) from MVUM; info "lab|hl|sx|atv"
mv=[(c,info+'|',p) for c,info,p in lines]
lines=[]
for fn,c in (('data/blm/tcty.json',9),('data/blm/tsec.json',8),('data/blm/tprim.json',7)):
    for f in json.load(open(fn)):
        a=f['attributes'];geo=f.get('geometry')
        if not geo:continue
        nm=(a.get('NAME') or '').strip() or ('County road' if c==9 else 'Highway')
        for path in geo['paths']:lines.append((c,f"{nm}||||",path))
lines+=mv
g=json.load(open('data/blm/gtlf.json'));cnt=collections.Counter()
for f in g:
    a=f['attributes'];geo=f.get('geometry')
    if not geo:continue
    m=(a.get('PLAN_ALLOW_MODE_TRNSPRT') or '').strip();des=(a.get('PLAN_OHV_ROUTE_DSGNTN') or '');acc=a.get('PLAN_ACCESS_RSTRCT') or ''
    if des=='Closed' or acc in('Authorized/Permitted User Only','Admin Only','All'):c=5
    elif m in('ALL_MOTO_VEH','TECH_VEH_SHARED','TECH_HI_CLEAR_VEH_ONLY'):c=1
    elif m=='STRT_LGL_VEH':c=0
    elif m=='MTC_ATV_UTV_SHARED':c=2
    elif m=='MTC_ATV_SHARED':c=3
    elif m=='MTC_SHARED':c=4
    elif m in('NON_MOTO_SHARED','EQU_HIK_ONLY','HIK_ONLY','BIKE_HIK_ONLY'):c=6
    else:continue
    nm=(a.get('ROUTE_PRMRY_NM') or '').strip();num=(a.get('ROUTE_PRMRY_NUM') or '').strip()
    lab=('BLM '+(nm.title() if nm and nm.upper() not in('UNKNOWN','N/A') else 'route')+(' '+num if num and num not in nm else '')).strip()
    note='seasonal limits; check the BLM travel map' if (a.get('PLAN_SEASON_RSTRCT_CODE') or '')=='YES' else ''
    if m.startswith('TECH'):note=(note+'; ' if note else '')+'technical 4WD route'
    cnt[c]+=1
    for path in geo['paths']:lines.append((c,f"{lab}|||{''}|{note}",path))
print('blm',cnt)
t=json.load(open('data/blm/fstrails.json'));n=0
for f in t:
    a=f['attributes'];geo=f.get('geometry')
    if not geo or a.get('terra_motorized')=='Y':continue
    nm=(a.get('trail_name') or '').strip().title();no=(a.get('trail_no') or '').strip()
    lab=f"Trail {no} {nm}".strip()
    n+=1
    for path in geo['paths']:lines.append((6,f"{lab}||||foot and horse",path))
print('fs foot',n,len(lines))
tab={};enc=[]
for c,info,p in lines:
    i=tab.setdefault(info,len(tab))
    x0=round((p[0][0]+109.1)*1e4);y0=round((41.05-p[0][1])*1e4);s=[f"{c},{i},{x0},{y0}"];px,py=x0,y0
    for x,y in p[1:]:
        X=round((x+109.1)*1e4);Y=round((41.05-y)*1e4)
        if X==px and Y==py:continue
        s.append(f"{X-px},{Y-py}");px,py=X,Y
    if len(s)>1:enc.append(' '.join(s))
json.dump({'info':list(tab.keys()),'ln':'\n'.join(enc)},open('app/roads.json','w'),separators=(',',':'))
import os;print(os.path.getsize('app/roads.json'))
