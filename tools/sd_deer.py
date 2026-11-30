"""South Dakota firearm deer (East River, West River and Black Hills seasons): unit and license-type harvest projections from the GFP harvest report (2025)
and the big game annual reports (2021-2024). Writes /home/claude/data/sd/deer.json:
{year: {unit: {type: [res_first_choice_applicants, res_avail, res_sold, nr_avail(-1 = leftovers only), nr_sold, hunter_success,
  wt_buck_adult, wt_buck_fawn, wt_doe_adult, wt_doe_fawn, md_buck_adult, md_buck_fawn, md_doe_adult, md_doe_fawn, total, nr_first_choice_applicants (-1 = no nonresident draw)]}}}
West River and Black Hills rows come from the big game annual reports (2021-2024) and the 2025 West River and Black Hills
harvest reports (wr2025, bh2025). The 2025 Black Hills table has only adult buck columns; does are 0 there."""
import re,json,subprocess,os
D='/home/claude/data/sd/'
SRC={'2025':'h2025','2024':'ar2024','2023':'ar2023','2022':'ar2022','2021':'ar2021'}
num=lambda t:int(t.replace(',',''))
out={}
for y,f in SRC.items():
    if not os.path.exists(D+f+'.txt'):subprocess.run(['pdftotext','-layout',D+f+'.pdf',D+f+'.txt'])
    L=open(D+f+'.txt').read().split('\n');on=False;rows={}
    for l in L:
        if re.search(y+r' East River Deer Harvest Projections',l):on=True;continue
        if on and re.search(r'Landowner Own Land|Special Buck|West River|Refuge',l)and 'Harvest Projections' in l:on=False
        if not on:continue
        m=re.match(r'\s*(\d\d[A-Z])-(\d\d)\s+(.*)$',l)
        if not m:continue
        u,t,rest=m.groups();tk=rest.split()
        try:
            ci=[i for i,x in enumerate(tk) if x.startswith('+/-')]
            end=ci[0] if ci else len(tk);tot=num(tk[end-1]);sp=[num(x) for x in tk[end-9:end-1]]
            pi=[i for i,x in enumerate(tk[:end-9]) if x.endswith('%')]
            pre=tk[:pi[0]];succ=int(tk[pi[-1]].rstrip('%'))/100
            nra=-1 if pre[3].lower().startswith('left') else num(pre[3])
            rows.setdefault(u,{})[t]=[num(pre[0]),num(pre[1]),num(pre[2]),nra,num(pre[4]),succ]+sp+[tot,-1]
        except Exception as e:print('skip',y,l[:90],e)
    out[y]=rows;print(y,len(rows),sum(len(v) for v in rows.values()),sum(r[14] for v in rows.values() for r in v.values()))
# ---- West River and Black Hills: residents and nonresidents both apply in the draw
WSRC={'2025':'wr2025','2024':'ar2024','2023':'ar2023','2022':'ar2022','2021':'ar2021'}
BSRC={'2025':'bh2025','2024':'ar2024','2023':'ar2023','2022':'ar2022','2021':'ar2021'}
def parse(y,f,title,unitrx):
    if not os.path.exists(D+f+'.txt'):subprocess.run(['pdftotext','-layout',D+f+'.pdf',D+f+'.txt'])
    L=open(D+f+'.txt').read().split('\n');on=False;rows={}
    for l in L:
        if re.search(y+' '+title+' Harvest Projections',l):on=True;continue
        if on and re.search(r'20\d\d .*Harvest Projections',l) and not re.search(title+'|Game Report',l):on=False
        if not on:continue
        if l.strip().startswith('Totals'):on=False;continue
        m=re.match(r'\s*('+unitrx+r')-(\d\d[A-Z]?)\s+(.*)$',l)
        if not m:continue
        u,t,rest=m.groups();tk=[x for x in rest.split() if x!='-']
        try:
            ci=[i for i,x in enumerate(tk) if x.startswith('+/-')];end=ci[0] if ci else len(tk)
            pi=[i for i,x in enumerate(tk[:end]) if x.endswith('%')];pre=tk[:pi[0]];succ=int(tk[pi[-1]].rstrip('%'))/100
            post=[num(x) for x in tk[pi[-1]+1:end]];tot=post[-1];sp=post[:-1]
            if len(sp)==2:sp=[sp[0],0,0,0,sp[1],0,0,0]   # 2025 Black Hills: adult bucks only
            if len(sp)!=8:raise ValueError('species cols %d'%len(sp))
            u={'BD1':'BH1'}.get(u,u)
            r=[num(pre[0]),num(pre[1]),num(pre[2]),num(pre[4]),num(pre[5]),succ]+sp+[tot,num(pre[3])]
            if t in rows.setdefault(u,{}):a=rows[u][t];r=[a[i]+r[i] if i!=5 else (a[i]*a[2]+r[i]*r[2])/max(1,a[2]+r[2]) for i in range(len(r))]
            rows[u][t]=r
        except Exception as e:print('skip',y,title,l[:100],e)
    return rows
for y in out:
    w=parse(y,WSRC[y],'West River Deer',r'\d\d[A-Z]');b=parse(y,BSRC[y],'Black Hills Deer',r'B[HD]1')
    for u,ts in list(w.items())+list(b.items()):
        if u in out[y]:print('clash',y,u)
        out[y][u]=ts
    print(y,'west',len(w),sum(len(v) for v in w.values()),sum(r[14] for v in w.values() for r in v.values()),'bh',{u:sum(r[14] for r in v.values()) for u,v in b.items()})
json.dump(out,open(D+'deer.json','w'))
