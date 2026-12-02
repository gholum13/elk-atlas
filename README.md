# Big Game Atlas (elk-atlas)

An installable web app for planning a Colorado elk hunt: statewide GMU map shaded by draw odds, success, public land, access and habitat; a page per unit with land ownership, roads and trails, terrain, cover, elk ranges, burns, snow, wolves, cabins and waypoints; hunt-code tables; and 2027 planning tools.

**Use it:** open the GitHub Pages address in Safari on iPhone, tap **Share → Add to Home Screen**. In the app, use **Save everything for offline** (bottom of the page) before heading out of cell service.

## Layout
- `docs/` — the site GitHub Pages serves (`index.html`, data, map images, `sw.js`, manifest, icons).
- `tools/build.py` — run after changing anything in `docs/`. It stamps content hashes into `index.html` and regenerates `docs/sw.js`, so phones re-download only files that changed.
- `tools/*.py` — the data pipelines used to build the map layers (CPW, BLM, USFS, USGS, NLCD, NIFC, SNOTEL, Census TIGER). Paths inside them point at the original working folders; adjust before re-running.

## Updating
1. Edit files in `docs/` (or regenerate data with the scripts in `tools/`).
2. `python3 tools/build.py`
3. Commit and push to `main`. GitHub Pages republishes in a minute or two; installed apps pick up the new version the next time they're opened online.


## Hunts and states

The app opens to **Your hunts** (`#home`). A hunt is a Firebase group (`groups/{code}`) plus `meta/hunt`
(`{name, state, invited[], createdBy, created}`); members, items and `meta/trip` work as before, so the Firestore
rules don't change. Invite links are `?join=CODE`.

Per-device data is kept per hunt. The keys in `SCOPED` (stars, waypoints, notes, tracks, tag, mode, local plan
items, lodging dates) are swapped into `elkH:<huntId>:<key>` when you switch hunts (`openHunt`). The hunt list is
`elkHunts`, and the active hunt is `elkActive`. A "solo" hunt (`solo-XX`) is a personal plan with no sync. Map
preferences, display and offline packs are shared across hunts.

### Adding a state
1. Add it to `STATES` in `index.html` with `ready:true`, `dir:'states/xx/'`, `agency` and `url`.
2. Put its data in `docs/states/xx/` with the same file names Colorado uses at the top level of `docs/`:
   - `data.json`: units, stats, hunt codes, cabins
   - `gmuhr.txt`, `own.png`, `elev2.png`, `veg.png`, `elkrange.png`, `extra.json`
   - `roads/`, `terrain/`
   - a state access file like `cpwacc.txt`

   `A()` prefixes every data path with the active state's `dir`.
3. Add those files to `ASSETS` in `tools/build.py` so they're hashed and cached.
4. Generalise the Colorado-specific text and links still in `index.html`. To find them, search for: CPW, OTC,
   preference-point draw rules, the 2027 season dates (`SEAS27`, `KEYD`), hunt-code parsing (`parseTag`) and the
   Plan tab's draw tips. Each state needs its own version.

National layers (BLM ownership, USFS roads and trails, NLCD cover, USGS imagery, topo and terrain, NWS weather)
already work for any western state.

## Group sharing (free Firebase)

Shared picks, notes, the checklist and the trip sheet sync through a free Firebase (Spark plan) project. Until `docs/firebase-config.js` holds a config, the Group panel only shows setup instructions; everything else works without it.

1. Go to https://console.firebase.google.com, choose **Create a project** (no Google Analytics needed). The free Spark plan is enough; it never bills.
2. In **Project settings → General → Your apps**, add a **Web** app. Copy the `firebaseConfig` object it shows into `docs/firebase-config.js` as `window.FIREBASE_CONFIG = {...};`. This config is public by design; the rules below are what protect the data.
3. **Build → Authentication → Get started → Sign-in method**: enable **Anonymous**. Under **Settings → Authorized domains**, add `gholum13.github.io`.
4. **Build → Firestore Database → Create database** (production mode, a US region), then paste these rules under **Rules** and publish:

```
rules_version = '2';
service cloud.firestore {
  match /databases/{db}/documents {
    match /groups/{code}/members/{uid} {
      allow read: if request.auth != null;
      allow write: if request.auth != null && request.auth.uid == uid;
    }
    match /groups/{code}/items/{id} {
      allow read, write: if request.auth != null;
    }
    match /groups/{code}/meta/{id} {
      allow read, write: if request.auth != null;
    }
  }
}
```

5. Run `python3 tools/build.py`, commit and push.

Anyone with the 8-letter group code can read and write that group, so share the code only with your party.


## Positional accuracy (checked Nov 2026)

- GMU boundaries: CPW big-game GMU layer, ~5 m, shared borders identical (`tools/gmu_hr.py`).
- Land ownership at close zoom: BLM Surface Management Agency, drawn live from BLM's map service at zoom 15+ (matches BLM's polygons to a pixel); cached BLM tiles (~7 m) at zoom 9-14 and offline. BLM data is derived from the public land survey and is not a legal survey.
- Trailheads: COTREX (CPW) at full precision; Forest Service trailheads only where COTREX has none (flagged approximate, often 50-250 m off). Campgrounds: Forest Service INFRA.
- Roads and trails: MVUM, BLM GTLF, TIGER, USFS trails, generalized to ~2 m, stored at ~1 m, split into 1-degree cells in `docs/roads/` (`tools/roads_dl.py`, `tools/roads2_hr.py`, `tools/roads_cells.py`).
- Imagery: USGS NAIP-based basemap (max zoom 16); tile placement error < 1 m at zoom 12+.

## Data sources
CPW draw recaps, harvest reports, population estimates, GMU boundaries, species activity mapping, managed properties and monthly wolf map; BLM Colorado surface management agency and GTLF routes; USFS motor vehicle use maps, trails, recreation sites and wilderness; USGS 3DEP elevation; NLCD 2021 land cover; NIFC fire perimeters; NRCS SNOTEL; Census TIGER roads; OSRM routing. Always confirm boundaries, access and regulations before hunting.


## Montana (added November 2026)

Montana data lives in `docs/states/mt/` and is built by `tools/mt_build.py` (stages: `land gmu elk elev veg terr msp roads pois fires snow codes ux`) from downloads made by `tools/mt_dl.py` and `tools/mt_sma.py` into `/home/claude/data/mt/`.

