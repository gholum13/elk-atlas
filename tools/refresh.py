#!/usr/bin/env python3
"""Keep the data honest.

  python3 tools/refresh.py            write docs/sources.json (sources, years, and the date each state's data was last rebuilt)
  python3 tools/refresh.py --check    list datasets that look out of date for the coming season, with the scripts that rebuild them

Agencies change their report formats most years, so rebuilding is: run the state's download script, then its build
script, look over the result, then run this and tools/build.py. The date shown in the app is the date the state's
data file was last committed, so it can't claim fresher data than it has."""
import json, subprocess, sys, datetime, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from sources_def import S, COMMON
ROOT = pathlib.Path(__file__).resolve().parent.parent
FILES = {'CO': 'docs/data.json', 'MT': 'docs/states/mt/data.json', 'WY': 'docs/states/wy/data.json', 'WD': 'docs/states/wd/data.json', 'ID': 'docs/states/id/data.json', 'MN': 'docs/states/mn/data.json', 'ND': 'docs/states/nd/data.json', 'IA': 'docs/states/ia/data.json', 'WI': 'docs/states/wi/data.json', 'SD': 'docs/states/sd/data.json'}
STEPS = {'CO': ['tools/cpw_hr.py', 'tools/gmu_hr.py', 'tools/ux.py'], 'MT': ['tools/mt_dl.py', 'tools/mt_build.py'],
         'WY': ['tools/wy_dl.py', 'tools/wy_build.py'], 'ID': ['ST=ID tools/wy_dl.py', 'ST=ID tools/wy_tiles_dl.py', 'ST=ID tools/wy_build.py'], 'WD': ['tools/wy_dl.py', 'SP=deer tools/wy_build.py land gmu terr msp codes ux'], 'MN': ['tools/mn_dl.py', 'tools/mn_deer.py', 'tools/mn_build.py'], 'ND': ['tools/nd_deer.py', 'ST=ND tools/deer_dl.py', 'ST=ND tools/deer_build.py'], 'IA': ['tools/ia_deer.py', 'ST=IA tools/deer_dl.py', 'ST=IA tools/deer_build.py'], 'WI': ['tools/wi_deer.py', 'ST=WI tools/deer_dl.py', 'ST=WI tools/deer_build.py'], 'SD': ['tools/sd_deer.py', 'tools/sd_units.py', 'ST=SD tools/deer_dl.py', 'ST=SD tools/deer_build.py']}
def built(st):
    try: return subprocess.check_output(['git', 'log', '-1', '--format=%cs', '--', FILES[st]], cwd=ROOT, text=True).strip() or None
    except Exception: return None
def main():
    out = {}
    for st, rows in S.items():
        out[st] = {'built': built(st), 'rows': [{'k': k, 'name': n, 'src': s, 'yr': y, 'url': u} for (k, n, s, y, u) in rows + COMMON]}
    if '--check' in sys.argv:
        today = datetime.date.today(); season = today.year + (1 if today.month >= 7 else 0)
        for st, d in out.items():
            import re
            yrs = lambda r: [int(x) for x in re.findall(r'\d{4}', r['yr'])]
            stale = [r for r in d['rows'] if yrs(r) and max(yrs(r)) < season - 2 and r['name'] != 'Aerial imagery']
            print(f"{st}: data rebuilt {d['built']}; {len(stale)} dataset(s) older than the {season - 2} season")
            for r in stale: print(f"   - {r['name']}: {r['src']} ({r['yr']})")
            if stale: print('   rebuild with: ' + ' → '.join('python3 ' + x for x in STEPS[st]) + ' → python3 tools/refresh.py → python3 tools/build.py')
        return
    (ROOT / 'docs' / 'sources.json').write_text(json.dumps(out, ensure_ascii=False, separators=(',', ':')))
    print('wrote docs/sources.json for', ', '.join(f"{k} (built {v['built']})" for k, v in out.items()))
main()
