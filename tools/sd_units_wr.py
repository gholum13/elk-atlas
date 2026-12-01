"""South Dakota West River deer units and Black Hills unit BH1, from Census county lines, PAD-US, OpenStreetMap roads and
rivers, and GFP's written unit descriptions (Deer Unit Descriptions, Aug. 19, 2026). Approximate: GFP's own boundary file
isn't public. Simplifications (also in the README):
- BH1 is the Black Hills National Forest, Custer State Park and Wind Cave NP block with private inholdings filled in, plus the
  land between it and I-90 north of Rapid City; its east and south edges follow that block rather than US 16 and the county
  roads to Dewey.
- 21B's south edge is a straight line at about 43.70 N (Custer Co. Rd 101 and the T6S section lines); 49A/49B's east line is New Underwood Rd carried north to US 212.
- 35L is Custer National Forest land in Harding County west pieces (West Short Pines, Long Pines) left out; 27L is the GFP
  land on the west side of Angostura Reservoir; 45D is the box in the description, with a straight west reservation edge.
- Custer State Park, Wind Cave NP, Mount Rushmore and Jewel Cave are closed and not in any unit; Rapid City is left out.
Appends to /home/claude/data/sd/units.geojson (run tools/sd_units.py first)."""
import json,re,math
from shapely.geometry import shape,mapping,LineString,Polygon,Point,MultiLineString
from shapely.ops import unary_union,polygonize,linemerge,nearest_points
D='/home/claude/data/sd/'
cty={f['properties']['BASENAME']:shape(f['geometry']).buffer(0) for f in json.load(open(D+'counties.geojson'))['features']}
pad=json.load(open(D+'padus.geojson'))['features']
O=json.load(open(D+'wr/osm.json'))
def pu(rx,mang=None,clip=None):
    g=[shape(f['geometry']).buffer(0) for f in pad if f['geometry'] and re.search(rx,f['properties'].get('Unit_Nm') or '',re.I) and (mang is None or f['properties'].get('Mang_Name')==mang)]
    g=unary_union(g) if g else Polygon()
    return g.intersection(clip) if clip is not None else g
def road(ref=None,name=None,within=None):
    ls=[LineString(p) for r,n,h,p in O['road'] if (ref and ref in [x.strip() for x in r.split(';')]) or (name and re.search(name,n))]
    g=unary_union(ls)
    return g.intersection(within) if within is not None else g
def river(n,within=None):
    g=unary_union([LineString(p) for nm,p in O['river'] if nm==n]);return g.intersection(within) if within is not None else g
def main(g):
    """longest connected piece, as one LineString"""
    if g.is_empty:raise ValueError('empty line')
    m=linemerge(g) if g.geom_type!='LineString' else g
    if m.geom_type=='LineString':return m
    # chain pieces end to end by proximity
    ps=sorted(m.geoms,key=lambda q:-q.length);cur=list(ps[0].coords);rest=ps[1:]
    while rest:
        best=None
        for q in rest:
            c=list(q.coords)
            for a,b,rev,front in [(cur[-1],c[0],False,False),(cur[-1],c[-1],True,False),(cur[0],c[-1],False,True),(cur[0],c[0],True,True)]:
                d=math.dist(a,b)
                if best is None or d<best[0]:best=(d,q,rev,front)
        d,q,rev,front=best
        if d>.08:break
        c=list(q.coords)[::-1] if rev else list(q.coords)
        cur=c+cur if front else cur+c;rest.remove(q)
    return LineString(cur)
def fnl(g,ew=True,step=.01):
    """a single-valued centerline: y as a function of x (ew) or x as a function of y, averaged in step-degree bins.
    Handles divided highways and braided channels, which don't merge into one line."""
    import collections
    pts=[c for q in getattr(g,'geoms',[g]) for c in q.coords]
    if not pts:raise ValueError('empty line')
    b=collections.defaultdict(list)
    for x,y in pts:b[round((x if ew else y)/step)].append(y if ew else x)
    ks=sorted(b);c=[(k*step,sum(b[k])/len(b[k])) if ew else (sum(b[k])/len(b[k]),k*step) for k in ks]
    return LineString(c)
