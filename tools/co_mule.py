"""Colorado deer (mule deer) layer for docs/data.json -> key 'mule'.
- Harvest by GMU, all manners of take: CPW statewide deer harvest estimates 2021-2024 (h21..h24 PDFs in /home/claude/data/co/deer).
  CPW doesn't split mule deer and whitetail; deer west of I-25 are almost all mule deer.
- 2026 primary draw: CPW deer post-draw recap (rec26 -> pd.py) for each hunt code, with valid GMUs read from the 2026
  Big Game brochure (pu.py -> dc_units.json; codes it couldn't read fall back to the GMU in the hunt code)."""
import json,re
D='/home/claude/data/co/deer/'
harv={}
for y in ['21','22','23','24']:
    L=open(D+f'h{y}.txt').read().split('\n');on=0;o={}
    for l in L:
        if 'for All Manners of Take' in l:on+=1;continue
        if on<2:continue
        if re.match(r'\s*Total\s+[\d,]',l):break
        m=re.match(r'\s*(\d{1,3})\s+([\d,]+)\s+([\d,]+)\s+([\d,]+)\s+([\d,]+)\s+([\d,]+)\s+(\d+)\s+([\d,]+)\s*$',l)
        if m:
            v=[int(x.replace(',','')) for x in m.groups()[1:]];o[str(int(m.group(1)))]=v[:6]
    harv['20'+y]=o;print('harv',y,len(o),sum(v[3] for v in o.values()))
rec=json.load(open(D+'rec26.json'));U=json.load(open(D+'dc_units.json'))
codes={}
for c,d in rec.items():
    if not d['rows']:continue
    rows={int(p):[r[0][0],r[1][0],r[0][1],r[1][1]] for p,r in d['rows'].items()}  # [res pre, res post, nr pre, nr post]
    t1=d['tot'].get('1') or d['tot'].get(1)
    codes[c]={'u':U.get(c) or [int(c[2:5])],'n':d.get('drawn'),'l':d.get('list'),'r':{str(p):v for p,v in sorted(rows.items())},'t1':[int(x) for x in t1[0][:2]]+[int(x) for x in t1[1][:2]] if t1 else None}
print('codes',len(codes),sum(1 for c in codes if c in U))
out={'st':'CO','yrs':sorted(int(y) for y in harv),'harv':harv,'codes':codes,'drawYr':2026}
p='/home/claude/elk-atlas/docs/data.json';d=json.load(open(p));d['mule']=out;json.dump(d,open(p,'w'),separators=(',',':'))
print('ok',codes.get('DM012O2R',{}).get('u'))
