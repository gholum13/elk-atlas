"""Deer states other than Minnesota (North Dakota, South Dakota, Iowa), same pipeline as mn_build.py.
Stages: ST=ND python3 deer_build.py land gmu elev veg elk terr msp codes deer roads pois snow fires ux
Grid must match GRIDS[ST] in docs/index.html."""
import json,sys,os,math,re,collections,numpy as np
from PIL import Image
ST=os.environ.get('ST','ND');STC=ST
CFG={'ND':dict(g=(-104.1,49.05,7.6,3.15),lat=47.5,name='North Dakota',ab='ND'),
     'SD':dict(g=(-104.1,46.0,7.75,3.55),lat=44.2,name='South Dakota',ab='SD'),
     'IA':dict(g=(-96.65,43.55,6.55,3.2),lat=42.0,name='Iowa',ab='IA'),
     'WI':dict(g=(-92.95,47.1,6.2,4.65),lat=44.7,name='Wisconsin',ab='WI')}[ST]
X0,Y0,W,H=CFG['g']
OCS,RCS,ECS,VCS,WCS,GCS=.002,.02,.004,.004,.005,.003
LAT=CFG['lat']
OW,OH=round(W/OCS),round(H/OCS)
D=f'/home/claude/data/{ST.lower()}/';OUT=f'/home/claude/elk-atlas/docs/states/{ST.lower()}/'
os.makedirs(OUT,exist_ok=True)
def T(cs):
    from rasterio.transform import from_origin;return from_origin(X0,Y0,cs,cs)
def gj(fn):return json.load(open(D+fn))['features']
def polys(geom):
    if not geom:return []
    if geom['type']=='Polygon':return [geom['coordinates']]
    if geom['type']=='MultiPolygon':return geom['coordinates']
    return []
def raster(shapes,cs,fill=0,dtype='uint8',all_touched=False):
    from rasterio import features
    return features.rasterize(shapes,out_shape=(round(H/cs),round(W/cs)),transform=T(cs),fill=fill,dtype=dtype,all_touched=all_touched)
UIDF={'ND':'UNIT_ID','IA':'BASENAME','SD':'UNIT','WI':'UNIT'}.get(ST,'UNIT_ID')
def ukey(s):
    return [(0,int(t),'') if t.isdigit() else (1,0,t) for t in re.findall(r'\d+|[A-Za-z]+',str(s))]
def ulabels():
    F=gj('units.geojson')
    labs=sorted({str(f['properties'][UIDF]).strip() for f in F},key=ukey)
    if ST=='SD':  # East River units keep the ids they had before West River and the Black Hills were added (Nov 2026)
        e=[l for l in labs if any(str(f['properties'][UIDF]).strip()==l and f['properties'].get('REG','E')=='E' for f in F)]
        labs=e+[l for l in labs if l not in e]
    return {i+1:l for i,l in enumerate(labs)}
def districts():
    from shapely.geometry import shape,mapping
    from shapely.ops import unary_union
    L=ulabels();inv={v:k for k,v in L.items()};parts={}
    for f in gj('units.geojson'):
        if f['geometry']:parts.setdefault(inv[str(f['properties'][UIDF]).strip()],[]).append(shape(f['geometry']).buffer(0))
    return {u:{'type':'Feature','properties':{'lab':L[u]},'geometry':mapping(unary_union(p))} for u,p in parts.items()}
def loadjson(fn,default):
    try:return json.load(open(fn))
    except Exception:return default
DJ=OUT+'data.json'
def dsave(upd):
    d=loadjson(DJ,{});d.update(upd);json.dump(d,open(DJ,'w'),separators=(',',':'))

# ---------------------------------------------------------------- land
def sma():
    import io
    os.makedirs(D+'sma',exist_ok=True)
    B='https://gis.blm.gov/arcgis/rest/services/lands/BLM_Natl_SMA_LimitedScale/MapServer/export'
    for k,ly in [('DOD',21),('BLM',22),('NPS',23),('USFS',24),('USFW',25),('BOR',26),('BIA',27),('OFED',28),('STATE',29),('LOCAL',30)]:
        u=f"{B}?bbox={X0},{Y0-H},{X0+W},{Y0}&bboxSR=4326&imageSR=4326&size={OW},{OH}&format=png32&transparent=true&layers=show:{ly}&dpi=96&f=image"
        im=np.array(Image.open(io.BytesIO(_get(u))).convert('RGBA'));m=im[...,3]>127
        np.save(D+f'sma/{k}.npy',m);print(k,round(float(m.mean()),4),flush=True)
def land():
    G=districts()
    # PAD-US 4.1 manager names -> app classes (state and county forest land shown as class 4, open to hunting unless posted)
    cls={'USFS':2,'BLM':1,'FWS':5,'USACE':5,'SDNR':4,'SFW':4,'SLB':4,'OTHS':4,'CNTY':4,'NPS':7,'DOD':7,'TRIB':7,'SPR':7,'BIA':7,'CITY':0,'UNKL':0,'PVT':0,'NGO':0,'JNT':0,'NRCS':0,'FSA':0}
    ras=np.zeros((OH,OW),np.uint8)
    for c in (7,4,5,1,2):   # later wins (reservation boundaries first: much of the land inside them is national or state forest)
        sh=[(f['geometry'],1) for f in gj('padus.geojson') if f['geometry'] and cls.get(f['properties'].get('Mang_Name'),0)==c and f['properties'].get('FeatClass')!='Easement']
        if sh:ras[raster(sh,OCS)==1]=c
    wild=[(g,1) for f in gj('wild.geojson') for g in [f['geometry']] if g]
    wm=raster(wild,OCS)
    ras[(wm==1)&((ras==1)|(ras==2))]=3
    lab=raster([(f['geometry'],u) for u,f in G.items()],OCS,dtype='int32')
    stm=raster([(f['geometry'],1) for f in gj('state.geojson')],OCS)
    ras[(lab==0)&(stm==1)&(ras!=5)]=7   # tribal lands, parks and other areas outside WGFD hunt areas
    ras[stm==0]=6
    # access bit: FWP WMAs, Block Management, other access programs
    elkok=lambda f:True
    ACCF=[fn for fn in ('plots.geojson','wia.geojson','ihap.geojson','vpa.geojson','dnrl.geojson','cfor.geojson') if os.path.exists(D+fn)]
    acc=[(f['geometry'],1) for fn in ACCF for f in gj(fn) if f['geometry']]
    am=raster(acc,OCS)
    ras=ras|(am.astype(np.uint8)<<3)
    Image.fromarray(ras,'L').save(OUT+'own.png',optimize=True)
    np.save(D+'own.npy',ras);np.save(D+'lab.npy',lab)
    print('own',collections.Counter((ras&7).ravel().tolist()),'acc',float((ras>>3&1).mean()))
    # per-district counts in .005-cell units (app's area formula)
    sc=(OCS/.005)**2;st=[]
    for u in sorted(G):
        m=lab==u;cnt=np.bincount((ras[m]&7),minlength=8)
        st.append(f"{u}:"+",".join(str(round(float(v)*sc,1)).rstrip('0').rstrip('.') for v in cnt))
    # coarse statewide raster (RCS) by majority, run-length coded
    f=round(RCS/OCS);rh,rw=OH//f,OW//f
    cls=(ras&7)[:rh*f,:rw*f].reshape(rh,f,rw,f).transpose(0,2,1,3).reshape(rh,rw,f*f)
    maj=np.apply_along_axis(lambda v:np.bincount(v,minlength=8).argmax(),2,cls)
    accm=((ras>>3)&1)[:rh*f,:rw*f].reshape(rh,f,rw,f).mean((1,3))>.25
    code='.BFWSR_X'
    rows=[]
    for y in range(rh):
        s='';x=0
        while x<rw:
            v=maj[y,x];e=x
            while e+1<rw and maj[y,e+1]==v:e+=1
            n=e-x+1;s+=code[v]+(str(n) if n>1 else '');x=e+1
        rows.append(s)
    cm=[]
    for y in range(rh):
        runs=[];x=0
        while x<rw:
            if accm[y,x]:
                e=x
                while e+1<rw and accm[y,e+1]:e+=1
                runs.append(f"{x}-{e}" if e>x else str(x));x=e+1
            else:x+=1
        if runs:cm.append(f"{y}:"+",".join(runs))
    # access labels + exact polygons (like cpwacc)
    labs=[];accl=[]
    def ring_enc(r):
        x=y=0;t=[]
        for p in r:
            X=round((p[0]-X0)*1e5);Y=round((Y0-p[1])*1e5);t.append(f'{X-x},{Y-y}');x,y=X,Y
        return ' '.join(t)
    for fn,typ,nk,ak,uk in [x for x in (('plots.geojson','PLOTS','Unit_Name','Access_Acres',None),('wia.geojson','WIA','NAME',None,None),('ihap.geojson','IHAP','NAME',None,None),('vpa.geojson','VPA','COUNTY_NAME','PROPERTY_ACRE_AMT','PDF_MAP'),('dnrl.geojson','DNR','PROP_NAME','PROP_ACRES',None),('cfor.geojson','CFOR','FR_PROP_NAME',None,None)) if os.path.exists(D+x[0])]:
        for f in gj(fn):
            p=f['properties'];ps=polys(f['geometry'])
            if not ps or not elkok(f):continue
            nm=(p.get(nk) or p.get('UNITNAME') or p.get('unit_name') if nk else None) or typ
            if typ=='WMA' and 'WMA' not in str(nm):nm=f'{nm} WMA'
            if typ=='PLOTS':nm=f"PLOTS tract ({p.get('County_Name') or ''} County, {p.get('Unit_Type') or 'walk-in'})".replace(' ( County, ','(')
            if typ=='WIH':nm=f"{nm} Walk-In Area"+(f" ({p.get('AccessDates')})" if p.get('AccessDates') else '')
            if typ=='HMA':nm=f"{nm} HMA (permission slip required)"
            if typ=='VPA':nm=f"VPA lease ({str(nm).title()} County)"
            if typ=='CFOR' and 'forest' not in str(nm).lower():nm=f"{str(nm).title()} County Forest"
            big=max(ps,key=lambda q:len(q[0]))[0];cx=sum(q[0] for q in big)/len(big);cy=sum(q[1] for q in big)/len(big)
            from shapely.geometry import shape
            ac=round(shape(f['geometry']).area*(111320**2)*math.cos(math.radians(cy))/4046.86)
            if ak and p.get(ak):ac=int(float(p[ak]))
            nm=str(nm).replace('|','/').strip()
            labs.append(f"{nm}|{typ}|{ac}|{cx:.3f}|{cy:.3f}")
            url=(p.get(uk) if uk else '') or ''
            accl.append(f"{typ}|{nm}|{url}:"+'|'.join(ring_enc(r) for q in ps for r in q))
    open(OUT+'cpwacc.txt','w').write('\n'.join(accl))
    dsave({'stats':'\n'.join(st),'ras':'\n'.join(rows),'cpwMask':';'.join(cm),'cpwLab':'\n'.join(labs)})
    print('labels',len(labs),'ras',rw,rh)

