"""Add simplified wilderness polygons to a state's extra.json so ownership tiles get smooth wilderness edges.
Usage: python3 wild_extra.py <wild.geojson> <extra.json> <x0> <y0>
Encoding (like fires): rings 'x,y dx,dy ...' at 1e4 deg from (x0,y0), rings joined by ';', areas by newline."""
import json,sys
from shapely.geometry import shape
src,dst,X0,Y0=sys.argv[1],sys.argv[2],float(sys.argv[3]),float(sys.argv[4])
out=[]
for f in json.load(open(src))['features']:
    if not f.get('geometry'):continue
    g=shape(f['geometry']).simplify(.00015,preserve_topology=True)
    polys=[g] if g.geom_type=='Polygon' else list(getattr(g,'geoms',[]))
    rs=[]
    for p in polys:
        for r in [p.exterior]+list(p.interiors):
            x=y=0;t=[]
            for lo,la in r.coords:
                X=round((lo-X0)*1e4);Y=round((Y0-la)*1e4)
                if t and X==x and Y==y:continue
                t.append(f'{X-x},{Y-y}' if t else f'{X},{Y}');x,y=X,Y
            if len(t)>=4:rs.append(' '.join(t))
    if rs:out.append(';'.join(rs))
ex=json.load(open(dst));ex['wild']='\n'.join(out);json.dump(ex,open(dst,'w'),separators=(',',':'))
print(dst,len(out),'areas',len(ex['wild'])//1024,'KB')