- Districts: FWP hunting districts (deer/elk layer, 139 districts, 2026). Reservations and national parks are not in any district and show as closed.
- Land: BLM national surface-management layer rasterized per agency at 0.002°; state trust land and wildlife refuges count as huntable in Montana (unlike Colorado); teal = FWP WMAs, Block Management and other access areas (exact polygons in `cpwacc.txt`).
- Licenses: `GEN-<HD>` / `GENA-<HD>` = general elk license (rifle / archery) in a district, parsed from the 2026 regulations PDF; permits (`410-20`) and Elk B licenses (`410-00`) from the same tables.
- Draw odds: combo curve by preference points from FWP's NR combination statistics (`hpG`); permits and B licenses by bonus points from FWP's detailed bonus-point reports 2023–2026 (summary totals where detail is missing). Permit odds on the map multiply in the combo odds.
- Harvest: FWP harvest estimates by district and residency (odd years often have no hunter counts).
- 2027 season dates and fees are estimates from 2026 until FWP publishes them.
- Colorado draw odds by point level: `tools/co_points.py` (isotonic fit of CPW draw-recap rows).

## Permissions (owner / co-owner / editor / viewer)

`meta/hunt` holds `owner` (uid), `roles` {uid: role}, `invites` {sha256(token): {name, role}} and `defaultRole`. A personal invite link carries `&i=<token>`; on joining, the app writes `claims/{uid}` {t: token} (readable only by that person) and `members/{uid}.ih` (the hash, for display). Signing in with Google or with an email and password (home page; enable both providers under Authentication → Sign-in method) makes the same person on every device: `users/{uid}.hunts` holds the hunt list, and a device that signs in into an existing account moves its memberships, invite claims and ownership to that account. Hunts made before permissions have no owner; the first person to tap "Make me the owner" becomes it. Enforced by these Firestore rules (paste into Firebase console → Firestore → Rules):

```
rules_version = '2';
service cloud.firestore {
  match /databases/{database}/documents {
    function isAdmin() {
      return request.auth != null
        && exists(/databases/$(database)/documents/admins/$(request.auth.uid));
    }
    // A hunt or camp that was deleted (guest cleanup or by an admin) leaves a note here
    match /deleted/{code} {
      allow read: if request.auth != null;
      allow create, update: if isAdmin();
    }
    match /users/{uid} {
      allow read, write: if request.auth != null && request.auth.uid == uid;
    }
    // Fast high-res LiDAR (tiles kept on Cloudflare R2): admins grant it per account from the admin page
    match /fastLidar/{uid} {
      allow read: if isAdmin() || (request.auth != null && request.auth.uid == uid);
      allow write: if isAdmin();
    }
    match /admins/{uid} {
      allow read: if request.auth != null && request.auth.uid == uid;
      allow write: if false;
    }
    match /admin/{doc} {
      allow read: if request.auth != null
        && exists(/databases/$(database)/documents/admins/$(request.auth.uid));
      allow write: if false;
    }
    // Error reports from the app (no personal data): anyone signed in can add one; admins read and clear them
    match /errors/{id} {
      allow create: if request.auth != null
        && request.resource.data.keys().hasOnly(['msg', 'src', 'stack', 'ver', 'ua', 'view', 'at'])
        && request.resource.data.msg is string && request.resource.data.msg.size() <= 300
        && request.resource.data.get('stack', '') is string && request.resource.data.get('stack', '').size() <= 2000
        && request.resource.data.get('src', '') is string && request.resource.data.get('src', '').size() <= 300;
      allow read, delete: if isAdmin();
    }
    match /suggestions/{id} {
      allow create: if request.auth != null
        && request.resource.data.uid == request.auth.uid
        && request.resource.data.keys().hasOnly(['uid', 'name', 'text', 'at', 'where', 'ver'])
        && request.resource.data.text is string
        && request.resource.data.text.size() > 0
        && request.resource.data.text.size() <= 2000
        && request.resource.data.get('name', '') is string
        && request.resource.data.get('name', '').size() <= 60;
      allow read: if isAdmin()
        || (request.auth != null && resource.data.uid == request.auth.uid);
      allow update: if isAdmin()
        && request.resource.data.diff(resource.data).affectedKeys().hasOnly(['status', 'reply', 'rAt']);
      allow delete: if isAdmin()
        || (request.auth != null && resource.data.uid == request.auth.uid);
    }
    match /groups/{code} {
      function signedIn() { return request.auth != null; }
      function h() {
        return exists(/databases/$(database)/documents/groups/$(code)/meta/hunt)
          ? get(/databases/$(database)/documents/groups/$(code)/meta/hunt).data : {};
      }
      function claimHash() {
        return exists(/databases/$(database)/documents/groups/$(code)/claims/$(request.auth.uid))
          ? hashing.sha256(get(/databases/$(database)/documents/groups/$(code)/claims/$(request.auth.uid)).data.t).toHexString().lower()
          : '';
      }
      function role() {
        let m = h();
        let uid = request.auth.uid;
        let roles = m.get('roles', {});
        let inv = m.get('invites', {});
        let c = claimHash();
        return m.get('owner', '') == uid ? 'owner'
          : (uid in roles) ? roles[uid]
          : (c != '' && c in inv) ? inv[c].get('role', 'editor')
          : m.get('defaultRole', 'editor');
      }
      function canEdit() { return signedIn() && role() in ['owner', 'coowner', 'editor']; }
      function canManage() { return signedIn() && role() in ['owner', 'coowner']; }

      match /members/{uid} {
        allow read: if signedIn();
        allow write: if signedIn() && request.auth.uid == uid;
        allow delete: if isAdmin();
      }
      match /claims/{uid} {
        allow read, write: if signedIn() && request.auth.uid == uid;
        allow read, delete: if isAdmin();
      }
      match /items/{id} {
        allow read: if signedIn();
        allow write: if canEdit();
        allow delete: if isAdmin();
      }
      match /photos/{id} {
        allow read: if signedIn();
        allow write: if canEdit();
        allow delete: if isAdmin();
      }
      match /meta/{doc} {
        allow read: if signedIn();
        allow delete: if isAdmin() || role() == 'owner';
        allow create: if signedIn();
        allow update: if doc == 'trip' ? canEdit()
          : role() == 'owner'
            || (canManage() && request.resource.data.get('owner', '') == resource.data.get('owner', ''))
            || (resource.data.get('owner', '') == ''
                && request.resource.data.get('owner', '') == request.auth.uid
                && request.resource.data.diff(resource.data).affectedKeys().hasOnly(['owner']));
      }
    }
  }
}
```
Texts and emails are not sent by a server: the app opens the phone's Messages or Mail app with the personal link written in. Sending automatically would need a paid service (for example Twilio or the Firebase Trigger Email extension on the Blaze plan).

