"""Build docs/verify.json: one checklist of every outside source behind the app's data, grouped by state, for the
admin's "Verify the data" section. Each item says what the app shows, where it came from, and links to the source.

Pulled together from:
  tools/sources_def.py        harvest, draw, success and land statistics (the "Where the numbers come from" list)
  tools/*_dl.py               the map layers downloaded from agency GIS services (boundaries, access land, ranges)
  docs/index.html             facts typed into the app itself (fees, key dates, deadlines, shooting hours, regulation links)
  the APP list below          services the app reads live or app-wide (imagery, basemaps, LiDAR, weather, parcels, search)

Run: python3 tools/verify_list.py   (then python3 tools/build.py)
"""
import json, os, re, sys, datetime
sys.path.insert(0, os.path.dirname(__file__))
import sources_def as SD

ROOT = os.path.join(os.path.dirname(__file__), '..')
APPF = os.path.join(ROOT, 'docs', 'index.html')
NAMES = {'CO': 'Colorado', 'MT': 'Montana', 'WY': 'Wyoming', 'ID': 'Idaho', 'AK': 'Alaska', 'MN': 'Minnesota',
         'ND': 'North Dakota', 'IA': 'Iowa', 'WI': 'Wisconsin', 'SD': 'South Dakota', 'ALL': 'All states: maps and services'}
ORDER = ['CO', 'MT', 'WY', 'ID', 'AK', 'MN', 'ND', 'IA', 'WI', 'SD', 'ALL']

# what each downloaded map layer is, in the app's words
KD = {
    'hd': 'Hunting district boundaries', 'hdp': 'Hunting district boundaries (permit areas)', 'hdr': 'Hunting district regions',
    'gmu': 'Game management unit boundaries', 'idgmu': 'Game management unit boundaries', 'idzone': 'Elk zones (general tags)',
    'idch': 'Controlled hunt boundaries (elk)', 'idclosed': 'Closed areas', 'idmvr': 'Motorized hunting restrictions',
    'ha': 'Elk hunt area boundaries', 'dha': 'Deer hunt area boundaries', 'dreg': 'Nonresident deer regions',
    'units_nd': 'Deer unit boundaries', 'units_ia': 'Deer zones', 'units_wi': 'Deer management units', 'counties': 'County lines',
    'closed': 'Closed areas', 'cua': 'Controlled use areas', 'mgmt': 'Management and special areas',
    'bma': 'Block Management Areas', 'bmac': 'Block Management Area points', 'acc': 'FWP fishing and hunting access sites',
    'wma': 'Wildlife management areas', 'wih': 'Walk-In Hunting areas', 'hma': 'Hunter Management Areas',
    'whma': 'Wildlife Habitat Management Areas', 'paa': 'Public Access Areas', 'ay': 'Access Yes! properties',
    'tracts': 'Large-tract access agreements', 'wha': 'Wildlife habitat areas', 'tribal': 'Tribal lands',
    'plots': 'PLOTS walk-in lands', 'ihap': 'IHAP walk-in tracts', 'vpa': 'Voluntary Public Access leases',
    'dnrl': 'DNR-managed lands', 'cfor': 'County forests', 'land': 'Land status (federal, state, Native corporation)',
    'nps': 'National Park Service lands', 'dnrc': 'State trust land (DNRC)',
    'elk': 'Elk range', 'elkw': 'Elk winter range', 'elkg': 'Elk general range', 'elkr': 'Elk seasonal range',
    'mdr': 'Mule deer seasonal range', 'wolf': 'Wolf hunt areas / wolf activity', 'moose': 'Moose areas', 'caribou': 'Caribou herd ranges',
}
# generic layers that are the same national service in every state: listed once under "All states"
GENERIC = {
    'tprim': 'Primary roads (Census TIGER)', 'tsec': 'Secondary roads (Census TIGER)', 'tcty': 'County roads (Census TIGER)',
    'mvum1': 'Forest Service motor vehicle use maps: roads', 'mvum2': 'Forest Service motor vehicle use maps: trails',
    'fstr': 'Forest Service trails', 'gtlf': 'BLM roads and trails (GTLF)', 'tnmtrail2': 'USGS National Map trails',
    'fsroad': 'Forest Service roads', 'fsroadc': 'Forest Service roads (closures)', 'rec': 'Forest Service campgrounds and recreation sites',
    'wild': 'Wilderness areas', 'state': 'State outlines (Census)', 'places': 'Town names (Census)', 'padus': 'Public land (USGS PAD-US)',
    'urban': 'Urban areas (Census)', 'hosp': 'Hospitals',
}
ID_KEYS = {'idgmu', 'idzone', 'idch', 'idclosed', 'idmvr', 'ay', 'tracts', 'wha', 'tribal'}
DEER_KEYS = {'units_nd': 'ND', 'plots': 'ND', 'units_ia': 'IA', 'ihap': 'IA', 'counties': 'IA', 'units_wi': 'WI', 'vpa': 'WI', 'dnrl': 'WI', 'cfor': 'WI'}
FILES = {'mt_dl.py': 'MT', 'mt_tiles_dl.py': 'MT', 'wy_dl.py': 'WY', 'wy_tiles_dl.py': 'WY', 'ak_dl.py': 'AK',
         'mn_dl.py': 'MN', 'mn_tiles_dl.py': 'MN', 'deer_dl.py': 'DEER'}

