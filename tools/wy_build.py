"""Build Wyoming atlas data into docs/states/wy/ (same pipeline as mt_build.py). Stages: python3 wy_build.py land|gmu|elev|veg|elk|terr|msp|codes|roads|pois|snow|fires|ux
Grid must match GRIDS.WY in docs/index.html."""
import json,sys,os,math,re,collections,numpy as np
from PIL import Image
# ST=ID runs the same pipeline for Idaho elk (docs/states/id/): IDFG game management units, general zone tags and
# controlled hunts (codes_id). Grid must match GRIDS.ID.
ST=os.environ.get('ST','WY')
if ST=='ID':
    X0,Y0,W,H=-117.3,49.05,6.25,7.1
    OCS,RCS,ECS,VCS,WCS,GCS=.002,.02,.004,.004,.005,.003
    LAT=45.5
    D='/home/claude/data/id/';OUT='/home/claude/elk-atlas/docs/states/id/'
else:
    X0,Y0,W,H=-111.1,45.05,7.1,4.1
    OCS,RCS,ECS,VCS,WCS,GCS=.0015,.015,.003,.003,.004,.003
    LAT=43.0
    D='/home/claude/data/wy/';OUT='/home/claude/elk-atlas/docs/states/wy/'
OW,OH=round(W/OCS),round(H/OCS)
# SP=deer builds the Wyoming deer map (docs/states/wd/): deer hunt areas instead of elk hunt areas. Only the unit-specific
# files are written there (data.json, gmuhr.txt, own.png and cpwacc.txt with deer access areas, terrain/); the app reads every
# other layer from docs/states/wy/.
SPD=os.environ.get('SP')=='deer';OUTB=OUT
if SPD:OUT='/home/claude/elk-atlas/docs/states/wd/'
LABF=D+('lab_d.npy' if SPD else 'lab.npy');OWNF=D+('own_d.npy' if SPD else 'own.npy');TPD=D+('tpd/' if SPD else 'tp/')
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
def uid(n):
    # Idaho unit names to numbers: '10' -> 10, '10A' -> 1101, '36B' -> 1362 (the app shows D.ulab)
    m=re.match(r'^(\d{1,2})([A-Z]?)$',str(n).strip())
    if not m:return None
    return int(m.group(1)) if not m.group(2) else 1000+int(m.group(1))*10+ord(m.group(2))-64
def districts():
    G={}
    if ST=='ID':
        for f in gj('gmu.geojson'):
            u=uid(f['properties']['NAME'])
            if u:G[u]=f
        return G
    for f in gj('dha.geojson' if SPD else 'ha.geojson'):
        G[int(f['properties']['HUNTAREA'])]=f
    return G
def loadjson(fn,default):
    try:return json.load(open(fn))
    except Exception:return default
DJ=OUT+'data.json'
def dsave(upd):
    d=loadjson(DJ,None)
    if d is None:d={k:v for k,v in loadjson(OUTB+'data.json',{}).items() if k in('hw','pts')} if SPD else {}
    d.update(upd);json.dump(d,open(DJ,'w'),separators=(',',':'))

