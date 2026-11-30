"""Iowa county deer harvest from the DNR real-time harvest report (gooutdoorsiowa.com), 2015 to now.
Writes /home/claude/data/ia/harv.json: {year: {county_code: [does, doe_fawn, antlered, button, shed, total]}}"""
import re,html,json,subprocess,urllib.parse,sys
URL='https://gooutdoorsiowa.com/RealTimeHarvestReport.aspx'
def get(data=None):
    a=['curl','-s','-m','180','-A','Mozilla/5.0','-c','/tmp/iack','-b','/tmp/iack',URL]
    if data:a+=['--data',urllib.parse.urlencode(data)]
    return subprocess.run(a,capture_output=True,text=True).stdout
def rows(s):
    t=re.sub(r'<script.*?</script>|<style.*?</style>','',s,flags=re.S)
    x=html.unescape(re.sub(r'<[^>]+>','|',t));x=re.sub(r'\|\s*(\|\s*)+','|',x)
    out={}
    for m in re.finditer(r'\|(\d\d)\|([A-Za-z\' .]+?)\s*\|([\d,]+)\|([\d,]+)\|([\d,]+)\|([\d,]+)\|([\d,]+)\|([\d,]+)\|',x):
        out[m.group(1)]=[int(v.replace(',','')) for v in m.groups()[2:]]+[m.group(2).strip()]
    return out
s=get();res={}
yrs=[int(y) for y in re.findall(r'<option[^>]*value="(\d{4})"',s)]
for y in [y for y in yrs if y>=int(sys.argv[1] if len(sys.argv)>1 else 2015)]:
    if y!=yrs[0]:
        f={k:v for k,v in re.findall(r'<input type="hidden" name="([^"]+)" id="[^"]*" value="([^"]*)"',s)}
        f.update({'__EVENTTARGET':'ctl00$ContentPlaceHolder1$ddlSeasonYear','__EVENTARGUMENT':'','ctl00$ContentPlaceHolder1$ddlSeasonYear':str(y)})
        s2=get(f)
    else:s2=s
    r=rows(s2);res[str(y)]=r;print(y,len(r),sum(v[5] for v in r.values()),flush=True)
json.dump(res,open('/home/claude/data/ia/harv.json','w'))
