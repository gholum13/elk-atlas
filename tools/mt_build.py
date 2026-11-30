"""Build Montana atlas data into docs/states/mt/. Stages: python3 mt_build.py land|terr|ux|...
Grid must match GRIDS.MT in docs/index.html."""
import json,sys,os,math,re,collections,numpy as np
from PIL import Image
X0,Y0,W,H=-116.1,49.05,12.1,4.8
OCS,RCS,ECS,VCS,WCS,GCS=.002,.02,.004,.004,.005,.003
OW,OH=round(W/OCS),round(H/OCS)
D='/home/claude/data/mt/';OUT='/home/claude/elk-atlas/docs/states/mt/'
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
def districts():
    G={}
    for f in gj('hd.geojson'):
        G[int(f['properties']['DISTRICT'])]=f
    return G
def loadjson(fn,default):
    try:return json.load(open(fn))
    except Exception:return default
DJ=OUT+'data.json'
def dsave(upd):
    d=loadjson(DJ,{});d.update(upd);json.dump(d,open(DJ,'w'),separators=(',',':'))

# ---------------------------------------------------------------- land
def land():
    G=districts()
    S={k:np.load(D+f'sma2/{k}.npy') for k in ['DOD','BLM','NPS','USFS','USFW','BOR','BIA','OFED','STATE','LOCAL']}
    ras=np.zeros((OH,OW),np.uint8)
    # order: later wins
    for k,c in [('LOCAL',7),('STATE',4),('BOR',5),('OFED',5),('USFW',5),('BLM',1),('USFS',2),('NPS',7),('DOD',7),('BIA',7)]:
        ras[S[k]]=c
    wild=[(g,1) for f in gj('wild.geojson') for g in [f['geometry']] if g]
    wm=raster(wild,OCS)
    ras[(wm==1)&((ras==1)|(ras==2))]=3
    lab=raster([(f['geometry'],u) for u,f in G.items()],OCS,dtype='int32')
    stm=raster([(f['geometry'],1) for f in gj('state.geojson')],OCS)
    ras[(lab==0)&(stm==1)&(ras!=5)]=7   # tribal lands and other areas outside FWP districts
    ras[stm==0]=6
    # access bit: FWP WMAs, Block Management, other access programs
    acc=[(f['geometry'],1) for fn in ('wma.geojson','bma.geojson','access.geojson') for f in gj(fn) if f['geometry']]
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
    for fn,typ,nk,ak,uk in (('wma.geojson','WMA','NAME','ACRES','WEB_PAGE'),('bma.geojson','BMA','BMANAME',None,'PDFMAP'),('access.geojson','ACC',None,None,None)):
        for f in gj(fn):
            p=f['properties'];ps=polys(f['geometry'])
            if not ps:continue
            nm=(p.get(nk) if nk else None) or p.get('NAME') or p.get('PROGRAMNAME') or p.get('PROPNAME') or ('Access area' if typ=='ACC' else typ)
            if typ=='BMA':nm=f"{nm} (BMA {p.get('BMANUM','')}".rstrip()+')'
            big=max(ps,key=lambda q:len(q[0]))[0];cx=sum(q[0] for q in big)/len(big);cy=sum(q[1] for q in big)/len(big)
            from shapely.geometry import shape
            ac=round(shape(f['geometry']).area*(111320**2)*math.cos(math.radians(cy))/4046.86)
            if ak and p.get(ak):ac=int(p[ak])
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
    json.dump(fc,open(D+'hd_gmuid.geojson','w'))
    os.system(f"python3 {os.path.dirname(__file__)}/gmu_hr.py {D}hd_gmuid.geojson {OUT}gmuhr.txt 5 {X0} {Y0} 46.7")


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
    for n,lo,la in [('Granite Pk 12799',-109.807,45.163),('Helena 4058',-112.03,46.59),('Billings 3123',-108.5,45.78)]:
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
    for fn,b in (('elkgen.geojson',0),('elkwinter.geojson',3)):
        m=raster([(f['geometry'],1) for f in gj(fn) if f['geometry']],WCS);a|=(m.astype(np.uint8)<<b);print(fn,m.mean())
    Image.fromarray(a,'L').save(OUT+'elkrange.png',optimize=True)
    w=raster([(f['geometry'],255) for f in gj('wolf.geojson') if f['geometry']],WCS)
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
        pf=f'/home/claude/data/mt/tp/{u}.json'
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
        json.dump([u,bb,st],open(f'/home/claude/data/mt/tp/{u}.json','w'))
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
        r=subprocess.run(["curl","-s","-m","120",f"https://router.project-osrm.org/table/v1/driving/{co}?sources=0&annotations=distance,duration"],capture_output=True)
        j=json.loads(r.stdout)
        for u,dm,du in zip(ch,j['distances'][0][1:],j['durations'][0][1:]):
            if dm:out[str(u)]=round(dm/1609.34)
    dsave({'msp':out});print('msp',len(out),[out.get(k) for k in ('100','313','380','410','700')])