## Property lines and landowners

When online and zoomed in, Colorado and Montana hunts draw county parcel lines (Colorado OIT public parcel composite, 44 of 64 counties; Montana State Library cadastral, statewide). Tapping the map looks up the owner, acres, land use and legal description, and Montana conservation easements. Both services send CORS headers for gholum13.github.io. Turn it off under Layers.

## Roads (OSM-first, Nov 2026)

Montana (`tools/mt_build.py roads`) and Colorado (`tools/co_osm2.py`) build roads with `merge2`: every OpenStreetMap road, track and trail (`tools/osm_extract.py <pbf> <out> all`; only OSM-tagged driveways, parking aisles and sidewalks are left out) is the base geometry, kept whole. Where an OSM line runs along an MVUM, BLM GTLF or agency trail line, that stretch takes the agency's class and notes (vehicle rules). Agency lines keep only stretches OSM doesn't have; TIGER, DNRC, USGS and Forest Service RoadBasic lines only fill remaining gaps (offset slivers and short stubs dropped). Labels: highway refs as shields, street and Forest road names at close zoom.

## Map tools (Nov 2026)

Search (local towns/trailheads/campgrounds/units/waypoints/loaded roads; coordinates in decimal, DMS, UTM and USNG/MGRS; online places via OSM Nominatim on Enter), Draw (areas and lines saved as hunt items `kind:'shape'`), partner locations (`members/{uid}.loc`, opt-in in field tools), land-status banner at the GPS position (parcel owner when online), offline areas (current view, imagery/topo to z16, roads cells, water, parcel-line tiles cached in `elk-tiles`), USGS HydroCached water layer, home-city drive distances (Nominatim + OSRM table, cached per state in localStorage), home-screen deadline reminders with calendar files.

## Wyoming (Nov 2026)

`docs/states/wy/`, built by `tools/wy_build.py` (same stages as Montana) from data fetched by `tools/wy_dl.py`, `tools/wy_tiles_dl.py` and `tools/mt_sma.py` (WY grid). Hunt areas, elk seasonal range, wolf trophy area and access areas (Walk-In and Hunter Management Areas listing elk, WHMAs, Public Access Areas) come from WGFD's ArcGIS Online services. Licenses: Region general (`GEN-<area>`, `GENA-` for archery) and limited quota (`<area>-<type>`), seasons parsed from the 2026 Chapter 7 table (`regs2026.txt`). Draw curves combine WGFD's nonresident demand reports: the preference-point draw (75%) plus the random draw (25%) for those not drawn on points, regular draw for 2023–2026 (`hp`), special draw kept in `hpS` and summarised in each license description. Harvest from the 2024 and 2025 WGFD elk harvest reports. In the app `WYS` marks Wyoming; it shares Montana's code paths (`MTS`) except the Montana combo/bonus-point logic (`MT1`).

## Idaho (elk, Dec 2026)

`docs/states/id/`, built by `ST=ID python3 tools/wy_build.py …` (the Wyoming/Montana stages) from IDFG's ArcGIS services and Hunt Planner. Game management units (99), elk zones, controlled hunts and general seasons come from the 2026 Big Game Seasons and Rules. Tags: a nonresident general zone tag is entered as `<Zone><A|B>-<weapon>` (for example `LoloB-rifle`), and a controlled hunt by its number (for example `2001`). Draw odds come from the Hunt Planner (nonresident first choice, 2021–2026), and the nonresident general tag draw by zone is kept in `hpG`. Harvest comes from IDFG's general-season stats by unit and controlled-hunt stats by hunt (2021–2025). Access layers are IDFG Access Yes!, the large-tract access agreements and wildlife habitat areas. Roads are OSM-first (`osm_idaho_all.json`) merged with BLM routes, as for Wyoming. In the app `IDS` marks Idaho; it shares Montana's code paths (`MTS`) without the Montana combo logic.

## Wyoming deer (Nov 2026)

A Wyoming hunt can be for elk, mule deer, whitetail or a mix. Picking a deer species loads `docs/states/wd/` instead of `docs/states/wy/` (switching between elk and deer reloads the page). The deer folder holds only what differs by species: `data.json`, `gmuhr.txt` (deer hunt areas), `own.png`, `cpwacc.txt` (access areas that list deer) and `terrain/`. Everything else (roads, vegetation, elevation, wolf, extra layers) is read from `states/wy/` through `AP()`/`A()`, which fall back to `window.SBASE`.

Built with `SP=deer python3 tools/wy_build.py land gmu terr msp codes ux` from WGFD's 2026 deer hunt areas (126), the 2026 Chapter 6 deer regulation (`regs_deer2026.txt`), the 2023–2026 nonresident deer demand reports (`ddraw/`) and the 2024 and 2025 deer harvest reports (`dharv2024.txt` uses Tables III-A/VI-A, 2025 uses Tables 7/8). Each license (`codes[i][14]`) carries its species: `mule`, `wtd` or `any`, and licenses for the other species are left out of the map. WGFD counts hunters separately in its mule deer and whitetail tables, so the atlas never adds the two: `dsp[year][area]` keeps six numbers per species (bucks, all deer, hunters, NR hunters, NR bucks, hunters on general and type 1–3 licenses), and an any-deer license shows the better species' success. Deer preference points are stored apart from elk points (`elkDPts`). Fees in the trip plan are the 2026 nonresident deer prices ($389 regular, $1,215 special, $41 point).

## MapLibre prototype (Montana, beta)

`New map (beta)` on Montana unit maps swaps the canvas map for MapLibre GL (vendored in `docs/vendor/maplibre`, Noto Sans glyphs from protomaps/basemaps-assets in `docs/vendor/fonts`, OFL). It reuses the same data: road cells and NHD water cells become GeoJSON sources for the current view, BLM ownership tiles are recoloured through the `elksma://` protocol, and imagery/topo/relief are raster sources. Measure and Draw switch back to the classic map for now.

The beta button is hidden (it reloaded pages on phones). To bring it back for testing on a device, run `localStorage.setItem('elkMapBeta','1')` in that browser and reload; the code stays in `index.html` (search for "MapLibre GL prototype"), and the branch `maplibre-prototype` marks the last version with it shown.

## Minnesota (whitetail)

