#!/usr/bin/env python3
"""Alaska caribou and moose hunts from ADF&G's own documents (text from pdftotext -layout):
  regs/draw2728.txt   2027-2028 Drawing Permit Hunt Supplement: each drawing hunt (number, permits, season, who may apply,
                      area) and the results of the 2026 drawing (applications, permits, odds)
  regs/gmuNN.txt      2026-2027 Hunting Regulations, one file per unit: the R/B/N (residents / both / nonresidents) rows
                      with their hunt numbers (HT = harvest ticket, R.. = registration, D../Y.. = drawing, T.. = Tier II)
  harv/{caribou,moose}YYYY.csv   ADF&G Harvest Lookup: one row per hunter report (hunt, hunted, killed, unit)
Writes /home/claude/data/ak/hunts.json. The regulation tables are laid out for print; reading who each row is open to is a
best effort, so every row keeps a 'sure' flag and the app tells hunters to confirm in the booklet."""
import csv, collections, json, re, os
D = '/home/claude/data/ak/'
SP = {'C': 'caribou', 'M': 'moose'}
MON = r'(?:Jan|Feb|Mar|Apr|May|June?|July?|Aug|Sept?|Oct|Nov|Dec)\.?'
SEAS = re.compile(MON + r'\s*\d{1,2}\s*[-–]\s*' + MON + r'\s*\d{1,2}')
SUBS = [f['properties']['UnitSub'] for f in json.load(open(D + 'gmu.geojson'))['features']]
def units_in(txt):
    """'7 & 14C, head of' -> ['07Z'... ]: unit tokens to subunit codes ('13' -> all of 13A-13E)"""
    out = []
    for n, l in re.findall(r'\b(\d{1,2})([A-F])?\b', txt):
        n = int(n)
        if not 1 <= n <= 26: continue
        if l: c = f'{n:02d}{l}'; out += [c] if c in SUBS else []
        else: out += [s for s in SUBS if int(s[:2]) == n]
    return sorted(set(out))

# ------------------------------------------------------------ drawing supplement
def draws():
    L = open(D + 'regs/draw2728.txt').read().split('\n')
    t = '\n'.join(L); k = t.find('The table below lists results of the 2026 drawing')
    odds = {h: (int(a), int(p), o) for h, a, p, o in re.findall(r'\b([DY][A-Z]\d{3})\**\s+(\d+)\s+(\d+)\s+(<?\d+)\b', t[k:])}
    secs = {'C': (636, 706), 'M': (942, 3876)}
    hunts = {}
    for sp, (a, b) in secs.items():
        for i in range(a, b):
            ln = L[i]
            for m in re.finditer(r'\b([DY]' + sp + r'\d{3})\b', ln):
                if m.start() > 70: continue                      # numbers quoted in the notes column
                h = m.group(1)
                if h in hunts: continue
                rest = ln[m.end():m.end() + 40]
                pm = re.match(r'\s*(up to\s+)?(\d+)', rest); permits = (('up to ' if pm.group(1) else '') + pm.group(2)) if pm else None
                seas = None
                for j in (i, i + 1, i - 1, i + 2, i - 2, i + 3, i - 3, i - 4):
                    q = SEAS.search(L[j][m.start():m.start() + 90]) if a <= j < b else None
                    if q: seas = re.sub(r'\s+', ' ', q.group(0)); break
                # the area block: from the line where the unit/area name starts (a digit in the first column) to the next one
                top = i
                while top > a and not re.match(r'^\d', L[top][:3].strip() or 'x'): top -= 1
                bot = i + 1
                while bot < b and not re.match(r'^\d', L[bot][:3].strip() or 'x'): bot += 1
                LAB = r'(Nonresidents?\s*(?:Guided|Nonguided)?\s*Only|Nonguided Only|Guided Only|Nonresidents|Residents Only|Youth Hunters Only)'
                labs = [(abs(j - i), j, re.search(LAB, L[j][:45]).group(1)) for j in range(top, bot) if re.search(LAB, L[j][:45])]
                who = 'B'
                if labs:
                    lab = min(labs)[2]
                    who = 'Y' if 'Youth' in lab else 'R' if lab.startswith('Residents') else 'N'
                if h.startswith('Y'): who = 'Y'
                area = [re.sub(LAB, '', L[j][:26]).strip() for j in range(top, i + 1)]
                atxt = re.sub(r'\s+', ' ', ' '.join(x for x in area if x)).strip(' ,')
                lead = re.match(r'^[\d\sA-F,&]+(?:and\s+[\dA-F]+)?', atxt)
                hunts[h] = {'sp': sp, 'hunt': h, 'kind': 'D', 'who': who, 'permits': permits, 'season': seas, 'area': atxt, 'units': units_in(lead.group(0) if lead else atxt), 'odds2026': odds.get(h)}
    return hunts

