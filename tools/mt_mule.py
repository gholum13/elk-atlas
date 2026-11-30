"""Montana mule deer layer for docs/states/mt/data.json -> key 'mule'.
- Harvest by hunting district and residency, mule deer only: FWP harvest estimates CSV (myfwp.mt.gov harvest reports, survey DE),
  /home/claude/data/mt/deer_harv.csv. Columns used per year and HD: hunters (all deer hunters; FWP doesn't count by species),
  mule deer bucks, does, fawns, total, 4+ point bucks, nonresident mule deer bucks.
- 2026 deer permit drawing (mule deer '-50' style permits): FWP Deer Permit Drawing Statistics Report (ds_116129) and the
  detailed bonus point report (ds_116128)."""
import csv,json,re
D='/home/claude/data/mt/'
harv={}
for r in csv.DictReader(open(D+'deer_harv.csv')):
    r={k.strip():v for k,v in r.items()}
    if r['Deer Species']!='md' or not r['Hunting District'].isdigit():continue
    y,hd,res=r['License Year'],r['Hunting District'],r['Residency']
    n=lambda k:int(float(r.get(k) or 0))
    e=harv.setdefault(y,{}).setdefault(hd,[0,0,0,0,0,0,0])
    if res=='SUM':e[0]=n('Hunters');e[1]=n('Bucks');e[2]=n('Does');e[3]=n('Fawns');e[4]=n('Total Harvest');e[5]=n('4 or More Points')
    elif res=='N':e[6]=n('Bucks')
for y in sorted(harv):print(y,len(harv[y]),sum(v[1] for v in harv[y].values()))
# 2026 permits
P={}
for l in open(D+'deer/ds_116129.txt'):
    m=re.match(r'\s*(\d{3})-(\d{2})\s+(MULE OR WT|MULE|WT)\s+([\d\s]+)$',l)
    if not m:continue
    v=[int(x) for x in m.group(4).split()]
    if len(v)!=23:print('skip',l.strip()[:80]);continue
    P[m.group(1)+'-'+m.group(2)]={'hd':int(m.group(1)),'sp':m.group(3),'q':v[0],'r':[v[8],v[11]],'n':[v[15],v[18]],'nq':v[14]}
cur=None
for l in open(D+'deer/ds_116128.txt'):
    m=re.match(r'\s*DEER PERMIT\s+(\d{3}-\d{2})\s+(?:MULE OR WT|MULE|WT)\s+(RESIDENT LANDOWNER|RESIDENT|NONRESIDENT)\s+(\d+)\s+(\d+)\s+(\d+)',l)
    if m and m.group(1) in P and m.group(2)!='RESIDENT LANDOWNER':
        P[m.group(1)].setdefault('pts',{}).setdefault('R' if m.group(2)=='RESIDENT' else 'N',{})[m.group(3)]=[int(m.group(4)),int(m.group(5))]
mule={k:v for k,v in P.items() if 'MULE' in v['sp']}
print('permits',len(P),'mule',len(mule),mule.get('270-50'))
out={'st':'MT','yrs':sorted(int(y) for y in harv),'harv':harv,'permits':mule,'drawYr':2026}
p='/home/claude/elk-atlas/docs/states/mt/data.json';d=json.load(open(p));d['mule']=out;json.dump(d,open(p,'w'),separators=(',',':'))
