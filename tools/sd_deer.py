"""South Dakota East River firearm deer: unit and license-type harvest projections from the GFP harvest report (2025)
and the big game annual reports (2021-2024). Writes /home/claude/data/sd/deer.json:
{year: {unit: {type: [res_first_choice_applicants, res_avail, res_sold, nr_avail(-1 = leftovers only), nr_sold, hunter_success,
  wt_buck_adult, wt_buck_fawn, wt_doe_adult, wt_doe_fawn, md_buck_adult, md_buck_fawn, md_doe_adult, md_doe_fawn, total]}}}"""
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
            rows.setdefault(u,{})[t]=[num(pre[0]),num(pre[1]),num(pre[2]),nra,num(pre[4]),succ]+sp+[tot]
        except Exception as e:print('skip',y,l[:90],e)
    out[y]=rows;print(y,len(rows),sum(len(v) for v in rows.values()),sum(r[-1] for v in rows.values() for r in v.values()))
json.dump(out,open(D+'deer.json','w'))
