import csv,json,re
T={}
for r in csv.DictReader(open('dl/uscities.csv')):
    if r['STATE_CODE']=='CO':
        lo,la=float(r['LONGITUDE']),float(r['LATITUDE'])
        T.setdefault(r['CITY'].lower(),(lo,la))
H="""Animas Surgical Hospital|Durango|IV
Aspen Valley Health|Aspen|III
Community Hospital|Grand Junction|III
Conejos County Hospital|La Jara|IV
Delta Health (Delta County Memorial)|Delta|IV
Estes Park Health|Estes Park|IV
Family Health West Hospital|Fruita|IV
Grand River Health|Rifle|IV
Gunnison Valley Health|Gunnison|IV
Heart of the Rockies Regional Medical Center|Salida|IV
Memorial Regional Health|Craig|IV
Mercy Regional Medical Center|Durango|III
Middle Park Health|Kremmling|IV
Middle Park Health - Granby|Granby|IV
Montrose Regional Health|Montrose|III
Pagosa Springs Medical Center|Pagosa Springs|IV
Pikes Peak Regional Hospital|Woodland Park|IV
Pioneers Medical Center|Meeker|IV
Rangely District Hospital|Rangely|IV
Rio Grande Hospital|Del Norte|IV
St. Anthony Summit Medical Center|Frisco|III
St. Mary's Medical Center|Grand Junction|II
St. Thomas More Hospital|Canon City|IV
St. Vincent Health|Leadville|ER
San Luis Valley Regional Medical Center|Alamosa|III
Southwest Memorial Hospital|Cortez|IV
Telluride Regional Medical Center|Telluride|V
Vail Health Hospital|Vail|III
Valley View Hospital|Glenwood Springs|III
UCHealth Yampa Valley Medical Center|Steamboat Springs|IV
Spanish Peaks Regional Health Center|Walsenburg|IV
Mt. San Rafael Hospital|Trinidad|IV
Medical Center of the Rockies|Loveland|I
St. Anthony Hospital|Lakewood|I
UCHealth Memorial Hospital Central|Colorado Springs|I
Poudre Valley Hospital|Fort Collins|III
Foothills Hospital|Boulder|II"""
hos=[]
for ln in H.split('\n'):
    n,c,l=ln.split('|');p=T.get(c.lower())
    if not p: print('missing',c);continue
    hos.append([n,c,l,round(p[0],4),round(p[1],4)])
cp=json.load(open('data/cpwpois.json'))
off=[]
for f in cp['off']:
    a=f['attributes'];g=f.get('geometry')
    if not g or a.get('OfficeType')=='Parks':continue
    off.append([a['OfficeName'].strip(),a.get('Phone') or '',(a.get('StreetAddr') or '').strip(),round(g['x'],4),round(g['y'],4)])
print(len(off),off[:3])
towns=[[c.title(),round(lo,4),round(la,4)] for c,(lo,la) in T.items() if -109.1<lo<-104.6 and 36.95<la<41.05]
th=[]
for f in cp['th']:
    a=f['attributes'];g=f.get('geometry')
    if not g:continue
    if -109.1<g['x']<-104.6 and 36.95<g['y']<41.05: th.append([(a['name'] or 'Trailhead').strip(),(a.get('manager') or '').strip(),round(g['x'],4),round(g['y'],4)])
json.dump({'hos':hos,'off':off,'towns':towns,'th2':th},open('data/pois.json','w'),separators=(',',':'))
print(len(hos),len(off),len(towns),len(th))
