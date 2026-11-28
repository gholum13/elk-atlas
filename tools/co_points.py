"""Per-preference-point NR draw odds for Colorado elk hunt codes.
Input: hist/prim{year}.json (parse_draw.py output of CPW draw recaps). Output: JSON {code:[bp_2021..bp_2026]}
bp = "level:pct,level:pct,..." breakpoints; odds at P points = pct of the last breakpoint with level<=P."""
import json,sys
YRS=range(2021,2027)
def iso(L):
    """L: [(level,apps,drawn)] ascending. Pool-adjacent-violators, apps-weighted, nondecreasing rate."""
    B=[[l,l,a,d] for l,a,d in L]
    k=0
    while k<len(B)-1:
        if B[k][3]/B[k][2]>B[k+1][3]/B[k+1][2]+1e-12:
            B[k]=[B[k][0],B[k+1][1],B[k][2]+B[k+1][2],B[k][3]+B[k+1][3]];del B[k+1];k=max(k-1,0)
        else:k+=1
    return B
def curve(L):
    """-> breakpoint string 'level:pct,...' (pct = odds at that many points or more until next breakpoint)"""
    if not L:return None
    out=[];last=None
    for l0,l1,a,d in iso(sorted(L)):
        pc=round(100*d/a)
        if pc==0 and d>0:pc=1
        if pc!=last:out.append(f"{0 if not out else l0}:{pc}");last=pc
    return ",".join(out)
def bps(rows,col):
    return curve([(int(k),v[0][col],min(v[1][col],v[0][col])) for k,v in rows.items() if v[0][col]>0])
P={y:json.load(open(f'{sys.argv[1]}/prim{y}.json')) for y in YRS}
codes=set().union(*P.values());O={}
for c in sorted(codes):
    v=[]
    for y in YRS:
        r=P[y].get(c);b=None
        if r and r['rows']:b=bps(r['rows'],1) or None
        v.append(b)
    if any(v):O[c]=v
json.dump(O,open(sys.argv[2],'w'),separators=(',',':'));print(len(O),len(json.dumps(O,separators=(',',':'))))
