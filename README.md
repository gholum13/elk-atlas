# Colorado Elk Unit Atlas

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