# ---------------------------------------------------------------- land
def land():
    G=districts()
    S={k:np.load(D+f'sma/{k}.npy') for k in ['DOD','BLM','NPS','USFS','USFW','BOR','BIA','OFED','STATE','LOCAL']}
    ras=np.zeros((OH,OW),np.uint8)
    # order: later wins
    for k,c in [('LOCAL',7),('STATE',4),('BOR',5),('OFED',5),('USFW',5),('BLM',1),('USFS',2),('NPS',7),('DOD',7),('BIA',7)]:
        ras[S[k]]=c
    wild=[(g,1) for f in gj('wild.geojson') for g in [f['geometry']] if g]
    wm=raster(wild,OCS)
    ras[(wm==1)&((ras==1)|(ras==2))]=3
    lab=raster([(f['geometry'],u) for u,f in G.items()],OCS,dtype='int32')
    stm=raster([(f['geometry'],1) for f in gj('state.geojson')],OCS)
    ras[(lab==0)&(stm==1)&(ras!=5)]=7   # tribal lands, parks and other areas outside WGFD hunt areas
    if ST=='ID':   # reservations and areas IDFG closes to big game hunting
        cl=raster([(f['geometry'],1) for fn in ('tribal.geojson','closed.geojson') for f in gj(fn) if f['geometry']],OCS);ras[cl==1]=7
    ras[stm==0]=6
    # access bit: FWP WMAs, Block Management, other access programs
    elkok=lambda f:('deer' if SPD else 'elk') in str(f['properties'].get('Species') or ('deer' if SPD else 'elk')).lower()   # Walk-In and HMA areas list the species they're open for
    ACCF=(('ay.geojson','AY','NAME','Acreage',None),('tracts.geojson','LT','Partnership',None,'IDFGMoreInfo'),('wha.geojson','WHA','PROPERTY',None,None)) if ST=='ID' else (('whma.geojson','WHMA','WHMA_Name','Acres',None),('paa.geojson','PAA','PAA_Name','Acres',None),('wih.geojson','WIH','WIH_Name','Acres',None),('hma.geojson','HMA','HMA_NAME','Acres',None))
    if ST=='ID':elkok=lambda f:(f['properties'].get('ACTIVE','Y')=='Y' and f['properties'].get('BigGame',1)==1)
    acc=[(f['geometry'],1) for fn,*_ in ACCF for f in gj(fn) if f['geometry'] and elkok(f)]
    am=raster(acc,OCS)
    ras=ras|(am.astype(np.uint8)<<3)
    Image.fromarray(ras,'L').save(OUT+'own.png',optimize=True)
    np.save(OWNF,ras);np.save(LABF,lab)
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
    for fn,typ,nk,ak,uk in ACCF:
        for f in gj(fn):
            p=f['properties'];ps=polys(f['geometry'])
            if not ps or not elkok(f):continue
            nm=(p.get(nk) if nk else None) or typ
            if typ=='WIH':nm=f"{nm} Walk-In Area"+(f" ({p.get('AccessDates')})" if p.get('AccessDates') else '')
            if typ=='HMA':nm=f"{nm} HMA (permission slip required)"
            if typ=='AY':nm=f"{nm} (Access Yes!)"
            if typ=='LT':nm=f"{nm} large tract access"+(f" ({p.get('Access')})" if p.get('Access') else '')
            if typ=='WHA':nm=f"{str(nm).title()} (wildlife habitat area)"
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
    dsave({'gmu':'\n'.join(lines)})
    # hi-res shared-border file via gmu_hr logic
    fc={"type":"FeatureCollection","features":[{"type":"Feature","properties":{"GMUID":u},"geometry":G[u]['geometry']} for u in G]}
    hf=D+('hd_gmuid_d.geojson' if SPD else 'hd_gmuid.geojson');json.dump(fc,open(hf,'w'))
    os.system(f"python3 {os.path.dirname(__file__)}/gmu_hr.py {hf} {OUT}gmuhr.txt 5 {X0} {Y0} {LAT}")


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
    for n,lo,la in [('Gannett Pk 13804',-109.654,43.184),('Cheyenne 6062',-104.82,41.14),('Jackson 6237',-110.76,43.48)]:
        if X0<lo<X0+W and Y0-H<la<Y0:print(n,ft[int((Y0-la)/ECS),int((lo-X0)/ECS)])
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
    if ST=='ID':   # IDFG publishes no statewide elk seasonal range; wolves occur statewide: both layers stay empty
        z=np.zeros((ny,nx),np.uint8);Image.fromarray(z,'L').save(OUT+'elkrange.png',optimize=True);Image.fromarray(z,'L').save(OUT+'wolf.png',optimize=True);return
    a=np.zeros((ny,nx),np.uint8)
    F=[f for f in gj('elkrange.geojson') if f['geometry']]
    WIN=('WIN','WYL','SWR')
    for sel,b in ((lambda r:r not in('OUT','UND',''),0),(lambda r:any(w in r for w in WIN),3)):
        m=raster([(f['geometry'],1) for f in F if sel(str(f['properties'].get('RANGE') or ''))],WCS);a|=(m.astype(np.uint8)<<b);print(b,m.mean())
    Image.fromarray(a,'L').save(OUT+'elkrange.png',optimize=True)
    w=raster([(f['geometry'],255) for f in gj('wolf.geojson') if f['geometry']],WCS)   # wolf trophy game areas (wolves also occur elsewhere as predators)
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
    os.makedirs(OUT+'terrain',exist_ok=True);os.makedirs(TPD,exist_ok=True)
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
        pf=f'{TPD}{u}.json'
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
        json.dump([u,bb,st],open(f'{TPD}{u}.json','w'))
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
    G=districts();own=np.load(OWNF);lab=np.load(LABF)
    pts={}
    for u,f in G.items():
        sh=shape(f['geometry']);c=sh.representative_point();pts[u]=(round(c.x,4),round(c.y,4))
    ids=sorted(pts);out={}
    for i in range(0,len(ids),50):
        ch=ids[i:i+50];co=';'.join(['-93.2650,44.9778']+[f"{pts[u][0]},{pts[u][1]}" for u in ch])
        r=subprocess.run(["curl","-s","-m","120",f"https://router.project-osrm.org/table/v1/driving/{co}?sources=0&annotations=distance,duration"],capture_output=True)
        j=json.loads(r.stdout)
        for u,dm,du in zip(ch,j['distances'][0][1:],j['durations'][0][1:]):
            if dm:out[str(u)]=round(dm/1609.34)
    dsave({'msp':out});print('msp',len(out),[out.get(k) for k in ('100','313','380','410','700')])


# ---------------------------------------------------------------- licenses, draw curves, harvest
DTR=r'(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\.? \d{1,2}'
def regs():return regs_file(D+'regs2026.txt')
def regs_file(fn):
    """WGFD Chapter 7 (elk) / Chapter 6 (deer) season table (two columns per page) -> [areas,type,archery dates,regular dates,limitations,quota]."""
    L=open(fn).read().split('\n');out=[];hdr=None;frag=[];DEER='deer' in fn;blk=0
    for li,ln in enumerate(L):
        ln=re.sub(r'\b(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\.(\d)',r'\1. \2',ln)
        if re.search(r'Area\s+Type\s+Opens',ln):
            hdr=([m.start() for m in re.finditer(r'\bArea\b',ln)],[m.start() for m in re.finditer('Opens',ln)]);blk+=1;continue
        if not hdr:continue
        if re.search(r'Section [3-9]\.',ln):hdr=None;continue
        idx,ops=hdr;cut=idx[1]-3 if len(idx)>1 else 10**6
        for half,(seg,off) in enumerate(((ln[:cut],0),(ln[cut:],cut))):
            m=re.match(r'^\s*(\d{1,3}(?:\s*,\s*\d{1,3})*)\s+(Gen|\d)\s+(.*)$',seg)
            if not m:
                t=seg.strip()
                if t and not re.search(DTR,t) and 'WGFD' not in t and not re.fullmatch(r'[\dA-Z\- ]+',t):
                    if DEER:frag.append((li,half,blk,t))
                    elif out and out[-1][6]==half:out[-1][4]+=' '+t
                continue
            rest=m.group(3);base=seg.index(rest)+off
            ds=[(mm.start()+base,mm.group(0).replace('.','')) for mm in re.finditer(DTR,rest)]
            r_op=ops[2*half+1] if len(ops)>2*half+1 else None
            arch=[d for x,d in ds if r_op and x<r_op-4];reg=[d for x,d in ds if not(r_op and x<r_op-4)]
            tail=re.sub(DTR,'',rest).strip();q=re.match(r'^(Unlimited|\d[\d,]*)\s*(.*)$',tail)
            quota,lim=(q.group(1),q.group(2)) if q else (None,tail)
            out.append([[int(v) for v in re.split(r'\s*,\s*',m.group(1))],m.group(2),arch,reg,lim.replace('- ',''),quota,half,li,blk])
    if DEER:
        # deer tables centre multi-line limitations on their row: give each fragment to the nearest row in its column
        # (a fragment just above a row belongs to that row)
        pieces={id(o):[(o[7],o[4])] for o in out}
        for li,half,b,t in frag:
            c=[o for o in out if o[6]==half and o[8]==b and abs(o[7]-li)<=3]
            if not c:continue
            o=min(c,key=lambda o:(abs(o[7]-li),0 if o[7]>li else 1));pieces[id(o)].append((li,t))
        for o in out:o[4]=' '.join(t for _,t in sorted(pieces[id(o)]) if t).replace('- ','')
    out=[o[:7] for o in out]
    for o in out:o[4]=re.sub(r'\s+',' ',re.sub(r'WGFD\.WYO\.GOV|ELK|DEER','',o[4])).strip()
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
class _G:
    def __init__(s,L):s.L=L
    def group(s,i):return s.L[i]
