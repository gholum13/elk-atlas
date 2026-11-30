import re, sys, json

HC = re.compile(r'^\s*(D[EFM]\d{3}[A-Z]\d[A-Z])\s*$')
TOK = re.compile(r'^(\d+|-)$')

def num(t):
    return 0 if t == '-' else int(t)

def parse(path):
    lines = open(path, encoding='utf-8', errors='ignore').read().split('\n')
    out = {}
    cur = None
    for ln in lines:
        m = HC.match(ln)
        if m:
            cur = m.group(1)
            out.setdefault(cur, {'rows': {}, 'tot': {}, 'drawn': None, 'list': None})
            continue
        if cur is None:
            continue
        d = out[cur]
        m = re.match(r'^\s*(\d+)\s+' + cur + r'\s+([ABC])\b', ln)
        if m:
            d['drawn'] = int(m.group(1)); d['list'] = m.group(2)
        m = re.search(r'Total Choice (\d)\s+([\d\s-]+?)\s+Total Choice \d\s+([\d\s-]+)$', ln)
        if m:
            pre = m.group(2).split(); post = m.group(3).split()
            d['tot'][int(m.group(1))] = (pre, post)
            continue
        toks = ln.split()
        if not toks or not all(TOK.match(t) for t in toks):
            continue
        # strip choice markers: try to find pp, 6 vals, pp, 6 vals
        for a in range(0, 2):
            for b in range(a + 7, a + 9):
                if b + 7 == len(toks) and toks[a] == toks[b] and toks[a] != '-':
                    if b == a + 8 and toks[a + 7] != '1':
                        continue
                    pp = int(toks[a])
                    pre = [num(t) for t in toks[a + 1:a + 7]]
                    post = [num(t) for t in toks[b + 1:b + 7]]
                    d['rows'][pp] = (pre, post)
                    break
            else:
                continue
            break
    return out

if __name__ == '__main__':
    res = parse(sys.argv[1])
    json.dump(res, open(sys.argv[2], 'w'))
    print(len(res))