# ---------------------------------------------------------------- licenses, draw curves, harvest
OPP=re.compile(r'(Brow-tined Bull or Antlerless Elk|Antlered Bull or Antlerless Elk|Spike Bull or Antlerless Elk|Brow-tined Bull Elk|Antlered Bull Elk|Either-sex Elk|Spike Bull Elk|Antlerless Elk)')
LAB=re.compile(r'(Elk Permit|Elk B License):\s*(\d{3}-\d{2})')
DT=re.compile(r'([A-Z][a-z]{2}) (\d{2})-([A-Z][a-z]{2}) (\d{2})')
def dkind(m1,d1):
    if m1=='Aug':return 'E'
    if m1=='Sep':return 'A'
    if m1=='Oct':return 'G'
    if m1=='Dec' and int(d1)<=14:return 'M'
    return 'L'
def regs():
    t=open(D+'dea2026.txt').read().split('\n');R={};cur=None;sec=None;last=None
    for ln in t:
        m=re.match(r'^\s*HD (\d{3})\s*-\s*(.+?)(?:\s+NOTE:.*)?\s*$',ln)
        if m and not m.group(2).startswith(('Check','Only')):
            cur=int(m.group(1));R.setdefault(cur,{'name':re.sub(r'\s*-\s*Continued.*','',m.group(2)).strip(),'gen':[],'lic':{}});sec=None;last=None;continue
        if cur is None:continue
        s=ln.strip()
        if s in('DEER','ANTELOPE','ELK') or s.lower().startswith('elk hunting by'):
            sec='ELK' if s.upper().startswith('ELK') else s;last=None
            if s.lower().startswith('elk hunting by'):R[cur]['draw']=True
            continue
        if sec!='ELK':continue
        o=OPP.search(ln);l=LAB.search(ln)
        if not o:continue
        ds=[(dkind(a,b),f"{a} {b}-{c} {d}") for a,b,c,d in DT.findall(ln)]
        q=re.search(r'(?:April 1|Jun 1)\s+(UNL|[\d,]+)',ln)
        if l:
            last=l.group(2);e=R[cur]['lic'].setdefault(last,{'kind':l.group(1),'opp':o.group(1),'ds':[],'q':None,'priv':False})
            e['ds']+=ds
            if q:e['q']=q.group(1)
            if 'private land' in ln:e['priv']=True
        elif last:
            R[cur]['lic'][last]['ds']+=ds
        else:R[cur]['gen'].append((o.group(1),ds))
    return R
def bpstats(fn):
    out=collections.defaultdict(list)
    for ln in open(fn):
        m=re.match(r'^\s*ELK (?:PERMIT|B LICENSE)\s+(\d{3}-\d{2})\s+NONRESIDENT\s+(\d+)\s+(\d+)\s+(\d+)',ln)
        if m:out[m.group(1)].append((int(m.group(2)),int(m.group(3)),int(m.group(4))))
    return out
def iso_curve(L):
    B=[[l,l,a,d] for l,a,d in sorted(L) if a>0];k=0
    while k<len(B)-1:
        if B[k][3]/B[k][2]>B[k+1][3]/B[k+1][2]+1e-12:
            B[k]=[B[k][0],B[k+1][1],B[k][2]+B[k+1][2],B[k][3]+B[k+1][3]];del B[k+1];k=max(k-1,0)
        else:k+=1
    out=[];last=None
    for l0,l1,a,d in B:
        pc=round(100*min(d,a)/a);pc=1 if pc==0 and d>0 else pc
        if pc!=last:out.append(f"{0 if not out else l0}:{pc}");last=pc
    return ",".join(out) or None
