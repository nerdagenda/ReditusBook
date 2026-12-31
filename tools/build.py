#!/usr/bin/env python3
"""Rebuild chapters.js from book.md and mark the sentences that changed.
Usage: python3 tools/build.py /path/to/book.md [--merge]
  default : edit marks = sentences that differ from the chapters.js currently in the repo (one round)
  --merge : keep earlier marks too (use for a second fix in the same round)
  --clear : drop all marks
Brand-new chapters get no marks.
Also writes 'd' = sentences that differ from tools/first_drafts.json (first version of each chapter; spelling-only
changes ignored). A chapter missing from that file is added to it as its own first draft."""
import re, json, html, sys, difflib, os
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
src = open(sys.argv[1], encoding='utf-8').read()
merge = '--merge' in sys.argv; clear = '--clear' in sys.argv
def inline(t):
    t = html.escape(t, quote=False)
    return re.sub(r'\*([^*]+)\*', r'<em>\1</em>', t)
def split(h):  # mirrors split() in index.html
    t = h.replace('A.T.L.A.S.', 'A\x01T\x01L\x01A\x01S\x01')
    t = re.sub(r'\b(Mr|Mrs|Ms|Dr|St)\.', '\\1\x01', t)
    r = re.findall(r'[^.!?]*[.!?]+(?:</em>)?["\'\u201d\u2019)]*(?:\s+|$)|[^.!?]+$', t) or [t]
    return [x.replace('\x01', '.') for x in r]
def sents(paras):
    out = []
    for i, p in enumerate(paras):
        if p == '---': continue
        for j, s in enumerate(split(p)): out.append((i, j, s))
    return out
old = {}
try:
    txt = open(os.path.join(root, 'chapters.js'), encoding='utf-8').read()
    for c in json.loads(txt[txt.index('=') + 1:].strip().rstrip(';')): old[c['n']] = c
except Exception: pass
fpath = os.path.join(root, 'tools', 'first_drafts.json')
first = json.load(open(fpath, encoding='utf-8')) if os.path.exists(fpath) else {}
def norm(t):
    t = re.sub(r'<[^>]+>', '', t).strip()
    for a, b in (('our', 'or'), ('grey', 'gray'), ('Grey', 'Gray'), ('tre', 'ter'), ('ll', 'l'), ('ise', 'ice'), ('nce', 'nse')): t = t.replace(a, b)
    return t.replace('percent', 'per cent')
book = []
for part in re.split(r'^# ', src, flags=re.M)[1:]:
    head, _, body = part.partition('\n')
    m = re.match(r'Chapter (\d+): (.*)', head)
    epi = head.strip().startswith('Epilogue')
    n = int(m.group(1)) if m else (20 if epi else 0)
    title = m.group(2).strip() if m else head.strip()
    paras = []
    for blk in re.split(r'\n\s*\n', body.strip()):
        blk = blk.strip()
        if not blk or blk.startswith('## '): continue
        if re.fullmatch(r'[-*_ ]{3,}', blk): paras.append('---'); continue
        paras.append(inline(' '.join(blk.split('\n'))))
    marks = []
    if n in old and not clear:
        a, b = sents(old[n]['p']), sents(paras)
        sm = difflib.SequenceMatcher(None, [x[2] for x in a], [x[2] for x in b], autojunk=False)
        carried = {tuple(e) for e in old[n].get('e', [])} if merge else set()
        mapped = set()
        for tag, i1, i2, j1, j2 in sm.get_opcodes():
            if tag == 'equal':
                for k in range(i2 - i1):
                    if (a[i1 + k][0], a[i1 + k][1]) in carried: mapped.add((b[j1 + k][0], b[j1 + k][1]))
            else:
                for k in range(j1, j2): mapped.add((b[k][0], b[k][1]))
        marks = sorted(mapped)
    if str(n) not in first: first[str(n)] = paras
    a, b = sents(first[str(n)]), sents(paras)
    sm = difflib.SequenceMatcher(None, [norm(x[2]) for x in a], [norm(x[2]) for x in b], autojunk=False)
    d = [[b[k][0], b[k][1]] for tag, i1, i2, j1, j2 in sm.get_opcodes() if tag != 'equal' for k in range(j1, j2)]
    entry = {'n': n, 'title': title, 'p': paras, 'e': [list(x) for x in marks], 'd': d}
    if epi: entry['x'] = 1  # no 'Chapter N:' prefix in the reader
    book.append(entry)
open(os.path.join(root, 'chapters.js'), 'w', encoding='utf-8').write('var BOOK = ' + json.dumps(book, ensure_ascii=False) + ';\n')
json.dump(first, open(fpath, 'w', encoding='utf-8'), ensure_ascii=False)
print('since first draft:', [(c['n'], len(c['d']), len(sents(c['p']))) for c in book])
print([(c['n'], len(c['e'])) for c in book if c['e']] or 'no marked edits')