def dharv(fn):
    """WGFD deer harvest report Tables 7 (mule deer) and 8 (whitetail) -> {'mule'|'wtd':{(area,key):(hunters,bucks,total)}};
    key is the license type ('GEN','1','3',...) or TOT/RES/NR (hunters)."""
    H={'mule':{},'wtd':{}};sp=None;area=None
    if not os.path.exists(fn):return H
    num=lambda v:float(v.replace(',','')) if v not in('-','') else 0
    for ln in open(fn):
        if 'Table 7' in ln or 'TABLE III-A' in ln:sp='mule'
        elif 'Table 8' in ln or 'TABLE VI-A' in ln:sp='wtd'
        elif re.search(r'Table (9|1\d)\b',ln) or re.match(r'\s*TABLE [IVX]+(-[B-Z])?\s*$',ln):sp=None
        if not sp:continue
        m=re.match(r'^\s{0,6}(\d{1,3}) ([A-Z][A-Za-z\.\'\- ]+?)\s*$',ln)
        if m:area=int(m.group(1));continue
        if area is None:continue
        m=re.search(r'(?:^|\s)(GEN|Gen|General|\d{1,2}|Total|Resident|Nonresident)\s+([\d,]+)\s+([\d,]+)\s+([\d,]+)\s+([\d,]+)\s+([\d,]+)\s+([\d,]+)\s+([\d.]+)',ln)
        if not m:
            m=re.search(r'(?:^|\s)(GEN|Gen|General|\d{1,2}|Total|Resident|Nonresident)\s+([\d,]+)\s+([\d,]+)\s+([\d,]+)\s+([\d,]+)\s+([\d,]+)\s+[\d.]+%',ln)
            if m:m=_G([None]+list(m.groups()))
        if not m:continue
        k=m.group(1);k={'Gen':'GEN','General':'GEN','Total':'TOT','Resident':'RES','Nonresident':'NR'}.get(k,k)
        if (area,k) in H[sp] and k not in('TOT','RES','NR'):
            a=H[sp][(area,k)];H[sp][(area,k)]=(a[0]+num(m.group(2)),a[1]+num(m.group(3)),a[2]+num(m.group(6)));continue
        H[sp][(area,k)]=(num(m.group(2)),num(m.group(3)),num(m.group(6)))
    return H