def ext(l,k=.3):
    c=list(l.coords);a,b=c[0],c[1];y,z=c[-2],c[-1]
    def go(p,q):
        dx,dy=p[0]-q[0],p[1]-q[1];L=math.hypot(dx,dy) or 1;return (p[0]+dx/L*k,p[1]+dy/L*k)
    return LineString([go(a,b)]+c+[go(z,y)])
def orient(l,ew=True):
    c=list(l.coords);return LineString(c if (c[0][0]<c[-1][0] if ew else c[0][1]<c[-1][1]) else c[::-1])
def left(p,l):
    """True if p is left of oriented line l (north of a W->E line, west of a S->N line)"""
    d=l.project(p);a=l.interpolate(max(0,d-1e-4));b=l.interpolate(min(l.length,d+1e-4))
    if a.equals(b):a=l.interpolate(max(0,d-1e-3));b=l.interpolate(min(l.length,d+1e-3))
    return (b.x-a.x)*(p.y-a.y)-(b.y-a.y)*(p.x-a.x)>0
def faces(poly,lines):
    u=unary_union([poly.boundary]+[ext(l).intersection(poly.buffer(.05)) for l in lines])
    return [f for f in polygonize(u) if poly.buffer(1e-9).contains(f.representative_point())]
U={};NAME={}
def add(k,g,name):
    g=g.buffer(0)
    if g.is_empty:return
    U[k]=unary_union([U[k],g]) if k in U else g;NAME[k]=name
# ---- closed areas and lines used more than once
closed=unary_union([pu('^Custer State Park$'),pu('^Wind Cave National Park$','NPS'),pu('^Mount Rushmore National Memorial$','NPS'),pu('^Jewel Cave National Monument$')])
i90=fnl(road('I 90',within=unary_union([cty[c] for c in ['Lawrence','Meade','Pennington','Butte']]).buffer(.1)))
rapid=[shape(f['geometry']) for f in json.load(open(D+'urban.geojson'))['features'] if 'Rapid City' in f['properties']['NAME']]
rapid=unary_union(rapid) if rapid else Polygon()
# ---- BH1
C5=unary_union([cty[c] for c in ['Custer','Fall River','Lawrence','Meade','Pennington']])
core=unary_union([pu('^Black Hills National Forest$','USFS',C5),closed])
# the forest, parks and their private inholdings (closing by ~4 km), then: north of Rapid City everything south of I-90
# within ~15 km of that block; south of Rapid City just the block (its east edge stands in for US 16 / BHNF / CSP / WCNP).
blk=unary_union([Polygon(q.exterior) for q in getattr(core,'geoms',[core]) if q.area>.0005]).buffer(.04).buffer(-.04).intersection(C5)
south_i90=unary_union([f for f in faces(C5,[i90]) if not left(f.representative_point(),i90)])
north=Polygon([(-104.1,44.06),(-102.9,44.06),(-102.9,45),(-104.1,45)])
bh=unary_union([blk,south_i90.intersection(blk.buffer(.15)).intersection(north)])
add('BH1',bh.difference(closed),'Black Hills')
# ---- simple counties
for k,c in [('20A','Corson'),('30A','Gregory'),('31A','Haakon'),('50A','Mellette'),('60A','Tripp'),('64A','Ziebach'),('65A','Oglala Lakota'),('67A','Todd')]:add(k,cty[c],c)
lm=pu('Little Moreau',clip=cty['Dewey']);add('24B',lm,'Dewey, Little Moreau');add('24A',cty['Dewey'].difference(lm),'Dewey')
# Bennett, US 18
us18b=fnl(road('US 18',within=cty['Bennett'].buffer(.05)));lac=pu('Lacreek')
for f in faces(cty['Bennett'],[us18b]):
    add('11A' if left(f.representative_point(),us18b) else '11B',f.difference(lac),'North Bennett' if left(f.representative_point(),us18b) else 'South Bennett')
# Butte (US 212 / SD 79) and Lawrence north of I-90
B=cty['Butte'];u212=fnl(road('US 212',within=B.buffer(.05)));s79=fnl(road('SD 79',within=B.buffer(.05)),False)
for f in faces(B,[u212,s79]):
    p=f.representative_point();add('15B' if (not left(p,u212) and left(p,s79)) else '15A',f,'Butte' if (not left(p,u212) and left(p,s79)) is False else 'Southwest Butte / North Lawrence')
