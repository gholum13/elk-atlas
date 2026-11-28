import json,numpy as np,re
from rasterio import features
from rasterio.transform import from_origin
from scipy import ndimage
from PIL import Image
CS=.001;NX,NY=4500,4100;T=from_origin(-109.1,41.05,CS,CS)
d=json.load(open('app/data.json'));e=json.load(open('app/extra.json'))
G={}
for ln in d['gmu'].split('\n'):
    u,v=ln.split(':');rings=[]
    for r in v.split('|'):
        x=y=0;pts=[]
        for p in r.split():
            a,b=map(int,p.split(','));x+=a;y+=b;pts.append((-109.1+x*.003,41.05-y*.003))
        rings.append(pts)
    G[int(u)]=rings
lab=features.rasterize([({'type':'Polygon','coordinates':r},u) for u,r in G.items()],out_shape=(NY,NX),transform=T,fill=0,dtype='int32')
own=np.array(Image.open('app/own.png'));c=own&7;pub=((c>=1)&(c<=3))|((own>>3)&1==1);ll=(own>>4)&1
up=lambda img,f:np.array(img)[np.minimum((np.arange(NY)[:,None]*CS/f).astype(int),np.array(img).shape[0]-1),np.minimum((np.arange(NX)[None,:]*CS/f).astype(int),np.array(img).shape[1]-1)]
elk=up(Image.open('app/elkrange.png'),.0025);wolf=up(Image.open('app/wolf.png'),.0025)>0
# access raster: open roads 0-4 + trailheads/campgrounds
r=json.load(open('app/roads.json'));lines=[];segs=[]
for l in r['ln'].split('\n'):
    t=l.split(' ');cl,i,x,y=map(int,t[0].split(','))
    p=[(-109.1+x/1e4,41.05-y/1e4)]
    for q in t[1:]:
        dx,dy=map(int,q.split(','));x+=dx;y+=dy;p.append((-109.1+x/1e4,41.05-y/1e4))
    if cl not in(5,6) and len(p)>1:lines.append(({'type':'LineString','coordinates':p},1))
    if cl in(1,2):segs.append(p)
acc=features.rasterize(lines,out_shape=(NY,NX),transform=T,fill=0,all_touched=True,dtype='uint8')
pts=[]
for ln in d['pts'].split('\n'):
    m=re.match(r'^(\w)(\d+),(\d+),',ln);pts.append((-109.1+int(m.group(2))*.002,41.05-int(m.group(3))*.002))
pts+=[(p[2],p[3]) for p in e['th2']]
for lo,la in pts:
    x=int((lo+109.1)/CS);y=int((41.05-la)/CS)
    if 0<=x<NX and 0<=y<NY:acc[y,x]=1
dist=ndimage.distance_transform_edt(acc==0,sampling=(111.2,111.2*np.cos(np.radians(39))))
rem=pub&(dist>1609)
# burns since 2010
fl=[]
for f in e['fires'].split('\n'):
    n,yr,ac,rs=f.split('|')
    if int(yr)<2010:continue
    rings=[]
    for rr in rs.split(';'):
        t=rr.split(' ');x,y=map(int,t[0].split(','));pp=[(-109.1+x/1e3,41.05-y/1e3)]
        for q in t[1:]:
            dx,dy=map(int,q.split(','));x+=dx;y+=dy;pp.append((-109.1+x/1e3,41.05-y/1e3))
        if len(pp)>=4:rings.append(pp)
    if rings:fl.append(({'type':'Polygon','coordinates':rings},1))
burn=features.rasterize(fl,out_shape=(NY,NX),transform=T,fill=0,dtype='uint8')==1
# sxs miles per unit by segment midpoint
sx={}
for p in segs:
    for a,b in zip(p,p[1:]):
        mx,my=(a[0]+b[0])/2,(a[1]+b[1])/2;x=int((mx+109.1)/CS);y=int((41.05-my)/CS)
        if 0<=x<NX and 0<=y<NY and lab[y,x]:
            u=int(lab[y,x]);sx[u]=sx.get(u,0)+np.hypot((b[0]-a[0])*np.cos(np.radians(my)),b[1]-a[1])*69.09
snow=e['snow'];ux={}
cell_acres=(CS*111320)*(CS*111320*np.cos(np.radians(39)))/4046.86
idx=ndimage.find_objects(lab)
for u in G:
    sl=idx[u-1] if u-1<len(idx) else None
    if sl is None:continue
    m=lab[sl]==u;n=m.sum()
    if n==0:continue
    pu=(pub[sl]&m).sum()
    E=elk[sl][m]
    sqmi=n*cell_acres/640
    allp=np.vstack([np.array(r) for r in G[u]]);cx,cy=allp.mean(0)
    near=sorted(snow,key=lambda s:np.hypot((s['lng']-cx)*.77,s['lat']-cy))[:2]
    ux[u]=dict(sr=round(float(((E>>0)&1).mean()),3),sc=round(float(((E>>1)&1).mean()),3),wr=round(float(((E>>3)&1).mean()),3),
      sxs=round(sx.get(u,0)/sqmi*10,2),rem=round(float((rem[sl]&m).sum()/max(pu,1)),3),remA=int((rem[sl]&m).sum()*cell_acres),
      burn=round(float((burn[sl]&m).mean()),3),snow=round(float(np.mean([s['p01'] for s in near])),2),wolf=round(float((wolf[sl]&m).mean()),3),
      ll=int((ll[sl].astype(bool)&m).sum()*cell_acres))
d['ux']=ux;json.dump(d,open('app/data.json','w'),separators=(',',':'))
for u in (421,41,12,24,61):print(u,ux.get(u))