COMBO={2021:"0:72,1:31,2:100",2022:"0:74,2:98,3:100",2023:"0:60,1:0,2:84,3:100",2024:"0:57,1:0,2:90,3:100",2025:"0:53,1:0,2:84,3:100",2026:"0:54,1:0,2:76,3:100"}
def codes():
    R=regs();G=districts();YR=range(2021,2027)
    # harvest
    H=collections.defaultdict(dict)
    import csv
    for r in csv.DictReader(open(D+'elk_harv.csv')):
        r={k.strip():v for k,v in r.items()}
        if not r['Hunting District'].isdigit():continue
        H[(int(r['Hunting District']),r['Residency'])][int(r['License Year'])]=r
    num=lambda v:float(v or 0)
    BP={y:{} for y in YR}
    for y in YR:
        for k in 'PB':
            fn=D+f'draw/{y}{k}.txt'
            if os.path.exists(fn):BP[y].update(bpstats(fn))
    S={}
    for ln in open(D+'draw/2026S.txt'):
        m=re.match(r'^(\d{3}-\d{2})(.*?)\s+(UNL|\d+)\s+(UNL|\d+)\s',ln)
        if m:S[m.group(1)]={'arch':'ARCHERY' in m.group(2),'q':m.group(3)}
    codes=[];hp={};desc={}
    def succ(hd,y=2024):
        r=H.get((hd,'N'),{}).get(y)
        if not r or num(r['Hunters'])<1:return None,None
        return round(100*num(r['Bulls'])/num(r['Hunters']),1),int(num(r['Hunters']))
    gk=lambda o:'M' if re.search('Brow-tined Bull|Antlered Bull',o) else 'E' if 'Either-sex' in o else 'P' if 'Spike' in o else 'F'
    rank={'E':3,'M':2,'P':1,'F':0}
    for hd in sorted(G):
        r=R.get(hd)
        if not r:print('no regs',hd);continue
        sc,hn=succ(hd)
        for meth,kinds in (('R','G'),('A','A')):
            ops=[o for o,ds in r['gen'] if any(k==kinds for k,_ in ds)]
            if not ops:continue
            sx=max((gk(o) for o in ops),key=lambda v:rank[v])
            hc=f"GEN{'A' if meth=='A' else ''}-{hd}"
            ds=sorted({d for o,dd in r['gen'] for k,d in dd if k==kinds})
            codes.append([hc,sx,'O',1,meth,'G',[hd],None,None,None,0,sc if meth=='R' else None,hn if meth=='R' else None,None])
            desc[hc]=f"General elk license · {'; '.join(sorted(set(ops)))} · {', '.join(ds)}"
    seen={}
    for hd,r in R.items():
        if hd not in G:continue
        for code,e in r['lic'].items():
            if code in seen:
                if hd not in seen[code][6]:seen[code][6].append(hd)
                continue
            kinds={k for k,_ in e['ds']}
            arch=S.get(code,{}).get('arch') or kinds=={'A'}
            sx=gk(e['opp']);lst='P' if e['kind']=='Elk Permit' else 'B'
            u=int(code[:3]);sc,hn=succ(u if u in G else hd)
            q=e['q'] or S.get(code,{}).get('q')
            c=[code,sx,'P' if e['priv'] else 'O',1,'A' if arch else 'R',lst,[hd],None,None,None,0,sc if sx in('M','E') else None,hn,None if not q or q=='UNL' else int(q.replace(',',''))]
            seen[code]=c;codes.append(c)
            desc[code]=f"{e['kind']} · {e['opp']}{' (archery only)' if arch else ''} · quota {q or '?'} · {', '.join(sorted({d for k,d in e['ds']}))}{' · private land only' if e['priv'] else ''}"
    for c in codes:
        if c[5]=='G':continue
        v=[];last=None
        for y in YR:
            L=BP[y].get(c[0]);v.append(iso_curve(L) if L else None)
            if L:last=L
        if any(v):hp[c[0]]=v
        if last:
            z=[x for x in last if x[0]==0];c[7]=sum(a for _,a,_ in z);c[8]=sum(d for _,_,d in z)
            dr=[l for l,a,d in last if d>0];c[9]=min(dr) if dr else None
    # summary reports: NR first-choice totals, used where the bonus-point detail is missing
    SUMM={}
    for y in YR:
        for k in 'S':
            fn=D+f'draw/{y}S.txt'
            if not os.path.exists(fn):continue
            for ln in open(fn):
                m=re.match(r'^(\d{3}-\d{2})\D*?((?:\s+(?:UNL|\d+)){23})\s*$',ln.rstrip())
                if m:
                    t=m.group(2).split()
                    try:SUMM.setdefault(m.group(1),{})[y]=(int(t[15]),int(t[18]))
                    except ValueError:pass
    for c in codes:
        if c[5]!='P':continue
        v=hp.get(c[0],[None]*len(YR));fl=False
        for i,y in enumerate(YR):
            if v[i] is None and c[0] in SUMM and y in SUMM[c[0]]:
                a_,d_=SUMM[c[0]][y]
                if a_>0:v[i]=f"0:{max(1,round(100*min(d_,a_)/a_)) if d_ else 0}";fl=True
        if any(v):hp[c[0]]=v
        if fl:desc[c[0]]+=' · some years: all nonresident first-choice applicants (no per-point detail)'
    hpG=[COMBO.get(y) for y in YR]
    # unit harvest table: season '1' = general (all methods)
    uh={'1':{}}
    for (hd,res),yy in H.items():
        if res!='SUM' or hd not in G:continue
        t={}
        for y,r in yy.items():
            if y<2018:continue
            n=num(r['Hunters'])
            if n>0 and y<=2024:t[str(y)]=[round(100*num(r['Bulls'])/n),int(n),round(100*num(r['Total Harvest'])/n),int(n)]
        uh['1'][str(hd)]=t
    # bulls taken by all hunters, every year (FWP estimates harvest by district every year, hunters only in even years)
    uhb={}
    for (hd,res),yy in H.items():
        if res!='SUM' or hd not in G:continue
        uhb[str(hd)]={str(y):int(num(r['Bulls'])) for y,r in yy.items() if y>=2018}
    nr={}
    for (hd,res),yy in H.items():
        if res!='N' or hd not in G:continue
        nr[str(hd)]={str(y):[int(num(r['Hunters'])),int(num(r['Bulls'])),int(num(r['Total Harvest'])),int(num(r['6 or More Points']))] for y,r in yy.items() if y>=2018}
    names={str(hd):r['name'] for hd,r in R.items()}
    dsave({'codes':codes,'hp':hp,'hpG':hpG,'hp0':2021,'drawYr':2026,'hist':{},'uharv':uh,'uyrs':[str(y) for y in range(2019,2026)],'succYr':2024,'nrh':nr,'uhb':uhb,'cdesc':desc,'hdn':names,'dau':{},'pops':{},'otc':{},'maps':[],'cabins':[]})
    print('codes',len(codes),collections.Counter(c[5]+c[4]+c[1] for c in codes),'hp',len(hp))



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
    OSMA='/home/claude/data/osm/osm_mt_all.json';OSMF='/home/claude/data/osm/osm_mt.json'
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
    KK=math.cos(math.radians(46.7));TOL=3/111320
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
        if r['STATE_CODE']=='MT':T[r['CITY'].lower()]=(float(r['LONGITUDE']),float(r['LATITUDE']))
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
    for f in gj('bmapts.geojson'):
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
    OFF=[('FWP Headquarters','406-444-2535','1420 E Sixth Ave, Helena','helena'),('Region 1 (Kalispell)','406-752-5501','490 N Meridian Rd, Kalispell','kalispell'),('Libby Area Office','406-293-4161','385 Fish Hatchery Rd, Libby','libby'),
      ('Thompson Falls Area Office','406-382-3031','5427 MT-200, Thompson Falls','thompson falls'),('Region 2 (Missoula)','406-542-5500','3201 Spurgin Rd, Missoula','missoula'),('Region 3 (Bozeman)','406-577-7900','1400 S 19th Ave, Bozeman','bozeman'),
      ('Butte Area Office','406-494-1953','1820 Meadowlark Ln, Butte','butte'),('Region 4 (Great Falls)','406-454-5840','4600 Giant Springs Rd, Great Falls','great falls'),('Lewistown Area Office','406-538-4658','190 Terminal Dr, Lewistown','lewistown'),
      ('Region 5 (Billings)','406-247-2940','2300 Lake Elmo Dr, Billings','billings'),('Region 6 (Glasgow)','406-228-3700','1 Airport Rd, Glasgow','glasgow'),('Havre Area Office','406-265-6177','2165 Hwy 2 E, Havre','havre'),('Region 7 (Miles City)','406-234-0900','352 I-94 Business Loop, Miles City','miles city')]
    off=[[n,ph,ad,round(T[c][0],4),round(T[c][1],4)] for n,ph,ad,c in OFF if c in T]
    HOS="""Billings Clinic|Billings
St. Vincent Regional Hospital|Billings
Benefis Health System|Great Falls
Logan Health|Kalispell
Providence St. Patrick Hospital|Missoula
Community Medical Center|Missoula
St. Peter's Health|Helena
Bozeman Health Deaconess Hospital|Bozeman
St. James Healthcare|Butte
Barrett Hospital|Dillon
Bitterroot Health - Daly Hospital|Hamilton
Livingston HealthCare|Livingston
Central Montana Medical Center|Lewistown
Holy Rosary Healthcare|Miles City
Frances Mahon Deaconess Hospital|Glasgow
Northern Montana Hospital|Havre
Madison Valley Medical Center|Ennis
Ruby Valley Medical Center|Sheridan
Broadwater Health Center|Townsend
Missouri River Medical Center|Fort Benton
Granite County Medical Center|Philipsburg
Mineral Community Hospital|Superior
Clark Fork Valley Hospital|Plains
Cabinet Peaks Medical Center|Libby
Logan Health Whitefish|Whitefish
Glendive Medical Center|Glendive
Sidney Health Center|Sidney
Roundup Memorial Healthcare|Roundup
Wheatland Memorial Healthcare|Harlowton
Stillwater Billings Clinic|Columbus
Beartooth Billings Clinic|Red Lodge
Pioneer Medical Center|Big Timber
Big Horn Hospital|Hardin
Phillips County Hospital|Malta
Teton Medical Center|Choteau
Marias Medical Center|Shelby
Pondera Medical Center|Conrad
Deer Lodge Medical Center|Deer Lodge
Pintler Medical Center|Anaconda
Rosebud Health Care Center|Forsyth
Dahl Memorial Healthcare|Ekalaka
Powder River Medical Center|Broadus
Garfield County Health Center|Jordan
Prairie Community Hospital|Terry
McCone County Health Center|Circle
Northeast Montana Health Services|Wolf Point
Petroleum County Medical Clinic|Winnett
Mountainview Medical Center|White Sulphur Springs
St. Luke Community Hospital|Ronan
North Valley Hospital|Whitefish"""
    hos=[]
    for ln in HOS.split('\n'):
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
    src=src.replace(':CO:SNTL',':MT:SNTL').replace('-109.2<s["longitude"]<-104.5','-116.2<s["longitude"]<-103.9').replace("open('data/snow.json','w')","open('/home/claude/data/mt/snow.json','w')")
    exec(src,{})
    ex=loadjson(OUT+'extra.json',{});ex['snow']=json.load(open(D+'snow.json'));json.dump(ex,open(OUT+'extra.json','w'),separators=(',',':'))
def fires():
    src=open(os.path.dirname(os.path.abspath(__file__))+'/fire.py').read()
    src=src.replace('"xmin":-109.1,"ymin":36.95,"xmax":-104.6,"ymax":41.05','"xmin":-116.1,"ymin":44.25,"xmax":-104.0,"ymax":49.05')
    src=src.replace("round((x+109.1)*1e3),round((41.05-yy)*1e3)","round((x+116.1)*1e3),round((49.05-yy)*1e3)").replace("open('data/fires.json','w')","open('/home/claude/data/mt/fires.json','w')")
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
        q=ln.split('|');x=int((float(q[1])-X0)/CS);y=int((Y0-float(q[2]))/CS)
        if 0<=x<NX and 0<=y<NY:acc[y,x]=1
    for p in e['th2']:
        x=int((p[2]-X0)/CS);y=int((Y0-p[3])/CS)
        if 0<=x<NX and 0<=y<NY:acc[y,x]=1
    dist=ndimage.distance_transform_edt(acc==0,sampling=(CS*111200,CS*111200*math.cos(math.radians(46.7))))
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
    cell_acres=(CS*111320)*(CS*111320*np.cos(np.radians(46.7)))/4046.86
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