# ---------------------------------------------------------------- districts geometry
def gmu():
    G=districts()
    # coarse .003 delta coding
    lines=[]
    from shapely.geometry import shape
    for u in sorted(G):
        sh=shape(G[u]['geometry']).simplify(.004,preserve_topology=True)
        ps=[sh] if sh.geom_type=='Polygon' else list(sh.geoms)
        parts=[]
        for pg in ps:
            for r in [pg.exterior]+list(pg.interiors):
                x=y=0;t=[]
                for lo,la in list(r.coords)[:-1]:
                    X=round((lo-X0)/GCS);Y=round((Y0-la)/GCS)
                    if t and X==x and Y==y:continue
                    t.append(f'{X-x},{Y-y}');x,y=X,Y
                if len(t)>=3:parts.append(' '.join(t))
        lines.append(f"{u}:"+'|'.join(parts))
    dsave({'gmu':'\n'.join(lines),'ulab':{str(u):G[u]['properties']['lab'] for u in G}})
    # hi-res shared-border file via gmu_hr logic
    fc={"type":"FeatureCollection","features":[{"type":"Feature","properties":{"GMUID":u},"geometry":G[u]['geometry']} for u in G]}
    json.dump(fc,open(D+'hd_gmuid.geojson','w'))
    os.system(f"python3 {os.path.dirname(__file__)}/gmu_hr.py {D}hd_gmuid.geojson {OUT}gmuhr.txt 5 {X0} {Y0} {LAT}")


# ---------------------------------------------------------------- rasters
def _get(u,tries=6):
    import subprocess,time
    for t in range(tries):
        r=subprocess.run(["curl","-s","-m","300",u],capture_output=True)
        if r.stdout[:4] in (b'\x89PNG',b'II*\x00',b'MM\x00*'):return r.stdout
        time.sleep(3*(t+1))
    raise RuntimeError(u[:120])
def elev():
    import io,tifffile
    B="https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer/exportImage"
    nx,ny=round(W/ECS),round(H/ECS);a=np.zeros((ny,nx));step=1000
    for ty in range(0,ny,step):
        for tx in range(0,nx,step):
            w,h=min(step,nx-tx),min(step,ny-ty);bx=X0+tx*ECS;by=Y0-ty*ECS
            u=f"{B}?bbox={bx},{by-h*ECS},{bx+w*ECS},{by}&bboxSR=4326&imageSR=4326&size={w},{h}&format=tiff&pixelType=F32&interpolation=RSP_BilinearInterpolation&compression=LZW&f=image"
            a[ty:ty+h,tx:tx+w]=tifffile.imread(io.BytesIO(_get(u))).astype(float)
    a[a<-100]=0
    ft=np.clip(np.round(a*3.28084),0,65535).astype(np.uint16)
    t10=np.round(ft/10).astype(np.uint16)   # app stores tens of feet (as Colorado's elev2.png)
    rgb=np.zeros(a.shape+(3,),np.uint8);rgb[...,0]=t10>>8;rgb[...,1]=t10&255
    Image.fromarray(rgb,'RGB').save(OUT+'elev2.png',optimize=True)
    for n,lo,la in [('Bismarck ~1680',-100.78,46.81),('Medora ~2270',-103.52,46.91)] if ST=='ND' else []:
        print(n,ft[int((Y0-la)/ECS),int((lo-X0)/ECS)])
def veg():
    import io
    pal={11:'466b9f',12:'d1def8',21:'dec5c5',22:'d99282',23:'eb0000',24:'ab0000',31:'b3ac9f',41:'68ab5f',42:'1c5f2c',43:'b5c58f',52:'ccb879',71:'dfdfc2',81:'dcd939',82:'ab6c28',90:'b8d9eb',95:'6c9fb8'}
    cls={11:1,12:3,21:2,22:2,23:2,24:2,31:3,41:4,42:5,43:6,52:7,71:8,81:9,82:9,90:10,95:10}
    P=np.array([[int(h[i:i+2],16) for i in (0,2,4)] for h in pal.values()]);V=np.array([cls[k] for k in pal])
    nx,ny=round(W/VCS),round(H/VCS);out=np.zeros((ny,nx),np.uint8);step=1500
    B="https://www.mrlc.gov/geoserver/mrlc_display/NLCD_2021_Land_Cover_L48/wms?service=WMS&version=1.1.1&request=GetMap&layers=NLCD_2021_Land_Cover_L48&styles=&srs=EPSG:4326&format=image/png&transparent=true"
    for ty in range(0,ny,step):
        for tx in range(0,nx,step):
            w,h=min(step,nx-tx),min(step,ny-ty);bx=X0+tx*VCS;by=Y0-ty*VCS
            im=np.array(Image.open(io.BytesIO(_get(f"{B}&bbox={bx},{by-h*VCS},{bx+w*VCS},{by}&width={w}&height={h}"))).convert('RGBA')).astype(int)
            d=((im[...,None,:3]-P[None,None])**2).sum(-1);k=d.argmin(-1)
            o=V[k].astype(np.uint8);o[(im[...,3]<128)|(d.min(-1)>300)]=0;out[ty:ty+h,tx:tx+w]=o
    Image.fromarray(out,'L').save(OUT+'veg.png',optimize=True);print('veg',collections.Counter(out.ravel().tolist()))
def elk():
    nx,ny=round(W/WCS),round(H/WCS)
    a=np.zeros((ny,nx),np.uint8)
    F=[f for f in (gj('elkrange.geojson') if os.path.exists(D+'elkrange.geojson') else []) if f['geometry']]
    WIN=('WIN','WYL','SWR')
    for sel,b in ((lambda r:r not in('OUT','UND',''),0),(lambda r:any(w in r for w in WIN),3)):
        m=raster([(f['geometry'],1) for f in F if sel(str(f['properties'].get('RANGE') or ''))],WCS);a|=(m.astype(np.uint8)<<b);print(b,m.mean())
    if not a.any():a[-1,-1]=4   # the app rejects all-zero images (guard against unreadable canvases); bit 2 is unused
    Image.fromarray(a,'L').save(OUT+'elkrange.png',optimize=True)
    w=raster([(f['geometry'],255) for f in (gj('wolf.geojson') if os.path.exists(D+'wolf.geojson') else []) if f['geometry']] or [({'type':'Point','coordinates':[0,0]},0)],WCS)   # wolf trophy game areas (wolves also occur elsewhere as predators)
    if not w.any():w[-1,-1]=1
    Image.fromarray(w,'L').save(OUT+'wolf.png',optimize=True);print('wolf',(w>0).mean())