for f in faces(cty['Lawrence'],[i90]):
    if left(f.representative_point(),i90):add('15B',f,'Southwest Butte / North Lawrence')
# Harding: US 85, Custer NF (35L, without the west pieces = West Short Pines / Long Pines)
H=cty['Harding'];cnf=pu('Custer National Forest',clip=H)
cnf=unary_union([q for q in getattr(cnf,'geoms',[cnf]) if q.representative_point().x>-103.9]) if not cnf.is_empty else cnf
u85=fnl(road('US 85',within=H.buffer(.05)),False)
for f in faces(H,[u85]):
    w=left(f.representative_point(),u85);add('35A' if w else '35C',f.difference(cnf),'West Harding' if w else 'East Harding')
add('35L',cnf,'Harding, Custer National Forest')
# Perkins SD 20; Meade north of US 212 -> 53C
P=cty['Perkins'];s20=fnl(road('SD 20',within=P.buffer(.05)))
for f in faces(P,[s20]):
    n=left(f.representative_point(),s20);add('53A' if n else '53C',f,'Perkins' if n else 'South Perkins / North Meade')
# Jackson, White River
J=cty['Jackson'];wr=fnl(river('White River',J.buffer(.05)))
for f in faces(J,[wr]):
    n=left(f.representative_point(),wr);add('39A' if n else '39B',f,'North Jackson' if n else 'South Jackson')
# Lower Brule reservation, 45C/45D, Lyman SD 47, Stanley, Jones
res=pu('^Lower Brule Reservation$')
pts=list(res.convex_hull.exterior.coords);xmin=min(x for x,y in pts)
west=[p for p in pts if p[0]<xmin+.08];NW=max(west,key=lambda p:p[1]);SW=min(west,key=lambda p:p[1])
mx=1/(69.17*math.cos(math.radians(NW[1])));my=1/69.0
box45d=Polygon([NW,(NW[0]-18*mx,NW[1]),(NW[0]-18*mx,NW[1]-20*my),(NW[0]+1*mx,NW[1]-20*my),(NW[0]+1*mx,NW[1]-18.5*my),SW,NW]).buffer(0).difference(res)
L3=unary_union([cty['Lyman'],cty['Stanley'],cty['Jones']])
add('45D',box45d.intersection(L3),'Fort Pierre National Grassland area')
add('45C',res.intersection(unary_union([cty['Lyman'],cty['Stanley']])),'Lower Brule Reservation (non-tribal land)')
Ly=cty['Lyman'].difference(res).difference(box45d);s47=fnl(road('SD 47',within=cty['Lyman'].buffer(.05)),False)
for f in faces(Ly,[s47]):
    w=left(f.representative_point(),s47);add('45A' if w else '45B',f,'South and Central Lyman' if w else 'Southeast Lyman')
add('58A',cty['Stanley'].difference(res).difference(box45d),'Stanley')
add('41A',cty['Jones'].difference(box45d),'Jones')
# Meade / Pennington: I-90, New Underwood Rd carried north, Belle Fourche + Cheyenne rivers
MP=unary_union([cty['Meade'],cty['Pennington']])
nu=main(road(name='New Underwood Road',within=MP.buffer(.05)));x_nu=sum(x for x,y in nu.coords)/len(nu.coords)
nuL=LineString([(x_nu,43.9),(x_nu,45.3)])
bf=river('Belle Fourche River',cty['Meade'].buffer(.05));xbf=max(c[0] for q in getattr(bf,'geoms',[bf]) for c in q.coords)
bfc=fnl(unary_union([bf,river('Cheyenne River',cty['Meade'].buffer(.03)).intersection(Polygon([(xbf-.01,43),(-100,43),(-100,46),(xbf-.01,46)]))]))
chy=fnl(river('Cheyenne River',cty['Pennington'].buffer(.05)))
s79p=fnl(road('SD 79',within=unary_union([cty['Pennington'],cty['Custer']]).buffer(.05)),False)
m212=fnl(road('US 212',within=cty['Meade'].buffer(.05)))
for f in faces(cty['Meade'].difference(bh),[i90,nuL,bfc,m212]):
    p=f.representative_point()
    if left(p,m212):add('53C',f,'South Perkins / North Meade')
    elif left(p,nuL):add('49A',f,'Meade / Northwest Pennington')
    elif left(p,bfc):add('49B',f,'East Meade')
    else:add('02A',f,'East Pennington / Southeast Meade')
