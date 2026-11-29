"""Build docs/gmuhr.txt: CPW big-game GMU boundaries with shared borders simplified once (topology kept).
Source: CPWAdminData FeatureServer/6 (download to gmu.geojson). Usage: python3 gmu_hr.py gmu.geojson out.txt TOL_M"""
import json,sys,math,collections
src,out,tol_m=sys.argv[1],sys.argv[2],float(sys.argv[3]) if len(sys.argv)>3 else 5
GX0,GY0,LAT=(float(sys.argv[4]),float(sys.argv[5]),float(sys.argv[6])) if len(sys.argv)>6 else (-109.1,41.05,39)
fs=json.load(open(src))['features']
K=math.cos(math.radians(LAT));TOL=tol_m/111320
def rings(f):
    g=f['geometry'];return g['coordinates'] if g['type']=='Polygon' else [r for p in g['coordinates'] for r in p]
R={}
for f in fs:
    u=f['properties']['GMUID'];rs=[]
    for r in rings(f):
        k=[(round(p[0],6),round(p[1],6)) for p in r]
        if k[0]==k[-1]:k=k[:-1]
        d=[k[0]]+[p for i,p in enumerate(k[1:],1) if p!=k[i-1]]
        if len(d)>=3:rs.append(d)
    R.setdefault(u,[]).extend(rs)
edge=collections.defaultdict(set);vc=collections.defaultdict(set)
for u,rs in R.items():
    for r in rs:
        n=len(r)
        for i in range(n):
            a,b=r[i],r[(i+1)%n];edge[(a,b) if a<b else (b,a)].add(u);vc[a].add(u)
def eo(a,b):return frozenset(edge[(a,b) if a<b else (b,a)])
def dp(pts):
    if len(pts)<3:return pts
    keep=[False]*len(pts);keep[0]=keep[-1]=True;st=[(0,len(pts)-1)]
    while st:
        i,j=st.pop();ax,ay=pts[i][0]*K,pts[i][1];bx,by=pts[j][0]*K,pts[j][1];dx,dy=bx-ax,by-ay;L=math.hypot(dx,dy);best,bi=-1,-1
        for k in range(i+1,j):
            px,py=pts[k][0]*K,pts[k][1]
            d=abs(dy*px-dx*py+bx*ay-by*ax)/L if L>0 else math.hypot(px-ax,py-ay)
            if d>best:best,bi=d,k
        if best>TOL:keep[bi]=True;st+=[(i,bi),(bi,j)]
    return [p for p,k in zip(pts,keep) if k]
cache={}
def arc(seq):
    key=tuple(seq);rk=tuple(reversed(seq))
    if key in cache:return cache[key]
    if rk in cache:return list(reversed(cache[rk]))
    s=dp(list(seq));cache[key]=s;return s
O={}
for u,rs in R.items():
    outr=[]
    for r in rs:
        n=len(r)
        node=[len(vc[r[i]])>=3 or eo(r[i-1],r[i])!=eo(r[i],r[(i+1)%n]) for i in range(n)]
        if not any(node):
            # closed ring with uniform neighbours: anchor at min vertex so both sides split identically
            i0=r.index(min(r));rr=r[i0:]+r[:i0];h=len(rr)//2
            s=arc(rr[:h+1])[:-1]+arc(rr[h:]+[rr[0]])[:-1]
        else:
            i0=node.index(True);rr=r[i0:]+r[:i0];nd=node[i0:]+node[:i0];s=[];start=0
            for i in range(1,n+1):
                if i==n or nd[i]:
                    seg=rr[start:i+1] if i<n else rr[start:]+[rr[0]]
                    s+=arc(seg)[:-1];start=i
        if len(s)>=3:outr.append(s)
    O[u]=outr
Q=1e5;lines=[];nv=0
for u in sorted(O):
    parts=[]
    for r in O[u]:
        x=y=0;t=[]
        for p in r+[r[0]]:
            X=round((p[0]-GX0)*Q);Y=round((GY0-p[1])*Q);t.append(f'{X-x},{Y-y}');x,y=X,Y;nv+=1
        parts.append(' '.join(t))
    lines.append(f'{u}:'+'|'.join(parts))
open(out,'w').write('\n'.join(lines));print('units',len(O),'verts',nv,'bytes',len('\n'.join(lines)))