G = {k: [] for k in ORDER}
SEEN = set()


def add(st, what, how, url, kind):
    key = (st, what, url)
    if key in SEEN: return
    SEEN.add(key)
    import hashlib
    hid = hashlib.sha1((st + '|' + what + '|' + url).encode()).hexdigest()[:10]   # stable across rebuilds, so check marks stay put
    G[st].append({'id': f'{st}:{hid}', 'what': what, 'how': how, 'url': url, 'kind': kind})


# 1. statistics (same list the app shows under "Where the numbers come from")
for st, rows in SD.S.items():
    tgt = 'WY' if st == 'WD' else st
    for keys, name, src, yr, url in rows:
        add(tgt, (name + ' (deer)') if st == 'WD' else name, f'{src}. Years: {yr}.', url, 'stats')

# 2. map layers downloaded from agency GIS services
for fn, st0 in FILES.items():
    p = os.path.join(os.path.dirname(__file__), fn)
    if not os.path.exists(p): continue
    src = open(p).read()
    var = {}
    for m in re.finditer(r'\b([A-Z][A-Z0-9_]*)\s*=\s*"(https?://[^"]+)"', src): var[m.group(1)] = m.group(2)
    for m in re.finditer(r"'(\w+)':\s*lambda:.*?dl\(\s*(?:([A-Z][A-Z0-9_]*)\s*\+\s*)?f?\"([^\"]*)\"", src):
        k, v, path = m.groups()
        url = (var.get(v, '') + path) if v else path
        url = re.sub(r'\{[^}]*\}', '', url).rstrip('/')
        if not url.startswith('http'): continue
        if k in GENERIC:
            add('ALL', GENERIC[k], 'Map layer, same national service for every state.', url, 'layer'); continue
        st = 'ID' if (st0 == 'WY' and k in ID_KEYS) else DEER_KEYS.get(k, st0)
        if st == 'DEER': continue
        add(st, KD.get(k, k), 'Map layer downloaded from the agency GIS service.', url, 'layer')

# Colorado layers come from its own older scripts
CO_L = [
    ('Game management unit boundaries', 'CPW big game GMUs (CPWAdminData layer 6).', 'https://services5.arcgis.com/ttNGmDvKQA7oeDQ3/arcgis/rest/services/CPWAdminData/FeatureServer/6'),
    ('CPW managed properties (public access)', 'State wildlife areas and state trust lands leased for access (CPWAdminData layer 5).', 'https://services5.arcgis.com/ttNGmDvKQA7oeDQ3/arcgis/rest/services/CPWAdminData/FeatureServer/5'),
    ('Elk range, wolf activity and other species layers', 'CPW species activity mapping (CPWSpeciesData).', 'https://services5.arcgis.com/ttNGmDvKQA7oeDQ3/arcgis/rest/services/CPWSpeciesData/FeatureServer'),
    ('BLM routes and Colorado land status', 'BLM Colorado GIS services.', 'https://gis.blm.gov/coarcgis/rest/services'),
]
for w, h, u in CO_L: add('CO', w, h, u, 'layer')