All 130 MN DNR deer permit areas (`docs/states/mn/`, built by `tools/mn_dl.py` and `tools/mn_build.py` with the same pipeline as Wyoming). Roads are OpenStreetMap-first (Geofabrik Minnesota extract); residential streets and service roads inside the larger Census urban areas are left out to keep the download small. Land ownership comes from USGS PAD-US 4.1; county tax-forfeited land is shown with state land. Hospitals are MDH's licensed hospitals (MnGeo).

Whitetail data (`deer` in data.json, stage `deer`): 2026 designations and season dates from the DNR's deer permit area layer, and harvest per permit area plus the firearms antlerless lottery tables for 2021–2025, parsed from the DNR's annual deer harvest reports by `tools/mn_deer.py`. The statewide map shades by bucks per square mile, deer per square mile, buck trend, antlerless chance at your lottery preference level (lottery areas; either-sex areas count as 100%, bucks-only as 0%), bag limit, public land or drive time. Hunt-mode codes are `GEN-<DPA>`.

## North Dakota (whitetail and mule deer)

All 38 NDGF deer gun units (`docs/states/nd/`), built by the generic deer-state pipeline: `ST=ND tools/deer_dl.py …` downloads the layers, `tools/nd_deer.py` parses the lottery pages, and `ST=ND tools/deer_build.py land gmu elev veg elk terr msp codes deer roads pois snow fires ux` builds the state. Unit codes like 3A1 are stored as numbers 1–38 in natural order (`ulab` in data.json maps them back). The app shows the codes everywhere (`ul(id)` and a localisation rule), and hunt-mode codes are `GEN-<unit>` (GEN-3A1).

- Roads: OpenStreetMap (Geofabrik North Dakota extract), Census TIGER and the Dakota Prairie Grasslands MVUM.
- Land: USGS PAD-US 4.1. National grasslands, waterfowl production areas, WMAs, Corps and state trust land count as public. Wetland and grassland easements are left out. PLOTS walk-in tracts (NDGF) are the teal access layer, with a label per tract.
- Deer (`deer` in data.json, `st:'ND'`): gun licenses by unit and type for 2019–2026, with drawn and applied counts by bonus points for the resident and nonresident lotteries (`lic`, `nr`), from gf.nd.gov's lottery summaries. Seasons come from the 2026 Deer Hunting Guide.
- Statewide map shading: gun licenses per sq mi, buck licenses per sq mi, license trend, buck-tag chance at your bonus points (resident or nonresident), public and PLOTS land, remote land and drive time. NDGF doesn't publish harvest by unit, so the unit sheet gives the statewide success rates and says so.

## Mule deer in Colorado and Montana

Both states keep their elk units; the Species dropdown switches the statewide page and unit sheets to mule deer (`muleApply` swaps the metric, year and points controls; `data.json` key `mule`).

