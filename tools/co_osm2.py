"""Rebuild the Colorado road cells with OpenStreetMap as the geometry reference (same scheme as Montana, Nov 2026).
Priorities (0 best): MVUM / BLM / COTREX atlas lines 0, OSM roads and tracks 1.5, TIGER highways 2, TIGER county roads 3,
OSM trails 5.5. Lower-priority lines keep only real gaps (offset slivers and short stubs dropped, see mt_build.dedupe).
Usage: python3 co_osm2.py /home/claude/data/osm/osm_co_all.json"""
import json,glob,os,sys,subprocess,numpy as np
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from mt_build import merge2,_dp
X0,Y0=-109.1,41.05;ROOT=os.path.dirname(os.path.abspath(__file__))+'/../docs/'
BACK='/home/claude/data/co_atlas_lines.json'
if not os.path.exists(BACK):   # first run: save the non-OSM atlas lines so reruns don't depend on already-merged cells
    keep=[];seen=set()
    for fn in sorted(glob.glob(ROOT+'roads/r*.json')):
        r=json.load(open(fn));q=r['q']
        for l in r['ln'].split('\n'):
            t=l.split(' ');h=t[0].split(',');g=int(h[0])
            if g in seen:continue
            seen.add(g);inf=r['info'][int(h[2])]
            if 'OpenStreetMap' in inf:continue
            c=int(h[1]);x=int(h[3]);y=int(h[4]);p=[(round(X0+x/q,6),round(Y0-y/q,6))]
            for s in t[1:]:
                a,b=s.split(',');x+=int(a);y+=int(b);p.append((round(X0+x/q,6),round(Y0-y/q,6)))
            keep.append([c,inf,p])
    json.dump(keep,open(BACK,'w'),separators=(',',':'))
lines=[]
for c,inf,p in json.load(open(BACK)):
    lines.append((c,inf,np.array(p),3 if c==9 else 2 if c in (7,8) else 0))
print('atlas lines',len(lines))
def mlen(a):return float(np.hypot(np.diff(a[:,0])*85600,np.diff(a[:,1])*111320).sum())
n=ns=0
for o in json.load(open(sys.argv[1])):
    a=np.array(o[2])
    if a[:,0].max()<X0 or a[:,0].min()>-104.0 or a[:,1].max()<36.95 or a[:,1].min()>Y0:continue
    if len(o)==4:
        if o[3]=='S' and mlen(a)<250:ns+=1;continue
        pr=1.5
    else:pr=1.5 if o[0] in (5,10) else 5.5
    lines.append((o[0],o[1],a,pr));n+=1
print('osm lines',n,'short service dropped',ns,flush=True)
out=merge2(lines)
tab={};enc=[]
for c,inf,p in out:
    p=_dp(np.asarray(p),K=.77);i=tab.setdefault(inf,len(tab))
    x0=round((p[0][0]-X0)*1e5);y0=round((Y0-p[0][1])*1e5);s=[f"{c},{i},{x0},{y0}"];px,py=x0,y0
    for x,y in p[1:]:
        X=round((x-X0)*1e5);Y=round((Y0-y)*1e5)
        if X==px and Y==py:continue
        s.append(f"{X-px},{Y-py}");px,py=X,Y
    if len(s)>1:enc.append(' '.join(s))
json.dump({'q':100000,'info':list(tab.keys()),'ln':'\n'.join(enc)},open('/home/claude/data/co_roads_osm.json','w'),separators=(',',':'))
subprocess.run(['python3',ROOT+'../tools/roads_cells.py','/home/claude/data/co_roads_osm.json',ROOT+'roads'])
print('lines',len(enc))