def codes_deer():
    """Wyoming deer licenses: Region general (GEN-<area>, GENA- archery) and limited quota (<area>-<type>), seasons from the
    2026 deer regulation (Chapter 6), nonresident draw curves from the deer demand reports (ddraw/), success from the 2024
    and 2025 deer harvest reports (mule deer + whitetail on the same license). dsp: species harvest by area for the map."""
    G=districts();RR=regs_file(D+'regs_deer2026.txt');YR=list(range(2023,2027))
    ar={u:(G[u]['properties'].get('Region') or '?').strip() for u in G}
    PP={y:drawrep(D+f'ddraw/{y}PP.txt',True) for y in YR};RN={y:drawrep(D+f'ddraw/{y}R.txt',False) for y in YR}
    SP={y:drawrep(D+f'ddraw/{y}SPP.txt',True) for y in YR};SR={y:drawrep(D+f'ddraw/{y}SR.txt',False) for y in YR}
    HS={2024:dharv(D+'dharv2024.txt'),2025:dharv(D+'dharv2025.txt')}
    def comb(y,a,k):
        m=HS[y]['mule'].get((a,k));w=HS[y]['wtd'].get((a,k))
        if not m and not w:return None
        h=max((m or (0,0,0))[0],(w or (0,0,0))[0]);return (h,(m or (0,0,0))[1]+(w or (0,0,0))[1],(m or (0,0,0))[2]+(w or (0,0,0))[2])
    def hp_of(k,P=PP,RQ=RN):
        v=[]
        for y in YR:
            if k in P[y] or k in RQ[y]:
                rows=P[y].get(k,[None,0,[]])[2];rq,ra=(RQ[y][k][1],RQ[y][k][2]) if k in RQ[y] else (0,0);v.append(curve(rows,rq,ra))
            else:v.append(None)
        return v if any(v) else None
    sexk=lambda t:'F' if re.search(r'doe|fawn|antlerless',t,re.I) else 'M' if re.search(r'antlered',t,re.I) else 'E'
    def spk(t):
        w=re.search(r'white-?\s*tailed',t,re.I);m=re.search(r'mule',t,re.I)
        rest=re.sub(r'(white-?\s*tailed|mule)\s+deer','',t,flags=re.I)
        if re.search(r'\bdeer\b',rest,re.I) or (w and m) or not (w or m):return 'any'
        return 'wtd' if w else 'mule'
    def dfmt(d):return ' – '.join(d) if d else ''
    def succ(a,t,y=2025,sk='any'):
        # WGFD reports mule deer and whitetail in separate tables with separate hunter counts, so success is worked out per
        # species; an any-deer license gets the better of the two (labelled so in the app)
        bk=t in('GEN','1','2','3','9');best=(None,None)
        for s in (('mule','wtd') if sk=='any' else (sk,)):
            h=HS[y][s].get((a,t))
            if not h or h[0]<5:continue
            r=round(100*(h[1] if bk else h[2])/h[0],1)
            if best[0] is None or r>best[0]:best=(r,int(h[0]))
        return best
    def spdesc(hs):
        sp=hs and hs[-1]
        if not sp:return ''
        bp=[(int(x.split(':')[0]),int(x.split(':')[1])) for x in sp.split(',')];sure=next((l for l,v in bp if v>=100),None)
        return f" · special draw 2026: {('every applicant drew' if sure==0 else 'everyone with '+str(sure)+'+ points drew') if sure is not None else 'top odds '+str(max(v for _,v in bp))+'%'}"
    codes=[];hp={};desc={};hpS={};byk=collections.OrderedDict()
    for areas,typ,arch,regd,lim,q,_ in RR:
        for a in areas:
            if a in G:byk.setdefault((a,typ),[]).append((arch,regd,lim,q,areas))
    SPN={'wtd':'white-tailed deer','mule':'mule deer','any':'deer'}
    for (a,typ),L in byk.items():
        first=L[0][2];sx=sexk(first);sk=spk(first)
        seas='; '.join(f"{x[2]}: {('archery '+dfmt(x[0])+', ') if x[0] else ''}{('rifle ' if x[0] else '')+dfmt(x[1])}" for x in L)
        priv='P' if 'private land' in first.lower() and 'entire area' not in first.lower() else 'O'
        if typ=='Gen':
            rk=ar[a]+'-G';sc,hn=succ(a,'GEN',sk=sk);hc=f"GEN-{a}"
            codes.append([hc,sx,priv,1,'R','G',[a],None,None,None,0,sc,hn,None,sk]);hp[hc]=hp_of(rk)
            desc[hc]=f"Nonresident Region {ar[a]} general deer license · {seas}"
            if any(x[0] for x in L):
                hc2=f"GENA-{a}";codes.append([hc2,sx,priv,1,'A','G',[a],None,None,None,0,None,None,None,sk]);hp[hc2]=hp[hc]
                desc[hc2]=f"Region {ar[a]} general license, special archery season (archery license also needed) · {seas}"
            hpS[hc]=hp_of(rk,SP,SR);desc[hc]+=spdesc(hpS[hc]);continue
        k=hc=f"{a}-{typ}";q=next((x[3] for x in L if x[3]),None);quota=None if not q or q=='Unlimited' else int(q.replace(',',''))
        meth='A' if typ=='9' or 'archery only' in first.lower() else 'R';sc,hn=succ(a,typ,sk=sk)
        c=[hc,sx,priv,1,meth,'P',sorted(set(L[0][4])) if len(L[0][4])>1 else [a],None,None,None,0,sc,hn,quota,sk]
        h=hp_of(k)
        if h:hp[hc]=h
        last=next((PP[y][k] for y in reversed(YR) if k in PP[y]),None)
        if last:
            z=[(p,ap,o) for p,ap,o in last[2] if p=='0'];c[7]=sum(ap for _,ap,_ in z) or None;c[8]=round(sum(ap*o/100 for _,ap,o in z)) if z else None
            pos=[int(p) for p,ap,o in last[2] if p.isdigit() and o>0];c[9]=min(pos) if pos else None
        hs=hp_of(k,SP,SR)
        if hs:hpS[hc]=hs
        codes.append(c)
        kind={'6':'Type 6 (reduced price)','7':'Type 7 (reduced price)','8':'Type 8 (reduced price)','9':'Type 9 archery only'}.get(typ,'Type '+typ)
        desc[hc]=f"Limited quota {kind}, {SPN[sk]} · quota {q or '?'} (resident + nonresident) · {seas}"+spdesc(hs)+('' if h else ' · no nonresident draw report (often leftover or reduced-price doe/fawn)')
    uh={'1':{}};nr={};dsp={}
    for a in G:
        t={};n={}
        for y in HS:

            # per area and year: mule [bucks, all deer, hunters, NR hunters, NR bucks, hunters on antlered-type licenses], then the same six for whitetail
            r=[]
            for s_ in ('mule','wtd'):
                T=HS[y][s_].get((a,'TOT'),(0,0,0));N=HS[y][s_].get((a,'NR'),(0,0,0));bh=sum(HS[y][s_].get((a,k),(0,0,0))[0] for k in ('GEN','1','2','3'));r+=[int(T[1]),int(T[2]),int(T[0]),int(N[0]),int(N[1]),int(bh)]
            dsp.setdefault(str(y),{})[str(a)]=r
        uh['1'][str(a)]=t;nr[str(a)]=n
    names={str(a):G[a]['properties'].get('HUNTNAME') or '' for a in G}
    dsave({'codes':codes,'hp':hp,'hpS':hpS,'hpG':None,'hp0':YR[0],'drawYr':2026,'hist':{},'uharv':uh,'uyrs':['2024','2025'],'succYr':2025,'nrh':nr,'cdesc':desc,'hdn':names,'wyreg':{str(a):ar[a] for a in G},'dau':{},'pops':{},'otc':{},'maps':[],'cabins':[],'dsp':dsp,'deerwy':1})
    print('deer codes',len(codes),collections.Counter(c[5]+c[4]+c[1] for c in codes),'hp',len(hp),'with succ',sum(1 for c in codes if c[11] is not None),'gen hp',sum(1 for c in codes if c[5]=='G' and hp.get(c[0])))
