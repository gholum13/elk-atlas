"""Extract trails, tracks and minor roads from an OpenStreetMap .pbf (Geofabrik state extract).
Usage: python3 osm_extract.py in.osm.pbf out.json
Output: [[cls, info, [[lon,lat],...]], ...] using the atlas road classes:
  2 trail open to side-by-sides, 3 ATV trail, 4 motorcycle trail, 5 closed/private, 6 hiking/horse trail, 10 other road or track.
Data © OpenStreetMap contributors, ODbL."""
import sys,json,osmium
TRAIL={'path','footway','bridleway'}
ROAD={'track','unclassified'}
NO={'no','private'}
class H(osmium.SimpleHandler):
    def __init__(s):super().__init__();s.out=[];s.n=0
    def way(s,w):
        t=w.tags;hw=t.get('highway')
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