- Montana (`tools/mt_mule.py`): FWP harvest estimates CSV (myfwp.mt.gov harvest reports, deer, 2019–2025) mule deer rows by district (bucks, 4+ point bucks, does, nonresident bucks; hunter counts are all deer hunters), and the 2026 deer permit drawing statistics plus the bonus point report for antlered mule deer permits. Districts with no mule deer permit in the draw show as general-license districts.
- Colorado (`tools/co_mule.py`): CPW statewide deer harvest estimates 2021–2024 by GMU (all manners of take; CPW doesn't split mule deer and whitetail, and the app says so), and the 2026 deer post-draw recap per hunt code, with each code's units read from the 2026 brochure (`pu.py`, falling back to the GMU in the code). The 2025 deer harvest report is only on CPW's widencollective viewer and wasn't downloadable.

## Wisconsin (whitetail, Dec 2026)

`docs/states/wi/`, built by `ST=WI python3 tools/deer_build.py land gmu elev veg elk terr msp codes deer roads pois snow fires ux` (the Iowa/North Dakota pipeline) from layers fetched by `ST=WI python3 tools/deer_dl.py units_wi vpa dnrl cfor padus …`. Units are the DNR's 98 deer management units (2025 boundaries: county DMUs in the farmland zones, numbered habitat-based DMUs 101–126 in the Northern Forest and 201–206 in the Central Forest, plus tribal reservations and Fort McCoy); metro subunits are merged into their DMU and noted on the unit sheet. `tools/wi_deer.py` scrapes the DNR Deer Metrics harvest history (antlered and antlerless registrations by DMU, 2014–2025) and the current-season harvest summary (`p2026`). The Northern Forest DMUs were redrawn in 2025, so their history starts that year (`deer.new25`). Licenses are over the counter (nonresident gun or archery $200, crossbow +$3, bonus antlerless $20), so there is no draw metric; tags are `GEN-<COUNTY>` or `GEN-<number>`. Access layers: DNR-managed land (wildlife, fishery, natural areas and state forests, fee and easement), county forests and Voluntary Public Access leases. In the app `WIS` marks Wisconsin; it shares the deer-state paths (`DEERS`) with `wi*` functions for metrics, the tooltip and the unit sheet.

## South Dakota (whitetail and mule deer)

All 83 firearm deer units (`docs/states/sd/`): 46 East River units, 36 West River units and the Black Hills unit BH1. GFP's unit boundary layer only answers its own website, so the app draws the units itself:
- `tools/sd_units.py` (East River) uses Census county lines and the GFP Deer Unit Descriptions. Most units are one county; 59A/59B split Sully County at US 83; 13L is the Brule Bottom, Pease and Boyer GPAs from PAD-US (the adjoining Corps lands aren't drawn); the refuges and parks the descriptions exclude are cut out; 07B and 12B (folded into 07A and 12A in 2026) are merged.
- `tools/sd_units_wr.py` (West River and the Black Hills, Nov 2026) adds county lines split by OpenStreetMap roads and rivers, plus PAD-US for 24B, 27L, 35L, 45C, the Lacreek NWR exclusion and the closed parks. Simplified: BH1 is the Black Hills National Forest, Custer State Park and Wind Cave block with inholdings filled in, plus the land up to I-90 north of Rapid City, instead of US 16 and the county roads to Dewey. 21B's south edge is a straight line at about 43.70° N (Co. Rd 101 and the T6S section lines). 49A/49B are split along New Underwood Road carried north to US 212. 45D is the box in its description. 35L leaves out the West Short Pines and Long Pines. Custer State Park, Wind Cave NP, Mount Rushmore, Jewel Cave and Rapid City aren't in any unit. 30B (Gregory County, other dates) is shown with 30A, and 58D (Stanley County wheelchair hunt) with 58A.
- East River unit ids stay the same as before; West River and Black Hills units are numbered after them (`ulabels`).
- The grid now covers the whole state (`GRIDS.SD`, `deer_build.py`, `deer_dl.py`).

Data:
- `tools/sd_deer.py` parses the firearm deer harvest projections into `deer.json`: per year, unit and license type, first-choice resident applicants, resident licenses and sales, nonresident licenses and sales, hunter success, harvest by species and sex, and nonresident first-choice applicants (index 15; -1 for East River). East River comes from the 2025 report and the 2021–2024 big game annual reports; West River and the Black Hills come from the 2025 West River and Black Hills reports and the same annual reports. The 2025 Black Hills report has adult bucks only. BD1 (Black Hills antlerless, until 2022) is folded into BH1. Species measures use only that species' harvest columns; licenses, applicants and success cover all deer and are labeled that way.
- `tools/sd_quota.py` reads the 2026 West River and Black Hills applications (resident and nonresident licenses by unit and type) into `quota2026.json`. `deer.reg` marks each unit E, W or B for the season, the text and the nonresident measure (`nrapp`: nonresident first-choice applicants per nonresident license).
- East River: nonresidents can't apply in the draws; they can buy leftovers (first come, first served) from early September. West River and the Black Hills: nonresidents draw for about 8% of the licenses.
- Walk-In Areas, CREP and CHAP come from the GFP public lands KMZ (`gfp.sd.gov/alternative-maps`), written to `wia.geojson` for the access layer.
- Run: `tools/sd_deer.py`, `ST=SD tools/deer_dl.py counties state places hosp urban tprim padus tsec tcty rec wild`, `tools/sd_units.py`, then `ST=SD tools/deer_build.py land gmu elev veg elk terr msp codes deer roads pois snow fires ux`.

Every statewide page, unit sheet and the Home map carry a "check before you rely on this" note linking the state agency's regulations (`discHtml`).

## Iowa (whitetail)

All 99 Iowa counties (`docs/states/ia/`) are the units, built by the same pipeline: `ST=IA tools/deer_dl.py units_ia ihap state places hosp urban padus tprim tsec tcty`, `tools/ia_deer.py` (county harvest), then `ST=IA tools/deer_build.py land gmu elev veg elk terr msp codes deer roads pois snow fires ux`. Counties are numbered 1–99 in alphabetical order (the Iowa county codes); `ulab` holds the names and the app reads "Allamakee County". Hunt-mode codes are `GEN-<COUNTY>` (GEN-ALLAMAKEE, GEN-VANBUREN).

- Harvest (`deer.harv[year][county]` = does, doe fawns, antlered, button bucks, shed-antler bucks, total) comes from the Iowa DNR real-time harvest report for 2015 onwards; `deer.part` marks the season in progress.
- Nonresident draw: `deer.nrz` lists the nonresident zones that cover each county (from the Hunting Atlas zone layer, zones with more than 8% of the county), and `deer.nr[zone]` holds the 2026 drawing statistics for gun and bow (quota, applicants, licenses won by preference points, % drawn at 0 points). Iowa doesn't publish applicants by points, so the pool where the draw ran out is shown as "Partial".
- Land: USGS PAD-US 4.1 for public land and Iowa DNR IHAP walk-in tracts as the teal access layer. Resident zone A/B boundaries aren't published as data and aren't drawn.

Statewide species: states with more than one species (North Dakota) show a Species dropdown on the statewide page. A hunt or camp offers only its own species; an Explore view from the Home map offers all of the state's species and starts on the one picked there (`sp0`). The choice is stored per hunt (`elkSp`). In North Dakota a species' measures use only that species' license types (wa/wl or ma/ml); any-deer licenses (aa/al), which are good for either species, have their own measures and are never added in.

To do before Wyoming deer: Wyoming deer hunt areas are drawn and numbered separately from elk hunt areas (Montana deer and elk share districts; Colorado shares GMUs; North Dakota whitetail and mule deer share units). Unit boundaries are one set per state today, so Wyoming deer needs per-species unit layers and unit ids keyed by species (stars, camp units, hunt codes).

Species per state live in `STATES[x].species`; the new hunt and new camp forms only offer species that have data for the chosen state.

## Camps

A camp is a shared hunt that's permanent: land a group owns or a spot it hunts every year. It's stored like a hunt (`groups/{code}`) with `meta/hunt.camp = true`, `units` (the focus units) and `y0` (first hunting year). Opening a camp goes straight to the detailed map of its units (the statewide map and compare are hidden), with a camp bar holding the season dropdown and unit links.

- The hunting year runs March to February (`HYR`). The chosen season (`CYEAR`) is kept per camp in `elkCampYr:<id>`; changing it reloads.
- Waypoints, saved tracks and drawings are permanent. A waypoint can be marked "only for this season" (`yr`).
- Plan items, the to-do list and hunt-log entries carry `yr`. Trip dates and notes for a camp live in `meta/trip` under `y<year>`, so the existing rules (editors can update `meta/trip`) still apply.
- Past seasons are read-only. The owner or a co-owner can unlock one on their device for the session.
- The camp's units can be changed under Edit on the home page (owner or co-owner). The owner or a co-owner can set a base camp point (`meta/hunt.base`); the camp's map opens centred on it.
- Camp Logistics: a dashboard at the top (owed by me, my packing, what's coming up), dates for the state and species, meals, packing, expenses, licenses and the hunt log. Where to stay, Getting there and Cost per hunter are hidden in camps.
- Camp expenses go through a treasurer (`meta/hunt.treasurer`, default the owner): the treasurer's expenses count right away and others' are suggestions (`st:'sug'`) until approved. The form asks who owes it (Everyone or chosen people), whether the amount is a fee per person or a total, and for a total whether to split it evenly or set an amount per person (with a per-night and fuel helper for totals). "Paid by" defaults to No one (a camp fee, `paid:'_camp'`): everyone who owes it, the treasurer included, owes the camp fund, which the treasurer collects. Payments are recorded as `pay` entries. The approval step is enforced by the app, not by the Firestore rules.

## Pin types, your own trails and blocked roads

- Waypoints carry an optional type (`ic`: stand, blind, cam, rub, tracks, bed, food, water, camp, park, gate, kill, hazard; flag when unset), chosen from the pin's popup and drawn as an emoji marker.
- Draw → Trail makes a saved trail (item `kind:'trail'`, permanent across camp seasons). Tapped points snap to a nearby road/trail vertex (18 px) or segment (12 px); route-finding adds unblocked trails to its graph and joins their ends to the network within 30 m.
- Your trails have a type (`ty`: walk, atv, road, horse, snow) and an optional name.
- Blocks (item `kind:'rblk'`) point at an app road (`rid`) or your trail (`tid`) and are `mode` 'pt' (one spot, `a`), 'sec' (between `a` and `b`) or 'all'. Route-finding drops only the segments a block covers; blocks are drawn in red with ⛔ markers and can be reopened from the road's or trail's box.

## Camp board, to-dos and calendar

- Every camp page has a Camp board in the camp bar: messages are items `kind:'msg'` (kept across seasons) with name and time; unread count is per device (`elkMsgSeen:<camp>`).
- Logistics has a Group to-do list (untyped items with `text`, `done`, optional `who` and `due`, per season) and a calendar on the dashboard showing season dates, group events (`kind:'date'`), to-dos by due date and the days at camp; tap a day to add an event or a to-do.

## ✨ Snap to imagery (beta)

`snapTrail(pts, D)` moves one of your trails onto a track visible in the USDA NAIP photo:
- **Imagery:** the photo is fetched for the area around the trail. Pixels are kept square in degrees, because otherwise the service widens the box and the photo is shifted under the line.
- **Bare-ground map:** each pixel is scored as luminance − 0.8 × excess green, standardised.
- **Scoring:** every 4 m, offsets up to D metres are scored for a stripe 2.5–6 m wide that is brighter than both sides, along the trail's direction.
- **Path choice:** dynamic programming picks a smooth path, penalising sideways jumps and distance from the drawn line.
- **What moves:** a point only moves where the stripe is clear and beats the drawn line's spot, over at least 24 m. Everything else eases back to the drawn line, and ends touching a road stay put.
- **Preview and undo:** results are previewed (green = snapped, orange = as drawn). Keeping a result stores the previous geometry in `orig`, and "Undo snap" restores it.
- **Tests:** OSM two-tracks pushed 6–9 m off came back to about 1 m. Unmoved lines stayed within about 1 m.

## Home screen

Hunts and camps are listed as cards: tap the name to open it, the state outline sits beside it, and ⋯ holds Edit, Invite and Delete/Leave. A blaze bubble on a card counts new expenses, board messages and to-dos that other people added since you last opened it (9+ above nine). The account bar at the top shows who is signed in, sync status and Sign out. Every page ends with the version, credits and last-updated date (stamped by `tools/build.py`).

## Hunt and camp pages (map first)

Inside a hunt or camp the header is compact: the logo (tap it for the home screen), the name, species and state, and the state outline. A bottom tab bar switches sections. Hunts: Trip plan, Compare, Map, Board, More; in On the hunt mode, Log takes Compare's place (otherwise the hunt log is in More). Camps: Logistics, Money, Map, Board, More (the hunt log is in More). Map is the centre tab and the default page. Camp units are edited by the owner from the camp's ⋯ → Edit on the home screen. Board is a full page of messages for everyone in the hunt or camp, with a new-message count on its tab. More holds the rest: statewide or whole-state map, Planning/On the hunt, Tables, the agency link, the display setting and Share. The header sticks to the top as you scroll. `#log` opens the plan with the hunt log open; `#board` opens the board.

## Hunt log

Its own page, opened from **More → Hunt log** (and the Log tab in On the hunt mode). It replaced the log section that used to sit in Trip plan and Logistics.

- **Harvests**: log who took it (anyone in the group, or "Someone else" by name), the sex (buck/doe, bull/cow and so on, by species), antler points, weight, date and time, a photo, notes and where. The spot comes from your GPS, a saved pin (yours, partners' or base camp), or a tap on the map. In camps, harvests are kept across seasons and file under the year of their date, so you can backfill past seasons. Harvests show on the map as harvest pins for the season you're viewing. Tap an entry to edit or delete it.
- **Field log**: the sightings, sign and shots logged from the map's field tools.
- **Stats & leaderboard**: totals, the camp record buck, heaviest animal, the hunter leaderboard (ranked by animals taken, then antler points, then weight), and charts: harvest by season, bucks by antler points, time of day and average weight by season. You can filter to one season, and copy everything as spreadsheet rows.

Photos are shrunk to about 1000 px JPEG (under ~600 KB). The entry carries only a ~200 px thumbnail; the full photo is its own document (`groups/<code>/photos/<id>`, needs the `photos` rule above) and is cached on the phone, loading only when you tap the thumbnail. Without the rule, photos fall back to being stored on the entry. Photos stored the old way are moved automatically.

## Who's coming (camps)

In a camp, Logistics → **Who's coming** replaces the hunt-code and tag-status table. Each person sets one or more stays (arrive and leave dates; `members/{uid}.sched[year]`). Each stay is filed under the year of its arrive date, so past seasons can be filled in from any season, and your own dates stay editable in archived seasons. The section shows a camp calendar: one row per person, filled nights, and a headcount for each night. The treasurer can set a **nightly fee** on the Money page (`meta/hunt.night.amt`). The treasurer's phone keeps one "camp nights" charge per season in step with everyone's dates: each person owes the camp fund nights × fee.

## Legal shooting hours

Unit maps show today's legal light (½ hour before sunrise to ½ hour after sunset) and a countdown, at your location if you're in the unit, otherwise at base camp or the unit centre. The On the hunt page shows a bigger version. Times are in the state's time zone. This is the big game rule in every state the app covers (MN Stat. 97B.075; CPW, FWP and WGFD regulations). Check your regulations for local exceptions.

## Extending your trails

Tap one of your trails → **Extend**, choose the end to add to, tap along the road, then **Save extension**. The trail stays one line, so its blocks and route-finding keep working. Undo snap is cleared, because the line changed.

## Title screen and sign-in

The app opens on a title screen (charcoal, like the app icon) while it loads the map data and checks whether you're signed in. Signed in, or already chose guest: the logo and title fly into the page header and the page slides in. Not signed in: the logo moves up and a sign-in card slides up with **Create account**, **Sign in** (Google or email, with Forgot password) and **Continue as guest**. Guests keep everything on the phone and can sign in later from the home screen; signing out shows the sign-in screen again on the next launch. Invite links skip the sign-in card. Reloads within a session (switching hunts) skip the title screen. Respects Reduce Motion. Offline, a phone that was signed in before goes straight in.

## Settings

The gear beside the home title (or More → Settings inside a hunt or camp) opens Settings: display (Auto, Light, Dark, plus Dim and Red low-light modes), the home town for drive distances, offline map saving, new-activity bubbles on or off, when calendar reminders go off (1 day, 3 days or 1 week before), back up and restore, Add to Home Screen help and Share. "Share this app" is also in the footer of every page.

## Camp money

The Money tab is the camp's accounts for the chosen season: what you owe (or are owed) at the top, and for the treasurer how much the camp fund still has to collect. Season dues: the treasurer sets an amount per person and a due date once; with "Repeat every season" on, each new season gets its dues automatically. Everyone sees who has paid; members tap "I've paid" and the treasurer confirms, or the treasurer marks people paid. Below: items waiting for approval, who pays whom to settle up, the expense list, a folded "Add an expense" panel, "Record a payment", a CSV download and the treasurer setting.

## Ready for no service

More → Ready for no service (inside a hunt or camp) checks what's saved on this phone for that trip: the state's unit data, roads, trails and terrain around the camp's units (or a hunt's starred units), each unit's map tiles (imagery, topo, land ownership, terrain, cover), extra-detail offline areas, and whether the phone may clear saved maps. "Save everything" downloads only what's missing and asks the browser to keep it; "Update maps" re-downloads.

## Where the numbers come from

`tools/sources_def.py` lists the source, years covered and link for every measure, per state. `python3 tools/refresh.py` writes `docs/sources.json` (with the date each state's data file was last committed), and `python3 tools/refresh.py --check` lists datasets more than a season behind with the scripts that rebuild them. In the app, the statewide map legend shows the source and years for the chosen measure, and More → Where the numbers come from lists them all.

## Demo hunt, demo camp and tours

Home → "See how a hunt works" opens a demo Colorado elk hunt (partners Jake and Mike, units 12, 23 and 33 starred, application fees and a cabin deposit split three ways, a packing list, to-dos, board messages and a few waypoints in unit 12). Home → "See how a camp works" opens a demo deer camp (Minnesota DPA 241) that lives only on the phone: made-up campmates (Bob, Sam, Dad), season dues with some paid, expenses including one waiting for approval, a few board messages, to-dos and stand, camera, rub and blind pins around a base camp. A banner offers "Start your own camp" and "Remove the demo". The first time the app opens, a short home tour points at the account bar, hunts, camps, the demos, the ⋯ menu and Settings; the first time any hunt or camp opens, a five-step tour points at each tab. Settings → Show the tours again replays them. Inside a hunt, a unit page has "Back to state map" at the top.

## Route here (how the network is joined)

Left out of routes: interstates, and roads OpenStreetMap tags as private (`(private)` in the road note). US and state highways are walkable. OSM local roads all carry the note "public or private, check", so the check matches only the exact `(private)` tag.

Route-finding builds a walking network from the roads and trails around the start and finish (a padded box, at least about 1.4 miles beyond each) plus your own trails. Because the roads come from several sources (Forest Service MVUM, BLM, OpenStreetMap) that rarely share points, it joins: line ends within 15 m of another line (30 m for your trails), any end or trail point that lands part-way along a segment (the segment is split there), and every place two lines cross. If the start and finish are still on separate pieces, it bridges the gaps with off-trail links of up to 2 km (counted as off-trail and costed at a third of trail speed); only if that fails does it fall back to a straight line. Tested with your trails that end mid-road, stop 20 m short, or cross a road: all now route along them.

## Importing pins (onX, Gaia, Garmin)

The **Import pins** button next to the unit map reads a GPX or KML file and adds its waypoints as pins on the active hunt or camp (tracks, lines and shapes are skipped; duplicates by name and position are skipped). onX exports GPX from the Hunt app (My Content → Select → Export) and GPX or KML from the web map. The **i** button next to it shows these steps in the app.

## Field features (Nov 30, 2026)

- **Get ready for the trip** (Trip plan / Logistics page, also in Field tools): one download for the state data and terrain for your units, roads and trails around them (so routing works offline), map tiles for each unit, detailed maps around base camp, and weather forecasts; shows a checklist and a "Ready for offline" badge. Routing warns when it runs offline without the roads saved.
- **Back to truck**: truck button on the map goes to the Truck pin, else base camp, else the start of your track, in a big full-screen compass view (tap the navigation bar to switch). Recording keeps the screen on; iPhone pauses web apps when the screen locks.
- **Battery saver** (Field tools): GPS handled every 10 s or 15 m, no map redraw per compass tick, location shared at most once a minute, dimmer map.
- **Location sharing** is per hunt or camp, off by default, and turns itself off the day after the season ends (two weeks if the season isn't known). Field tools lists where everyone is, with Show and Go to.
- **Search** also finds partners' pins, partners' locations and base camp. Long-press the map for lat/long, UTM and USNG, with Copy coordinates.
- **Sources on the unit sheet**: each number is tagged with its dataset, years and the date the state's data was last rebuilt, linked to the agency page. Numbers we can't match confidently get no tag.
- **Message reactions** on hunt and camp boards (👍 ❤️ 😂 😮 🦌 🎯), stored on the message as `rx["<emoji #>|<user>"]`.
- **Pins are the hunt log**: pin types are grouped into Places (stand, blind, camera, food, water, camp, parking, gate, hazard) and Hunt log (deer/elk seen, buck/bull seen, rub or scrape, tracks, bedding, shot, animal down, field note). Hunt-log pins are dated, signed, carry an optional count and note (synced through the member doc), and are what Hunt log → Field log lists; "Log here" and "Log a sighting" drop one. Older `kind:'log'` entries still show.
- **Camp tiles** on the map page are rebuilt when shared trails, partners' pins, harvests or members arrive, and include season sightings with a link to the field log.
- **Board**: reply to a message (quoted above yours, tap to jump to it) and pin messages to a strip at the top.
- **Photos on pins**: a ~120 px thumbnail syncs with the pin; the full photo is stored like harvest photos and opens from the pin or the field log.
- **Hunt-log pin layer** (Layers → Hunt-log pins): show only hunt-log pins, filter by type and time (this season, 7 or 30 days, all seasons), heatmap of sign and sightings. Legend: "Your pins" plus a Pin symbols fold-out.
- **Season recap** (Hunt log → Stats → Season recap): harvests, sightings by week, sign, busiest stands and blinds, leaderboard; share as text or print / save as PDF.
- **Early access** badge next to the title on every page and the splash screen.
- **Opens instantly and offline**: the service worker serves the app page from the phone's copy (a new release installs a new worker and the page offers a reload), and keeps Firebase's versioned libraries, so shared hunts and camps open with no signal from Firestore's on-device cache. Writes are queued by Firestore; the app no longer waits on the network for them (`fsQ`), and a "No service" note shows in shared hunts and camps while offline.

## Admin dashboard and suggestion box (Nov 2026)

`#admin` is only for admins. It shows accounts and guests, active and new users, hunts and camps, storage against the plan limits, the people list (name, email, sign-in method, joined, last seen; never passwords), and suggestions. Anyone can send a suggestion from Home ("Suggest an improvement"). It lands in `suggestions/`, which only admins and the person who sent it can read. Admins can mark a suggestion done, reply (the sender sees the reply under their suggestion), or delete it.

The phone can't list Firebase accounts or measure storage, so the **Admin stats** GitHub Action (`.github/workflows/admin-stats.yml`, daily plus "Run workflow") runs `tools/admin/stats.mjs` with the Firebase Admin SDK. It writes `admin/stats` and `admin/history`, and syncs `admins/{uid}` from the emails in `ADMIN_EMAILS`. The job log only prints totals, because the repository is public. Setup:

1. Firebase console → Project settings → Service accounts → **Generate new private key**. In GitHub → Settings → Secrets and variables → Actions, add the whole JSON file as the secret `FIREBASE_SA`. Then delete the downloaded file.
2. Add the secret `ADMIN_EMAILS`: the sign-in emails of the admins, comma separated. Each admin must have signed in to the app with that email (Google or email) at least once.
3. Publish the rules above (they include `admins`, `admin` and `suggestions`). Then run the Admin stats workflow once.

Firestore size is an estimate made with Firebase's storage-size formula (documents plus single-field indexes). The limits shown are Spark's 1 GiB, GitHub Pages' 1 GB site and GitHub's recommended 1 GB for a Pages source repository.

## Season wrap-up (camps, Nov 2026)

A camp's season normally turns over on March 1 (`HYR`). Between October and February, an owner or co-owner sees "Wrap up YYYY and start YYYY+1" in the camp bar (it's under More at any time of year). The wrap-up:
- sets `meta/hunt.season`, so `CSEA = max(HYR, season)` is the camp's current season and older seasons are archived (read-only);
- records `roll {from, to, at, by, pins}` and a short summary in `arch[year]`;
- copies unfinished to-dos and camp calendar dates into the new season (dates move 52 weeks ahead, so they keep the same weekday) and confirms season dues (`meta/hunt.dues`).

Pins live in each person's member doc, so each app copies its own "only for this season" pins (place pins, not hunt-log pins) the next time it opens the camp. The copies carry `cf` (the id of the original), so this happens only once. Members and roles don't change. An owner can undo a wrap-up for 14 days, until the new season would have started anyway.

## Trail-camera import (Nov 2026)

Hunt log → Field log → "Import trail-camera photos", or "Import this camera’s photos" on a Trail camera pin. Up to 60 photos per batch. Each checked photo becomes a hunt-log pin (`seen` by default; the type and count can be changed per photo). The pin's id is the time the photo was taken, so the entry is dated by the camera. In camps, the photo's date also picks its season. The spot comes from the photo's EXIF GPS; without GPS, the photo goes on the chosen camera pin. EXIF is read in the browser (`exifRead`: DateTimeOriginal and GPS). Photos are stored at 800 px to save space.

### Guest cleanup and deleting hunts (Nov 2026)

Each daily run of the Admin stats job deletes every hunt or camp where **nobody has an account** and **nobody has been active for 7 days**. Activity counts any write (member doc, items) and any guest opening the app online (Auth refresh time). It also deletes those groups' guest logins, plus guest logins that aren't in any remaining group. Groups with any account holder are never deleted automatically. Safeguards:
- At most 50 groups are deleted per run.
- A run deletes nothing when at least 6 groups, and more than half of all groups, qualify. To allow one such run, set the repository variable `CLEANUP_FORCE=1`.
- The repository variable `CLEANUP_DAYS` changes the 7 days; set it to 0 to turn cleanup off.

A deleted group leaves `deleted/{code}` behind. When a member's app opens it, the app turns it into a personal plan on that phone (its pins and notes stay) and explains why. Guests with a shared hunt see the 7-day rule on the Home sign-in card.

Admins can tap a hunt or camp on the dashboard to see its size, what's in it and who's in it, and delete it (they confirm by typing its name). The Firestore rules let admins delete group documents.

## Backups, error reports, usage, privacy and account deletion (Nov 2026)

- **Backups.** Each run of the Admin stats job first saves every Firestore document and a short login list, *before* guest cleanup. The file is gzipped and encrypted with AES-256-GCM, using a key derived from the `BACKUP_KEY` secret with scrypt. It's kept for 30 days as a run artifact (`big-game-atlas-DATE.bga`). Without `BACKUP_KEY`, no backup is made, and the dashboard says so. `tools/admin/restore.mjs` lists what's in a backup, writes it out as JSON, or puts back one hunt or camp (`--group CODE`) or any path prefix (`--path`). Restoring a group also clears its `deleted/` note.
- **Error reports.** Uncaught errors and unhandled promise rejections go to `errors/` (at most 5 per session, and repeats are skipped). Each report holds the message, file:line, the stack with URLs cut down to file names and emails masked, the app version, the browser and OS, and the page. There's no user id. Admins see the reports grouped on the dashboard, and the job deletes reports older than 30 days.
- **Reads and writes.** The job reads Firestore's `document/read_ops_count`, `write_ops_count` and `delete_ops_count` from Cloud Monitoring (with `read_count` etc. as fallbacks). It totals them per Pacific-time day and compares them with Spark's daily limits of 50,000 reads, 20,000 writes and 20,000 deletes. This needs the **Monitoring Viewer** role on the service account.
- **Privacy page** at `#privacy`, linked from the footer.
- **Delete account** is on Home, in the account bar, once you're signed in. It needs a sign-in within the last few minutes; if there hasn't been one, Google sign-in opens again or it asks for the password. It then:
  - leaves every hunt and camp, deleting its member and claim docs;
  - deletes hunts and camps where it's the only member;
  - passes ownership to a co-owner, editor or the longest-standing member, and clears the treasurer field;
  - deletes the person's suggestions and `users/{uid}`, then the account itself.
- **Sign-in nudges.** Guests in a shared hunt get one prompt per hunt and per kind (shared hunt, first harvest, first photo), with at most one prompt a day.
- **Fonts** (Barlow, Barlow Condensed; SIL OFL) are served from `vendor/fonts/barlow` and precached by the service worker. Home renders before `data.json` arrives.