for f in faces(cty['Pennington'].difference(bh).difference(rapid),[i90,nuL,chy,s79p]):
    p=f.representative_point()
    if left(p,i90):add('49A' if left(p,nuL) else '02A',f,'Meade / Northwest Pennington' if left(p,nuL) else 'East Pennington / Southeast Meade')
    elif not left(p,chy):add('02C',f,'Southeast Pennington')
    elif not left(p,s79p):add('21A',f,'East Custer / Central Pennington')
    else:add('21B',f,'Central Custer / South Pennington')
# Custer: SD 79, Co. Rd 101 line; Fall River: US 18 / US 385, Hill Ranch (27L)
y101=43.70  # Custer Co. Rd 101 and the T6S R7E section lines the description uses run along about 43.70 N
l101=LineString([(-104.1,y101),(-102.9,y101)])
s79c=fnl(road('SD 79',within=cty['Custer'].buffer(.05)),False)
for f in faces(cty['Custer'].difference(bh).difference(closed),[s79c,l101]):
    p=f.representative_point()
    if not left(p,s79c):add('21A',f,'East Custer / Central Pennington')
    elif left(p,l101):add('21B',f,'Central Custer / South Pennington')
    else:add('27A',f,'North Fall River / South Custer')
FR=cty['Fall River']
hr=unary_union([g for g in [pu('South Dakota Game Fish and Parks - Wildlife Division','SFW',FR),pu('Angostura Reservoir','USBR',FR)] if not g.is_empty])
hr=unary_union([q for q in getattr(hr,'geoms',[hr]) if q.representative_point().x<-103.43 and q.representative_point().y>43.25])
add('27L',hr,'Fall River, Hill Ranch complex')
u18=fnl(road('US 18',within=FR.buffer(.05)));u385=fnl(road('US 385',within=FR.buffer(.05)),False)
for f in faces(FR.difference(bh).difference(closed).difference(hr),[u18,u385]):
    p=f.representative_point()
    add('27A' if (left(p,u18) and left(p,u385)) else '27B',f,'North Fall River / South Custer' if (left(p,u18) and left(p,u385)) else 'South and West Fall River')
# ---- write
fc=json.load(open(D+'units.geojson'));have={f['properties']['UNIT'] for f in fc['features']}
fc['features']=[f for f in fc['features'] if f['properties'].get('REG','E')=='E']
for k,g in sorted(U.items()):
    print(k,NAME[k],round(g.area*3500),g.geom_type)
    fc['features'].append({'type':'Feature','properties':{'UNIT':k,'NAME':NAME[k],'REG':'B' if k=='BH1' else 'W'},'geometry':mapping(g.simplify(.0003))})
json.dump(fc,open(D+'units.geojson','w'))
# sanity: West River counties covered
WRC=['Bennett','Butte','Corson','Custer','Dewey','Fall River','Gregory','Haakon','Harding','Jackson','Jones','Lawrence','Lyman','Meade','Mellette','Oglala Lakota','Pennington','Perkins','Stanley','Todd','Tripp','Ziebach']
allu=unary_union(list(U.values()));gap=unary_union([cty[c] for c in WRC]).difference(allu).difference(closed).difference(rapid).difference(lac).difference(res)
print('uncovered sq mi',round(gap.area*3500),[] if gap.is_empty else [ (round(q.representative_point().x,2),round(q.representative_point().y,2),round(q.area*3500)) for q in sorted(getattr(gap,'geoms',[gap]),key=lambda q:-q.area)[:6]])
ov=sum(U[a].intersection(U[b]).area for a in U for b in U if a<b)*3500;print('overlap sq mi',round(ov,1))