# ------------------------------------------------------------ unit regulation tables
def regs():
    out = []
    for n in range(1, 27):
        L = open(D + f'regs/gmu{n:02d}.txt').read().split('\n')
        for sp, name in (('C', 'Caribou'), ('M', 'Moose')):
            st = [i for i, l in enumerate(L) if re.match(r'^\s{0,4}' + name + r'\b', l)]
            if not st: continue
            i0 = st[0]; i1 = len(L)
            for i in range(i0 + 1, len(L)):
                if re.match(r'^\s{0,4}(Bison|Black bear|Brown|Caribou|Deer|Elk|Goat|Moose|Muskox|Sheep|Wolf|Wolverine|Furbearer|Small game|Trapping)\b', L[i]) and i > i0 + 1 and not L[i].strip().startswith(name): i1 = i; break
            rows = L[i0:i1]
            anchors = [(k, m.group(1)) for k, l in enumerate(rows) for m in [re.match(r'^\s{0,4}([RBN])(?:\s|$)', l)] if m]
            subl = [(k, units_in(re.sub(r'\s+', ' ', l[3:18]))) for k, l in enumerate(rows) if re.search(r'\b\d{1,2}[A-F]?\b', l[3:18])]
            for k, l in enumerate(rows):
                if 'no open season' in l:
                    a = min(anchors, key=lambda x: abs(x[0] - k), default=None)
                    s = min(subl, key=lambda x: abs(x[0] - k), default=None)
                    out.append({'unit': n, 'sp': sp, 'hunt': None, 'who': a[1] if a else '?', 'subs': s[1] if s else [], 'closed': True, 'sure': bool(a and abs(a[0] - k) == 0)})
                for m in re.finditer(r'(?<![A-Z])(HT|[DRTCYA][CM]\d{3})(?![0-9])', l):
                    if m.start() < 90: continue                     # hunt numbers sit in the permit column on the right
                    h = m.group(1)
                    d = sorted(anchors, key=lambda x: abs(x[0] - k))
                    s = min(subl, key=lambda x: abs(x[0] - k), default=None)
                    def season_at(j0):
                        for j in (j0, j0 - 1, j0 + 1):
                            if 0 <= j < len(rows):
                                q = SEAS.search(rows[j][max(0, m.start() - 10):])
                                if q: return re.sub(r'\s+', ' ', q.group(0))
                        return None
                    near = [x for x in d if abs(x[0] - k) <= 2]
                    # one hunt number shared by an R row and an N row (each with its own season on its own line)
                    if len({x[1] for x in near}) > 1 and all(SEAS.search(rows[x[0]][m.start() - 10:]) for x in near):
                        for x in near:
                            out.append({'unit': n, 'sp': sp, 'hunt': h, 'who': x[1], 'tie': '', 'subs': s[1] if s else [], 'season': season_at(x[0]), 'sure': True})
                        continue
                    a = d[0] if d else None
                    tie = len(d) > 1 and abs(d[1][0] - k) == abs(d[0][0] - k) and d[1][1] != d[0][1]
                    out.append({'unit': n, 'sp': sp, 'hunt': h, 'who': a[1] if a else '?', 'tie': ''.join(sorted({d[0][1], d[1][1]})) if tie else '',
                                'subs': s[1] if s else [], 'season': season_at(k), 'sure': bool(a and abs(a[0] - k) <= 1 and not tie)})
    return out

# ------------------------------------------------------------ harvest reports
def harvest():
    H = collections.defaultdict(lambda: [0, 0])                     # (sp, year, unit, hunt) -> hunted, killed
    for sp, nm in SP.items():
        for y in range(2021, 2026):
            fn = D + f'harv/{nm}{y}.csv'
            if not os.path.exists(fn): continue
            for r in csv.DictReader(open(fn)):
                if r['hunted'] != 'Y' or not r['gmu']: continue
                k = (sp, y, r['gmu'], r['hunt']); H[k][0] += 1; H[k][1] += r['killed'] == 'Y'
    return H

if __name__ == '__main__':
    dr = draws(); rg = regs(); H = harvest()
    # check the table reader against the supplement, which says plainly who each drawing hunt is for
    agree = tot = 0
    for r in rg:
        h = dr.get(r['hunt'] or '')
        if h and h['who'] in 'RN' and r['sure']:
            tot += 1; agree += (r['who'] == h['who']) or (r['who'] == 'B')
    print('drawing hunts', collections.Counter(h['sp'] + h['who'] for h in dr.values()), 'with 2026 odds', sum(1 for h in dr.values() if h['odds2026']))
    print('reg rows', len(rg), 'sure', sum(r['sure'] for r in rg), f'check vs supplement {agree}/{tot}')
    json.dump({'draws': dr, 'regs': rg, 'harv': [[*k, *v] for k, v in H.items()]}, open(D + 'hunts.json', 'w'))
