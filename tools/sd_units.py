"""South Dakota East River deer units, built from Census county lines and the GFP unit descriptions
(Deer Unit Descriptions, updated Aug. 19, 2026). Most units are a county; 59A/59B split Sully County at US 83;
13L is the Brule Bottom, Pease and Boyer GPAs (PAD-US; the adjoining Corps lands in the description are not drawn);
refuges and parks the descriptions exclude are cut out. Approximate: GFP's own boundary file isn't public.
Writes /home/claude/data/sd/units.geojson with property UNIT."""
import json,re
from shapely.geometry import shape,mapping,LineString,box
from shapely.ops import unary_union,split,linemerge
D='/home/claude/data/sd/'
C={'01A':'Minnehaha','03A':'Brown','04A':'Beadle','05A':'Codington','06A':'Brookings','07A':'Yankton','08A':'Davison','10A':'Aurora','12A':'Bon Homme',
 '13A':'Brule','14A':'Buffalo','16A':'Campbell','17A':'Charles Mix','18A':'Clark','19A':'Clay','22A':'Day','23A':'Deuel','25A':'Douglas','26A':'Edmunds',
 '28A':'Faulk','29A':'Grant','32A':'Hamlin','33A':'Hand','34A':'Hanson','36A':'Hughes','37A':'Hutchinson','38A':'Hyde','40A':'Jerauld','42A':'Kingsbury',
 '43A':'Lake','44A':'Lincoln','46A':'McCook','47A':'McPherson','48A':'Marshall','51A':'Miner','52A':'Moody','54A':'Potter','55A':'Roberts','56A':'Sanborn',
 '57A':'Spink','59A':'Sully','59B':'Sully','61A':'Turner','62A':'Union','63A':'Walworth','13L':'Brule (Brule Bottom, Pease and Boyer GPAs)'}
cty={f['properties']['BASENAME']:shape(f['geometry']).buffer(0) for f in json.load(open(D+'counties.geojson'))['features']}
pad=json.load(open(D+'padus.geojson'))['features']
def pu(rx,mang=None):
    g=[shape(f['geometry']).buffer(0) for f in pad if f['geometry'] and re.search(rx,f['properties'].get('Unit_Nm') or '',re.I) and (mang is None or f['properties'].get('Mang_Name')==mang)]
    return unary_union(g) if g else None
U={k:cty[v] for k,v in C.items() if v in cty}
# Sully: US 83
r=[shape(f['geometry']) for f in json.load(open(D+'tsec.geojson'))['features'] if (f['properties'].get('NAME') or '')=='US Hwy 83']
s=cty['Sully'];x0,y0,x1,y1=s.bounds
l=unary_union([g for g in r if g.intersects(s.buffer(.2))]);l=linemerge(l) if l.geom_type=='MultiLineString' else l
if l.geom_type=='MultiLineString':l=max(l.geoms,key=lambda g:g.length)
cs=list(l.coords);cs.sort(key=lambda c:-c[1]);cs=[(cs[0][0],y1+.5)]+cs+[(cs[-1][0],y0-.5)]
parts=split(s,LineString(cs)).geoms;w=[p for p in parts if p.centroid.x<LineString(cs).centroid.x];e=[p for p in parts if p not in w]
U['59A']=unary_union(w);U['59B']=unary_union(e)
# 13L and exclusions
l13=unary_union([g for g in [pu('Brule Bottom'),pu('^Pease Game'),pu('Boyer Game')] if g]).intersection(unary_union([cty['Brule'],cty['Buffalo']]))
U['13L']=l13;U['13A']=U['13A'].difference(l13);U['14A']=U['14A'].difference(l13)
for k,rx,m in [('03A','Sand Lake National Wildlife','FWS'),('17A','Lake Andes National Wildlife','FWS'),('22A','Waubay National Wildlife','FWS'),('36A','^Farm Island|Laframboise',None),('44A','^Newton Hills',None)]:
    g=pu(rx,m)
    if g:U[k]=U[k].difference(g.buffer(0))
for k,g in U.items():print(k,round(g.area*3500),g.geom_type)
json.dump({'type':'FeatureCollection','features':[{'type':'Feature','properties':{'UNIT':k,'NAME':C[k]},'geometry':mapping(g.simplify(.0003))} for k,g in sorted(U.items())]},open(D+'units.geojson','w'))
