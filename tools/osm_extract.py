"""Extract trails, tracks and minor roads from an OpenStreetMap .pbf (Geofabrik state extract).
Usage: python3 osm_extract.py in.osm.pbf out.json
Output: [[cls, info, [[lon,lat],...]], ...] using the atlas road classes:
  2 trail open to side-by-sides, 3 ATV trail, 4 motorcycle trail, 5 closed/private, 6 hiking/horse trail, 10 other road or track.
Data © OpenStreetMap contributors, ODbL."""
import sys,json,osmium
TRAIL={'path','footway','bridleway'}
ROAD={'track','unclassified'}
# full road network (used for Montana, where OSM is the geometry reference for non-federal roads)
MAJ={'motorway':7,'motorway_link':7,'trunk':7,'trunk_link':7,'primary':7,'primary_link':7,'secondary':8,'secondary_link':8}
LOC={'tertiary','tertiary_link','residential','living_street','road'}
SKIPSV={'driveway','parking_aisle','drive-through','emergency_access','parking'}
ALL=len(sys.argv)>3 and sys.argv[3]=='all'
NO={'no','private'}
class H(osmium.SimpleHandler):
    def __init__(s):super().__init__();s.out=[];s.n=0
    def way(s,w):
        t=w.tags;hw=t.get('highway')
        if ALL and (hw in MAJ or hw in LOC or hw=='service'):
            if t.get('area')=='yes' or t.get('construction') or t.get('proposed'):return
            if hw=='service' and (t.get('service') in SKIPSV or (t.get('service') and not t.get('name'))):return
            try:pts=[[round(n.lon,6),round(n.lat,6)] for n in w.nodes]
            except osmium.InvalidLocationError:return
            if len(pts)<2:return
            nm=(t.get('name') or t.get('ref') or '').replace('|','/').strip();acc=t.get('access');mv=t.get('motor_vehicle')
            priv=acc in NO or mv in NO
            if hw in MAJ:
                ref=(t.get('ref') or '').split(';')[0].strip();c=MAJ[hw];lab=(ref+(' ('+t.get('name')+')' if t.get('name') and t.get('name')!=ref else '')) if ref else (nm or 'Highway');note=[]
            elif hw=='service':c=5 if priv else 10;lab=nm or 'Service road';note=['service road']
            else:c=5 if priv else 9;lab=nm or 'Local road';note=['local road; public or private, check']
            if priv:note.insert(0,'no public motor access ('+(acc or mv)+')')
            note.append('OpenStreetMap')
            s.out.append([c,f"{lab}||||{'; '.join(note)}",pts,'S' if hw=='service' else 'R']);s.n+=1;return
        if hw not in TRAIL and hw not in ROAD:return
        if t.get('area')=='yes':return
        if hw=='footway' and (t.get('footway') in ('sidewalk','crossing','traffic_island','access_aisle') or not t.get('name')):return
        if hw=='path' and t.get('footway') in ('sidewalk','crossing'):return
        if hw in TRAIL and t.get('surface') in ('paved','asphalt','concrete','paving_stones') and not t.get('name'):return
        try:pts=[[round(n.lon,6),round(n.lat,6)] for n in w.nodes]
        except osmium.InvalidLocationError:return
        if len(pts)<2:return
        nm=(t.get('name') or t.get('ref') or '').replace('|','/').strip()
        acc=t.get('access');mv=t.get('motor_vehicle');note=[]
        if hw in TRAIL:
            if t.get('atv')in('yes','designated') or t.get('ohv')in('yes','designated'):c=3
            elif t.get('motorcycle')in('yes','designated'):c=4
            else:c=6
            if acc in NO:note.append('access '+acc)
            lab=nm or ('Trail' if hw!='footway' else 'Footpath')
        else:
            c=5 if (acc in NO or mv in NO) else 10
            if acc in NO or mv in NO:note.append('no public motor access ('+(acc or mv)+')')
            tt=t.get('tracktype');note.append(('track, '+tt) if (hw=='track' and tt) else ('track' if hw=='track' else 'minor road'))
            lab=nm or ('Track' if hw=='track' else 'Road')
        note.append('OpenStreetMap')
        s.out.append([c,f"{lab}||||{'; '.join(note)}",pts]);s.n+=1
h=H();h.apply_file(sys.argv[1],locations=True,idx='flex_mem')
json.dump(h.out,open(sys.argv[2],'w'),separators=(',',':'))
import collections;print(len(h.out),collections.Counter(x[0] for x in h.out))
