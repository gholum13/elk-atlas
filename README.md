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

## Data sources
CPW draw recaps, harvest reports, population estimates, GMU boundaries, species activity mapping, managed properties and monthly wolf map; BLM Colorado surface management agency and GTLF routes; USFS motor vehicle use maps, trails, recreation sites and wilderness; USGS 3DEP elevation; NLCD 2021 land cover; NIFC fire perimeters; NRCS SNOTEL; Census TIGER roads; OSRM routing. Always confirm boundaries, access and regulations before hunting.
