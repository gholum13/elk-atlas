"""Merge OpenStreetMap trails/tracks into the Colorado road cells (docs/roads/).
Existing atlas lines (MVUM, BLM, COTREX, county roads, highways) always win; OSM keeps only stretches more than ~20 m from them.
Usage: python3 co_osm.py /home/claude/data/osm/osm_co.json"""
import json,glob,os,sys,subprocess,numpy as np
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from mt_build import dedupe,_dp
X0,Y0=-109.1,41.05;ROOT=os.path.dirname(os.path.abspath(__file__))+'/../docs/'
lines=[];info=[];imap={};seen=set()
for fn in sorted(glob.glob(ROOT+'roads/r*.json')):
    r=json.load(open(fn));q=r['q']
    for l in r['ln'].split('\n'):
        t=l.split(' ');h=t[0].split(',');g=int(h[0])
        if g in seen:continue
        seen.add(g);c=int(h[1]);x=int(h[3]);y=int(h[4]);p=[(X0+x/q,Y0-y/q)]
        for s in t[1:]:
            a,b=s.split(',');x+=int(a);y+=int(b);p.append((X0+x/q,Y0-y/q))
        lines.append((c,r['info'][int(h[2])],np.array(p),0))
print('atlas lines',len(lines))
osm=json.load(open(sys.argv[1]));n=0
for c,inf,p in osm:
    a=np.array(p)
    if a[:,0].max()<X0 or a[:,0].min()>-104.0 or a[:,1].max()<36.95 or a[:,1].min()>Y0:continue
    lines.append((c,inf,a,1 if c not in (5,10) else 2));n+=1
print('osm lines',n)
out=dedupe(lines)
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