# Alaska regulations and harvest come from ADF&G documents
for w, h, u in [
    ('Drawing hunts, permits and 2026 draw odds', 'ADF&G 2027–2028 Drawing Permit Hunt Supplement (hunt numbers, permits, seasons, who may apply, 2026 results). Read from the printed tables, so each hunt is marked sure/unsure in the app.', 'https://www.adfg.alaska.gov/index.cfm?adfg=huntlicense.draw'),
    ('Seasons, bag limits and hunt types by unit', 'ADF&G 2026–2027 Hunting Regulations, one table per unit (resident/nonresident rows, harvest ticket, registration, drawing, Tier II).', 'https://www.adfg.alaska.gov/index.cfm?adfg=wildliferegulations.hunting'),
    ('Harvest and hunter success', 'ADF&G Harvest Lookup (hunter reports per hunt and unit) for caribou and moose.', 'https://secure.wildlife.alaska.gov/index.cfm?fuseaction=harvest.lookup'),
]: add('AK', w, h, u, 'stats')

# 3. facts typed into the app
app = open(APPF).read()
stm = re.search(r'const STATES=\{(.*?)\};', app, re.S)
if stm:
    for m in re.finditer(r"(\w\w):\{name:'([^']+)'.*?agency:'([^']+)',url:'([^']+)'", stm.group(1)):
        st, nm, ag, url = m.groups()
        if st in G: add(st, 'Regulations link on the state page', f'The app sends hunters to {ag} here for the official rules. Check the link still opens the current regulations.', url, 'app')
lg = re.search(r'const LGLR=\{([^}]*)\}', app)
if lg:
    for st, a, b in re.findall(r'(\w\w):\[(\d+),(\d+)\]', lg.group(1)):
        if st not in G: continue
        txt = 'sunrise to sunset (no offset)' if a == b == '0' else f'{a} minutes before sunrise to {b} minutes after sunset'
        add(st, 'Legal shooting hours', f'The app shows shooting light as {txt}, using sunrise and sunset computed for the spot. Check this against the state rule for each species and season.', '', 'app')
fe = re.search(r'const FEE=(.*?);', app)
if fe:
    flag = {'WIS': 'WI', 'AKS': 'AK', 'IDS': 'ID', 'WDS': 'WY', 'WYS': 'WY', 'MTS': 'MT'}
    for f, body in re.findall(r'(\w+S)\?\{([^}]*)\}', fe.group(1)):
        st = flag.get(f)
        if st: add(st, 'Fees in the trip-cost estimate' + (' (deer)' if f == 'WDS' else ' (elk)' if f == 'WYS' else ''), 'Values used: ' + body.replace(',', ', ') + ' (nonresident license, qualifying/conservation license, habitat stamp, application, preference point; dollars).', '', 'app')
    last = re.findall(r':\{([^}]*)\}\s*$', fe.group(1))
    if last: add('CO', 'Fees in the trip-cost estimate (elk)', 'Values used: ' + last[0].replace(',', ', ') + ' (nonresident elk license, qualifying license, habitat stamp, application; dollars).', 'https://cpw.state.co.us/buy-license', 'app')
kd = re.search(r'const KEYD=(.*?);\n', app, re.S)
if kd:
    segs = re.split(r'(?:^|:)\s*([A-Z]+S)\?(?=\[)', kd.group(1))
    flag = {'AKS': 'AK', 'IDS': 'ID', 'WDS': 'WY', 'WYS': 'WY', 'MTS': 'MT'}
    pairs = []
    cur = None
    for s_ in segs:
        if re.fullmatch(r'[A-Z]+S', s_ or ''): cur = s_; continue
        if s_ and s_.strip():
            parts = re.split(r'\]\s*:\s*\[', s_, maxsplit=1)   # the last flagged list is followed by the default (Colorado) list
            pairs.append((cur, parts[0]))
            if len(parts) > 1: pairs.append((None, parts[1]))
            cur = None
    for f, body in pairs:
        st = flag.get(f, 'CO')
        ent = re.findall(r"\{d:'([\d-]+)'(?:,d2:'([\d-]+)')?.*?t:'((?:[^'\\]|\\.)*)'", body)
        if ent:
            lines = '; '.join(f"{d}{(' to ' + d2) if d2 else ''}: {t}" for d, d2, t in ent)
            add(st, 'Key dates' + (' (deer)' if f == 'WDS' else ' (elk)' if f == 'WYS' else ''), 'Dates shown in the app (estimated ones are marked in the app): ' + lines, '', 'app')
dl = re.search(r'const DLS=\{(.*?)\};', app, re.S)
if dl:
    for st, body in re.findall(r'(\w\w):\[(.*?\])\]', dl.group(1), re.S):
        ent = re.findall(r"\['([\d-]+)','([^']+)'", body)
        if st in G and ent: add(st, 'Deadline banners', 'Shown at the top of the app as the date nears: ' + '; '.join(f'{d}: {t}' for d, t in ent), '', 'app')

