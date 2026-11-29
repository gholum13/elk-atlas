"""Minnesota whitetail data from the DNR's annual deer harvest reports (files.dnr.state.mn.us/wildlife/deer/reports/harvest/deerharvest_YYYY.pdf).
Parses Table 3 (harvest per deer permit area) and the firearms antlerless permit lottery distribution table.
Usage: python3 mn_deer.py  -> /home/claude/data/mn/deer/deer.json"""
import re,json,subprocess,os
D='/home/claude/data/mn/deer/'
num=lambda s:float(s.replace(',',''))
def txt(y):
    if not os.path.exists(D+f'h{y}.txt'):subprocess.run(['pdftotext','-layout',D+f'h{y}.pdf',D+f'h{y}.txt'])
    return open(D+f'h{y}.txt').read().split('\n')
def sections(L,start,stop):
    out=[];on=False
    for l in L:
        if re.search(start,l) and '....' not in l:on=True;continue
        if on and re.search(stop,l) and '....' not in l and 'Continued' not in l:on=False
        if on:out.append(l)
    return out
def harvest(y):
    L=sections(txt(y),r'^\s*Table 3\.',r'^\s*Table 4\.');H={}
    for l in L:
        m=re.match(r'^\s*(\d{3})\s+([\d,]+)\s+([\d,]+)\s+([\d,]+)\s+([\d,]+)\s+([\d,]+)\s+([\d,]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)',l)
        if m:
            g=[num(x) for x in m.groups()];H[int(g[0])]=dict(am=int(g[1]),fm=int(g[2]),af=int(g[3]),ff=int(g[4]),tot=int(g[5]),sqmi=int(g[6]),bsq=g[7],asq=g[8],tsq=g[9])
    return H
def lottery(y):
    L=sections(txt(y),r'Firearms antlerless permit lottery distribution',r'Muzzleloader lottery distribution|^\s*Table 1[7-9]\.');O={};cur=None
    for l in L:
        m=re.match(r'^\s*(\d{3})\s+(\d+)\s+([\d,]+)\s+([\d,]+)\s+([\d,]+)\s+([\d,]+)(?:\s+([\d,]+))?\s*$',l)
        if m:
            g=m.groups();cur=int(g[0]);O[cur]={'avail':int(num(g[6])) if g[6] else None,'lv':{}}
            O[cur]['lv'][int(g[1])]=[int(num(g[2])),int(num(g[3])),int(num(g[5]))];continue
        m=re.match(r'^\s+(\d+)\s+([\d,]+)\s+([\d,]+)\s+([\d,]+)\s+([\d,]+)\s*$',l)
        if m and cur:
            g=m.groups();O[cur]['lv'][int(g[0])]=[int(num(g[1])),int(num(g[2])),int(num(g[4]))];continue
        m=re.match(r'^\s+Total\s+([\d,]+)\s+([\d,]+)\s+([\d,]+)\s+([\d,]+)',l)
        if m and cur:O[cur]['tot']=[int(num(x)) for x in m.groups()];cur=None
    return O
out={'harv':{},'lot':{}}
for y in range(2021,2026):
    h=harvest(y);lo=lottery(y);out['harv'][y]=h;out['lot'][y]=lo
    print(y,'harvest DPAs',len(h),'lottery DPAs',len(lo),'e.g.',list(lo.items())[:1])
json.dump(out,open(D+'deer.json','w'))
