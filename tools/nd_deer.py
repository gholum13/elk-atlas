"""North Dakota deer gun lottery: licenses available and applicants by unit and license type, with drawn/total applicants
by bonus points (gf.nd.gov/licensing/lotteries/summary/deer and .../deer-nonresident, plus the archive pages).
Usage: python3 nd_deer.py  -> /home/claude/data/nd/deer.json  {res:{year:{unit:{type:[avail,issued,applicants,{pts:[won,total]}]}}}, nr:{...}}"""
import re,json,html,subprocess,os
D='/home/claude/data/nd/'
def get(u,fn):
    if not os.path.exists(D+fn):subprocess.run(['curl','-s','-m','90','-o',D+fn,u])
    return open(D+fn).read()
num=lambda s:int(s.replace(',','')) if re.fullmatch(r'[\d,]+',s.strip() or 'x') else None
def tables(t):
    out={}
    for m in re.finditer(r'<caption>(\d{4}) (?:Deer Licenses Available|Nonresident Deer Lottery Statistics|Nonresident Deer Licenses)[^<]*</caption>(.*?)</table>',t,re.S):
        y=int(m.group(1));rows={}
        for tr in re.findall(r'<tr[^>]*>(.*?)</tr>',m.group(2),re.S):
            c=[html.unescape(re.sub(r'<[^>]+>','',x)).strip() for x in re.findall(r'<t[dh][^>]*>(.*?)</t[dh]>',tr,re.S)]
            if len(c)<10 or c[0] in('Unit','') or not re.match(r'^\d[A-Z]?\d?$',c[0]):continue
            u,typ=c[0],c[1];rest=c[2:]
            pts=[x for x in rest if '/' in x];nums=[x for x in rest if '/' not in x]
            pp={}
            for i,x in enumerate(pts):
                a,b=x.split('/');a,b=num(a),num(b)
                if b:pp[i]=[a,b]
            vals=[num(x) for x in nums]
            avail=vals[0];apps=vals[-1] if len(vals)>=2 else None;issued=vals[-2] if len(vals)>=3 else None
            rows.setdefault(u,{})[typ]=[avail,issued,apps,pp]
        out[y]=rows
    return out
res={};nr={}
res.update(tables(get('https://gf.nd.gov/licensing/lotteries/summary/deer/archive','arch.html')))
res.update(tables(get('https://gf.nd.gov/licensing/lotteries/summary/deer','sum.html')))
nr.update(tables(get('https://gf.nd.gov/licensing/lotteries/summary/deer-nonresident/archive','narch.html')))
nr.update(tables(get('https://gf.nd.gov/licensing/lotteries/summary/deer-nonresident','nr.html')))
for y in sorted(res):
    t=sum(v[0] or 0 for u in res[y].values() for v in u.values())
    print('res',y,len(res[y]),'units, licenses',t,'types',sorted({k for u in res[y].values() for k in u})[:8])
for y in sorted(nr):print('nr',y,len(nr[y]),sum(v[0] or 0 for u in nr[y].values() for v in u.values()))
json.dump({'res':res,'nr':nr},open(D+'deer.json','w'))