def hs_table(fn):
    """IDFG Hunt Planner harvest statistics page (general by unit, or controlled by hunt) -> list of row lists."""
    import html as H
    if not os.path.exists(fn):return []
    t=open(fn).read();i=t.find('<tbody');j=t.find('</tbody>',i);rows=[]
    for tr in re.findall(r'<tr>(.*?)</tr>',t[i:j],re.S):
        rows.append([H.unescape(re.sub(r'<[^>]+>','',c)).strip() for c in re.findall(r'<td[^>]*>(.*?)</td>',tr,re.S)])
    return rows
def codes_id():
    """Idaho elk: general zone tags (A and B tags, one code per zone and tag) and controlled hunts (one code per hunt number).
    Idaho has no points: controlled hunts are a random draw with nonresidents capped at 10% of each hunt, so the curve is
    one level (0 points) per year from IDFG's first-choice nonresident results. General tags aren't drawn; nonresident
    general tags are capped by zone and sold first come, first served. Success from the IDFG harvest statistics."""
    G=districts();RD=D+'raw/';YR=list(range(2021,2027))
    zone={u:(G[u]['properties'].get('Elk_Zone') or '').strip() for u in G}
    num=lambda v:float(v.replace(',','')) if v not in ('',None) else None
    toks=lambda a:[uid(x) for x in re.findall(r'\b(\d{1,2}[AB]?)\b',a or '') if uid(x) in G]
    MON=['','Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec']
    df=lambda d:(lambda m,dd,y:f"{MON[int(m)]} {int(dd)}")(*d.split('/'))
    METH={'Any Weapon':'R','Archery':'A','Muzzleloader':'M','Short-Range Weapons':'M','Short-Range Weapon':'M'}
    def sexk(o):
        o=(o or '').lower()
        if o.startswith('antlerless or') or 'either' in o:return 'E'
        if o in('antlerless','spike','antlerless or spike'):return 'F' if o=='antlerless' else 'E'
        return 'M'
    # harvest: general by unit and method, controlled by hunt
    GH={};CH={}
    for y in range(2021,2026):
        for r in hs_table(RD+f'hs_general_{y}.html'):
            if len(r)<10:continue
            u=uid(r[1]);
            if u is None:continue
            GH[(u,r[0],y)]=[num(r[2]) or 0,num(r[3]) or 0,num(r[6]) or 0,num(r[7]) or 0]   # harvest, hunters, antlered, antlerless
        for r in hs_table(RD+f'hs_controlled_{y}.html'):
            if len(r)<10:continue
            CH[(r[0],y)]=[num(r[3]) or 0,num(r[4]) or 0,num(r[5]),num(r[7]) or 0]   # hunters, harvest, success %, antlered
    OD={y:{str(r['CHunt']):r for r in json.load(open(RD+f'odds_elk_{y}.json'))['rows']} for y in YR if os.path.exists(RD+f'odds_elk_{y}.json')}
    L=json.load(open(RD+'list_elk_2026.json'))['rows']
    codes=[];hp={};desc={}
    # 2026 nonresident general tag draw by zone (first-choice applicants; the first IDFG draw for these tags)
    ZO={}
    if os.path.exists(RD+'nrdraw2026.txt'):
        for ln in open(RD+'nrdraw2026.txt'):
            m=re.match(r'^\s*([A-Z][A-Za-z\- ]+?) ([AB])\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)%',ln)
            if m:ZO[(m.group(1).replace(' ','').replace('-',''),m.group(2))]=tuple(int(m.group(k)) for k in (3,4,5,6))
    # general zone tags
    gz=collections.OrderedDict()
    for r in L:
        if not r['season'].startswith('General'):continue
        t='A' if ' A Tag' in r['season'] else 'B';z=re.sub(r'^Elk [AB] Tag - ','',r['tag']).replace(' Zone','').strip()
        gz.setdefault((z,t,METH.get(r['method'],'R')),[]).append(r)
    for (z,t,meth),rs in gz.items():
        us=sorted({u for r in rs for u in toks(r['area'])} or {u for u in G if zone[u]==z})
        if not us:continue
        sx=['M' if sexk(r['ornament'])=='M' else sexk(r['ornament']) for r in rs];sex='M' if 'M' in sx else 'E' if 'E' in sx else 'F'
        hc=f"{z.replace(' ','').replace('-','')}{t}-{dict(R='rifle',A='arch',M='muzz')[meth]}"
        # zone success for that method: antlered (or all elk) per hunter across its units, latest year
        key={'R':'Any Weapon','A':'Archery','M':'Muzzleloader'}[meth];sc=hn=None
        for y in (2025,2024):
            hv=[GH[(u,key,y)] for u in us if (u,key,y) in GH]
            if hv and sum(x[1] for x in hv)>=20:
                h=sum(x[1] for x in hv);sc=round(100*sum((x[2] if sex=='M' else x[0]) for x in hv)/h,1);hn=int(h);break
        codes.append([hc,sex,'P' if all('private' in (r['area'] or '').lower() for r in rs) else 'O',1,meth,'G',us,None,None,None,0,sc,hn,None])
        zo=ZO.get((z.replace(' ','').replace('-',''),t))
        hp[hc]=[None]*(len(YR)-1)+([f"0:{round(100*zo[2]/zo[1]) if zo[1] else 100}"] if zo else [None])
        if zo:codes[-1][7],codes[-1][8],codes[-1][13]=zo[1],zo[2],zo[0]
        seas='; '.join(f"{r['ornament']} {r['method'].lower()} in {r['area']}: {('archery ' if METH.get(r['method'])=='A' else '')}{df(r['open'])} – {df(r['close'])}" for r in rs)
        desc[hc]=f"Nonresident general {t} tag, {z} Zone ({dict(R='any-weapon seasons',A='archery seasons; archery permit needed',M='muzzleloader or short-range seasons')[meth]}; one {t} tag covers every season on it) · {seas}"+(f" · 2026 nonresident draw: {zo[0]} tags, {zo[2]} of {zo[1]} first-choice applicants drew" if zo else '')
    # controlled hunts
    for r in L:
        s=r['season']
        if not s.startswith('Controlled') or 'Youth' in s or 'Outfitter' in s:continue
        n=str(r['number']);us=toks(r['area'])
        if not us:continue
        meth=METH.get(r['method'],'R');sex='F' if 'Antlerless' in s and 'Either' not in s else 'E' if 'Either' in s else sexk(r['ornament'])
        o=OD.get(2026,{}).get(n);curve=[]
        for y in YR:
            q=OD.get(y,{}).get(n)
            if not q or not q.get('NonResApp'):curve.append(None if not q else ('0:100' if q.get('PermitAvailable') and not q.get('ApplChoice1') else None));continue
            curve.append(f"0:{round(100*(q['NonResPermit'] or 0)/q['NonResApp'])}")
        if any(curve):hp[n]=curve
        sc=hn=None
        for y in (2025,2024):
            h=CH.get((n,y))
            if h and h[0]>=5:sc=round(100*((h[3] if sex=='M' else h[1]))/h[0],1);hn=int(h[0]);break
        c=[n,sex,'P' if 'private' in (r['area'] or '').lower() else 'O',1,meth,'P',sorted(set(us)),
           (o or {}).get('NonResApp'),(o or {}).get('NonResPermit'),None,0,sc,hn,r['permits']]
        codes.append(c)
        kind='extra antlerless (a second elk tag)' if 'Extra' in s else s.replace('Controlled Hunt ','').lower()
        wd=f"{'archery ' if meth=='A' else ''}{df(r['open'])} – {df(r['close'])}"
        desc[n]=f"Controlled hunt {n} ({kind}), {r['ornament'].lower()}, {r['method'].lower()} · area {r['area']} · {r['permits']} permits · {r['ornament']}: {wd}"+(f" · 2026 draw: {o['NonResPermit']} of {o['NonResApp']} nonresident first-choice applicants drew" if o and o.get('NonResApp') else '')
    # unit harvest table for the map and unit sheet (general seasons): [bull success %, hunters, all-elk success %, hunters]
    uh={'1':{},'A':{},'M':{}}
    for (u,m,y),v in GH.items():
        k={'Any Weapon':'1','Archery':'A','Muzzleloader':'M'}.get(m)
        if not k or not v[1]:continue
        uh[k].setdefault(str(u),{})[str(y)]=[round(100*v[2]/v[1]),int(v[1]),round(100*v[0]/v[1]),int(v[1])]
    names={str(u):(zone[u]+' Zone' if zone[u] else '') for u in G}
    ulab={str(u):G[u]['properties']['NAME'] for u in G}
    dsave({'codes':codes,'hp':hp,'hpS':{},'hpG':None,'hp0':YR[0],'drawYr':2026,'hist':{},'uharv':uh,'uyrs':[str(y) for y in range(2021,2026)],'succYr':2025,'nrh':{},'cdesc':desc,'hdn':names,'ulab':ulab,'idzone':{str(u):zone[u] for u in G},'dau':{},'pops':{},'otc':{},'maps':[],'cabins':[]})
    print('id codes',len(codes),collections.Counter(c[5]+c[4]+c[1] for c in codes),'hp',len(hp),'succ',sum(1 for c in codes if c[11] is not None))
