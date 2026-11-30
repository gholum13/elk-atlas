import re,json
html=open('/home/claude/data/co/deer/deerpages.html').read()
units={}
def num(t):
    m=re.match(r'^[^\d]*(\d{1,3}),?$',t); return int(m.group(1)) if m else None
for p in html.split('<page ')[1:]:
    W=[(float(a),float(b),t) for a,b,c,d,t in re.findall(r'xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">([^<]*)<',p)]
    codes=[w for w in W if re.match(r'D-[EFM]-\d{3}-\w\w-[RAM]$',w[2])]
    for cc in sorted(set(round(c[0]/60) for c in codes)):
        cs=[c for c in codes if round(c[0]/60)==cc]
        cx=min(c[0] for c in cs)
        lw=sorted([w for w in W if cx-102<=w[0]<=cx-22],key=lambda w:w[1])
        lines=[]
        for w in lw:
            if lines and abs(w[1]-lines[-1][0])<3: lines[-1][1].append(w)
            else: lines.append([w[1],[w]])
        groups=[]
        for y,ws in lines:
            ws.sort()
            if ws[0][0]>cx-60: continue
            nums=[];cont=False
            for w in ws:
                n=num(w[2])
                if n is None: break
                nums.append(n); cont=w[2].endswith(',')
            if not nums: continue
            if groups and groups[-1]['cont'] and y-groups[-1]['y1']<12:
                groups[-1]['u']+=nums; groups[-1]['y1']=y; groups[-1]['cont']=cont
            else: groups.append({'y0':y,'y1':y,'u':nums,'cont':cont})
        if not groups: continue
        for c in cs:
            lead=int(c[2][4:7])
            cand=[g for g in groups if lead in g['u']] or groups
            g=min(cand,key=lambda g:0 if g['y0']-4<=c[1]<=g['y1']+10 else min(abs(c[1]-g['y0']),abs(c[1]-g['y1'])))
            if lead not in g['u']: g={'u':g['u']+[lead],'flag':1}
            units[c[2].replace('-','')]=sorted(set(g['u']))
json.dump(units,open('/home/claude/data/co/deer/dc_units.json','w'))