for st in ('MN', 'ND', 'IA', 'SD'):
    add(st, 'Trip plan: fees and season dates', 'This state has no fee or key-date list of its own in the app. Open the trip plan for a hunt here and check every fee and date it shows against the agency.', '', 'app')

# 4. app-wide services
for w, h, u in [
    ('Aerial imagery (NAIP)', 'USDA NAIP, newest flight at the spot (USGS NAIP Plus as fallback). Public domain.', 'https://imagery.geoplatform.gov/iipp/rest/services/NAIP/NAIP'),
    ('Topo, shaded relief and hydrography basemaps', 'USGS The National Map (USGSTopo, shaded relief, hydro). Public domain.', 'https://basemap.nationalmap.gov/arcgis/rest/services'),
    ('LiDAR relief and elevation', 'USGS 3DEP elevation service (also the source of the app\'s elevation and terrain grids).', 'https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer'),
    ('3D terrain', 'AWS Terrain Tiles (Mapzen; SRTM, 3DEP and other sources). Attribution required.', 'https://registry.opendata.aws/terrain-tiles/'),
    ('Land ownership (federal and state)', 'BLM national surface management agency map.', 'https://gis.blm.gov/arcgis/rest/services/lands/BLM_Natl_SMA_LimitedScale/MapServer'),
    ('Streams and lakes', 'USGS National Hydrography Dataset.', 'https://hydro.nationalmap.gov/arcgis/rest/services/nhd/MapServer'),
    ('Vegetation', 'USGS LANDFIRE 2024 and NLCD 2021 land cover.', 'https://www.mrlc.gov/'),
    ('Recent burns', 'NIFC interagency fire perimeters.', 'https://data-nifc.opendata.arcgis.com/'),
    ('Early snow', 'USDA NRCS SNOTEL stations.', 'https://www.nrcs.usda.gov/resources/data-and-reports/snow-and-water-interactive-map'),
    ('Weather forecast and alerts', 'National Weather Service API, read live.', 'https://www.weather.gov/documentation/services-web-api'),
    ('Radar', 'Iowa Environmental Mesonet NEXRAD tiles, read live.', 'https://mesonet.agron.iastate.edu/ogc/'),
    ('Roads, tracks and trails', 'OpenStreetMap contributors, with Forest Service (MVUM) and BLM route rules. ODbL: attribution required.', 'https://www.openstreetmap.org/copyright'),
    ('Place search', 'OpenStreetMap Nominatim, read live. Usage policy limits requests.', 'https://operations.osmfoundation.org/policies/nominatim/'),
    ('Drive times', 'OSRM demo routing server on OpenStreetMap roads, read live.', 'https://github.com/Project-OSRM/osrm-backend/wiki/Demo-server'),
    ('Parcels: Colorado', 'Colorado public parcels (state GIS), shown on camp maps.', 'https://gis.colorado.gov/Public/rest/services/Address_and_Parcel/Colorado_Public_Parcels/MapServer'),
    ('Parcels: Montana', 'Montana cadastral (MSDI).', 'https://gisservice.mt.gov/arcgis/rest/services/msdi_cadastral_map_v1/MapServer'),
    ('Parcels: Wyoming', 'Wyoming Office of State Lands parcels 2025.', 'https://gis2.statelands.wyo.gov/arcgis/rest/services/oslisde/Parcels2025/MapServer'),
    ('Parcels: Minnesota', 'MnGeo open parcels.', 'https://enterprise.gisdata.mn.gov/aghost/rest/services/us_mn_state_mngeo/plan_parcels_open/MapServer'),
]: add('ALL', w, h, u, 'service')
for keys, name, src, yr, url in SD.COMMON if hasattr(SD, 'COMMON') else []:
    add('ALL', name, f'{src}. {yr}.', url, 'stats')

out = {'built': datetime.date.today().isoformat(), 'groups': [{'st': k, 'name': NAMES[k], 'items': G[k]} for k in ORDER if G[k]]}
json.dump(out, open(os.path.join(ROOT, 'docs', 'verify.json'), 'w'), ensure_ascii=False, separators=(',', ':'))
print({g['st']: len(g['items']) for g in out['groups']}, sum(len(g['items']) for g in out['groups']), 'items')