def codes():
    if SPD:return codes_deer()
    if ST=='ID':return codes_id()
    G=districts();R=regs();YR=list(range(2021,2027))
    reg={'Western':'W','Southern':'S','Eastern':'E'};ar={u:reg.get(G[u]['properties'].get('Region'),'W') for u in G}
    PP={y:drawrep(D+f'draw/{y}PP.txt',True) for y in YR};RN={y:drawrep(D+f'draw/{y}R.txt',False) for y in YR}
    SP={y:drawrep(D+f'draw/{y}SPP.txt',True) for y in YR};SR={y:drawrep(D+f'draw/{y}SR.txt',False) for y in YR}
    HV={2024:harv(D+'harv2024.txt'),2025:harv(D+'harv2025.txt')}
    def hp_of(k,P=PP,RR=RN):
        v=[]
        for y in YR:
            if k in P[y] or k in RR[y]:
                rows=P[y].get(k,[None,0,[]])[2];rq,ra=(RR[y][k][1],RR[y][k][2]) if k in RR[y] else (0,0)
                v.append(curve(rows,rq,ra))
            else:v.append(None)
        return v if any(v) else None
    sexk=lambda t:'F' if re.search(r'antlerless|cow or calf',t,re.I) else 'M' if re.search(r'antlered',t,re.I) else 'E'
    def dfmt(d):return ' – '.join(d) if d else ''
    codes=[];hp={};desc={};hpS={}
    byk=collections.OrderedDict()
    for areas,typ,arch,regd,lim,q,_ in R:
        for a in areas:
            if a not in G:continue
            byk.setdefault((a,typ),[]).append((arch,regd,lim,q,areas))
    def succ(a,t,y=2025):
        h=HV[y].get((a,t))
        if not h or h[0]<1:return None,None
        return round(100*(h[1] if t in('GEN','1','2','3','9') else h[2])/h[0],1),int(h[0])
    for (a,typ),L in byk.items():
        lims=[x[2] for x in L];first=lims[0];sx=sexk(first)
        seas='; '.join(f"{x[2]}: {('archery '+dfmt(x[0])+', ') if x[0] else ''}{dfmt(x[1])}" for x in L)
        priv='P' if 'private land' in first.lower() and 'entire area' not in first.lower() else 'O'
        if typ=='Gen':
            rk=ar[a]+'-G';sc,hn=succ(a,'GEN',sk=sk)
            hc=f"GEN-{a}";codes.append([hc,sx,priv,1,'R','G',[a],None,None,None,0,sc,hn,None]);hp[hc]=hp_of(rk)
            desc[hc]=f"Nonresident Region {ar[a]} general elk license · {seas}"
            if any(x[0] for x in L):
                hc2=f"GENA-{a}";codes.append([hc2,sx,priv,1,'A','G',[a],None,None,None,0,None,None,None]);hp[hc2]=hp[hc]
                desc[hc2]=f"Region {ar[a]} general license, special archery season (archery license also needed) · {seas}"
            hpS[hc]=hp_of(rk,SP,SR);sp=hpS[hc] and hpS[hc][-1]
            if sp:
                bp=[(int(x.split(':')[0]),int(x.split(':')[1])) for x in sp.split(',')];sure=next((l for l,v in bp if v>=100),None)
                desc[hc]+=f" · special draw ($1,965) 2026: {('every applicant drew' if sure==0 else 'everyone with '+str(sure)+'+ points drew') if sure is not None else 'top odds '+str(max(v for _,v in bp))+'%'}"
            continue
        k=f"{a}-{typ}";hc=f"{a}-{typ}"
        q=next((x[3] for x in L if x[3]),None);quota=None if not q or q=='Unlimited' else int(q.replace(',',''))
        meth='A' if typ=='9' or 'archery only' in first.lower() else 'R'
        sc,hn=succ(a,typ)
        c=[hc,sx,priv,1,meth,'P',sorted(set(L[0][4])) if len(L[0][4])>1 else [a],None,None,None,0,sc,hn,quota]
        h=hp_of(k)
        if h:hp[hc]=h
        last=next((PP[y][k] for y in reversed(YR) if k in PP[y]),None)
        if last:
            z=[(p,ap,o) for p,ap,o in last[2] if p=='0'];c[7]=sum(ap for _,ap,_ in z) or None;c[8]=round(sum(ap*o/100 for _,ap,o in z)) if z else None
            pos=[int(p) for p,ap,o in last[2] if p.isdigit() and o>0];c[9]=min(pos) if pos else None
        hs=hp_of(k,SP,SR)
        if hs:hpS[hc]=hs
        codes.append(c)
        kind={'1':'Type 1','2':'Type 2','3':'Type 3','4':'Type 4','5':'Type 5','6':'Type 6 (reduced price)','7':'Type 7 (reduced price)','8':'Type 8 (reduced price)','9':'Type 9 archery only'}.get(typ,'Type '+typ)
        sp=hs and hs[-1];sptxt=''
        if sp:
            bp=[(int(x.split(':')[0]),int(x.split(':')[1])) for x in sp.split(',')];sure=next((l for l,v in bp if v>=100),None)
            sptxt=f" · special draw ($1,965) 2026: {('every applicant drew' if sure==0 else 'everyone with '+str(sure)+'+ points drew') if sure is not None else 'top odds '+str(max(v for _,v in bp))+'%'}"
        desc[hc]=f"Limited quota {kind} · quota {q or '?'} (resident + nonresident) · {seas}"+sptxt+('' if h else ' · no nonresident draw report (often leftover or reduced-price cow/calf)')
    uh={'1':{}};nr={}
    for a in G:
        t={};n={}
        for y,H in HV.items():
            h=H.get((a,'TOT'))
            if h and h[0]>0:t[str(y)]=[round(100*h[1]/h[0]),int(h[0]),round(100*h[2]/h[0]),int(h[0])]
            h=H.get((a,'NR'))
            if h and h[0]>0:n[str(y)]=[int(h[0]),int(h[1]),int(h[2]),0]
        uh['1'][str(a)]=t;nr[str(a)]=n
    names={str(a):G[a]['properties'].get('HUNTNAME') or '' for a in G}
    regions={str(a):ar[a] for a in G}
    dsave({'codes':codes,'hp':hp,'hpS':hpS,'hpG':None,'hp0':2021,'drawYr':2026,'hist':{},'uharv':uh,'uyrs':['2024','2025'],'succYr':2025,'nrh':nr,'cdesc':desc,'hdn':names,'wyreg':regions,'dau':{},'pops':{},'otc':{},'maps':[],'cabins':[]})
    print('codes',len(codes),collections.Counter(c[5]+c[4]+c[1] for c in codes),'hp',len(hp),'with succ',sum(1 for c in codes if c[11] is not None))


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
    OSMA='/home/claude/data/osm/osm_idaho_all.json' if ST=='ID' else '/home/claude/data/osm/osm_wy_all.json';OSMF='/home/claude/data/osm/osm_wy.json' if ST!='ID' else ''
    OSMALL=json.load(open(OSMA)) if os.path.exists(OSMA) else None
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
    STG=_prep(_sh(gj('state.geojson')[0]['geometry']).buffer(.04))
    for k in range(len(lines)):
        c,info,p,pr=lines[k];a=np.asarray(p,dtype=np.float64)[:,:2]
        a=a[(a[:,0]>=X0)&(a[:,0]<=X0+W)&(a[:,1]>=Y0-H)&(a[:,1]<=Y0)]
        lines[k]=(c,info,a,pr) if len(a)>=2 and not (c==10 and not STG.intersects(_LS(a))) else None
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
        if r['STATE_CODE']==ST:T[r['CITY'].lower()]=(float(r['LONGITUDE']),float(r['LATITUDE']))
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
    OFF=[('WGFD Headquarters','307-777-4600','5400 Bishop Blvd, Cheyenne','cheyenne'),('Casper Region','307-473-3400','3030 Energy Ln, Casper','casper'),('Cody Region','307-527-7125','2820 WY-120, Cody','cody'),
      ('Green River Region','307-875-3223','351 Astle Ave, Green River','green river'),('Jackson Region','307-733-2321','420 N Cache St, Jackson','jackson'),('Lander Region','307-332-2688','260 Buena Vista Dr, Lander','lander'),
      ('Laramie Region','307-745-4046','1212 S Adams St, Laramie','laramie'),('Pinedale Region','307-367-4353','432 E Mill St, Pinedale','pinedale'),('Sheridan Region','307-672-7418','700 Valley View Dr, Sheridan','sheridan')]
    if ST=='ID':   # IDFG office list (idfg.idaho.gov/offices, checked Nov 2026)
        OFF=[('IDFG Headquarters','208-334-3700','600 S. Walnut St, Boise','boise'),('Panhandle Region',"208-769-1414","2885 W. Kathleen Ave, Coeur d'Alene","coeur d'alene"),('Clearwater Region','208-799-5010','3316 16th St, Lewiston','lewiston'),
          ('Southwest Region (Nampa)','208-465-8465','15950 N. Gate Blvd, Nampa','nampa'),('Southwest Region (McCall)','208-634-8137','555 Deinhard Ln, McCall','mccall'),('Magic Valley Region','208-324-4359','324 S 417 E, Suite 1, Jerome','jerome'),
          ('Southeast Region','208-232-4703','1345 Barton Rd, Pocatello','pocatello'),('Upper Snake Region','208-525-7290','4279 Commerce Circle, Idaho Falls','idaho falls'),('Salmon Region','208-756-2271','99 Hwy 93 N, Salmon','salmon')]
    off=[[n,ph,ad,round(T[c][0],4),round(T[c][1],4)] for n,ph,ad,c in OFF if c in T]
    HOS="""Cheyenne Regional Medical Center|Cheyenne
Banner Wyoming Medical Center|Casper
Ivinson Memorial Hospital|Laramie
St. John's Health|Jackson
Cody Regional Health|Cody
SageWest Health Care|Lander
SageWest Health Care|Riverton
Sheridan Memorial Hospital|Sheridan
Campbell County Memorial Hospital|Gillette
Memorial Hospital of Sweetwater County|Rock Springs
Evanston Regional Hospital|Evanston
Memorial Hospital of Carbon County|Rawlins
Sublette County Health|Pinedale
Star Valley Health|Afton
Powell Valley Healthcare|Powell
South Big Horn County Hospital|Basin
North Big Horn Hospital|Lovell
Hot Springs Health|Thermopolis
Washakie Medical Center|Worland
Johnson County Healthcare Center|Buffalo
Platte County Memorial Hospital|Wheatland
Community Hospital|Torrington
Niobrara Health and Life Center|Lusk
Weston County Health Services|Newcastle
Crook County Medical Services|Sundance
Memorial Hospital of Converse County|Douglas
South Lincoln Medical Center|Kemmerer
Sublette County Health Big Piney|Big Piney"""
    hos=[]
    if ST=='ID':   # HIFLD hospitals (general acute care and critical access, open), specialty hospitals left out
        SKIP=('Intermountain','Vibra','Specialty','Advanced Care','Treasure Valley Hospital','Idaho Doctors')
        for f in json.load(open(D+'hos.json'))['features']:
            a=f['attributes'];n=re.sub(r"'S\b","'s",a['NAME'].title())
            if not any(k in n for k in SKIP):hos.append([n,a['CITY'].title(),'ER',round(a['LONGITUDE'],4),round(a['LATITUDE'],4)])
        HOS=''
    for ln in (HOS.split('\n') if HOS else []):
        n,c=ln.split('|');p=T.get(c.lower())
        if p:hos.append([n,c,'ER',round(p[0],4),round(p[1],4)])
        else:print('hos missing',c)
    json.dump({'pts':'\n'.join(pts)},open(D+'pts.json','w'))
    dsave({'pts':'\n'.join(pts)})
    ex=loadjson(OUT+'extra.json',{});ex.update({'th2':th,'camp':camp,'towns':towns,'off':off,'hos':hos,'mig':ex.get('mig','')})
    json.dump(ex,open(OUT+'extra.json','w'),separators=(',',':'))
    print('pts',len(pts),'th2',len(th),'camp',len(camp),'towns',len(towns),'off',len(off),'hos',len(hos))
