"""Split app/roads.json (from roads2_hr.py, q=1e5) into 1-degree cells docs/roads/r{-lon}_{lat}.json.
Each line keeps a global id so lines crossing cells are drawn once."""
import json,math,os,collections,sys
src,dst=sys.argv[1],sys.argv[2]
MINOR={5,6,10}   # closed roads, foot/horse trails, other roads/tracks: separate 'm' files loaded only when zoomed in
GX0,GY0=(float(sys.argv[3]),float(sys.argv[4])) if len(sys.argv)>4 else (-109.1,41.05)
d=json.load(open(src));Q=d['q'];info=d['info']
out=collections.defaultdict(list);used=collections.defaultdict(set)
for gid,l in enumerate(d['ln'].split('\n')):
    t=l.split(' ');c,i,x0,y0=map(int,t[0].split(','));x,y=x0,y0;xs=[x];ys=[y]
    for q in t[1:]:
        a,b=map(int,q.split(','));x+=a;y+=b;xs.append(x);ys.append(y)
    lo0=GX0+min(xs)/Q;lo1=GX0+max(xs)/Q;la0=GY0-max(ys)/Q;la1=GY0-min(ys)/Q
    for cx in range(math.floor(lo0),math.floor(lo1)+1):
        for cy in range(math.floor(la0),math.floor(la1)+1):
            k=(cx,cy,'m' if c in MINOR else '')
            out[k].append((gid,c,i,l.split(' ',1)[1] if ' ' in l else '',x0,y0));used[k].add(i)
os.makedirs(dst,exist_ok=True)
for (cx,cy,sfx),ls in out.items():
    loc={i:k for k,i in enumerate(sorted(used[(cx,cy,sfx)]))}
    ln='\n'.join(f"{g},{c},{loc[i]},{x0},{y0}"+(' '+rest if rest else '') for g,c,i,rest,x0,y0 in ls)
    json.dump({'q':Q,'info':[info[i] for i in sorted(used[(cx,cy,sfx)])],'ln':ln},open(f'{dst}/r{-cx}_{cy}{sfx}.json','w'),separators=(',',':'))
print('cells',len(out))