# ---------------------------------------------------------------- terrain (per district, from terr2.py)
def terr():
    import subprocess,io,tifffile
    from scipy import ndimage
    from PIL import ImageDraw
    from skimage import measure
    from matplotlib.path import Path
    from concurrent.futures import ThreadPoolExecutor
    B="https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer/exportImage"
    os.makedirs(OUT+'terrain',exist_ok=True);os.makedirs(D+'tp',exist_ok=True)
    d=json.load(open(DJ));G={}
    for ln in d['gmu'].split('\n'):
        u,v=ln.split(':');rings=[]
        for r in v.split('|'):
            x=y=0;pts=[]
            for p in r.split():
                a,b=map(int,p.split(','));x+=a;y+=b;pts.append((X0+x*GCS,Y0-y*GCS))
            rings.append(np.array(pts))
        G[int(u)]=rings
    def get(bb,W,H):
        u=f"{B}?bbox={bb[0]},{bb[1]},{bb[2]},{bb[3]}&bboxSR=4326&imageSR=4326&size={W},{H}&format=tiff&pixelType=F32&interpolation=RSP_BilinearInterpolation&compression=LZW&f=image"
        import time
        for t in range(8):
            r=subprocess.run(["curl","-s","-m","240",u],capture_output=True)
            if t: time.sleep(2*t)
            try:
                a=tifffile.imread(io.BytesIO(r.stdout)).astype(float)
                if a.shape==(H,W): return a
            except Exception: pass
        raise RuntimeError('fail')
    stops=[(2000,(222,206,166)),(4000,(214,196,150)),(5500,(201,186,130)),(6000,(176,178,112)),(7000,(140,168,96)),(8000,(86,132,78)),(9500,(52,98,62)),(10000,(128,118,96)),(11500,(150,138,116)),(12800,(168,156,136))]
    def tint(ft):
        e=[s[0] for s in stops];return np.stack([np.interp(ft,e,[s[1][k] for s in stops]) for k in range(3)],-1)
    def one(u):
        pf=D+f'tp/{u}.json'
        if os.path.exists(pf) and not os.environ.get('FORCE'): return json.load(open(pf))
        try: return _one(u)
        except Exception as e: print('FAIL',u,e,flush=True); return [u,None,None]
    def _one(u):
        rings=G[u];allp=np.vstack(rings);x0,y0=allp.min(0);x1,y1=allp.max(0)
        mx=max((x1-x0)*.18,.06);my=max((y1-y0)*.18,.05);bb=[round(x0-mx,4),round(y0-my,4),round(x1+mx,4),round(y1+my,4)]
        kk=np.cos(np.radians((bb[1]+bb[3])/2));ar=(bb[2]-bb[0])*kk/(bb[3]-bb[1])
        W=1300 if ar>=1 else int(1300*ar);H=int(W/ar)
        if H>1300: H=1300;W=int(H*ar)
        z=get(bb,W,H);z[z<-100]=np.nan;z=np.where(np.isnan(z),np.nanmean(z),z)
        mxm=(bb[2]-bb[0])/W*111320*kk;mym=(bb[3]-bb[1])/H*111320
        gy,gx=np.gradient(ndimage.gaussian_filter(z,0.6),mym,mxm)
        slope=np.arctan(np.hypot(gx,gy));asp=np.arctan2(-gx,gy)
        az,alt=np.radians(315),np.radians(42)
        hs=np.clip(np.sin(alt)*np.cos(slope)+np.cos(alt)*np.sin(slope)*np.cos(az-asp),0,1)
        ft=z*3.28084
        rgb=np.clip(tint(ft)*(0.42+0.68*hs[...,None]),0,255).astype(np.uint8)
        im=Image.fromarray(rgb);dr=ImageDraw.Draw(im)
        fs=ndimage.gaussian_filter(ft,1.2)
        step=200 if (bb[2]-bb[0])<0.9 else 250
        for lev in range(int(np.nanmin(fs)//step*step)+step,int(np.nanmax(fs))+1,step):
            idx=lev%1000==0
            for cn in measure.find_contours(fs,lev):
                if len(cn)<8: continue
                dr.line([(p[1],p[0]) for p in cn[::2]],fill=(55,45,34) if idx else (110,98,82),width=1)
        im.save(OUT+f'terrain/t{u}.jpg',quality=74,optimize=True,progressive=True)
        # stats inside unit
        yy,xx=np.mgrid[0:H,0:W];lon=bb[0]+(xx+.5)/W*(bb[2]-bb[0]);la=bb[3]-(yy+.5)/H*(bb[3]-bb[1])
        ins=np.zeros((H,W),bool);P=np.c_[lon.ravel(),la.ravel()]
        for r in rings: ins^=Path(r).contains_points(P).reshape(H,W)
        f2=ft[ins];sl=np.degrees(slope[ins])
        st=[int(f2.min()),int(np.median(f2)),int(f2.max()),round(float((f2>7500).mean()),3),round(float((f2>9500).mean()),3),round(float((sl>30).mean()),3)] if f2.size else None
        json.dump([u,bb,st],open(D+f'tp/{u}.json','w'))
        return u,bb,st
    
    meta={};stats={}
    with ThreadPoolExecutor(6) as ex:
        for i,(u,bb,st) in enumerate(ex.map(one,sorted(G))):
            if bb:meta[u]=bb;stats[u]=st
            if i%20==0:print(i,u,st,flush=True)
    dsave({'terr':meta,'terrStats':stats});print('terr done',len(meta))


# ---------------------------------------------------------------- drive miles from Minneapolis (OSRM) to a public-land point in each district
def msp():
    import subprocess
    from shapely.geometry import shape
    G=districts();own=np.load(D+'own.npy');lab=np.load(D+'lab.npy')
    pts={}
    for u,f in G.items():
        sh=shape(f['geometry']);c=sh.representative_point();pts[u]=(round(c.x,4),round(c.y,4))
    ids=sorted(pts);out={}
    for i in range(0,len(ids),50):
        ch=ids[i:i+50];co=';'.join(['-93.2650,44.9778']+[f"{pts[u][0]},{pts[u][1]}" for u in ch])
        for k in range(5):
            r=subprocess.run(["curl","-s","-m","120",f"https://router.project-osrm.org/table/v1/driving/{co}?sources=0&annotations=distance,duration"],capture_output=True)
            try:j=json.loads(r.stdout);break
            except Exception:import time;time.sleep(10*(k+1))
        for u,dm,du in zip(ch,j['distances'][0][1:],j['durations'][0][1:]):
            if dm:out[str(u)]=round(dm/1609.34)
    dsave({'msp':out});print('msp',len(out),[out.get(k) for k in ('100','313','380','410','700')])


# ---------------------------------------------------------------- licenses, draw curves, harvest
DTR=r'(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\.? \d{1,2}'
def regs():
    """WGFD Chapter 7 season table (two columns per page) -> [areas,type,archery dates,regular dates,limitations,quota]."""
    L=open(D+'regs2026.txt').read().split('\n');out=[];hdr=None
    for ln in L:
        if re.search(r'Area\s+Type\s+Opens',ln):
            hdr=([m.start() for m in re.finditer(r'\bArea\b',ln)],[m.start() for m in re.finditer('Opens',ln)]);continue
        if not hdr:continue
        if re.search(r'Section [3-9]\.',ln):hdr=None;continue
        idx,ops=hdr;cut=idx[1]-3 if len(idx)>1 else 10**6
        for half,(seg,off) in enumerate(((ln[:cut],0),(ln[cut:],cut))):
            m=re.match(r'^\s*(\d{1,3}(?:\s*,\s*\d{1,3})*)\s+(Gen|\d)\s+(.*)$',seg)
            if not m:
                t=seg.strip()
                if t and out and out[-1][6]==half and not re.search(DTR,t) and 'WGFD' not in t and not re.fullmatch(r'[\dA-Z\- ]+',t):out[-1][4]+=' '+t
                continue
            rest=m.group(3);base=seg.index(rest)+off
            ds=[(mm.start()+base,mm.group(0).replace('.','')) for mm in re.finditer(DTR,rest)]
            r_op=ops[2*half+1] if len(ops)>2*half+1 else None
            arch=[d for x,d in ds if r_op and x<r_op-4];reg=[d for x,d in ds if not(r_op and x<r_op-4)]
            tail=re.sub(DTR,'',rest).strip();q=re.match(r'^(Unlimited|\d[\d,]*)\s*(.*)$',tail)
            quota,lim=(q.group(1),q.group(2)) if q else (None,tail)
            out.append([[int(v) for v in re.split(r'\s*,\s*',m.group(1))],m.group(2),arch,reg,lim.replace('- ',''),quota,half])
    for o in out:o[4]=re.sub(r'\s+',' ',re.sub(r'WGFD\.WYO\.GOV|ELK','',o[4])).strip()
    return out
def drawrep(fn,pp):
    """WGFD demand report -> {hunt:(desc,quota,[(pts,apps,odds)]) } for preference-point files, {hunt:(desc,quota,apps1)} for random."""
    out={};cur=None
    if not os.path.exists(fn):return out
    for ln in open(fn):
        if pp:
            m=re.match(r'^(\d{3}|[A-Z])\s+(\d)?\s+(.{3,26}?)\s{2,}(\d+)\s+(\d+)?\s+(<=?\s*\d+|\d+)\s+(\d+)\s+([\d.]+)%',ln)
            if m:
                k=(m.group(1).lstrip('0') or '0')+'-'+(m.group(2) or 'G');cur=k;out[k]=[m.group(3).strip(),int(m.group(4)),[]]
                out[k][2].append((m.group(6).replace(' ',''),int(m.group(7)),float(m.group(8))));continue
            m=re.match(r'^\s{20,}(\d+)\s+(\d+)?\s+(<=?\s*\d+|\d+)\s+(\d+)\s+([\d.]+)%',ln)
            if m and cur:out[cur][2].append((m.group(3).replace(' ',''),int(m.group(4)),float(m.group(5))))
        else:
            m=re.match(r'^(\d{3}|[A-Z])\s+(\d)?\s+(.{3,26}?)\s{2,}(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s*$',ln)
            if m:out[(m.group(1).lstrip('0') or '0')+'-'+(m.group(2) or 'G')]=[m.group(3).strip(),int(m.group(4)),int(m.group(5))]
    return out
def curve(rows,rq,ra):
    """Points -> % chance, preference-point draw (75% of quota) plus the random draw (25%) for those not drawn by points."""
    lv={int(p):o/100 for p,a,o in rows if p.isdigit()}
    r=0 if not rq else (1 if not ra else min(1,rq/ra))
    if not lv:
        return f"0:{max(1,round(100*r)) if r>0 else 0}"
    mx=max(lv);pos=[p for p,o in lv.items() if o>0];lo=min(pos) if pos else mx+1
    out=[];last=None
    for p in range(0,mx+2):
        pp=lv.get(p,1.0 if p>mx else (0.0 if p<lo else 1.0))
        t=pp+(1-pp)*r;pc=round(100*t);pc=1 if pc==0 and t>0 else pc
        if pc!=last:out.append(f"{p}:{pc}");last=pc
    return ','.join(out)
def harv(fn):
    """WGFD elk harvest report Table 3 -> {(area,type or 'GEN' or 'NR' or 'TOT'):(hunters,bull,total)}"""
    H={};area=None
    if not os.path.exists(fn):return H
    num=lambda v:float(v.replace(',','')) if v not in('-','') else 0
    for ln in open(fn):
        m=re.match(r'^\s{0,6}(\d{1,3}) ([A-Z][A-Za-z\.\' ]+?)\s*$',ln)
        if m:area=int(m.group(1));continue
        if area is None:continue
        t=ln.split()
        if not t:continue
        m=re.search(r'(?:^|\s)(GEN|General|(?:Full|Reduced)?\s*\d|Pooled Nonresident|Nonresident|Pooled Total|Total)\s+([\d,]+)\s+([\d,]+)\s+([\d,]+)\s+([\d,]+)\s+([\d,]+)\s+([\d,]+)',ln)
        if not m:continue
        k=m.group(1);k='GEN' if k in('GEN','General') else 'NR' if 'Nonresident' in k else 'TOT' if 'Total' in k else k.split()[-1]
        if (area,k) in H and k not in('NR','TOT'):continue
        H[(area,k)]=(num(m.group(2)),num(m.group(3)),num(m.group(7)))
    return H
SEAS={'WI':{'arch':'Sept. 12, 2026 to Jan. 3, 2027 (to Jan. 31 in metro subunits and extended-season counties)','gun':'Nov. 21 to 29, 2026 (metro subunits to Dec. 9); antlerless-only Dec. 10 to 13','youth':'Oct. 10 to 11, 2026','muzz':'Nov. 30 to Dec. 9, 2026'},'IA':{'arch':'Oct. 1 to Dec. 4, 2026 and Dec. 21, 2026 to Jan. 10, 2027','gun':'Shotgun 1: Dec. 5 to 9; shotgun 2: Dec. 12 to 20, 2026','youth':'Sept. 19 to Oct. 4, 2026','muzz':'Early (residents): Oct. 17 to 25; late: Dec. 21, 2026 to Jan. 10, 2027'},'ND':{'arch':'Sept. 4 to Jan. 3, 2027','gun':'Nov. 6 to Nov. 22, 2026','youth':'Sept. 18 to Sept. 27, 2026','muzz':'Nov. 27 to Dec. 13, 2026'}}
def codes():
    G=districts();codes=[];desc={};names={};hp={}
    for a in sorted(G):
        lab=G[a]['properties']['lab'];hc=f"GEN-{lab}" if ST not in('IA','WI') else f"GEN-{lab.upper().replace(' ','').replace("'",'')}"
        codes.append([hc,'E','O',1,'R','G',[a],None,None,None,0,None,None,None]);hp[hc]=["0:100"]*6
        names[str(a)]=(f"DMU {lab}" if lab.isdigit() else f"{lab} DMU") if ST=='WI' else f"Deer unit {lab}" if ST!='IA' else f"{lab} County"
        desc[hc]=f"Wisconsin {names[str(a)]} (2026)." if ST=='WI' else f"{CFG['name']} deer unit {lab} (2026)." if ST!='IA' else f"{lab} County, Iowa (2026)."
    dsave({'codes':codes,'hp':hp,'hpS':{},'hpG':None,'hp0':2021,'drawYr':2026,'hist':{},'uharv':{'1':{}},'uyrs':[],'succYr':2025,'nrh':{},'cdesc':desc,'hdn':names,'wyreg':{str(a):'N' for a in G},'dau':{},'pops':{},'otc':{},'maps':[],'cabins':[]})
    print('codes',len(codes))
TYPES=[('Any Antlered Deer','aa'),('Any Antlerless Deer','al'),('Antlered Whitetail','wa'),('Antlerless Whitetail','wl'),('Antlered Mule Deer','ma'),('Antlerless Mule Deer','ml')]
def tkey(t):
    t=t.replace('White-tailed','Whitetail').replace(' Deer','').replace('Any Antlered','Any Antlered Deer').replace('Any Antlerless','Any Antlerless Deer')
    for n,k in TYPES:
        if t.startswith(n.replace(' Deer','')) or t==n:return k
    return None
def nrstats(fn):
    """Iowa nonresident draw statistics PDF text: successful applicants by preference points, per zone, gun and bow."""
    import re
    out={};sec=None;L=open(fn).read().split('\n')
    for i,l in enumerate(L):
        t=l.strip()
        if 'Successful Applicants' in t:sec='gun' if sec is None else 'bow';continue
        if sec is None:continue
        m=re.match(r'(?:GUN|BOW)?\s*(\d)\+?\s+([\d\s]+)$',t)
        if m and len(m.group(2).split())==10:
            for z,v in enumerate(m.group(2).split()):out.setdefault(str(z+1),{}).setdefault(sec,{'pts':{}})['pts'][m.group(1)]=int(v)
            continue
        for key,lab in (('q','Quota'),('apps','Applications'),('won','Total Licenses Awarded'),('p0','% Successful with 0 Points')):
            if t.startswith(lab):
                vals=re.findall(r'\d+',t[len(lab):])
                if len(vals)==10:
                    for z,v in enumerate(vals):out[str(z+1)][sec][key]=int(v)
    return out
def deer():
    if ST=='IA':return deer_ia()
    if ST=='WI':return deer_wi()
    if ST=='SD':return deer_sd()
    """North Dakota: deer gun licenses by unit and type, resident and nonresident lottery odds by bonus points, 2019-2026 (nd_deer.py)."""
    G=districts();inv={G[u]['properties']['lab']:u for u in G};dj=json.load(open(D+'deer.json'))
    def conv(tab):
        out={}
        for y,units in tab.items():
            o={}
            for lab,types in units.items():
                if lab not in inv:continue
                r={}
                for t,v in types.items():
                    k=tkey(t)
                    if k:r[k]=[v[0],v[1],v[2],{int(p):w for p,w in v[3].items()}]
                o[inv[lab]]=r
            out[y]=o
        return out
    res=conv(dj['res']);nr=conv(dj['nr'])
    S=SEAS[ST];seas={u:[S['arch'],S['gun'],None,S['muzz']] for u in G}
    des={}
    for u in G:
        r=res.get('2026',{}).get(u,{});nm={'aa':'any antlered','al':'any antlerless','wa':'antlered whitetail','wl':'antlerless whitetail','ma':'antlered mule deer','ml':'antlerless mule deer'}
        des[u]='2026 gun licenses: '+(', '.join(f"{r[k][0]:,} {nm[k]}" for k in ('aa','wa','ma','al','wl','ml') if k in r and r[k][0]) or 'none')
    dsave({'deer':{'st':ST,'des':des,'q':{},'seas':seas,'harv':{},'lot':{},'lic':res,'nr':nr,'yrs':sorted(int(y) for y in res)}})
    print('deer',len(des),'years',sorted(res),'e.g.',des.get(inv.get('3A1')))

def deer_wi():
    """Wisconsin: DMU deer registrations 2014-2025 (DNR Deer Metrics) and 2026 so far (DNR harvest summary), from wi_deer.py.
    Northern Forest units were redrawn on habitat lines in 2025 and several Central Forest units shrank, so their history starts in 2025."""
    G=districts();nk=lambda t:re.sub(r'[^A-Z0-9]','',t.upper().replace('DMU','').replace('RESERVATION','').replace('COUNTY',''))
    inv={nk(G[u]['properties']['lab']):u for u in G};hj=json.load(open(D+'harv.json'))
    NEW=set(u for u in G if G[u]['properties']['lab'][:1] in '12' and G[u]['properties']['lab'].isdigit())
    harv={}
    for y,cs in hj['hist'].items():
        if int(y)<2014:continue
        o={}
        for lab,v in cs.items():
            u=inv.get(nk(lab))
            if u is None:print('no unit',lab);continue
            if u in NEW and int(y)<2025:continue
            o[u]=v
        harv[y]=o
    p={}
    for lab,v in hj['p2026'].items():
        if lab=='Total Harvest':continue
        base=re.sub(r' Metro Subunit$','',lab);u=inv.get(nk(base))
        if u is None:print('no unit 2026',lab);continue
        a=p.setdefault(u,[0,0]);a[0]+=v[0];a[1]+=v[1]
    harv['2026']=p
    S=SEAS[ST];seas={u:[S['arch'],S['gun'],S['youth'],S['muzz']] for u in G}
    zone={};metro={}
    for f in gj('units.geojson'):
        u=inv.get(nk(str(f['properties']['UNIT'])));zone[u]=f['properties'].get('ZONE','');metro[u]=f['properties'].get('METRO','')
    des={u:(f"2025: {harv['2025'][u][0]:,} antlered, {harv['2025'][u][1]:,} antlerless registered" if u in harv['2025'] else '')+f" · {zone.get(u,'')}"+(f" · {metro[u]} metro subunit" if metro.get(u) else '') for u in G}
    ys=sorted(harv)
    dsave({'deer':{'st':ST,'des':des,'q':{},'seas':seas,'harv':harv,'lot':{},'zone':zone,'metro':metro,'new25':sorted(NEW),'yrs':[int(y) for y in ys],'part':2026,'pulled':hj.get('pulled')}})
    print('deer WI',len(des),ys[0],ys[-1],len(harv['2025']),len(p),des[1])

def deer_ia():
    """Iowa: county deer harvest 2015-2026 (ia_deer.py), nonresident zones and 2026 draw statistics."""
    from shapely.geometry import shape
    G=districts();nk=lambda t:re.sub(r'[^A-Z]','',t.upper());inv={nk(G[u]['properties']['lab']):u for u in G};hj=json.load(open(D+'harv.json'))
    harv={}
    for y,cs in hj.items():
        o={}
        for code,v in cs.items():
            u=inv.get(nk(v[6]))
            if u is None:print('no county',v[6]);continue
            o[u]=v[:6]
        harv[y]=o
    Z=[(int(f['properties']['NR_Deer']),shape(f['geometry']).buffer(0)) for f in gj('nrz.geojson') if f['geometry'] and f['properties'].get('NR_Deer')]
    nrz={}
    for u in G:
        g=shape(G[u]['geometry']).buffer(0);a={}
        for z,zg in Z:
            if g.intersects(zg):a[z]=a.get(z,0)+g.intersection(zg).area
        tot=sum(a.values()) or 1;nrz[u]=sorted([z for z,v in a.items() if v/tot>.08],key=lambda z:-a[z])
    nr=nrstats(D+'nrstat.txt')
    S=SEAS[ST];seas={u:[S['arch'],S['gun'],S['youth'],S['muzz']] for u in G}
    ys=sorted(harv);last=[y for y in ys if y!='2026'][-1]
    des={u:(f"{last}: {harv[last][u][2]:,} antlered bucks, {harv[last][u][5]:,} deer reported" if u in harv[last] else '')+f" · nonresident zone {'/'.join(map(str,nrz[u]))}" for u in G}
    dsave({'deer':{'st':ST,'des':des,'q':{},'seas':seas,'harv':harv,'lot':{},'nr':nr,'nrz':nrz,'nrYr':2026,'yrs':[int(y) for y in ys],'part':2026}})
    print('deer IA',len(des),ys,des[1],nr['4'])

def deer_sd():
    """South Dakota: license-type rows from sd_deer.py (GFP harvest projections 2021-2025) for East River, West River and
    the Black Hills. Units 07B/12B (separate until 2024) fold into 07A/12A as the 2026 descriptions do; 30B (Gregory, other
    dates) folds into 30A and 58D (Stanley, wheelchair hunt) into 58A, since they cover the same ground.
    reg: E East River (residents only in the draw; leftovers to anyone), W West River, B Black Hills (residents and
    nonresidents both draw; about 8% of licenses go to nonresidents). q: 2026 [resident, nonresident] licenses by type."""
    G=districts();inv={G[u]['properties']['lab']:u for u in G};hj=json.load(open(D+'deer.json'));harv={}
    FOLD={'07B':'07A','12B':'12A','30B':'30A','58D':'58A'}
    reg={}
    for f in json.load(open(D+'units.geojson'))['features']:
        u=inv.get(f['properties']['UNIT'])
        if u is not None:reg[u]=f['properties'].get('REG','E')
    for y,us in hj.items():
        o={}
        for lab,ts in us.items():
            lab=FOLD.get(lab,lab);u=inv.get(lab)
            if u is None:print('no unit',y,lab);continue
            for t,r in ts.items():
                if t in o.setdefault(u,{}):a=o[u][t];o[u][t]=[a[i]+r[i] if i not in (5,15) or a[i]<0 else ((a[i]*a[2]+r[i]*r[2])/max(1,a[2]+r[2]) if i==5 else a[i]+r[i]) for i in range(len(r))]
                else:o[u][t]=r
        harv[y]=o
    q={}
    for lab,ts in json.load(open(D+'quota2026.json')).items():
        u=inv.get(FOLD.get(lab,lab))
        if u is None:continue
        for t,v in ts.items():
            a=q.setdefault(u,{}).get(t);q[u][t]=[a[0]+v[0],a[1]+v[1]] if a else v
    ys=sorted(harv);last=ys[-1]
    def des(u):
        r=harv[last].get(u)
        if not r:return 'No regular-season licenses in '+last
        lic=sum(v[1] for v in r.values());nr=sum(v[3] for v in r.values() if v[3]>0);wb=sum(v[6] for v in r.values());mb=sum(v[10] for v in r.values())
        return f"{last}: {lic:,} resident{f' and {nr:,} nonresident' if nr else ''} licenses, {wb:,} whitetail and {mb:,} mule deer bucks taken"
    SEAS={'E':'Nov. 21 to Dec. 6, 2026; antlerless-only tags also Dec. 12 to 20','W':'Nov. 14 to 29, 2026','B':'Nov. 1 to 30, 2026'}
    seas={u:[None,SEAS[reg.get(u,'E')],None,None] for u in G}
    if inv.get('30A') is not None:seas[inv['30A']][1]='Nov. 7 to 10 and Nov. 23 to 29, 2026 (30A); Nov. 14 to 29, 2026 (30B)'
    dsave({'deer':{'st':ST,'des':{u:des(u) for u in G},'q':q,'seas':seas,'harv':harv,'lot':{},'yrs':[int(y) for y in ys],'reg':reg}})
    print('deer SD',ys,len(G),collections.Counter(reg.values()),des(1))

# ---------------------------------------------------------------- de-duplicate overlapping sources
def _dp(a,tol=3/111320,K=.69):
    a=np.asarray(a);n=len(a)
    if n<3:return a
    keep=np.zeros(n,bool);keep[0]=keep[-1]=True;st=[(0,n-1)]
    while st:
        i,j=st.pop()
        if j<=i+1:continue
        P=a[i+1:j];A=a[i];B=a[j];dx,dy=(B[0]-A[0])*K,B[1]-A[1];L=np.hypot(dx,dy)
        d=np.abs(dy*(P[:,0]-A[0])*K-dx*(P[:,1]-A[1]))/L if L>0 else np.hypot((P[:,0]-A[0])*K,P[:,1]-A[1])
        k=int(d.argmax())
        if d[k]>tol:keep[i+1+k]=True;st+=[(i,i+1+k),(i+1+k,j)]
    return a[keep]
def merge2(lines,R=1e-4,RA=3,RM=5,TS=0.25,MINA=15,MINO=8):
    """OSM-first merge (Nov 2026). lines: [(c,info,pts,pr)].
    pr<1.5 authoritative (MVUM, BLM, agency trails): their rules win; pr==1.5 OpenStreetMap roads/tracks: geometry kept whole;
    pr>1.5 everything else fills gaps only.
    OSM stretches that run along an authoritative line take that line's class and notes, so the clean OSM geometry carries
    MVUM/BLM vehicle rules; authoritative lines keep only the stretches OSM doesn't have. Done per TS-degree tile."""
    import math
    from shapely.geometry import LineString,box
    NB=round(TS/R);tiles=collections.defaultdict(list)
    for idx,(c,info,p,pr) in enumerate(lines):
        mn=p.min(0);mx=p.max(0)
        for tx in range(math.floor(mn[0]/TS),math.floor(mx[0]/TS)+1):
            for ty in range(math.floor(mn[1]/TS),math.floor(mx[1]/TS)+1):tiles[(tx,ty)].append(idx)
    FL=[float(np.hypot(np.diff(np.asarray(l[2])[:,0])*78500,np.diff(np.asarray(l[2])[:,1])*111320).sum()) for l in lines]
    def offs(r):return [(dy,dx) for dy in range(-r,r+1) for dx in range(-r,r+1) if dx*dx+dy*dy<=r*r+1]
    OA,OM=offs(RA),offs(RM)
    def samples(pts):
        a=np.array(pts);d=np.hypot(np.diff(a[:,0])*.69,np.diff(a[:,1]));L=d.sum()
        if L==0:return a[:1]
        n=max(2,int(L/(R*0.7))+1);t=np.r_[0,np.cumsum(d)]/L;u=np.linspace(0,1,n)
        return np.c_[np.interp(u,t,a[:,0]),np.interp(u,t,a[:,1])]
    def runs_of(v):
        out=[];st=0
        for k in range(1,len(v)+1):
            if k==len(v) or v[k]!=v[st]:out.append([st,k,v[st]]);st=k
        return out
    out=[];stat=collections.Counter()
    for (tx,ty),ids in tiles.items():
        x0,y0=tx*TS,ty*TS;N=NB+2*RM+2;rect=(x0,y0,x0+TS,y0+TS)
        AID=np.full((N,N),-1,np.int32);MO=np.zeros((N,N),bool);MALL=np.zeros((N,N),bool)
        def parts(idx):
            g=LineString(lines[idx][2]).intersection(box(*rect))
            ps=[g] if g.geom_type=='LineString' else [h for h in getattr(g,'geoms',[]) if h.geom_type=='LineString']
            for part in ps:
                if part.is_empty or len(part.coords)<2:continue
                S=samples(list(part.coords));col=np.clip(((S[:,0]-x0)/R).astype(int)+RM,0,N-1);row=np.clip(((S[:,1]-y0)/R).astype(int)+RM,0,N-1)
                yield part,S,row,col
        def paint(M,row,col,O,val=True):
            for dy,dx in O:M[np.clip(row+dy,0,N-1),np.clip(col+dx,0,N-1)]=val
        ids=sorted(ids,key=lambda k:(lines[k][3],k))
        A=[i for i in ids if lines[i][3]<1.5];O=[i for i in ids if lines[i][3]==1.5];REST=[i for i in ids if lines[i][3]>1.5]
        AP={}
        for idx in A:
            AP[idx]=list(parts(idx))
            for part,S,row,col in AP[idx]:
                for dy,dx in OA:
                    r2=np.clip(row+dy,0,N-1);c2=np.clip(col+dx,0,N-1);free=AID[r2,c2]<0;AID[r2[free],c2[free]]=idx
        for idx in O:
            c,info,_,_=lines[idx]
            for part,S,row,col in parts(idx):
                lab=AID[row,col].copy()
                R_=runs_of(lab)
                for r in R_:
                    if r[2]>=0 and r[1]-r[0]<MINO:lab[r[0]:r[1]]=-1
                R_=runs_of(lab)
                for k in range(1,len(R_)-1):
                    if R_[k][2]<0 and R_[k][1]-R_[k][0]<MINO and R_[k-1][2]==R_[k+1][2]>=0:lab[R_[k][0]:R_[k][1]]=R_[k-1][2]
                R_=runs_of(lab)
                if len(R_)==1 and R_[0][2]<0:out.append((idx,c,info,np.array(part.coords,dtype=np.float32)));stat['osm whole']+=1
                else:
                    for a,b,k in R_:
                        seg=S[a:min(len(S),b+1)]
                        if len(seg)<2:continue
                        if k>=0:out.append((idx,lines[k][0],lines[k][1],np.array(_dp(seg)).astype(np.float32)));stat['osm with agency rules']+=1
                        else:out.append((idx,c,info,np.array(_dp(seg)).astype(np.float32)));stat['osm part']+=1
                paint(MO,row,col,OA);paint(MALL,row,col,OM)
        def keep_runs(idx,part,S,row,col,M,mr,pr):
            cov=M[row,col]
            if cov.all():stat['dropped']+=1;return
            if not cov.any():
                if pr>=6 and FL[idx]<200:stat['dropped stub']+=1;return
                out.append((idx,lines[idx][0],lines[idx][1],np.array(part.coords,dtype=np.float32)));paint(MALL,row,col,OA);stat['kept whole']+=1;return
            for a,b,v in runs_of(cov):
                if v or b-a<mr:continue
                seg=S[max(0,a-RA-2):min(len(S),b+RA+2)];out.append((idx,lines[idx][0],lines[idx][1],np.array(_dp(seg)).astype(np.float32)));stat['kept part']+=1
                paint(MALL,row[a:b],col[a:b],OA)
        for idx in A:
            for part,S,row,col in AP[idx]:keep_runs(idx,part,S,row,col,MO,MINA,lines[idx][3])
        for idx in REST:
            pr=lines[idx][3];mr=15 if pr in (4,5,5.5) else 40
            for part,S,row,col in parts(idx):keep_runs(idx,part,S,row,col,MALL,mr,pr)
    out.sort(key=lambda t:t[0]);print('merge2',dict(stat),flush=True)
    return [(c,info,p.astype(np.float64)) for _,c,info,p in out]
def dedupe(lines,R=1e-4,RAD=3,MINRUN=5,TS=0.5):
    """lines: [(c,info,pts,priority)] in draw order. Walk sources by priority (0 best); a lower-priority line keeps only
    stretches farther than ~RAD*R degrees (~15-20 m) from anything already kept. Done per TS-degree tile on a bool grid."""
    import math
    from shapely.geometry import LineString,box
    N=round(TS/R);tiles=collections.defaultdict(list)
    for idx,(c,info,p,pr) in enumerate(lines):
        mn=p.min(0);mx=p.max(0)
        for tx in range(math.floor(mn[0]/TS),math.floor(mx[0]/TS)+1):
            for ty in range(math.floor(mn[1]/TS),math.floor(mx[1]/TS)+1):tiles[(tx,ty)].append(idx)
    off=[(dy,dx) for dy in range(-RAD,RAD+1) for dx in range(-RAD,RAD+1) if dx*dx+dy*dy<=RAD*RAD+1]
    out=[];drop=keep=0
    FL=[float(np.hypot(np.diff(np.asarray(l[2])[:,0])*78500,np.diff(np.asarray(l[2])[:,1])*111320).sum()) for l in lines]
    def samples(pts):
        a=np.array(pts);d=np.hypot(np.diff(a[:,0])*.69,np.diff(a[:,1]));L=d.sum()
        if L==0:return a[:1]
        n=max(2,int(L/(R*0.7))+1);t=np.r_[0,np.cumsum(d)]/L;u=np.linspace(0,1,n)
        return np.c_[np.interp(u,t,a[:,0]),np.interp(u,t,a[:,1])]
    for (tx,ty),ids in tiles.items():
        x0,y0=tx*TS,ty*TS;M=np.zeros((N+2*RAD+2,N+2*RAD+2),bool);rect=(x0,y0,x0+TS,y0+TS)
        for idx in sorted(ids,key=lambda k:(lines[k][3],k)):
            c,info,p,pr=lines[idx]
            g=LineString(p).intersection(box(*rect))
            parts=[g] if g.geom_type=='LineString' else [h for h in getattr(g,'geoms',[]) if h.geom_type=='LineString']
            for part in parts:
                if part.is_empty or len(part.coords)<2:continue
                S=samples(list(part.coords));col=((S[:,0]-x0)/R).astype(int)+RAD;row=((S[:,1]-y0)/R).astype(int)+RAD
                col=np.clip(col,0,M.shape[1]-1);row=np.clip(row,0,M.shape[0]-1)
                cov=M[row,col] if pr>0 else np.zeros(len(S),bool)
                if cov.all():drop+=1;continue
                if not cov.any():
                    if pr>=6 and FL[idx]<200:drop+=1;continue   # short stand-alone county/DNRC/4WD stubs (driveways)
                    runs=[(0,len(S))]
                else:
                    runs=[];st=None
                    for k,v in enumerate(cov):
                        if not v and st is None:st=k
                        if v and st is not None:runs.append((st,k));st=None
                    if st is not None:runs.append((st,len(S)))
                    mr=MINRUN if pr<=1.5 else 15 if pr in (4,5,5.5) else 40   # leftovers of offset copies are slivers; keep only real gaps
                    runs=[(a,b) for a,b in runs if b-a>=mr]
                for a,b in runs:
                    seg=S[max(0,a-RAD-2):min(len(S),b+RAD+2)] if cov.any() else np.array(part.coords)
                    if pr>0 and cov.any():seg=np.array(_dp(seg))
                    out.append((idx,c,info,seg.astype(np.float32)));keep+=1
                    r2=row[a:b];c2=col[a:b]
                    for dy,dx in off:M[np.clip(r2+dy,0,M.shape[0]-1),np.clip(c2+dx,0,M.shape[1]-1)]=True
    out.sort(key=lambda t:t[0]);print('dedupe kept',keep,'dropped',drop,flush=True)
    return [(c,info,p.astype(np.float64)) for _,c,info,p in out]

# ---------------------------------------------------------------- roads and trails -> 1-degree cells
def roads():
    def openon(v,dates,md=(10,25)):
        if v is None or str(v).lower()!='open':return False
        if not dates:return True
        ok=False
        for a,b in re.findall(r'(\d\d/\d\d)\s*-\s*(\d\d/\d\d)',dates):
            a=tuple(map(int,a.split('/')));b=tuple(map(int,b.split('/')))
            ok|=(a<=md<=b) if a<=b else (md>=a or md<=b)
        return ok if re.search(r'\d\d/\d\d',dates) else True
    def paths(g):
        if not g:return []
        return [g['coordinates']] if g['type']=='LineString' else g['coordinates'] if g['type']=='MultiLineString' else []
    lines=[]
    import glob
    TD=D+'tiles/'
    def tl(name):
        seen=set()
        for fn in sorted(glob.glob(TD+name+'_*.geojson')):
            for f in json.load(open(fn))['features']:
                g=f.get('geometry')
                if not g:continue
                k=(f.get('id'),json.dumps(g['coordinates'][0])[:60])
                if k in seen:continue
                seen.add(k);yield f
    # bottom layer: other public roads and 4WD tracks (USGS National Transportation Dataset, from Census/USFS/BLM)
    # Montana DNRC statewide roads (State Library framework + Census + DNRC forest roads + USFS gap roads)
    OSMA=f'/home/claude/data/osm/osm_{STC.lower()}_all.json';OSMF=f'/home/claude/data/osm/osm_{STC.lower()}.json'
    OSMALL=json.load(open(OSMA)) if os.path.exists(OSMA) else None
    if OSMALL is not None and os.path.exists(D+'urban.geojson'):
        # drop residential streets and service roads inside the bigger urban areas (Twin Cities, Duluth, Rochester, St. Cloud...): no hunting there, and they'd triple the download
        ub=[(f['geometry'],1) for f in gj('urban.geojson') if f['geometry'] and float(f['properties'].get('AREALAND') or 0)>40e6]
        um=raster(ub,.002) if ub else None;n0=len(OSMALL)
        def urb(p):
            x,y=p[len(p)//2][:2];X=int((x-X0)/.002);Y=int((Y0-y)/.002)
            return um is not None and 0<=X<um.shape[1] and 0<=Y<um.shape[0] and um[Y,X]==1
        OSMALL=[o for o in OSMALL if not ((o[0]==9 or (len(o)==4 and o[3]=='S') or (o[0]==10 and len(o)==4)) and urb(o[2]))]
        print('osm urban streets dropped',n0-len(OSMALL),flush=True)
    OSM=[o[:3] for o in OSMALL if len(o)==3] if OSMALL is not None else (json.load(open(OSMF)) if os.path.exists(OSMF) else [])
    def mlen(p):
        a=np.asarray(p,dtype=np.float64)[:,:2];return float(np.hypot(np.diff(a[:,0])*78500,np.diff(a[:,1])*111320).sum()) if len(a)>1 else 0
    OSMP=1.5 if OSMALL is not None else 8   # every OSM road, track and trail is the base layer, kept whole   # OSM is the geometry reference for highways, local roads and tracks
    if OSMALL is not None:
        ns=0
        for o in OSMALL:
            if len(o)==4:
                lines.append((o[0],o[1],o[2],1.5))
        print('osm short service dropped',ns)
    for c,info,p in OSM:
        if c in (5,10):lines.append((c,info,p,OSMP))
    PRI=6
    src='dnrc' if glob.glob(TD+'dnrc_*') else 'tnmlocal'
    for f in tl(src):
        a=f['properties']
        if src=='dnrc':
            sym=(a.get('SymbolName') or '').strip();st=(a.get('Status') or '').strip()
            if 'Runway' in sym:continue
            nm=(a.get('RoadName') or '').strip().title() or 'Road'
            closed='Closed to Motorized' in sym or 'Closed to Motorized' in st
            sys_=(a.get('System') or '').strip().lower();note=('closed to motor vehicles' if closed else 'open status not published; check land ownership and the travel map')+(f'; {sys_}' if sys_ else '')
            for p in paths(f['geometry']):lines.append((5 if closed else 10,f"{nm}||||{note}",p,PRI))
        else:
            for p in paths(f['geometry']):lines.append((10,"Local road||||open status not published; check land ownership and the travel map",p,PRI))
    PRI=7
    for f in tl('tnm4wd'):
        for p in paths(f['geometry']):lines.append((10,"4WD road||||open status not published; check land ownership and the travel map",p,PRI))
    # every National Forest road (USFS RoadBasic), drawn under the MVUM so MVUM rules win where they exist
    PRI=4
    for name,cl in (('fsroad',10),('fsroadc',5)):
        for f in tl(name):
            a=f['properties'];rid=(a.get('id') or '').strip();nm=(a.get('name') or '').strip()
            lab=(f"FSR {rid}"+(f" {nm.title()}" if nm and nm.upper()!=rid.upper() else '')).strip()
            note='closed to motor vehicles' if cl==5 else 'Forest road; check this forest’s MVUM for vehicle rules'
            for p in paths(f['geometry']):lines.append((cl,f"{lab}||||{note}",p,PRI))
    TPOS=len(lines)
    PRI_MARK=[('dnrc_fs_end',len(lines))]
    for fn,c in (('tcty.geojson',9),('tsec.geojson',8),('tprim.geojson',7)):
        PRI=3 if c==9 else 2
        for f in gj(fn):
            nm=(f['properties'].get('NAME') or '').strip() or ('County road' if c==9 else 'Highway')
            for p in paths(f['geometry']):lines.append((c,f"{nm}||||",p,PRI))
    PRI=0
    for L in ('1','2'):
        for f in gj(f'mvum{L}.geojson'):
            a=f['properties'];g=a.get
            hl=openon(g('passengervehicle'),g('passengervehicle_datesopen')) or openon(g('highclearancevehicle'),g('highclearancevehicle_datesopen'))
            sx=openon(g('other_ohv_gt50inches'),g('other_ohv_gt50_datesopen')) or openon(g('fourwd_gt50inches'),g('fourwd_gt50_datesopen'))
            at=openon(g('atv'),g('atv_datesopen')) or openon(g('other_ohv_lt50inches'),g('other_ohv_lt50_datesopen'))
            mo=openon(g('motorcycle'),g('motorcycle_datesopen'))
            if L=='1':c=1 if (hl and sx) else 0 if hl else 1 if sx else 3 if (at or mo) else 5
            else:c=2 if sx else 3 if at else 4 if mo else 5
            sxd=g('other_ohv_gt50_datesopen') or g('fourwd_gt50_datesopen') or ''
            hld=g('highclearancevehicle_datesopen') or g('passengervehicle_datesopen') or ''
            nm=(a.get('name') or '').strip();rid=(a.get('id') or '').strip()
            lab=(f"{'FSR' if L=='1' else 'Trail'} {rid}"+(f" {nm.title()}" if nm and nm.upper()!=rid.upper() else '')).strip()
            info=lab+'|'+(hld if L=='1' else '')+'|'+(sxd if sx or L=='2' else '')+'|'+(g('atv_datesopen') or '')+'|'
            for p in paths(f['geometry']):lines.append((c,info,p,PRI))
    PRI=1;cnt=collections.Counter()
    for i in range(6):
        if not os.path.exists(D+f'gtlf{i}.geojson'):continue
        for f in gj(f'gtlf{i}.geojson'):
            a=f['properties'];m=(a.get('PLAN_ALLOW_MODE_TRNSPRT') or '').strip();des=(a.get('PLAN_OHV_ROUTE_DSGNTN') or '');acc=a.get('PLAN_ACCESS_RSTRCT') or ''
            if des=='Closed' or acc in('Authorized/Permitted User Only','Admin Only','All'):c=5
            elif m in('ALL_MOTO_VEH','TECH_VEH_SHARED','TECH_HI_CLEAR_VEH_ONLY'):c=1
            elif m=='STRT_LGL_VEH':c=0
            elif m=='MTC_ATV_UTV_SHARED':c=2
            elif m=='MTC_ATV_SHARED':c=3
            elif m=='MTC_SHARED':c=4
            elif m in('NON_MOTO_SHARED','EQU_HIK_ONLY','HIK_ONLY','BIKE_HIK_ONLY'):c=6
            elif i==0:c=1
            elif i in (4,5):c=6
            else:c=10
            nm=(a.get('ROUTE_PRMRY_NM') or '').strip()
            lab=('BLM '+(nm.title() if nm and nm.upper() not in('UNKNOWN','N/A') else 'route')).strip()
            note='seasonal limits; check the BLM travel map' if (a.get('PLAN_SEASON_RSTRCT_CODE') or '')=='YES' else ''
            cnt[c]+=1
            for p in paths(f['geometry']):lines.append((c,f"{lab}||||{note}",p,PRI))
    print('blm',cnt)
    yes=lambda v:str(v or '').strip().upper() in ('Y','YES','TRUE','1')
    tlines=[];PRI=5
    nt=collections.Counter()
    for f in tl('tnmtrail2'):
        a=f['properties']
        if a.get('trailtype')!='Terra Trail':continue
        c=2 if yes(a.get('ohvover50inches')) else 3 if yes(a.get('ohvisorunder50inches')) else 4 if yes(a.get('motorcycle')) else 6
        nm=(a.get('name') or '').strip().title();no=(a.get('trailnumber') or '').strip();org=a.get('sourceoriginator') or ''
        note={6:'foot and horse (motor use per the agency travel map)'}.get(c,'')+('; '+org if org else '')
        nt[c]+=1
        for p in paths(f['geometry']):tlines.append((c,f"Trail {no} {nm}".strip()+f"||||{note}",p,1.2 if OSMALL is not None else PRI))
    tlines+=[(c,info,p,1.5 if OSMALL is not None else 5.5) for c,info,p in OSM if c not in (5,10)]
    lines[TPOS:TPOS]=tlines
    print('trails',nt)
    KK=math.cos(math.radians(LAT));TOL=3/111320
    def dp(pts):
        if len(pts)<3:return pts
        keep=[False]*len(pts);keep[0]=keep[-1]=True;st=[(0,len(pts)-1)]
        while st:
            i,j=st.pop();ax,ay=pts[i][0]*KK,pts[i][1];bx,by=pts[j][0]*KK,pts[j][1];dx,dy=bx-ax,by-ay;L=math.hypot(dx,dy);best,bi=-1,-1
            for k in range(i+1,j):
                px,py=pts[k][0]*KK,pts[k][1];d=abs(dy*px-dx*py+bx*ay-by*ax)/L if L>0 else math.hypot(px-ax,py-ay)
                if d>best:best,bi=d,k
            if best>TOL:keep[bi]=True;st+=[(i,bi),(bi,j)]
        return [p for p,k in zip(pts,keep) if k]
    from shapely.geometry import shape as _sh,LineString as _LS
    from shapely.prepared import prep as _prep
    ST=_prep(_sh(gj('state.geojson')[0]['geometry']).buffer(.04))
    for k in range(len(lines)):
        c,info,p,pr=lines[k];a=np.asarray(p,dtype=np.float64)[:,:2]
        a=a[(a[:,0]>=X0)&(a[:,0]<=X0+W)&(a[:,1]>=Y0-H)&(a[:,1]<=Y0)]
        lines[k]=(c,info,a,pr) if len(a)>=2 and not (c==10 and not ST.intersects(_LS(a))) else None
    lines=[l for l in lines if l is not None];import gc;gc.collect()
    lines=merge2(lines) if OSMALL is not None else dedupe(lines)
    tab={};enc=[]
    for c,info,p in lines:
        p=_dp(np.asarray(p,dtype=np.float64)).tolist();i=tab.setdefault(info,len(tab))
        x0=round((p[0][0]-X0)*1e5);y0=round((Y0-p[0][1])*1e5);s=[f"{c},{i},{x0},{y0}"];px,py=x0,y0
        for x,y in p[1:]:
            X=round((x-X0)*1e5);Y=round((Y0-y)*1e5)
            if X==px and Y==py:continue
            s.append(f"{X-px},{Y-py}");px,py=X,Y
        if len(s)>1:enc.append(' '.join(s))
    json.dump({'q':100000,'info':list(tab.keys()),'ln':'\n'.join(enc)},open(D+'roads.json','w'),separators=(',',':'))
    os.system(f"python3 {os.path.dirname(os.path.abspath(__file__))}/roads_cells.py {D}roads.json {OUT}roads {X0} {Y0}")
    # highways for the statewide map (hw): primary+secondary, coarse
    hw=[];k=0
    for fn,c in (('tprim.geojson',2),('tsec.geojson',1)):
        for f in gj(fn):
            for p in paths(f['geometry']):
                q=[(round(x,2),round(y,2)) for x,y in p];q=[v for i,v in enumerate(q) if i==0 or v!=q[i-1]]
                if len(q)>1:hw.append(f"{c} "+' '.join(f"{x},{y}" for x,y in q))
    dsave({'hw':'\n'.join(hw)});print('lines',len(enc),'hw',len(hw))


# ---------------------------------------------------------------- points, towns, hospitals, offices, snow, fires
def pois():
    import csv
    T={}
    for r in csv.DictReader(open('/home/claude/dl/uscities.csv')):
        if r['STATE_CODE']==CFG['ab']:T[r['CITY'].lower()]=(float(r['LONGITUDE']),float(r['LATITUDE']))
    pts=[];th=[];camp=[]
    for f in gj('rec.geojson'):
        p=f['properties'];g=f['geometry']
        if not g or g['type']!='Point':continue
        lo,la=g['coordinates'][:2];nm=(p.get('recareaname') or '').replace('|','/').strip();a=p.get('markeractivity') or ''
        if not(X0<lo<X0+W and Y0-H<la<Y0):continue
        if a in('Campground Camping','Group Camping','Horse Camping'):pts.append(f"C|{lo:.6f}|{la:.6f}|{nm}|0")
        elif a=='Trailhead':pts.append(f"T|{lo:.6f}|{la:.6f}|{nm}|0");th.append([nm,p.get('forestname') or '',round(lo,6),round(la,6)])
        elif a=='Dispersed Camping':camp.append([nm,'Dispersed Camping',round(lo,4),round(la,4)])
        elif a=='Cabin Rentals':camp.append([nm,'Forest Service cabin rental',round(lo,4),round(la,4)])
    for f in (gj('bmapts.geojson') if os.path.exists(D+'bmapts.geojson') else []):
        p=f['properties'];g=f['geometry']
        if not g or p.get('CLASS') not in('Sign-in Box','Parking Area','Parking Sign-in Box','Map Box'):continue
        cc=g['coordinates'];lo,la=(cc[0] if g['type']=='MultiPoint' else cc)[:2]
        th.append([f"{p.get('BMANAME','BMA')} BMA {p.get('BMANUM','')} {p['CLASS'].lower()}".strip(),'Block Management',round(lo,6),round(la,6)])
    towns=[]
    for fn in ('places.json','cdp.json'):   # Census TIGERweb places + CDPs (internal points); the city CSV was kilometres off
        if os.path.exists(D+fn):
            for x in json.load(open(D+fn))['features']:
                q=x['attributes'];towns.append([re.sub(r' (town|city|CDP|village)$','',q['NAME']),round(float(q['INTPTLON']),4),round(float(q['INTPTLAT']),4)])
    for k,(lo,la) in list(T.items()):
        if not any(t[0].lower()==k for t in towns):towns.append([k.title(),round(lo,4),round(la,4)])
    for t in towns:T[t[0].lower()]=(t[1],t[2])
    off=[]
    hos=[]
    for f in gj('hosp.geojson'):   # MDH licensed hospitals (MnGeo)
        p=f['properties'];g=f['geometry']
        if not g:continue
        nm=(p.get('name') or p.get('NAME') or '').title().replace("'S ","'s ")
        if (p.get('STATUS') or 'OPEN')!='OPEN' or (p.get('TYPE') and p.get('TYPE') not in ('GENERAL ACUTE CARE','CRITICAL ACCESS')):continue
        if re.search(r'Behavioral|Psychiatr|Security Hospital|Treatment|Rehab|Children.s Minnesota|Gillette',nm,re.I):continue
        lo,la=g['coordinates'][:2];hos.append([nm,(p.get('city') or p.get('CITY') or '').title(),'ER',round(lo,4),round(la,4)])
    json.dump({'pts':'\n'.join(pts)},open(D+'pts.json','w'))
    dsave({'pts':'\n'.join(pts)})
    ex=loadjson(OUT+'extra.json',{});ex.update({'th2':th,'camp':camp,'towns':towns,'off':off,'hos':hos,'mig':ex.get('mig','')})
    json.dump(ex,open(OUT+'extra.json','w'),separators=(',',':'))
    print('pts',len(pts),'th2',len(th),'camp',len(camp),'towns',len(towns),'off',len(off),'hos',len(hos))
def snow():
    ex=loadjson(OUT+'extra.json',{});ex['snow']=[];json.dump(ex,open(OUT+'extra.json','w'),separators=(',',':'));return
    src=open(os.path.dirname(os.path.abspath(__file__))+'/snow.py').read()
    src=src.replace(':CO:SNTL',':WY:SNTL').replace('-109.2<s["longitude"]<-104.5','-111.2<s["longitude"]<-103.9').replace("open('data/snow.json','w')","open('/home/claude/data/wy/snow.json','w')")
    exec(src,{})
    ex=loadjson(OUT+'extra.json',{});ex['snow']=json.load(open(D+'snow.json'));json.dump(ex,open(OUT+'extra.json','w'),separators=(',',':'))
def fires():
    src=open(os.path.dirname(os.path.abspath(__file__))+'/fire.py').read()
    src=src.replace('"xmin":-109.1,"ymin":36.95,"xmax":-104.6,"ymax":41.05',f'"xmin":{X0},"ymin":{Y0-H},"xmax":{X0+W},"ymax":{Y0}')
    src=src.replace("round((x+109.1)*1e3),round((41.05-yy)*1e3)",f"round((x-({X0}))*1e3),round(({Y0}-yy)*1e3)").replace("open('data/fires.json','w')",f"open('{D}fires.json','w')")
    exec(src,{})
    ex=loadjson(OUT+'extra.json',{});ex['fires']=json.load(open(D+'fires.json'))['fires'];json.dump(ex,open(OUT+'extra.json','w'),separators=(',',':'))


# ---------------------------------------------------------------- per-district metrics (ux), same definitions as tools/ux.py
def ux():
    from scipy import ndimage
    from rasterio import features
    d=json.load(open(DJ));e=json.load(open(OUT+'extra.json'))
    own=np.load(D+'own.npy');lab=np.load(D+'lab.npy');NY,NX=own.shape;CS=OCS
    c=own&7;pub=((c>=1)&(c<=5))|((own>>3)&1==1);ll=np.zeros_like(own)
    up=lambda img,f:np.array(img)[np.minimum((np.arange(NY)[:,None]*CS/f).astype(int),np.array(img).shape[0]-1),np.minimum((np.arange(NX)[None,:]*CS/f).astype(int),np.array(img).shape[1]-1)]
    elk=up(Image.open(OUT+'elkrange.png'),WCS);wolf=up(Image.open(OUT+'wolf.png'),WCS)>0
    r=json.load(open(D+'roads.json'));Q=r['q'];lines=[];segs=[]
    for l in r['ln'].split('\n'):
        t=l.split(' ');cl,i,x,y=map(int,t[0].split(','));p=[(X0+x/Q,Y0-y/Q)]
        for q in t[1:]:
            dx,dy=map(int,q.split(','));x+=dx;y+=dy;p.append((X0+x/Q,Y0-y/Q))
        if cl not in(5,6,10) and len(p)>1:lines.append(({'type':'LineString','coordinates':p},1))
        if cl in(1,2):segs.append(p)
    acc=raster(lines,CS,all_touched=True)
    for ln in d['pts'].split('\n'):
        q=ln.split('|')
        if len(q)<3:continue
        x=int((float(q[1])-X0)/CS);y=int((Y0-float(q[2]))/CS)
        if 0<=x<NX and 0<=y<NY:acc[y,x]=1
    for p in e['th2']:
        x=int((p[2]-X0)/CS);y=int((Y0-p[3])/CS)
        if 0<=x<NX and 0<=y<NY:acc[y,x]=1
    dist=ndimage.distance_transform_edt(acc==0,sampling=(CS*111200,CS*111200*math.cos(math.radians(LAT))))
    rem=pub&(dist>1609)
    fl=[]
    for f in (e.get('fires') or '').split('\n'):
        if not f:continue
        n,yr,ac,rs=f.split('|')
        if int(yr)<2010:continue
        rings=[]
        for rr in rs.split(';'):
            t=rr.split(' ');x,y=map(int,t[0].split(','));pp=[(X0+x/1e3,Y0-y/1e3)]
            for q in t[1:]:
                dx,dy=map(int,q.split(','));x+=dx;y+=dy;pp.append((X0+x/1e3,Y0-y/1e3))
            if len(pp)>=4:rings.append(pp)
        if rings:fl.append(({'type':'Polygon','coordinates':rings},1))
    burn=raster(fl,CS)==1
    sx={}
    for p in segs:
        for a,b in zip(p,p[1:]):
            mx,my=(a[0]+b[0])/2,(a[1]+b[1])/2;x=int((mx-X0)/CS);y=int((Y0-my)/CS)
            if 0<=x<NX and 0<=y<NY and lab[y,x]:
                u=int(lab[y,x]);sx[u]=sx.get(u,0)+np.hypot((b[0]-a[0])*np.cos(np.radians(my)),b[1]-a[1])*69.09
    snow=e.get('snow') or [];out={}
    cell_acres=(CS*111320)*(CS*111320*np.cos(np.radians(LAT)))/4046.86
    for u in np.unique(lab):
        if u==0:continue
        m=lab==u;n=m.sum();pu=(pub&m).sum();E=elk[m];sqmi=n*cell_acres/640
        ys,xs=np.nonzero(m);cx=X0+xs.mean()*CS;cy=Y0-ys.mean()*CS
        near=sorted(snow,key=lambda s:np.hypot((s['lng']-cx)*.69,s['lat']-cy))[:2]
        out[str(u)]=dict(sr=round(float((E&1).mean()),3),sc=0,wr=round(float(((E>>3)&1).mean()),3),sxs=round(sx.get(int(u),0)/sqmi*10,2),
          rem=round(float((rem&m).sum()/max(pu,1)),3),remA=int((rem&m).sum()*cell_acres),burn=round(float((burn&m).mean()),3),
          snow=round(float(np.mean([s['p01'] for s in near])),2) if near else None,wolf=round(float((wolf&m).mean()),3),ll=0)
    dsave({'ux':out});print('ux',len(out),out.get('380'),out.get('410'))

if __name__=='__main__':
    for st in sys.argv[1:]:globals()[st]()
