# Notes for Claude

- The site is `docs/` (served by GitHub Pages from `main` /docs). `docs/index.html` is a single hand-edited file (HTML + CSS + JS).
- After ANY change in `docs/`, run `python3 tools/build.py` before committing. It also bumps the app version shown in the footer (patch number on any page or data change; `--minor`/`--major` for bigger releases; state in `tools/version.json`, which must be committed). It rewrites the `AV`/`AVS` asset-hash maps in `index.html` and regenerates `docs/sw.js` from `tools/sw.template.js`. Never edit `docs/sw.js` directly.
- Load data files through the `A('file')` helper so they carry their `?v=` hash; the service worker caches `?v=` URLs cache-first and drops stale ones on activate.
- Large images must be decoded in tiles (`imgData`): iOS Safari caps canvases at ~16.7M pixels.
- Test with a local server (`python3 -m http.server` in `docs/`) and headless Chrome; check mobile width (390 px) and offline (`context.set_offline(True)`).
- The owner is a nonresident hunter from Minneapolis planning 1st/2nd rifle in 2027; keep caveats honest (county roads, landlocked flags, OTC inference).
