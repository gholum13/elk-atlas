"""2026 South Dakota West River and Black Hills deer license numbers (resident, nonresident) by unit and license type,
from GFP's 2026 application booklets (wrapp2026.pdf, bhapp2026.pdf). Writes /home/claude/data/sd/quota2026.json."""
import re,json
D='/home/claude/data/sd/'
def parse(fn):
    out={};segs=None;cur=[None]*4
    for l in open(D+fn).read().split('\n'):
        if 'Unit General Area' in l:
            st=[m.start() for m in re.finditer('Unit General Area',l)]
            segs=[]
            for i,a in enumerate(st):
                b=st[i+1] if i+1<len(st) else len(l)
                k=l.find('Nonresident',a,b);segs.append((a,(k+13) if k>=0 else b))
            cur=[None]*len(segs);continue
        if not segs:continue
        if re.search(r'^\s*\d+\s*$',l):continue
        for i,(a,b) in enumerate(segs):
            t=l[a:b]
            m=re.match(r' ?(\d\d[A-Z]|BH1|CU1) ',t)
            if m:cur[i]=m.group(1)
            q=re.search(r'\s(\d\d[A-Z]?)\s+([\d,]+)\s+([\d,]+)\s*$',t)
            if q and cur[i]:out.setdefault(cur[i],{})[q.group(1)]=[int(q.group(2).replace(',','')),int(q.group(3).replace(',',''))]
    return out
Q={**parse('wrapp2026.txt'),**parse('bhapp2026.txt')}
json.dump(Q,open(D+'quota2026.json','w'))
print(len(Q),sum(v[0] for u in Q.values() for v in u.values()),sum(v[1] for u in Q.values() for v in u.values()))
for k in ['02A','27L','45C','49A','58D','BH1','64A','35L']:print(k,Q.get(k))
