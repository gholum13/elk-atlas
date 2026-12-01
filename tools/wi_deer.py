"""Wisconsin deer harvest by DMU from the DNR Deer Metrics harvest history (registration data), and 2026 so far from the
DNR harvest summary. Writes /home/claude/data/wi/harv.json: {year: {dmu_label: [antlered, antlerless]}} and opts.json."""
import re,html,json,subprocess,urllib.parse,time
U='https://apps.dnr.wi.gov/deermetrics/DeerStats.aspx?R=HarvestHistory'
def get(data=None,url=U):
    a=['curl','-s','-m','180','-A','Mozilla/5.0','-c','/tmp/wick','-b','/tmp/wick',url]
    if data:a+=['--data',urllib.parse.urlencode(data)]
    for t in range(4):
        r=subprocess.run(a,capture_output=True,text=True).stdout
        if r:return r
        time.sleep(5)
    return ''
import os
OLD=json.load(open('/home/claude/data/wi/harv.json')) if os.path.exists('/home/claude/data/wi/harv.json') else None
s=get() if not OLD else '';opts=re.findall(r'<option[^>]*value="([^"]*)"[^>]*>([^<]*)</option>',s)
res={};names={}
for v,lab in opts:
    lab=html.unescape(lab).strip()
    if v=='0' or lab.startswith('Statewide'):continue
    f={k:v2 for k,v2 in re.findall(r'<input type="hidden" name="([^"]+)" id="[^"]*" value="([^"]*)"',s)}
    f.update({'__EVENTTARGET':'ctl00$cphBody$ddlCounty','__EVENTARGUMENT':'','ctl00$cphBody$ddlCounty':v})
    r=get(f);i=r.find('<map name="cphBody_Chart8ImageMap');j=r.find('</map>',i)
    n=0
    for t in re.findall(r'title="([^"]*)"',r[i:j]):
        m=re.match(r'(\d{4}) (Antlerless|Buck) Harvest: (\d+)',html.unescape(t))
        if m:res.setdefault(m.group(1),{}).setdefault(lab,[0,0])[0 if m.group(2)=='Buck' else 1]=int(m.group(3));n+=1
    names[v]=lab;print(lab,n,flush=True)
# 2026 so far (all seasons) from the harvest summary page
p=get(url='https://dnr.wisconsin.gov/topic/WildlifeHabitat/harvest/deerharvest/TotalHarvest')
t=re.sub(r'<script.*?</script>|<style.*?</style>','',p,flags=re.S);t=html.unescape(re.sub(r'<[^>]+>','|',t));t=re.sub(r'\s*\|\s*(\|\s*)*','|',t)
pulled=re.search(r'Data pulled on ([^|]+)',t);cur={}
for m in re.finditer(r'\|((?:DMU \d+(?: Metro Subunit)?)|[A-Z][A-Za-z .\']+?)\|([\d,]+)\|([\d,]+)\|([\d,]+)(?=\|)',t):
    k=m.group(1).strip()
    if k in('N/A',)or k.endswith('Totals'):continue
    cur[k]=[int(m.group(2).replace(',','')),int(m.group(3).replace(',',''))]
json.dump({'hist':res or OLD['hist'],'p2026':cur,'pulled':pulled.group(1).strip() if pulled else None},open('/home/claude/data/wi/harv.json','w'))
print('years',sorted(res),'2026 so far',len(cur),pulled and pulled.group(1))
