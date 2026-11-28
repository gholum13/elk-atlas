"""Build docs/cpwacc.txt from CPWAdminData FeatureServer/5 (CPW Managed Properties, public access only).
Line: TYPE|Name|URL:ring|ring  (rings: first point absolute, then deltas; units 1e-5 deg from -109.1 / 41.05). ~2 m Douglas-Peucker."""
import json,sys,math
src,out=sys.argv[1],sys.argv[2];TOL=2/111320;K=math.cos(math.radians(39));Q=1e5
def dp(pts):
    if len(pts)<4:return pts
    keep=[False]*len(pts);keep[0]=keep[-1]=True;st=[(0,len(pts)-1)]
    while st:
        i,j=st.pop();ax,ay=pts[i][0]*K,pts[i][1];bx,by=pts[j][0]*K,pts[j][1];dx,dy=bx-ax,by-ay;L=math.hypot(dx,dy);best,bi=-1,-1
        for k in range(i+1,j):
            px,py=pts[k][0]*K,pts[k][1];d=abs(dy*px-dx*py+bx*ay-by*ax)/L if L>0 else math.hypot(px-ax,py-ay)
            if d>best:best,bi=d,k
        if best>TOL:keep[bi]=True;st+=[(i,bi),(bi,j)]
    return [p for p,k in zip(pts,keep) if k]
lines=[];nv=0
for f in json.load(open(src))['features']:
    g=f['geometry'];p=f['properties']
    if not g:continue
    rs=g['coordinates'] if g['type']=='Polygon' else [r for poly in g['coordinates'] for r in poly]
    enc=[]
    for r in rs:
        r=dp(r)
        if len(r)<4:continue
        x=y=0;t=[]
        for q in r:
            X=round((q[0]+109.1)*Q);Y=round((41.05-q[1])*Q);t.append(f'{X-x},{Y-y}');x,y=X,Y;nv+=1
        enc.append(' '.join(t))
    if enc:lines.append(f"{p.get('PropType') or ''}|{(p.get('PropName') or '').replace('|','/')}|{p.get('CPW_URL') or ''}:"+'|'.join(enc))
open(out,'w').write('\n'.join(lines));print('props',len(lines),'verts',nv)