def snow():
    src=open(os.path.dirname(os.path.abspath(__file__))+'/snow.py').read()
    src=src.replace(':CO:SNTL',f':{ST}:SNTL').replace('-109.2<s["longitude"]<-104.5',f'{X0-.1}<s["longitude"]<{X0+W+.1}').replace("open('data/snow.json','w')",f"open('{D}snow.json','w')")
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
    d=json.load(open(DJ));e=json.load(open(OUTB+'extra.json'))
    own=np.load(OWNF);lab=np.load(LABF);NY,NX=own.shape;CS=OCS
    c=own&7;pub=((c>=1)&(c<=5))|((own>>3)&1==1);ll=np.zeros_like(own)
    up=lambda img,f:np.array(img)[np.minimum((np.arange(NY)[:,None]*CS/f).astype(int),np.array(img).shape[0]-1),np.minimum((np.arange(NX)[None,:]*CS/f).astype(int),np.array(img).shape[1]-1)]
    elk=up(Image.open(OUTB+'elkrange.png'),WCS);wolf=up(Image.open(OUTB+'wolf.png'),WCS)>0
    r=json.load(open(D+'roads.json'));Q=r['q'];lines=[];segs=[]
    for l in r['ln'].split('\n'):
        t=l.split(' ');cl,i,x,y=map(int,t[0].split(','));p=[(X0+x/Q,Y0-y/Q)]
        for q in t[1:]:
            dx,dy=map(int,q.split(','));x+=dx;y+=dy;p.append((X0+x/Q,Y0-y/Q))
        if cl not in(5,6,10) and len(p)>1:lines.append(({'type':'LineString','coordinates':p},1))
        if cl in(1,2):segs.append(p)
    acc=raster(lines,CS,all_touched=True)
    for ln in d['pts'].split('\n'):
        q=ln.split('|');x=int((float(q[1])-X0)/CS);y=int((Y0-float(q[2]))/CS)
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
