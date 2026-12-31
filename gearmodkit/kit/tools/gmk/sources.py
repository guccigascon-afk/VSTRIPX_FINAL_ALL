"""gmk.sources — sources init/add/check/plan/log/grep/fetch/attach/audit. Tách từ gmk.py (0.13.8, Bước 2 / 1B); logic giữ nguyên."""
import hashlib, os, re, shlex, shutil, subprocess, sys
from gmk.core import KIT, drawing_err, find_ledger, gate_cfg, load_manifest, page_ok, sha

def _read_text(path, errors='strict'):
    with open(path, encoding='utf8', errors=errors) as fh:
        return fh.read()


def _write_text(path, data, newline=None):
    with open(path, 'w', encoding='utf8', newline=newline) as fh:
        return fh.write(data)


def _sources_audit(root, dec=None, batroc_strict=None):
    """-> (n_rows, [problems]) for sources/search_log.tsv (K-A.1); used by `sources audit` and `check`."""
    classes = ('repo', 'project', 'designer-forum', 'build-thread', 'bench', 'patent', 'datasheet', 'web')
    lp = os.path.join(root, 'sources', 'search_log.tsv'); bad = []; seen = set(); n = 0; blocked = {}; found_count = 0; rows = []
    if not os.path.isfile(lp): bad.append('sources/search_log.tsv missing')
    else:
        try: log_txt = _read_text(lp)
        except (UnicodeDecodeError, OSError) as e: return 0, [f'sources/search_log.tsv not readable UTF-8 text ({type(e).__name__}); re-save it as UTF-8 TSV']
        for ln, l in enumerate(log_txt.splitlines(), 1):
            if not l.strip() or l.lstrip().startswith('#'): continue
            c = (l.split('\t') + [''] * 9)[:9]; sid, cls, q, act, dt, ev, h, res, note = [x.strip() for x in c]; n += 1; t = f'row {ln} ({sid})'
            row_rec = dict(ln=ln, sid=sid, cls=cls, q=q, act=act, dt=dt, ev=ev, h=h, res=res, note=note, body='')
            rows.append(row_rec)
            if cls not in classes: bad.append(f'{t}: unknown class {cls!r}')
            elif act == 'OPENED':
                seen.add(cls)   # a SNIPPET_ONLY row does not cover a class (L50)
                if res == 'FOUND': found_count += 1
            elif act == 'BLOCKED':                # 0.16.26: a site that refuses everyone must not stop a release: two different pages refused to `sources fetch` itself cover the class
                fp = os.path.join(root, ev.replace('\\', '/'))
                if 'tool=kit-fetch' in note and os.path.isfile(fp) and len(h) >= 12 and sha(fp).startswith(h.lower()):
                    ev_txt = _read_text(fp, errors='replace')
                    ev_hd = '\n'.join(_src_split(ev_txt)[0])
                    if 'status=BLOCKED' in ev_hd and 'status=NO_TEXT' not in ev_hd and 'all attempts failed:' in ev_txt:
                        blocked.setdefault(cls, set()).add(q)
            if act not in ('OPENED', 'SNIPPET_ONLY', 'BLOCKED', 'NONE'): bad.append(f'{t}: unknown action {act!r}')
            if res not in ('FOUND', 'NOT_FOUND') and not (act in ('BLOCKED', 'SNIPPET_ONLY', 'NONE') and res == '-'): bad.append(f'{t}: unknown result {res!r}')
            if res in ('FOUND', 'NOT_FOUND') and act != 'OPENED': bad.append(f'{t}: result={res} but action={act} (only OPENED may conclude)')
            if act == 'OPENED':
                fp = os.path.join(root, ev.replace('\\', '/'))
                if not ev or not os.path.isfile(fp) or os.path.getsize(fp) == 0: bad.append(f'{t}: OPENED but evidence_file missing/empty: {ev}'); continue
                if len(h) < 12 or not sha(fp).startswith(h.lower()): bad.append(f'{t}: evidence sha mismatch')
                with open(fp, encoding='utf8', errors='replace') as _fh_ev: full = _fh_ev.read()
                body = full.lower(); row_rec['body'] = full
                bad += _src_strength(root, sid, cls, q, res, note, fp, ln, dec)
                toks = [w for w in re.findall(r'[a-z0-9]{4,}', q.lower()) if w not in ('http', 'https', 'www')]
                if toks and not any(w in body for w in toks): bad.append(f'{t}: evidence contains none of the query tokens {toks[:4]}')
                if cls == 'repo' and not re.search(r'^\$ grep', body, re.M): bad.append(f'{t}: class=repo evidence has no "$ grep" line')
                mp_ = re.search(r'plan=(P[0-9A-F]+)', note); mk_ = re.search(r'kw=(\S+)', note)
                if mp_ and res == 'FOUND':
                    kws_ = mk_.group(1).split(',') if mk_ else next((r['kws'] for r in _src_plan(root)[2] if r['id'] == mp_.group(1)), [])   # stored at log time; live plan only for rows logged without kw=
                    if kws_ and not _kw_hits(kws_, full): bad.append(f'{t}: evidence holds none of the gap keywords of {mp_.group(1)} {kws_[:6]}')
    for c_ in classes:
        if c_ == 'project' or len(blocked.get(c_, ())) >= 2: continue      # `project` = a claude.ai Project's own files: most people have none
        if c_ not in seen: bad.append(f'class {c_}: no row in search_log.tsv (open a page, or let `sources fetch` be refused by 2 different ones)')
    ext_classes = [c_ for c_ in classes if c_ not in ('project', 'repo')]
    if blocked and all(c_ not in seen and len(blocked.get(c_, ())) >= 2 for c_ in ext_classes):
        bad.append('all external source classes are BLOCKED (0 external pages opened across search_log.tsv): release cannot PASS without opening at least one external source')
    lg = _ledger_read(root)
    if lg is not None: bad += lg[1]
    if batroc_strict is None:
        batroc_strict = (os.environ.get('GMK_BATROC_STRICT') or '').strip().lower() in ('1', 'true', 'yes', 'on')
    bad += _batroc_gates(rows, root=root, strict=bool(batroc_strict))
    return n, bad


_DEALER_HOSTS = ('sweetwater.com', 'thomann.de', 'thomannmusic.com', 'reverb.com', 'vintageking.com', 'amazon.com', 'ebay.com', 'guitarcenter.com', 'musiciansfriend.com', 'bhphotovideo.com')
_PRIMARY_CLASSES = frozenset(('datasheet', 'bench', 'patent'))


def _batroc_host(q):
    m = re.match(r'^https?://([^/]+)', (q or '').strip(), re.I)
    return m.group(1).lower().removeprefix('www.') if m else ''


def _batroc_gates(rows, root=None, strict=False):
    """BATROC-GMK 4-gate audit over collected search_log rows.
    When strict=False (default in _sources_audit), returns [] so existing projects stay compatible;
    when strict=True, returns all gate failure messages."""
    findings = []
    if not rows:
        return findings if strict else []

    opened = [r for r in rows if r.get('act') == 'OPENED']
    found = [r for r in opened if r.get('res') == 'FOUND']
    blocked = [r for r in rows if r.get('act') == 'BLOCKED']

    # 1. GATE_NO_FLAT_SURRENDER: all OPENED rows NOT_FOUND across fewer than 3 distinct source classes
    opened_classes = {r.get('cls') for r in opened if r.get('cls')}
    if opened and not found and len(opened_classes) < 3:
        findings.append(f'GATE_NO_FLAT_SURRENDER: 0 FOUND across only {len(opened_classes)} opened class(es) {sorted(opened_classes)} (need >=3 classes before concluding NOT_FOUND)')

    # 2. GATE_DEALER_BLURB_SKEPTICISM: FOUND relies on dealer/retailer host without primary class corroboration
    has_primary = any(r.get('cls') in _PRIMARY_CLASSES for r in found)
    for r in found:
        host = _batroc_host(r.get('q', ''))
        if any(host == d or host.endswith('.' + d) for d in _DEALER_HOSTS) and not has_primary:
            findings.append(f'GATE_DEALER_BLURB_SKEPTICISM: row {r.get("ln")} ({r.get("sid")}) FOUND on retailer host {host!r} without primary datasheet/bench/patent corroboration')

    # 3. GATE_LINEAGE_INDEPENDENCE: 2+ FOUND rows collapse to a single host
    found_hosts = [_batroc_host(r.get('q', '')) for r in found if _batroc_host(r.get('q', ''))]
    if len(found_hosts) >= 2 and len(set(found_hosts)) == 1:
        findings.append(f'GATE_LINEAGE_INDEPENDENCE: {len(found_hosts)} FOUND rows all originate from single host {found_hosts[0]!r} (need independent lineage)')

    # 4. GATE_CONNECTOR_FALLBACK: BLOCKED row(s) with no fallback capture (browser / archive / other OPENED in same class)
    for r in blocked:
        cls = r.get('cls')
        q = r.get('q', '')
        has_fallback = any(
            o.get('cls') == cls and (
                'tool=browser' in (o.get('note') or '')
                or 'web.archive.org' in (o.get('q') or '').lower()
                or o.get('q') != q
            )
            for o in opened
        )
        if not has_fallback:
            findings.append(f'GATE_CONNECTOR_FALLBACK: row {r.get("ln")} ({r.get("sid")}) [{cls}] BLOCKED with no browser/archive/alternate fallback')

    return findings if strict else []

def src_cover(root, dec=None):
    """-> (rows, what is wrong with the evidence, '' or the classes --release still needs). S0, S1 and a plain `check` stop on wrong evidence only, whether the log is empty or started."""
    n, bad = _sources_audit(root, dec); miss = [b.split()[1][:-1] for b in bad if re.match(r'class [\w-]+: no row', b)]
    return n, [b for b in bad if not re.match(r'class [\w-]+: no row|sources/search_log\.tsv missing$', b)], f'--release still needs {len(miss)} of the 7 source classes: {", ".join(miss)} (`gmk.py sources plan` lists what to open)' if miss else ''

# ---- L50: the kit, not the agent, owns the page capture. A conclusion needs tool=kit-fetch | browser | kit-grep | project_search; WebFetch/WebSearch/manual text is weak ----
_STRONG_TOOLS = ('kit-fetch', 'browser', 'kit-grep', 'project_search')
_IMG_CLASSES = ('designer-forum', 'build-thread', 'bench')

def _src_accept(root, sid, dec=None):
    dp = dec or find_ledger(root, None)[0]           # 0.15.3: the Gate's ledger (DECISIONS_X.md, docs/), not only root/DECISIONS.md
    if not dp or not os.path.isfile(dp): return False
    from gmk.gate.approvals import strip_fences       # lazy: gate imports sources (0.16.32: one fence rule for check and sources; an unclosed fence hides the rest = fail closed)
    for l in strip_fences(_read_text(dp, errors='replace')).splitlines():   # 0.16.2: a fenced ACCEPT_SRC is not a decision (check ignores fences too)
        m = re.match(r'^\s*[-*]?\s*ACCEPT_SRC\s+((?:S\d+\s*,\s*)*S\d+)\s*[:—-]\s*\S.{14,}$', l)
        if m and sid in re.findall(r'S\d+', m.group(1)): return True
    return False

def _kw_hits(kws, text):
    """keywords on the page. VTB9045 is also `VTB-9045` and `VTB 9045`; two letters or fewer before a space only in capitals (`to 220 V` is no TO220)."""
    low = text.lower(); out = []
    for k in kws:
        run = re.findall(r'[a-z]+|\d+', k.lower())
        near = re.finditer(r'(?<![A-Za-z0-9])' + r'[\s‐‑–-]?'.join(run) + r'(?![A-Za-z0-9])', text, re.I) if len(run) > 1 else ()
        if k.lower() in low or any(len(run[0]) > 2 or not re.search(r'\s', m.group()) or m.group().isupper() for m in near): out.append(k)
    return out

def _src_split(text):
    """kit evidence file -> (header dict-ish lines, body after '# ---')."""
    if '\n# ---\n' not in text: return text.splitlines(), None
    h, b = text.split('\n# ---\n', 1); return h.splitlines(), b

def _src_strength(root, sid, cls, q, res, note, fp, ln, dec=None):
    """problems for one OPENED row about HOW the evidence was captured (L50)."""
    bad = []; t = f'row {ln} ({sid})'
    m = re.search(r'tool=([\w-]+)', note); tool = m.group(1).lower() if m else {'repo': 'kit-grep', 'project': 'project_search'}.get(cls, '')   # untagged legacy repo/project rows: the "$ grep" check below / the tool itself is the capture
    if tool not in _STRONG_TOOLS:
        if not _src_accept(root, sid, dec): bad.append(f'{t}: tool={tool or "?"} is condensed/snippet/pasted text, not a capture -> redo with `sources fetch` or `sources attach` (or a DECISIONS line `ACCEPT_SRC {sid}: <reason >=15 chars>`)')
        return bad
    if tool not in ('kit-fetch', 'browser'): return bad
    raw = _read_text(fp, errors='replace'); hd, body = _src_split(raw)
    if body is None: return bad + [f'{t}: tool={tool} but evidence has no kit header / "# ---" separator']
    hh = {k: v for k, v in re.findall(r'^# (\w+): ?(.*)$', '\n'.join(hd), re.M)}
    mb = re.search(r'body_sha=([0-9a-f]{64})', raw)
    if not mb or hashlib.sha256(body.encode('utf8')).hexdigest() != mb.group(1): bad.append(f'{t}: body_sha mismatch (evidence edited after capture)')
    lg = _ledger_read(root)
    if lg is None and not _src_accept(root, sid, dec): bad.append(f'{t}: tool={tool} but there is no sources/fetch_ledger.tsv, which the kit writes at every capture: nothing shows this page was fetched -> capture it again with `sources fetch`/`attach` (or a DECISIONS line `ACCEPT_SRC {sid}: <reason >=15 chars>`)')
    if lg is not None:   # G1: the ledger line written at capture time, not the file's own header, decides
        ents, _ = lg; mine = [e for e in ents if e[0] == sid and e[1] == q]; pre = {x for e in ents if e[0] == '#pre' for x in e[1].split(',')}
        if not mine and sid in pre and _src_accept(root, sid, dec): pass       # captured before the ledger existed: a person vouches for it, one real capture beside it does not
        elif not mine: bad.append(f'{t}: no fetch_ledger.tsv entry for this capture (ledger line deleted, or captured outside the kit) -> re-capture with `sources fetch`/`attach`')
        elif mine and hashlib.sha256(body.encode('utf8')).hexdigest() != mine[-1][2]: bad.append(f'{t}: body differs from the sha recorded in fetch_ledger.tsv at capture time (evidence edited, header body_sha recomputed)')
    if res == 'NOT_FOUND' and len(body) < 4000:
        qt0 = re.sub(r'\s+', ' ', hh.get('quote', '')).strip().lower()
        if tool != 'browser' or len(body) < 800 or len(qt0) < 20 or qt0 not in re.sub(r'\s+', ' ', body).lower(): bad.append(f'{t}: NOT_FOUND from a {len(body)}-char page (<4000: only a browser capture >=800 chars with a verbatim quote may conclude)')
    if res == 'FOUND':
        qt = re.sub(r'\s+', ' ', hh.get('quote', '')).strip().lower()
        if len(qt) < 20 or qt not in re.sub(r'\s+', ' ', body).lower(): bad.append(f'{t}: FOUND without a verbatim >=20-char quote present in the captured page')
    if tool == 'kit-fetch' and cls in _IMG_CLASSES and res in ('FOUND', 'NOT_FOUND'):
        mi = re.search(r'img_content=(\d+)', raw)
        nsaved = len(re.findall(r'^# img: ', raw, re.M))
        if mi and int(mi.group(1)) > 0 and nsaved < min(int(mi.group(1)), 12) and not _src_accept(root, sid, dec):
            lp = os.path.join(root, 'sources', 'search_log.tsv'); paired = False
            for l in _read_text(lp).splitlines():
                c = (l.split('\t') + [''] * 9)[:9]
                if c[2].strip() == q + '#browser' and 'tool=browser' in c[8] and c[3].strip() == 'OPENED':
                    e = os.path.join(root, c[5].strip().replace('\\', '/'))
                    if os.path.isfile(e) and '# shot:' in _read_text(e, errors='replace'): paired = True
            if not paired: bad.append(f'{t}: page has {mi.group(1)} content image(s) (data may live in images) and only {nsaved} saved by the kit: `sources fetch` must download them, or `sources attach {cls} {q} --shot`')
    return bad

# ---- K-A.9 `sources plan|log|grep`: search plan generated from the Gap tables + repo leads (exhaust the internet, class by class) ----
_SRC_CLASSES = ('repo', 'project', 'designer-forum', 'build-thread', 'bench', 'patent', 'datasheet', 'web')
_ID_RE = re.compile(r'\b(?=[A-Za-z0-9]*\d)[A-Za-z][A-Za-z0-9]+\b|\b[A-Z]{3,}\b')
_ID_STOP = {'PASS', 'FAIL', 'UNVERIFIED', 'PROXY', 'VERIFIED', 'NOT', 'AVAILABLE', 'PLACEHOLDER', 'TODO', 'DECISIONS', 'VAC', 'DMM', 'XLR', 'THE', 'AND', 'NOTE', 'GAP', 'DSP', 'CSV', 'TSV', 'MAIN', 'JPK', 'DCR', 'THD', 'SAT', 'FIT', 'ALT'}

def _id_tokens(text, gear=''):
    g = {w.upper() for w in re.findall(r'[A-Za-z0-9]+', gear)}
    return [w for w in dict.fromkeys(x.upper() for x in _ID_RE.findall(text)) if w not in _ID_STOP and w not in g]

def _gap_items(root):
    """-> (gear, [dict(name, text, toks)]) from DECISIONS.md '## Gap*' tables + sync_map rows UNVERIFIED/PROXY/PLACEHOLDER."""
    dp = find_ledger(root, None)[0]; gear = ''; items = []
    if dp and os.path.isfile(dp):
        sec = ''
        for l in _read_text(dp, errors='replace').splitlines():
            if l.startswith('# ') and not gear:
                raw_t = l[2:].strip()
                if '→' in raw_t:
                    rhs = re.split(r'\s[(|—-]', raw_t.split('→', 1)[1].strip())[0].strip()
                    if rhs and '<' not in rhs: gear = rhs
                if not gear:
                    g = re.split(r'\s[(|→—-]', raw_t)[0].strip()
                    gear = '' if '<' in g else g
            if l.startswith('## '): sec = l[3:].strip(); continue
            if re.match(r'Gap', sec) and l.startswith('|'):
                cells = [c.strip() for c in l.strip().strip('|').split('|')]
                if not cells or re.fullmatch(r'[-: |]+', l.strip()) or cells[0] in ('Gap', 'Khối của đích') or '<' in cells[0]: continue
                items.append(dict(name=cells[0], text=' '.join(cells)))
    mp = os.path.join(root, 'sync_map.tsv')
    if os.path.isfile(mp):
        for l in _read_text(mp, errors='replace').splitlines():
            c = l.split('\t')
            if len(c) >= 4 and not l.lstrip().startswith('#') and c[3].strip() in ('UNVERIFIED', 'PROXY', 'PLACEHOLDER'):
                items.append(dict(name=c[0].strip(), text=c[0].replace('_', ' ') + ' ' + c[2]))
    if not gear: gear = os.path.basename(os.path.abspath(root))
    for it in items: it['toks'] = _id_tokens(it['text'], gear)
    return gear, items

# links around the text of a saved page: account, share, search, sponsor, front page
_JUNK_RX = re.compile(r'^https?://[^/]+/?(?:index\.\w+)?$|/(?:log-?(?:in|out)|sign-?(?:in|up)|register|account|members?|search|share(?:r|\.php)?|intent|misc|help|cdn-cgi|reply|advertis\w*|privacy|terms|contact)(?:[/?.]|$)|[?&](?:utm_\w+|from|ref|aff\w*)=', re.I)

def _src_leads(root):
    """Topic / URL leads already named in the Project's own text (docs, DECISIONS, sources notes) -> [dict(url, ctx, file)]."""
    skip = {'.git', 'ev', 'node_modules', 'build', '__pycache__', 'netlist', 'spice', 'source', 'dsp', 'results', 'libs'}
    files = []
    for dp, dns, fns in os.walk(root):
        dns[:] = [d for d in dns if d not in skip]
        for f in fns:
            if f.lower().endswith(('.md', '.txt', '.tsv')) and f not in ('search_plan.tsv', 'search_log.tsv', 'fetch_ledger.tsv', 'manifest.tsv') and os.path.getsize(os.path.join(dp, f)) < 2_000_000: files.append(os.path.join(dp, f))
    base_re = re.compile(r'(https?://[^\s)\]>"\'`]*?/index\.php)(?=[?\s)\]>"\'`.,;]|$)')
    texts = {f: _read_text(f, errors='replace') for f in sorted(files)}
    bases = [m for t in texts.values() for m in base_re.findall(t)]
    gbase = max(set(bases), key=bases.count) if bases else ''
    leads = []; seen = set()
    for f, t in texts.items():
        page = os.path.relpath(f, root).replace('\\', '/').startswith('sources/'); ads = set(re.findall(r'!\[[^\]]*\]\([^)]*\)\]\((https?://[^\s)]+)', t)) if page else ()
        fb = (base_re.findall(t) or [gbase])[0]; head = ''; sect = {}; cur = ''
        for l in t.splitlines():   # section body = context of every topic/URL named inside it
            if l.startswith('#'): cur = l
            sect[cur] = (sect.get(cur, '') + ' ' + l)[:1500]
        for l in t.splitlines():
            if l.startswith('#'): head = l
            for m in re.finditer(r'topics?\s*[=#]?\s*(\d{1,7}(?:\s*[,/&]\s*\d{1,7})*)', l, re.I):
                for n in re.findall(r'\d+', m.group(1)):
                    if not fb: continue
                    u = f'{fb}?topic={n}.0'
                    if u in seen:   # same page cited elsewhere: pool what every file says about it
                        d_ = next(x for x in leads if x['url'] == u); d_['ctx'] += ' ' + sect.get(head, '') + ' ' + l; d_['own'] += ' ' + l + ' ' + sect.get(head, '')[:400]; continue
                    seen.add(u); leads.append(dict(url=u, ctx=sect.get(head, '') + ' ' + l, own=l + ' ' + sect.get(head, '')[:400], file=os.path.relpath(f, root).replace('\\', '/')))
            for u in re.findall(r'https?://[^\s)\]>"\'`|]+', l):
                u = u.rstrip('.,;')
                if u.lower().endswith(('.pdf', '.png', '.jpg')) or u in seen or page and (u in ads or _JUNK_RX.search(u)) or 'topic=' in u and u.split('=')[-1] in seen: continue
                seen.add(u); leads.append(dict(url=u, ctx=sect.get(head, '') + ' ' + l, own=l + ' ' + sect.get(head, '')[:400], file=os.path.relpath(f, root).replace('\\', '/')))
    return leads

_PART_RE = re.compile(r'\b(?:[A-Z]{1,4}\d{2,}[A-Z0-9]*|\d[NS][A-Z]?\d{3,}[A-Z]?)\b')
_SEMI_RE = re.compile(r'(?:BC|BD|BF|MJ|MJE|TIP|LM|TL|NE|OP|AD|THAT|1N|2N|2S[A-Z]|J|K|P)\d|Z\d+V\d')
_DEV_HOST = re.compile(r'(?:^|\.)(?:github|githubusercontent|juce|steinberg|cmake|python|gnu)\.(?:com|org|io)$')

def _ledger_text(root):
    dp = find_ledger(root, None)[0]; return _read_text(dp, errors='replace') if dp and os.path.isfile(dp) else ''

def _src_parts(root, items, gear):
    """17/12/2026 -> (parts, noise). parts = [(name as a person would search it, token, 'bench'|'semi')] of the parts that make the sound: soul map, Gap rows, sync_map sources, netlist.
    noise = tokens that are no part: ledger ids (S009), designators and test points (TP2, HD1), other gear (`MU524 parts list`). Real distortion data turned up under the PART, never under the gear."""
    import glob
    rd = lambda f: _read_text(f, errors='replace')
    led = _ledger_text(root); soul = []; sec = ''; nets = []; refs = set(); vals = []
    for l in led.splitlines():
        if l.startswith('## '): sec = l[3:]
        elif sec.startswith('Bản đồ linh hồn') and l.startswith('|'): soul.append(l)
    for f in sorted(glob.glob(os.path.join(glob.escape(root), 'netlist', '*.net'))):
        for l in rd(f).splitlines():
            m = re.match(r'([A-Z][A-Za-z0-9]*)\s+([A-Z_]+)\s+(\S+)\s', l)
            if m:
                refs.add(m.group(1).upper())
                if m.group(2) in ('NPN', 'PNP', 'NJF', 'PJF', 'TRIODE', 'PENTODE', 'OPTO', 'VCA', 'ZENER', 'OPAMP'): vals.append(m.group(3))
            elif re.match(r'#\s*-*\s*T\d+\b', l): nets.append(l)
    maps = [l for f in (os.path.join(root, 'sync_map.tsv'), os.path.join(root, 'docs', 'sync_map.tsv')) if os.path.isfile(f) for l in rd(f).splitlines() if re.match(r'T\d+_', l)]
    text = re.sub(r'\((?:không khớp|loại)[^)]*\)', ' ', '\n'.join(soul + [it['text'] for it in items] + nets + maps)) + '\n' + ' '.join(vals)
    other = {m.upper() for m in re.findall(r'\b([A-Z]{1,4}\d{2,}[A-Z0-9]*)\s+(?:parts? ?list|BOM|manual|schematic|capture)', led + text)}
    other |= {w.upper() for w in re.findall(r'[A-Za-z0-9]+', gear)}
    noise = lambda t: t in refs or t in other or re.fullmatch(r'(?:S\d{1,3}|TP\d+|HD\d+|REV\d+|SW\d+\w*|L\d{2}|[RCQDTGUP]\d{1,2}[A-Z]?)', t) is not None
    cand = list(dict.fromkeys([t for t in _PART_RE.findall(text) if not noise(t)] + [v for v in vals if re.fullmatch(r'[\w-]+', v) and any(c.isdigit() for c in v)]))
    cand = [t for t in cand if len(re.findall(r'\d', t)) >= 3 or _SEMI_RE.match(t) or t in vals]
    cand = [t for t in cand if not any(o != t and t.startswith(o) for o in cand)]                                  # Z3002E next to Z3002: one part
    parts = []
    for t in cand:
        mk = re.search(r'\b(?!(?:Guide|Design|Issue|Table|Rev|Cordell|Datasheet)\b)([A-Z][a-z]{3,}|OEP|UTC|RCA)\s+' + re.escape(t) + r'\b', text)
        parts.append(((mk.group(1) + ' ' if mk else '') + t, t, 'semi' if _SEMI_RE.match(t) else 'bench'))
    maker = {t[:3]: n.split()[0] for n, t, kd in parts if kd == 'bench' and ' ' in n}                              # VTB1148 next to `Carnhill VTB1847`: same series, same maker (without it the query loses half of the benches)
    parts = [(f'{maker[t[:3]]} {t}' if kd == 'bench' and n == t and t[:3] in maker else n, t, kd) for n, t, kd in parts]
    for mk, no in dict.fromkeys(re.findall(r'\b(Marinair|Neve|Sowter|Jensen|Lundahl|Cinemag|Haufe|UTC|Beyer)\s+(?:LO)?(\d{3,5})\b', text)): parts.append((f'{mk} {no}', no, 'bench'))   # parts whose name is a bare number
    return parts, noise

_BOM_KIND = (('xfmr', r'transformer|\btransfo'), ('tube', r'\b(?:triode|pentode|tetrode|tube|valve)s?\b'), ('semi', r'op-?\s?amp|operational|transistor|\bfet\b|zener|opto|vactrol|\bldr\b|\bvca\b|\bota\b|amplifier'))

def bom_parts(root):
    """25/12/2026 -> [(refs, name as a person would search it, [codes], 'xfmr'|'tube'|'semi')]: the parts of the project's BOM.csv that make the sound. A transformer code loses its last letter (A262A3C -> A262A3:
    the maker's page of a sister suffix is the same part). No row for passives, rectifiers, regulators, connectors."""
    import csv
    arg = (gate_cfg(_ledger_text(root)).get('bom_args') or ['sources/BOM.csv'])[0]; p = os.path.join(root, arg if arg != 'NONE' else 'sources/BOM.csv'); out = []
    if not os.path.isfile(p): return out
    with open(p, encoding='utf-8-sig', errors='replace', newline='') as f: rows = list(csv.DictReader(l for l in f if not l.lstrip().startswith('#')))
    for r in rows:
        refs, val, desc = ((r.get(k) or '').strip() for k in ('refs', 'value_as_printed', 'description'))
        if (r.get('status') or 'fitted').strip().lower() in ('nc', 'dnp', 'omit', 'not fitted') or re.search(r'regulator|rectifier|\bled\b|relay|switch', desc, re.I): continue
        kind = next((k for k, rx in _BOM_KIND if re.search(rx, f'{desc} {val}', re.I)), 'xfmr' if re.match(r'T\d', refs) else 'tube' if re.match(r'V\d', refs) else None)
        codes = [c for c in re.findall(r'[A-Z0-9][A-Z0-9-]{2,}', val.upper()) if re.search(r'[A-Z]', c) and re.search(r'\d', c)]
        if not kind or not codes: continue
        if kind == 'xfmr': codes = list(dict.fromkeys(re.sub(r'(?<=\d)[A-Z]$', '', c) for c in codes))
        mk = re.search(r'\(([A-Z][A-Za-z/& ]{2,})\)', desc)
        out.append((refs, ' '.join([*([mk.group(1)] if mk else []), *codes]), codes, kind))
    return out

def src_family(root, gear):
    """The circuits this gear is a version of: Gate `- family: Neve 1073, BA283` (`NONE <reason>` = an own design), else the donor in the title `# <donor> -> <gear>`. None = nobody said."""
    text = _ledger_text(root); m = re.search(r'(?m)^\s*[-*]\s*family:\s*([^<\n]+)$', text)
    if m: return [] if m.group(1).strip().upper().startswith('NONE') else [x.strip() for x in m.group(1).split(',') if x.strip()][:6]
    t = re.search(r'(?m)^# (.+?)\s*→', text); d = t.group(1).strip() if t else ''
    return [d] if d and '<' not in d and gear.lower() not in d.lower() else None

def src_part_todo(root):
    """-> ['T1 A262A3C: ...'] transformers and tubes of the BOM whose datasheet rows of the plan are not opened yet (a page that has nothing, logged NOT_FOUND, counts as opened)."""
    rows = _src_plan(root)[2]; done = _src_done(root); out = []
    for refs, _, codes, kind in bom_parts(root):
        ids = [r['id'] for r in rows if r['cls'] == 'datasheet' and r['gap'] == refs and r['id'] not in done and r['target'] not in done]
        if kind != 'semi' and ids: out.append((refs, codes, ids))
    return out

def _src_plan(root):
    """-> (gear, items, rows). row = dict(id, cls, kind, target, domain, gap, kws, lead). kind: grep|search|open|project."""
    gear, items = _gap_items(root); leads = _src_leads(root)
    verdict_words = {'BỎ', 'QUA', 'GHI', 'SỬA', 'FAIL', 'PASS', 'GAP', 'ACCEPT', 'UNVERIFIED', 'VERIFIED', 'PROXY', *(f'H{k}' for k in range(1, 10))}   # 0.16.20: words of the kit, not of the part
    for it in items: it['toks'] = [t for t in it['toks'] if t.upper() not in verdict_words]
    parts, noise = _src_parts(root, items, gear)
    for it in items: it['toks'] = [t for t in it['toks'] if not noise(t)]
    bom = bom_parts(root); known = {c for _, _, codes, _ in bom for c in codes}; fam = src_family(root, gear)
    parts = [p for p in parts if not any(p[1].startswith(c) or c.startswith(p[1]) for c in known)]
    allt = list(dict.fromkeys([c for _, _, codes, k in bom if k != 'semi' for c in codes] + [t for _, t, _ in parts] + [t for it in items for t in it['toks']]))
    rows = []
    def add(cls, kind, target, domain='-', gap='-', kws=None, lead='-'):
        rows.append(dict(cls=cls, kind=kind, target=target, domain=domain, gap=gap, kws=list(kws if kws is not None else allt), lead=lead))
    qk = ' '.join(allt[:8])
    add('repo', 'grep', '|'.join(allt[:12]) or gear, '-', 'all gaps')
    add('project', 'project', f'{gear} {qk}'.strip(), 'Claude Project knowledge (project_search)', 'all gaps')
    def cls_of(u):
        d = u.lower()
        if 'patent' in d: return 'patent'
        if re.search(r'forum|groupdiy|gearspace|diyaudio|lynx|index\.php', d): return 'designer-forum'
        if 'datasheet' in d: return 'datasheet'
        return 'web'
    scored = []
    for ld in leads:
        if _DEV_HOST.search(re.sub(r'https?://([^/]+).*', r'\1', ld['url']).lower()) or re.search(r'[?&]board=', ld['url']) or re.match(r'sources/(?:ds|ref)/', ld['file']): continue   # build tools, a forum's front page, files already in the Project
        ct = set(_id_tokens(ld['ctx'], gear)); best = max(items, key=lambda it: len(ct & set(it['toks'])), default=None)
        ov = sorted(ct & set(best['toks'])) if best else []
        own = _id_tokens(ld.get('own', ''), gear)   # terms the Project itself cites for this page (its line + section head)
        ovall = sorted(ct & set(allt))   # every Gap term this page's context shares (not only the best-matching gap: stable when docs grow)
        scored.append((len(ov), ld, best['name'] if best and ov else '-', list(dict.fromkeys(ovall + own)) or allt))
    scored.sort(key=lambda x: -x[0])
    hosts = []
    for sc, ld, gname, kws in scored[:14]:
        add(cls_of(ld['url']), 'open', ld['url'], re.sub(r'https?://([^/]+).*', r'\1', ld['url']), gname, kws, ld['file'])
        h = re.sub(r'https?://([^/]+).*', r'\1', ld['url'])
        if h not in hosts and cls_of(ld['url']) == 'designer-forum': hosts.append(h)
    for h in hosts[:2] + [x for x in ('groupdiy.com', 'diyaudio.com', 'gearspace.com') if x not in hosts[:2]]: add('designer-forum', 'search', f'site:{h} "{gear}"', h)
    add('build-thread', 'search', f'"{gear}" build OR clone OR DIY OR schematic', 'groupdiy.com / diyaudio.com / gearspace.com')
    add('bench', 'search', f'"{gear}" review measured THD "maximum input" OR "test point" OR bench', 'soundonsound.com / audiosciencereview.com / web')
    for name, t, kind in [p for p in parts if p[2] == 'bench'][:8]:                                                  # 17/12/2026: by part, then the machines that share it
        xf = kind == 'bench' and (t.isdigit() or re.search(r'\bT\d+\b[^\n]*' + re.escape(t), '\n'.join(it['text'] for it in items) + _ledger_text(root)))
        # wording tested on the web 17/12/2026: "<part> THD distortion measurement" returns only articles ABOUT distortion; naming the kind of part, 20 Hz and dBu returns the benches
        add('bench', 'search', f'{name} audio transformer distortion % at 20Hz +dBu tested groupdiy' if xf else f'{name} distortion % vs level dBu tested harmonics 2nd 3rd groupdiy', 'web', name, [t])
    for refs, name, codes, kind in bom:      # wording tested on the web 25/12/2026: both transformer lines return the maker's older issue that prints the measured graphs, which the newest issue left out
        if kind == 'xfmr':
            add('datasheet', 'search', f'{name} audio transformer datasheet frequency response distortion graph', 'the maker\'s own page and its plots', refs, codes)
            add('datasheet', 'search', f'{codes[0]} audio transformer datasheet pdf RS components OR Farnell issue', 'distributors keep older issues: open each, look for graphs', refs, codes)
            add('bench', 'search', f'{name} audio transformer distortion % at 20Hz +dBu tested groupdiy', 'web', refs, codes)
        elif kind == 'tube': add('datasheet', 'search', f'{name} tube datasheet plate characteristics curves', 'frank.pocnet.net / maker', refs, codes)
        else: add('datasheet', 'search', f'{name} datasheet curves', 'manufacturer site / alldatasheet.com / octopart.com', refs, codes)
    for f_ in fam or ():      # the same circuit under another name has been measured far more often than this machine
        kw = [w for w in re.findall(r'[A-Za-z0-9-]{3,}', f_)]
        add('web', 'search', f'{f_} schematic service manual', 'web', f'family {f_}', kw); add('bench', 'search', f'{f_} measured THD frequency response', 'web', f'family {f_}', kw)
        add('designer-forum', 'search', f'{f_} clone transformer substitute groupdiy', 'groupdiy.com', f'family {f_}', kw)
    add('patent', 'search', f'"{gear}" patent {" ".join(p[0] for p in parts[:3])}'.strip(), 'patents.google.com')
    for name, t, kind in [p for p in parts if p[2] == 'semi'][:8]: add('datasheet', 'search', f'{name} datasheet curves', 'manufacturer site / alldatasheet.com / octopart.com', t, [t])
    for name, t, kind in [p for p in parts if p[2] == 'bench'][:8]: add('datasheet', 'search', f'{name} datasheet', 'manufacturer site', t, [t])
    if not parts and not bom: add('datasheet', 'search', f'{gear} datasheet {qk}'.strip(), 'manufacturer site / alldatasheet.com')
    add('web', 'search', f'"{gear}" schematic manual service manual', 'web')
    import hashlib as _h
    for r in rows: r['id'] = 'P' + _h.sha1(f"{r['cls']}|{r['kind']}|{r['target']}".encode('utf8')).hexdigest()[:4].upper()   # stable: ids do not shift when rows are added/removed
    return gear, items, rows

def _src_done(root):
    lp = os.path.join(root, 'sources', 'search_log.tsv'); done = set()
    if os.path.isfile(lp):
        for l in _read_text(lp, errors='replace').splitlines():
            c = (l.split('\t') + [''] * 9)[:9]
            if c[3].strip() == 'OPENED': done.add(c[2].strip().removesuffix('#browser'))
            m = re.search(r'plan=(P[0-9A-F]+)', c[8])
            if m and c[3].strip() == 'OPENED': done.add(m.group(1))
    return done

def _src_plan_cmd(root):
    gear, items, rows = _src_plan(root); done = _src_done(root)
    pp = os.path.join(root, 'sources', 'search_plan.tsv'); os.makedirs(os.path.dirname(pp), exist_ok=True)
    with open(pp, 'w', encoding='utf8') as f:
        f.write('# id\tclass\tkind\ttarget\tdomain\tgap\tkeywords\tlead\tstatus  (generated by `gmk.py sources plan`; keywords = gate for `sources log --plan`)\n')
        for r in rows:
            st = 'DONE' if (r['target'] in done or r['id'] in done) else 'TODO'; r['st'] = st
            f.write('\t'.join([r['id'], r['cls'], r['kind'], r['target'], r['domain'], r['gap'], ','.join(r['kws']), r['lead'], st]) + '\n')
    if src_family(root, gear) is None: print('WARN every row about the circuit names this machine only: add to the Gate `- family: <the original circuit, its sister units>` (own design: `- family: NONE <reason>`), then run this again')
    todo = [r for r in rows if r['st'] == 'TODO']
    print(f'sources plan: gear={gear} gaps={len(items)} rows={len(rows)} TODO={len(todo)} -> sources/search_plan.tsv')
    for r in todo:
        if r['kind'] == 'open': print(f'OPEN {r["id"]} [{r["cls"]}] {r["target"]}  gap={r["gap"]}  from={r["lead"]}')
    for r in todo:
        if r['kind'] == 'grep': print(f'GREP {r["id"]} [repo] gmk.py sources grep --root <P> --plan {r["id"]}   (pattern: {r["target"]})')
    for r in todo:
        if r['kind'] in ('search', 'project'): print(f'SEARCH {r["id"]} [{r["cls"]}] {r["target"]}   @ {r["domain"]}')
    print('Then per row: `gmk.py sources fetch <class> <url> --quote "<exact sentence>" --plan <id> --root <P>`; if the site blocks it, open it in a browser and run `sources attach <class> <url> --text F --shot PNG --quote "..."` (`sources log` is for class project only; the release audit refuses it elsewhere); the gate refuses evidence that holds none of the row keywords.')
    return 0

def _src_next_id(lp):
    n = 0
    if os.path.isfile(lp):
        for l in _read_text(lp).splitlines():
            m = re.match(r'S(\d+)\t', l)
            if m: n = max(n, int(m.group(1)))
    return f'S{n + 1:03d}'

def _src_append(root, cls, target, evfile_rel, res, note, act='OPENED'):
    import datetime
    lp = os.path.join(root, 'sources', 'search_log.tsv'); os.makedirs(os.path.dirname(lp), exist_ok=True)
    lines = _read_text(lp).splitlines() if os.path.isfile(lp) else []
    lines = [l for l in lines if not (l.strip() and not l.startswith('#') and (l.split('\t') + [''] * 3)[1:3] == [cls, target])]
    sid = _src_next_id(lp)
    lines.append('\t'.join([sid, cls, target, act, datetime.date.today().isoformat(), evfile_rel, sha(os.path.join(root, evfile_rel)), res, note or '-']))
    _write_text(lp, '\n'.join(lines) + '\n'); return sid

def _pop_opt_val(args, flag):
    i = args.index(flag)
    if i + 1 >= len(args) or not args[i + 1] or args[i + 1].startswith('--'):
        sys.exit(f'FAIL {flag} needs an argument')
    val = args[i + 1]
    del args[i:i + 2]
    return val

def _src_path(root, p, what, cwd_first=False):
    """a path as typed: from --root or from the current folder; FAIL names both"""
    p = p.replace('\\', '/'); c = [os.path.join(root, p), p][::-1 if cwd_first else 1]
    return next((x for x in c if os.path.isfile(x)), None) or sys.exit(f'FAIL {what} not found: {c[0]}' + ('' if os.path.isabs(p) else f', nor {c[1]} (looked from --root and from the current folder {os.getcwd()})'))

def _src_log_cmd(root, rest):
    opt = {'--evidence': None, '--result': None, '--plan': None, '--note': ''}
    for k in list(opt):
        if k in rest: opt[k] = _pop_opt_val(rest, k)
    if len(rest) != 2 or not opt['--evidence'] or opt['--result'] not in ('FOUND', 'NOT_FOUND'): sys.exit(cmd_sources.__doc__)
    cls, target = rest
    if cls not in _SRC_CLASSES: sys.exit(f'FAIL class {cls!r} must be one of {_SRC_CLASSES}')
    if not os.path.isfile(opt['--evidence']) or os.path.getsize(opt['--evidence']) == 0: sys.exit(f'FAIL evidence file missing/empty: {opt["--evidence"]}')
    body = _read_text(opt['--evidence'], errors='replace')
    low = body.lower(); kws = []
    if opt['--plan']:
        _, _, rows = _src_plan(root); row = next((r for r in rows if r['id'] == opt['--plan']), None)
        if not row: sys.exit(f'FAIL plan id {opt["--plan"]} not in the plan (run `sources plan`)')
        kws = row['kws']
        if opt['--result'] == 'FOUND' and kws and not _kw_hits(kws, body):
            sys.exit(f'FAIL evidence holds none of the gap keywords {kws[:8]} (empty/blocked/unrelated page?) -> not logged')
    elif not any(w in low for w in re.findall(r'[a-z0-9]{4,}', target.lower()) if w not in ('http', 'https', 'www', 'index', 'topic')):
        sys.exit('FAIL evidence holds none of the target tokens -> not logged')
    if re.search(r'^(\$ grep|# source:)', body, re.M) is None and cls == 'repo': sys.exit('FAIL class=repo evidence must come from `sources grep` ("$ grep" line)')
    evd = os.path.join(root, 'sources', 'ev'); os.makedirs(evd, exist_ok=True)
    sid = _src_next_id(os.path.join(root, 'sources', 'search_log.tsv'))
    dst = os.path.join(evd, f'{sid}.txt')
    import datetime
    hdr = f'# source: {target}\n# class: {cls}  fetched: {datetime.date.today().isoformat()}  plan: {opt["--plan"] or "-"}\n'
    _write_text(dst, body if body.startswith('# source:') or cls == 'repo' else hdr + body, newline='\n')
    tool_ = 'kit-grep' if cls == 'repo' else 'project_search' if cls == 'project' else 'manual'   # manual = agent-pasted text: weak, audit refuses it (L50)
    note = f'tool={tool_} ' + (opt['--note'] + ' ' if opt['--note'] else '') + (f'plan={opt["--plan"]} kw={",".join(kws[:24])}' if opt['--plan'] else '')   # kw: the gate list accepted NOW (docs may change later)
    sid2 = _src_append(root, cls, target, f'sources/ev/{sid}.txt', opt['--result'], note.strip())
    print(f'logged {sid2} [{cls}] {target} {opt["--result"]} evidence=sources/ev/{sid}.txt sha={sha(dst)[:12]}')
    return 0

def _src_grep_cmd(root, rest):
    plan = None
    if '--plan' in rest: plan = _pop_opt_val(rest, '--plan')
    _, _, rows = _src_plan(root)
    if rest: pat = rest[0]
    else:
        row = next((r for r in rows if r['id'] == plan), None) if plan else next((r for r in rows if r['kind'] == 'grep'), None)
        if not row: sys.exit('FAIL no grep row in plan')
        pat = row['target']; plan = plan or row['id']
    rx = re.compile(pat, re.I); hits = []; scanned = 0
    led = find_ledger(root, None)[0]
    for sub in ('docs', 'sources', *([os.path.relpath(led, root)] if led and os.path.dirname(os.path.abspath(led)) == os.path.abspath(root) else ['DECISIONS.md']), 'sync_map.tsv', 'README.md', 'START_HERE.md', 'HANDOFF_TS500.md', 'tests'):
        base = os.path.join(root, sub)
        fl = [base] if os.path.isfile(base) else [os.path.join(dp, f) for dp, dns, fns in os.walk(base) if os.path.basename(dp) != 'ev' for f in fns] if os.path.isdir(base) else []
        for fp in sorted(fl):
            if os.path.basename(fp).lower() in ('manifest.tsv', 'fetch_ledger.tsv', 'search_log.tsv'): continue
            if not fp.lower().endswith(('.md', '.txt', '.tsv', '.csv', '.json', '.cpp', '.h', '.py')): continue
            scanned += 1
            for n, l in enumerate(_read_text(fp, errors='replace').splitlines(), 1):
                if rx.search(l): hits.append(f'{os.path.relpath(fp, root).replace(chr(92), "/")}:{n}:{l.strip()[:200]}')
    evd = os.path.join(root, 'sources', 'ev'); os.makedirs(evd, exist_ok=True)
    tmp = os.path.join(evd, '_grep.tmp')
    _write_text(tmp, f"$ grep -rniE '{pat}' docs sources DECISIONS.md sync_map.tsv tests\n" + '\n'.join(hits) + f'\n[{len(hits)} match(es) in {scanned} file(s)]\n', newline='\n')
    res = 'FOUND' if hits else 'NOT_FOUND'
    rc = _src_log_cmd(root, ['repo', f'grep:{pat}', '--evidence', tmp, '--result', res] + (['--plan', plan] if plan else []))
    os.remove(tmp); return rc

# ---- L50 `sources fetch|attach`: the kit captures the page itself; the agent only names the URL and supplies a verbatim quote ----
_UA_DEFAULT = 'gmk-sources/1.0'
_WALL_RX = re.compile(r'(please (log ?in|sign ?in)|you (must|need to) (be )?(logged|log ?in|sign)|captcha|verify you are human|access denied|enable javascript|403 forbidden|just a moment|attention required)', re.I)   # NOT bare 'login': every forum page has a LOGIN link in its nav

def _fetch_ua():
    return (os.environ.get('GMK_FETCH_UA') or '').strip() or _UA_DEFAULT

def _src_save_imgs(root, sid, base, imgs, cap=12):
    """download the content images of a captured page next to its evidence (so the agent can LOOK at them with Read); -> [header lines]"""
    import urllib.parse; out = []; evd = os.path.join(root, 'sources', 'ev')
    ua = _fetch_ua()
    for k, u in enumerate(imgs[:max(cap * 4, 48)], 1):
        if len(out) >= cap: break
        st, ct, b = _http_get(urllib.parse.urljoin(base, u), ua)
        d = _png_dims(b) if st == 200 else None
        if st != 200 or not d or len(b) < 2000: continue
        ext = '.png' if b[:4] == b'\x89PNG' else '.jpg'; fn = f'{sid}_img{len(out) + 1}{ext}'
        with open(os.path.join(evd, fn), 'wb') as fh: fh.write(b)
        out.append(f'# img: sources/ev/{fn} sha={hashlib.sha256(b).hexdigest()} dims={d[0]}x{d[1]}')
    return out

def _html_text(raw):
    from html.parser import HTMLParser
    class P(HTMLParser):
        def __init__(s): super().__init__(); s.o = []; s.skip = 0; s.imgs = []
        def handle_starttag(s, t, a):
            if t in ('script', 'style'): s.skip += 1
            if t == 'a':
                href = (dict(a).get('href') or '').strip()
                if href and re.search(r'\.(pdf|lib|cir|zip)(\?|$)', href, re.I): s.o.append(f' [LINK: {href}] ')
            if t == 'img':
                src = dict(a).get('src') or ''
                if src and not re.search(r'avatar|smilie|emoji|icon|logo|spacer|button|Themes/|/Smileys/|/images/(misc|buttons|statusicon)|\.gif(\?|$)|sprite', src, re.I): s.imgs.append(src)
            if t in ('br', 'p', 'div', 'tr', 'li', 'h1', 'h2', 'h3'): s.o.append('\n')
        def handle_endtag(s, t):
            if t in ('script', 'style') and s.skip: s.skip -= 1
        def handle_data(s, d):
            if not s.skip: s.o.append(d)
    p = P(); p.feed(raw); txt = re.sub(r'[ \t\r\f\v]+', ' ', ''.join(p.o)); txt = re.sub(r'\n\s*\n+', '\n', txt).strip()
    return txt, p.imgs

def _strip_archive_prefix(u):
    return re.sub(r'^https?://[^/]+/web/\d+[a-z_]*/(?=https?:)', '', u, flags=re.I)

def _http_get(url, ua, timeout=40, page=None):
    """-> status, type, body. page: the URL that is asked for; status 302 and the new URL when the server or the page itself sends on to another page: that is no answer about this one"""
    import html, urllib.request, urllib.error, urllib.parse, http.client
    rq = urllib.request.Request(url, headers={'User-Agent': ua, 'Accept': 'text/html,application/xhtml+xml,text/plain,*/*;q=0.8', 'Accept-Language': 'en'})
    try:
        with urllib.request.urlopen(rq, timeout=timeout) as r: got = r.status, r.headers.get('Content-Type', ''), r.read(); at = r.geturl()
    except urllib.error.HTTPError as e: return e.code, '', b''
    except (urllib.error.URLError, OSError, TimeoutError, http.client.HTTPException, ValueError) as e: return 0, '', str(e).encode()
    raw_head = re.sub(rb'<!--.*?-->', b'', got[2][:20000], flags=re.S) if b'<' in got[2][:200] else b''
    m = re.search(rb'<meta[^>]+http-equiv=["\']?refresh["\']?[^>]*?url=\s*["\']?([^"\'>\s]+)', raw_head, re.I)
    if m:
        try:
            ref_url = urllib.parse.urljoin(at, html.unescape(m[1].decode('utf8', 'replace')))
        except ValueError:
            return 0, '', b'malformed refresh URL'
    else:
        ref_url = at
    return _sent_on(page, ref_url) or got

def _sent_on(page, at):
    at_s = _strip_archive_prefix(at)
    page_s = _strip_archive_prefix(page) if page else page
    return (302, at_s, b'') if page_s and _page_key(at_s) != _page_key(page_s) else None

_URL_BOILERPLATE = frozenset(('http', 'https', 'www', 'index', 'topic', 'php', 'html', 'htm', 'pdf', 'en', 'abstract', 'claims', 'description'))
_PATENT_BOILERPLATE = frozenset(('patent', 'patents', 'google', 'uspto', 'epo', 'espacenet', 'wipo'))
_PATENT_NUM_RX = re.compile(r'^(?:us|ep|wo|jp|de|gb|cn|fr)\d+[a-z0-9]*$', re.I)

def _src_kw(root, cls, target, plan):
    if plan:
        row = next((r for r in _src_plan(root)[2] if r['id'] == plan), None)
        if not row: sys.exit(f'FAIL plan id {plan} not in the plan (run `sources plan`)')
        return row['kws']
    if cls == 'patent':
        sp_path = os.path.join(root, 'sources', 'search_plan.tsv')
        if os.path.isfile(sp_path):
            pat_kws, gen_kws = [], []
            with open(sp_path, encoding='utf8', errors='replace') as _spf:
                _sp_lines = _spf.read().splitlines()
            for l in _sp_lines:
                if not l.strip() or l.startswith('#'): continue
                cols = l.split('\t')
                if len(cols) >= 7 and cols[6].strip():
                    toks = [w.strip() for w in cols[6].split(',') if w.strip() and w.strip().lower() not in _PATENT_BOILERPLATE and w.strip().lower() not in _URL_BOILERPLATE]
                    if cols[1].strip() == 'patent': pat_kws.extend(toks)
                    elif cols[1].strip() != 'repo': gen_kws.extend(toks)
            chosen = list(dict.fromkeys(pat_kws or gen_kws))
            if chosen:
                return chosen
        import urllib.parse
        ps = urllib.parse.urlsplit(target)
        raw_part = f'{ps.path} {ps.query}' if ps.scheme else target
        return [
            w for w in re.findall(r'[a-z0-9]{4,}', raw_part.lower())
            if w not in _URL_BOILERPLATE and w not in _PATENT_BOILERPLATE and not _PATENT_NUM_RX.fullmatch(w)
        ]
    return [w for w in re.findall(r'[a-z0-9]{4,}', target.lower()) if w not in ('http', 'https', 'www', 'index', 'topic', 'php')]

# ---- G1 (C6): append-only chained ledger of capture-time body hashes. The evidence header carries its own body_sha, so editing body+header was undetectable;
# the ledger is written by the kit at capture time and `sources audit` re-checks body_sha against it. No ledger file, or a row older than the ledger = its kit-fetch/browser row FAILs unless ACCEPT_SRC names it (blind audit H7: a home-made header passed).
# Limit (by design): the ledger lives in the project like everything else, so a writer who rewrites the ledger AND every later chain line still wins; it removes the one-file/two-file edit.
_LEDGER = ('sources', 'fetch_ledger.tsv')

def _ledger_chain(prev, sid, target, bsha): return hashlib.sha256(f'{prev}|{sid}|{target}|{bsha}'.encode('utf8')).hexdigest()

def _ledger_read(root):
    """-> None (no ledger) or ([(sid, target, body_sha, chain)], [chain problems])."""
    lp = os.path.join(root, *_LEDGER)
    if not os.path.isfile(lp): return None
    ents = []; bad = []; prev = '0' * 64
    for i, l in enumerate(_read_text(lp, errors='replace').splitlines(), 1):
        if l.startswith('# pre-ledger:'): ents.append(('#pre', l.split(':', 1)[1].strip(), '', '')); continue
        if not l.strip() or l.startswith('#'): continue
        c = l.split('\t')
        if len(c) != 4 or _ledger_chain(prev, c[0], c[1], c[2]) != c[3]: bad.append(f'sources/fetch_ledger.tsv line {i}: chain broken (ledger edited or truncated)'); prev = c[3] if len(c) == 4 else prev; continue
        prev = c[3]; ents.append(tuple(c))
    return ents, bad

def _ledger_add(root, sid, target, bsha):
    lp = os.path.join(root, *_LEDGER); prev = '0' * 64
    if not os.path.isfile(lp):   # first capture in a project that already has rows: those rows predate the ledger and are exempt (named once, here)
        slp = os.path.join(root, 'sources', 'search_log.tsv'); old = []
        if os.path.isfile(slp): old = [l.split('\t')[0] for l in _read_text(slp, errors='replace').splitlines() if re.match(r'S\d+\t', l) and l.split('\t')[0] != sid]
        with open(lp, 'w', encoding='utf8', newline='\n') as f: f.write('# pre-ledger: ' + ','.join(old) + '\n')
    else:
        for l in _read_text(lp, errors='replace').splitlines():
            c = l.split('\t')
            if len(c) == 4: prev = c[3]
    with open(lp, 'a', encoding='utf8', newline='\n') as f: f.write('\t'.join([sid, target, bsha, _ledger_chain(prev, sid, target, bsha)]) + '\n')

def _src_store(root, cls, target, hdr, body, res, tool, plan, kws, act='OPENED', extra=''):
    import datetime
    evd = os.path.join(root, 'sources', 'ev'); os.makedirs(evd, exist_ok=True)
    lp = os.path.join(root, 'sources', 'search_log.tsv'); sid = _src_next_id(lp); dst = os.path.join(evd, f'{sid}.txt')
    bsha = hashlib.sha256(body.encode('utf8')).hexdigest()
    head = f'# source: {target}\n# class: {cls}  fetched: {datetime.date.today().isoformat()}  plan: {plan or "-"}\n# capture: tool={tool} {hdr} body_sha={bsha}\n'
    _write_text(dst, head + '# ---\n' + body, newline='\n')
    _ledger_add(root, sid, target, bsha)
    note = f'tool={tool} {extra} ' + (f'plan={plan} kw={",".join(kws[:24])}' if plan else '')
    sid2 = _src_append(root, cls, target, f'sources/ev/{sid}.txt', res, note.strip(), act)
    print(f'logged {sid2} [{cls}] {target} {act} {res} tool={tool} evidence=sources/ev/{sid}.txt sha={sha(dst)[:12]}')
    return sid2

_BOT_RX = re.compile(r'(captcha|just a moment|attention required|access denied|(validating|checking) (your )?browser|verify(ing)? (that )?you are|you are (a )?human|please (log|sign) ?in|you (must|need to) (be )?(logged|log ?in|sign))', re.I)   # the site refuses robots or asks for a login: never retried with a browser

def _js_shell(st, ct, raw, tx):
    """Page that only fills in with JavaScript: 200, HTML with a <script>, almost no text, and not a bot check or login."""
    return st == 200 and 'html' in ct.lower() and b'<script' in raw.lower() and len(tx) < 1500 and not _BOT_RX.search(tx)

def _robots_ok(url):
    import urllib.parse, urllib.robotparser
    ua = _fetch_ua()
    p = urllib.parse.urlsplit(url); st, _, raw = _http_get(f'{p.scheme}://{p.netloc}/robots.txt', ua, 20)
    if st in (404, 410): return True
    if st != 200: return False
    r = urllib.robotparser.RobotFileParser(); r.parse(raw.decode('utf8', errors='replace').splitlines()); return r.can_fetch(ua, url)

def _http_render(url):
    """Optional step: page after JavaScript, from Playwright's Chromium. None when Playwright is not installed (nothing changes then)."""
    try: from playwright.sync_api import sync_playwright
    except ImportError: return None
    if not _robots_ok(url): return 0, 'robots', b''
    try:
        with sync_playwright() as pw:
            b = pw.chromium.launch()
            try: pg = b.new_page(); r = pg.goto(url, wait_until='domcontentloaded', timeout=40000); pg.wait_for_timeout(2500); return _sent_on(url, pg.url) or ((r.status if r else 0), 'text/html', pg.content().encode('utf8'))
            finally: b.close()
    except Exception as e: return 0, type(e).__name__, b''

def _src_fetch_cmd(root, rest):
    opt = {'--plan': None, '--quote': None}
    for k in list(opt):
        if k in rest: opt[k] = _pop_opt_val(rest, k)
    if len(rest) != 2: sys.exit(cmd_sources.__doc__)
    cls, url = rest
    if cls not in _SRC_CLASSES or cls in ('repo', 'project'): sys.exit(f'FAIL class {cls!r}: fetch is for designer-forum|build-thread|bench|patent|datasheet|web (repo -> `sources grep`, project -> `sources log`)')
    kws = _src_kw(root, cls, url, opt['--plan']); wb = os.environ.get('GMK_WAYBACK', 'https://web.archive.org/web/2/')
    ua = _fetch_ua()
    chain = [('direct', url, ua)] if _strip_archive_prefix(url) != url else [('direct', url, ua), ('wayback', wb + url, ua)]
    log = []; text = None; imgs = []; used = None; saw_no_text = False; saw_wall = False; barred = False; moved = ''
    for name, u, ua in chain:   # `browser` is inserted after `direct` below, only for a JavaScript page
        st, ct, raw = _http_get(u, ua, page=url) if name != 'browser' else ua; why = f':sent on to {ct}' if st == 302 else f':{ct}' if name == 'browser' and not raw else ''
        if st == 200 and 'pdf' in ct.lower():
            import tempfile
            with tempfile.NamedTemporaryFile(suffix='.pdf', delete=False) as ntf:
                ntf.write(raw); tf = ntf.name
            tx, w_ = _pdf_text(tf); why = f':{w_}' if w_ else why
            try: os.remove(tf)
            except OSError: pass
            im = []
        elif st == 200:
            tx, im = _html_text(raw.decode('utf8', errors='replace')) if ('html' in ct.lower() or raw.lstrip()[:1] == b'<') else (raw.decode('utf8', errors='replace'), [])
        else: tx, im = '', []
        wall = st == 200 and len(tx) < 6000 and bool(_WALL_RX.search(tx)) and not _kw_hits(kws, tx)   # a real page that mentions the gap keywords is not a wall
        no_tx = st == 200 and len(tx) < 1500 and not wall
        if wall: saw_wall = True
        if no_tx: saw_no_text = True
        if st == 302: moved = moved or ct
        if name == 'direct' and st == 0 and b'Tunnel connection failed: 403' in raw: barred = True; log.append('direct:proxy-403:0B'); break      # the network policy of this machine, not the site: an archive copy would only go round it
        log.append(f'{name}:{st}:{len(tx)}B' + (':wall' if wall else ':NO_TEXT' if no_tx else '') + why)
        if st == 200 and len(tx) >= 1500 and not wall: text, imgs, used = tx, im, name; break
        if name == 'direct' and _js_shell(st, ct, raw, tx):
            rd = _http_render(url)
            if rd: chain.insert(1, ('browser', url, rd))
    attempts = ' '.join(log) + ('' if _fetch_ua() == _UA_DEFAULT else f' ua="{_fetch_ua()}"')      # a changed user agent shows in the evidence
    if text is None and moved:      # neither an answer nor a refusal
        print(f'MOVED {url}: sent on to {moved}\nNOT logged. If that is the page you want: `gmk.py sources fetch {cls} {shlex.quote(moved)}' + (f' --plan {opt["--plan"]}' if opt['--plan'] else '') + f' --quote "verbatim line" --root {shlex.quote(root)}`'); return 2
    if text is None:
        st_tag = 'NO_TEXT' if (saw_no_text and not saw_wall) else 'BLOCKED'
        body = f'URL {url}\nall attempts failed: {attempts}\n'
        _src_store(root, cls, url, f'status={st_tag} attempts={attempts}', body, '-', 'kit-fetch', opt['--plan'], kws, act='BLOCKED')
        if barred:
            import urllib.parse
            q = shlex.quote
            print(f'BLOCKED {url}: this machine cannot reach {urllib.parse.urlsplit(url).hostname} (its own network policy, not the site). Use {_conn_call(url)}, save the result as it is, then `gmk.py sources attach {cls} {q(url)} <saved file> --quote {q(opt["--quote"]) if opt["--quote"] else chr(34) + "<verbatim line>" + chr(34)}' + (f' --plan {opt["--plan"]}' if opt['--plan'] else '') + f' --root {q(root)}`'); return 2
        print(f'{st_tag} {url}: {attempts}\nNEXT (mandatory, no NOT_FOUND from a blocked page): open it in the built-in browser / Chrome, save the page text + a screenshot, then `gmk.py sources attach {cls} {url} --text FILE [--shot PNG] --quote "verbatim line" --root {root}`'); return 2
    hit = _kw_hits(kws, text)
    qt = re.sub(r'\s+', ' ', opt['--quote'] or '').strip()
    qt_ok = len(qt) >= 20 and qt.lower() in re.sub(r'\s+', ' ', text).lower()
    if hit or (qt_ok and not opt['--plan'] and cls != 'patent'):      # a page that never names the gap (or a patent without keyword hit) is off topic, however true the quote
        if not qt_ok:
            sys.exit(f'FAIL gap keyword(s) {hit[:4]} are on the page but --quote is missing/short/not verbatim in the captured text ({len(text)} chars). Saved text to {_src_pending(root, url, text)}; read it, copy one real line (>=20 chars), and re-run. Capture NOT logged.')
        res = 'FOUND'
    else:
        if qt and len(qt) < 20: sys.exit(f'FAIL --quote must be >=20 chars (got {len(qt)}): "{qt}". Capture NOT logged.')
        if len(text) < 4000: sys.exit(f'FAIL page has only {len(text)} chars and none of the keywords {kws[:6]}: too small to conclude NOT_FOUND. Capture NOT logged.')
        res = 'NOT_FOUND'; qt = ''
    hdr = f'status=200 via={used} attempts={attempts} text_bytes={len(text)} img_content={len(imgs)}'
    body = text
    sid = _src_store(root, cls, url, hdr, body, res, 'kit-fetch', opt['--plan'], kws, extra=f'img_content={len(imgs)}')
    if res == 'FOUND':   # quote line goes in the header so audit can re-verify it
        fp = os.path.join(root, 'sources', 'ev', f'{sid}.txt'); raw = _read_text(fp)
        raw = raw.replace('# ---\n', f'# quote: {qt}\n# ---\n', 1); _write_text(fp, raw, newline='\n')
        lp = os.path.join(root, 'sources', 'search_log.tsv'); L = _read_text(lp).splitlines()
        for i, l in enumerate(L):
            if l.startswith(sid + '\t'): c = l.split('\t'); c[6] = sha(fp); L[i] = '\t'.join(c)
        _write_text(lp, '\n'.join(L) + '\n')
    if imgs:
        fp = os.path.join(root, 'sources', 'ev', f'{sid}.txt'); sv = _src_save_imgs(root, sid, url, imgs)
        if sv:
            raw = _read_text(fp).replace('# ---\n', '\n'.join(sv) + '\n# ---\n', 1); _write_text(fp, raw, newline='\n')
            lp = os.path.join(root, 'sources', 'search_log.tsv'); L = _read_text(lp).splitlines()
            for i, l in enumerate(L):
                if l.startswith(sid + '\t'): c = l.split('\t'); c[6] = sha(fp); L[i] = '\t'.join(c)
            _write_text(lp, '\n'.join(L) + '\n')
            print(f'saved {len(sv)}/{len(imgs)} content image(s) next to the evidence: LOOK at them (Read) before concluding')
    if imgs and cls in _IMG_CLASSES: print(f'NOTE {len(imgs)} content image(s) on the page: data may live in them -> `sources attach {cls} {url} --text FILE --shot PNG` (audit FAILs without it)')
    return 0

def _png_dims(b):
    if b[:8] == b'\x89PNG\r\n\x1a\n': import struct; return struct.unpack('>II', b[16:24])
    if b[:2] == b'\xff\xd8':   # JPEG: scan SOF
        import struct; i = 2
        while i < len(b) - 9:
            if b[i] != 0xFF: i += 1; continue
            mk = b[i + 1]
            if mk in (0xC0, 0xC1, 0xC2): return struct.unpack('>HH', b[i + 5:i + 9])[::-1]
            i += 2 + struct.unpack('>H', b[i + 2:i + 4])[0]
    return None

def _conn_call(url):
    """the connector call that brings this URL"""
    import json, urllib.parse
    pdf = urllib.parse.urlsplit(url).path.lower().endswith('.pdf'); return f'your web connector, for example Firecrawl `firecrawl_scrape {json.dumps(dict(url=url, formats=["file" if pdf else "markdown"]))}`' + (' (no file, or over about 8 MB: formats markdown)' if pdf else '')

def _note_url(note): m = re.search(r'https?://[^\s|]+', note); return m.group().rstrip('.,;)') if m else ''

def _src_refetch(root, rest):
    """put a missing file of the manifest back: from its URL, or from FILE; only the recorded sha256 is accepted"""
    ents = load_manifest(os.path.join(root, 'sources', 'manifest.tsv'), root)[0]; at = lambda e: os.path.join(root, e['target']); left = 0; tail = f' --root {shlex.quote(root)}`'
    for sid in rest[:1] or [k for k, e in ents.items() if e['kind'] != 'url' and not os.path.isfile(at(e))]:
        e = ents.get(sid); left += 1
        if not e or e['kind'] == 'url' or len(e['sha']) < 8: print(f'FAIL {sid}: no file with a sha256 under this id in the manifest'); continue
        to = at(e); url = _note_url(e['note'])
        if not os.path.realpath(to).startswith(os.path.realpath(root) + os.sep): print(f'FAIL {sid}: {e["target"]} is outside the project'); continue
        if os.path.exists(to):
            if sha(to).startswith(e['sha'].lower()): left -= 1; print(f'{sid}: {e["target"]} is there, sha256 as recorded')
            else: print(f'FAIL {sid}: {e["target"]} is there and is another file than recorded: move it away first')
            continue
        if rest[1:]:
            with open(_src_path(root, rest[1], 'file', True), 'rb') as fh: b = fh.read()
        elif not url: print(f'FAIL {sid}: no URL in its row: search the web by its name and note ({e["note"]}), then `gmk.py sources refetch {sid} <file>{tail}'); continue
        else:
            st, _, b = _http_get(url, _fetch_ua())
            if st != 200: print(f'FAIL {sid}: {url} gave {st or b.decode(errors="replace")[:80]}. Use {_conn_call(url)}, then `gmk.py sources refetch {sid} <saved file>{tail}'); continue
        safe = re.sub(r'[^\w-]+', '_', sid); rel = f'sources/ev/_pending/{safe}_{hashlib.sha256(b).hexdigest()[:8]}{os.path.splitext(to)[1]}'; new = os.path.join(root, rel); os.makedirs(os.path.dirname(new), exist_ok=True)
        with open(new, 'wb') as fh: fh.write(b)
        h = sha(new)
        if not h.startswith(e['sha'].lower()):
            print(f'FAIL {sid}: another version: recorded sha256 {e["sha"][:12]}, this one is {h[:12]} (kept as {rel}, {sid} unchanged). Read it; to use it: `gmk.py sources add {safe}_2 {rel} --page <N>' + (f' --url {shlex.quote(url)}' if url else '') + tail); continue
        os.makedirs(os.path.dirname(to), exist_ok=True); os.replace(new, to); left -= 1; print(f'restored {sid}: {e["target"]}, sha256 as recorded')
    return int(left > 0)

def _pdf_text(fp):
    """-> (text, '' or what went wrong)"""
    try: rp = subprocess.run(['pdftotext', '-layout', fp, '-'], capture_output=True, text=True, timeout=30, encoding='utf-8', errors='replace')
    except Exception as e: return '', f'pdftotext-{type(e).__name__}'
    return (rp.stdout, '') if rp.returncode == 0 else ('', f'pdftotext-rc={rp.returncode}')

def _pdf_blank(fp):
    """-> True if blank PDF, False if non-blank, None if pdftoppm failed."""
    try:
        r = subprocess.run(['pdftoppm', '-r', '20', '-gray', '-l', '9', fp], capture_output=True, timeout=60)
    except (subprocess.TimeoutExpired, OSError):
        return None
    if r.returncode != 0:
        return None
    return not re.sub(rb'P5\s\d+ \d+\s255\s', b'', r.stdout).strip(b'\xff')

def _pdf_place(root, fp, url):
    """-> (manifest id, path from root, already in the manifest?) for a PDF from this URL. Writes nothing; FAIL when the name is taken or the file is an excerpt."""
    from urllib.parse import unquote, urlsplit
    h = sha(fp); ents = load_manifest(os.path.join(root, 'sources', 'manifest.tsv'), root)[0]; old = next((k for k, e in ents.items() if len(e['sha']) > 7 and h.startswith(e['sha'].lower())), None)
    if old and ents[old]['kind'] == 'excerpt': sys.exit(f'FAIL {old} records this file as an excerpt, not an opened document. Not logged.')
    if old: return old, ents[old]['target'], True
    stem = re.sub(r'\W+$|\.pdf$', '', re.sub(r'[^\w.-]+', '_', unquote(os.path.basename(urlsplit(url).path)))) or 'doc'; rel = f'sources/docs/{stem}.pdf'; to = os.path.join(root, rel)
    if stem in ents or os.path.exists(to) and sha(to) != h: sys.exit(f'FAIL {stem} is already in sources/ and is another file: rename or remove that one first. Not logged.')
    return stem, rel, False

def _pdf_keep(root, fp, url, page, place):
    sid, rel, old = place; to = os.path.join(root, rel)
    if old: return
    os.makedirs(os.path.dirname(to), exist_ok=True)
    if not os.path.exists(to): shutil.copyfile(fp, to)
    cmd_sources(['add', sid, rel, '--page', page, '--url', url, '--root', root])

def _src_pending(root, url, text):
    """text of a page that is not logged yet, for the agent to read and quote"""
    rel = 'sources/ev/_pending/' + hashlib.sha256(url.encode('utf8')).hexdigest()[:12] + '.txt'; pf = os.path.join(root, rel); os.makedirs(os.path.dirname(pf), exist_ok=True)
    _write_text(pf, f'# pending: {url}\n' + text, newline='\n'); return rel

_OK_RX = re.compile(r'200\b.*|ok|true|success|succeeded|complete|completed|done|finished|handled|cached', re.I)

def _conn_fail(x, md):
    """what this level of a connector's result says went wrong, '' = nothing. A status nobody knows counts as a failure."""
    for d in (x, md):
        err = d.get('error') or d.get('isError')
        if err: return str(err)[:200]
        for k, v in d.items():
            if v is not None and (k in ('success', 'ok') or k == 'status' and (d is x or re.match(r'\d', str(v))) or re.fullmatch(r'(?:http_?|page)?status_?code|http_?status|requestStatus', k, re.I)) and not isinstance(v, (dict, list)) and not _OK_RX.fullmatch(str(v).strip()): return f'HTTP {v}' if str(v)[:1].isdigit() else f'{k} {v}'
    return ''

def _conn_pages(raw):
    """Result file of a web connector -> [dict(urls, text, why, cut)]; why = the reason it is no opened page. None = not JSON: a text somebody saved. Known: Firecrawl, TinyFish, Bright Data, Parallel, Apify, bare or as MCP content."""
    import json
    m = re.search(r'=====UNTRUSTED_\w+_BEGIN=====\n(.*)\n=====UNTRUSTED', raw, re.S); raw = (m.group(1) if m else raw).strip(); none = lambda why: [dict(urls=[], text='', why=why, cut=False)]
    if not re.match(r'\{\s*["}]|\[\s*[{"\]]', raw): return None
    try: d = json.JSONDecoder().raw_decode(raw)[0]      # Apify writes a line of its own behind the JSON
    except ValueError: return none('JSON that does not parse (cut or edited?)')
    out = []
    def walk(x, bad):
        if isinstance(x, list):
            for y in x: walk(y, bad)
        if not isinstance(x, dict): return
        sub = lambda k: x[k] if isinstance(x.get(k), dict) else {}; md = sub('metadata'); bad = bad or _conn_fail(x, md)
        urls = [u for u in (md.get('sourceURL'), x.get('url'), x.get('final_url'), md.get('url'), sub('fetch').get('loadedUrl'), sub('crawl').get('loadedUrl')) if isinstance(u, str) and u.startswith('http')]
        k = next((k for k in ('full_content', 'markdown', 'text', 'content', 'html', 'rawHtml', 'body') if isinstance(x.get(k), str) and x[k].strip()), None); errs = x.get('errors') or []
        if k and not urls and (inner := _conn_pages(x[k])) is not None: out.extend(dict(g, why=bad or g['why']) for g in inner); return
        if k or bad and not any(x.get(c) for c in _BOX) or urls and not any(x.get(c) for c in _BOX):
            t = re.sub(r'\r\n?', '\n', x[k]) if k else ''
            t = _html_text(t)[0] if k in ('html', 'rawHtml') else re.sub(r'\\([\\`*_{}\[\]()#+.!|<>~-])', r'\1', t); t = re.sub(r'PHPSESSID=\w+(?:&amp;|&)?', '', t)
            why = bad or next(filter(None, (_conn_fail(v, {}) for v in x.values() if isinstance(v, dict) and v is not md)), '') or str(errs)[:200] * bool(errs)
            why = why or ('' if k else 'an excerpt or a search result, not the page' if any(x.get(e) for e in ('excerpts', 'description', 'snippet')) else 'no text of the page in the result')
            if not why and any(re.search(r'/(?:log-?in|sign-?in|register)\b', u, re.I) for u in urls[1:] if u != urls[0]): why = f'sent on to a login page {urls[-1]}'
            out.append(dict(urls=urls, text=t, why=why, cut=bool(x.get('next') or x.get('truncated')), lang=str(md.get('language')))); return
        errs = errs if isinstance(errs, list) else [errs]; own = [e['url'] for e in errs if isinstance(e, dict) and isinstance(e.get('url'), str)]
        out.extend(dict(urls=[e['url']], text='', why=str(e.get('error') or e)[:200], cut=False) for e in errs if isinstance(e, dict) and isinstance(e.get('url'), str))
        if len(own) < len(errs): bad = bad or f'errors {errs}'[:200]      # which page failed is not said
        n = len(out)
        for c in _BOX: walk(x.get(c), bad)
        for g in out[n:]:
            if set(own) & set(g['urls']): g['why'] = g['why'] or 'its URL is among the errors'
    walk(d, ''); return out or none('JSON with no page in it')
_BOX = ('data', 'results', 'items', 'content', 'pages', 'web', 'news')

def _page_key(u, lang=''):
    """the page a URL names: without http(s), www, case of the host, last slash, order of the query, session id, and the language that the page declares"""
    from urllib.parse import unquote
    m = re.match(r'https?://(?:www\.)?([^/?#]*)([^?#]*)\??([^#]*)', u, re.I)
    if not m: return u, '', []
    h, p, q = m.groups(); p = unquote(p).rstrip('/'); m = re.match(r'/([a-z]{2})(?:[-_][a-z]{2})?(?=/|$)', p, re.I)
    return re.sub(r':(80|443)$', '', h.lower()), p[m.end():] if m and m[1].lower() == lang[:2].lower() else p, sorted(x for x in unquote(q).split('&') if x and not x.startswith('PHPSESSID='))

def _src_attach_cmd(root, rest):
    opt = {'--plan': None, '--text': None}; shots = []; quotes = []; rc = 0; pages = []
    for k, l in {'--shot': shots, '--quote': quotes}.items():
        while k in rest: l.append(_pop_opt_val(rest, k))
    for k in list(opt):
        if k in rest: opt[k] = _pop_opt_val(rest, k)
    cls, *todo = [*rest, *([opt['--text']] if opt['--text'] else [])] or ['']; url = None; files = []
    for x in todo:      # a URL names the file after it; the files of a folder must say theirs: a file name is no URL
        if re.match(r'https?://', x, re.I): url = x; continue
        d = next((d for d in (x, os.path.join(root, x)) if os.path.isdir(d)), None)
        files += [(None, os.path.join(d, f)) for f in sorted(os.listdir(d)) if f[0] != '.' and os.path.isfile(os.path.join(d, f))] if d else [(url, _src_path(root, x, 'file', True))]; url = None
    if not files or url: sys.exit(cmd_sources.__doc__)
    if cls in ('repo', 'project') or cls not in _SRC_CLASSES: sys.exit(f'FAIL class {cls!r} not attachable')
    key = lambda u, g: _page_key(u, g.get('lang', ''))
    for u, f in files:
        raw = _read_text(f, errors='replace'); name = os.path.basename(f); m = re.match(r'\[Resource from .+? at (https?://\S+)\] Binary content \([^)]*\) saved to (\S+)', raw)
        if m: f = _src_path(root, os.path.join(os.path.dirname(f), os.path.basename(m.group(2))), 'file', True)      # Firecrawl says beside the PDF where it came from
        with open(f, 'rb') as fh: _head5 = fh.read(5)
        if _head5 == b'%PDF-':
            tx, why = _pdf_text(f)
            if not why and not tx.strip():
                _b = _pdf_blank(f)
                why = 'a blank PDF' if _b is True else ('pdftoppm failed' if _b is None else '')
            got = [dict(urls=[m.group(1)] if m else [], text=tx, why=why, cut=False, pdf=f)]
        else: got = _conn_pages(raw)
        if got is None: got = [dict(urls=[], text=_html_text(raw)[0] if re.match(r'\s*<(?:!doctype|html)', raw, re.I) else raw, why='', cut=False)]; name = ''
        for g in got: us = g['urls']; g['end'] = next((v for v in us[::-1] if key(v, g) != key(us[0], g)), next(iter(us), None))      # where it was sent on to
        if u and any(g['urls'] for g in got):
            g = max(got, key=lambda g: key(u, g) in [key(v, g) for v in g['urls']])
            got = [g for g in got if g['end'] and key(u, g) == key(g['end'], g)] or [dict(g, why=f'it holds {g["end"] or "another page"}, not {u}: to log that one, put its own URL before the file')]
        elif not u:
            for g in got:
                if g['end'] != next(iter(g['urls']), None): g['why'] = g['why'] or f'it was sent on to {g["end"]}: to log that page, put this URL before the file'
        pages += [(u or next(iter(g['urls']), None), g, name and f'{name} file_sha={sha(f)[:12]}', os.path.basename(f)) for g in got]
    if shots and len(pages) != 1: sys.exit(f'FAIL --shot belongs to one page, this call has {len(pages)}')
    for u, g, src, f in pages:
        try:
            if g['why']: sys.exit(f'FAIL {u or "?"} was not opened: {g["why"]}. Not logged.')
            if not u: sys.exit(f'FAIL no URL for this file ({f}): put the URL before it. Not logged.')
            place = _pdf_place(root, g['pdf'], u) if g.get('pdf') else None
            if place and len(g['text']) < 800:
                _pdf_keep(root, g['pdf'], u, '-', place); rc = rc or 2; print(f'NOT logged as opened: {place[1]} has {len(g["text"])} chars of text (a drawing or a scan). Look at it, then `gmk.py sources add {place[0]} {place[1]} --page <N> --drawing --root {root}` if it shows the wiring'); continue
            qt = _src_attach(root, cls, u, g['text'], quotes, shots, opt['--plan'], src, g['cut'])
            if place: _pdf_keep(root, g['pdf'], u, next((str(i) for i, t in enumerate(g['text'].split('\f'), 1) if qt and qt.lower() in re.sub(r'\s+', ' ', t).lower()), '-'), place)
        except SystemExit as e: print(e.code if len(pages) < 2 or (u or '?') in str(e.code) else f'{e.code} [{u}]', file=sys.stderr); rc = 1
    return rc

def _src_attach(root, cls, url, text, quotes, shots, plan, src, cut):
    if len(text) < 800: sys.exit(f'FAIL page text only {len(text)} chars (<800): the browser did not give the page (login wall / lazy load). Not logged.')
    shot_info = []
    for sp in shots:
        if os.path.isfile(sp):
            with open(sp, 'rb') as fh: b = fh.read()
        else: b = b''
        d = _png_dims(b)
        if len(b) < 10000 or not d or d[0] < 300 or d[1] < 300: sys.exit(f'FAIL screenshot {sp}: need a real PNG/JPEG >=10 KB and >=300x300 (got {len(b)} B, dims {d})')
        shot_info.append((sp, b, d))
    kws = _src_kw(root, cls, url, plan); hit = _kw_hits(kws, text); flat = re.sub(r'\s+', ' ', text).lower()
    qt = next((q for q in (re.sub(r'\s+', ' ', q).strip() for q in quotes) if len(q) >= 20 and q.lower() in flat), '')
    if not hit and _WALL_RX.search(text) and len(text) < 6000: sys.exit('FAIL text looks like a login/captcha wall (no gap keyword on it). Not logged.')
    if hit:
        if not qt: sys.exit(f'FAIL keyword(s) {hit[:4]} on the page but --quote missing/short/not verbatim in the text. Not logged.' + (f' Text in {_src_pending(root, url, text)}: read it, copy one real line (>=20 chars), run again.' if src else ''))
        res = 'FOUND'
    else:
        if cut: sys.exit('FAIL the connector cut this page: no keyword in the part it gave proves nothing, get the rest first. Not logged.')
        if len(text) < 4000 and not qt: sys.exit('FAIL no keyword and the page is <4000 chars: NOT_FOUND needs --quote (verbatim >=20 chars of the real thread text, proves the right page loaded) when 800<=len<4000. Not logged.')
        res = 'NOT_FOUND'
    lp = os.path.join(root, 'sources', 'search_log.tsv'); sid_next = _src_next_id(lp); evd = os.path.join(root, 'sources', 'ev'); os.makedirs(evd, exist_ok=True)
    shot_lines = ''
    for k, (sp, b, d) in enumerate(shot_info, 1):
        ext = '.png' if b[:4] == b'\x89PNG' else '.jpg'; dst = os.path.join(evd, f'{sid_next}_shot{k}{ext}')
        with open(dst, 'wb') as fh: fh.write(b)
        shot_lines += f'# shot: sources/ev/{sid_next}_shot{k}{ext} sha={hashlib.sha256(b).hexdigest()} dims={d[0]}x{d[1]}\n'
    hdr = f'text_bytes={len(text)} shots={len(shot_info)}' + (f' from={src}' if src else '') + (' cut=1' if cut else '')
    sid = _src_store(root, cls, url + '#browser', hdr, text, res, 'browser', plan, kws)
    fp = os.path.join(root, 'sources', 'ev', f'{sid}.txt'); raw = _read_text(fp)
    raw = raw.replace('# ---\n', (f'# quote: {qt}\n' if qt and (res == 'FOUND' or len(text) < 4000) else '') + shot_lines + '# ---\n', 1); _write_text(fp, raw, newline='\n')
    L = _read_text(lp).splitlines()
    for i, l in enumerate(L):
        if l.startswith(sid + '\t'): c = l.split('\t'); c[6] = sha(fp); L[i] = '\t'.join(c)
    _write_text(lp, '\n'.join(L) + '\n'); return qt

def cmd_sources(a):
    """gmk.py sources init|add|check [--root DIR]
      sources init [--root DIR]
      sources add <id> <file_or_url> --page <p> [--url <where it came from>] [--note <txt>] [--drawing | --excerpt] [--not-excerpt "<reason>"] [--root DIR]
        --drawing: you opened this file and it shows the wiring (needs --page) -> kind=drawing, the only kind the Gate line `- schematic: <id>` takes; good everywhere kind=file is.
          A fetched, attached or already added file: the same command with its path (`sources add <id> sources/ev/S001_shot1.png --page 1 --drawing`).
        --excerpt: the file holds a search-engine excerpt or a second-hand retelling, not the document itself -> kind=excerpt:
        `check` refuses it as src of a VERIFIED model, as src_id of a target and as the Gate `schematic:`, under any id, until the file itself changes.
        --not-excerpt "<reason>": --excerpt was a mistake, the file is the opened document itself: the entry becomes file (or drawing) and the reason stays in its note.
        --new-version "<reason>": the id already records another file: without this it is refused; the old sha256 and the reason stay in the note.
      sources check [--root DIR]   sha256 of every file; counts the excerpts; names each missing file with its URL
      sources refetch [<id> [FILE]] [--root DIR]   put missing files back from the URL in their row (or from FILE): only the recorded sha256 is accepted, another version is reported and kept aside
      sources audit [--batroc-strict] [--root DIR]   K-A.1: audit sources/search_log.tsv (anti 'no source' from snippets; --batroc-strict or GMK_BATROC_STRICT=1 fails on the 4 BATROC gates instead of warning): columns
        id class query_or_url action date evidence_file sha256 result note; class in repo|project|designer-forum|build-thread|bench|patent|datasheet|web.
        FAIL: a required class has no row; result=NOT_FOUND or FOUND without action=OPENED; OPENED with evidence_file missing/empty/sha mismatch;
        evidence lacking every >=4-char token of query_or_url; class=repo evidence without a '$ grep' line. Proves a page was opened and saved,
        not that it was read correctly.
      sources plan [--root DIR]    K-A.9: build sources/search_plan.tsv from the Gap tables (DECISIONS.md '## Gap*', sync_map UNVERIFIED/PROXY rows) and from
        the topic/URL leads already named in the Project's own text (e.g. 'topic 83' + forum index.php -> index.php?topic=83.0); one+ rows per class
        (repo|project|designer-forum|build-thread|bench|patent|datasheet|web) with concrete query + domain; prints OPEN/GREP/SEARCH lines still TODO.
      sources grep [PATTERN] [--plan Pnn] [--root DIR]   run the repo grep (docs, sources, DECISIONS, sync_map, tests) and log it (evidence has the '$ grep' line)
      sources log <class> <url_or_query> --evidence FILE --result FOUND|NOT_FOUND [--plan Pnn] [--note TXT] [--root DIR]
        copy the saved page text to sources/ev/, add the sha256 row to search_log.tsv; with --plan the evidence must contain a keyword of that row's gap.
        L50: for every class except repo/project this stamps tool=manual (agent-pasted text) which `sources audit` REFUSES -> use fetch/attach.
      sources fetch <class> <url> [--plan Pnn] [--quote "verbatim >=20 chars"]   the KIT downloads the page (direct -> Wayback; direct only when this machine's own network refuses the host), strips HTML,
        records status/bytes/attempts/body_sha, decides FOUND/NOT_FOUND itself (keyword on page => --quote must be a real line of the captured text;
        NOT_FOUND only from a >=4000-char page). With Playwright installed (optional: pip install playwright && playwright install chromium) a page that
        only fills in with JavaScript is rendered after `direct`, if robots.txt allows; a 403, bot check or login is never retried with it. All attempts fail => BLOCKED/NO_TEXT row (NO_TEXT counts for nothing) + rc 2: go to the browser and `attach`.
      sources attach <class> [<url>] FILE|FOLDER ... [--shot PNG ...] [--quote ".." ...] [--plan Pnn]   what a browser or a web connector saved (`--text FILE` = FILE):
        its JSON result as it is (one or more pages, the URL is read from it) or the page text (URL before the file); one --quote per page. Excerpts, search results, an HTTP error are refused.
        A PDF: text by pdftotext, the file kept in sources/docs/ and in manifest.tsv; without text (a drawing, a scan) it is kept, not logged, rc 2. A blank one is refused.
        text >=800 chars, not a login wall, shots = real PNG/JPEG >=10KB >=300x300; row target = <url>#browser, tool=browser.
        `sources audit` (so check --release): tool must be kit-fetch|browser|kit-grep|project_search; body_sha re-verified; FOUND needs the quote inside the
        page; a kit-fetch page with content images in designer-forum|build-thread|bench needs them downloaded by the kit (`# img:` lines) or a paired attach with a shot. Escape: DECISIONS.md line
        `ACCEPT_SRC S0nn: reason >=15 chars`."""
    import datetime
    a = list(a)
    root = '.'
    if '--root' in a:
        root = _pop_opt_val(a, '--root')
    if not a or a[0] not in ('init', 'add', 'check', 'audit', 'plan', 'log', 'grep', 'fetch', 'attach', 'refetch'): sys.exit(cmd_sources.__doc__)
    mode = a[0]; rest = a[1:]
    if mode == 'plan': sys.exit(_src_plan_cmd(root))
    if mode == 'log': sys.exit(_src_log_cmd(root, rest))
    if mode == 'grep': sys.exit(_src_grep_cmd(root, rest))
    if mode == 'fetch': sys.exit(_src_fetch_cmd(root, rest))
    if mode == 'attach': sys.exit(_src_attach_cmd(root, rest))
    if mode == 'refetch': sys.exit(_src_refetch(root, rest))
    if mode == 'audit':
        b_strict = '--batroc-strict' in rest
        rest = [x for x in rest if x != '--batroc-strict']
        env_strict = (os.environ.get('GMK_BATROC_STRICT') or '').strip().lower() in ('1', 'true', 'yes', 'on')
        use_strict = b_strict or env_strict
        n, bad = _sources_audit(root, batroc_strict=use_strict)
        if not use_strict:
            _, bad_all = _sources_audit(root, batroc_strict=True)
            for w in [x for x in bad_all if x.startswith('GATE_') and x not in bad]:
                print('WARN ' + w)
        for b in bad: print('FAIL ' + b)
        print(f'sources audit {"FAIL" if bad else "PASS"}: {n} row(s), {len(bad)} problem(s)' + (f'  NEXT: gmk.py sources plan --root {root}' if bad else ''))
        sys.exit(1 if bad else 0)
    mp = os.path.join(root, 'sources', 'manifest.tsv')
    if mode == 'init':
        os.makedirs(os.path.dirname(mp), exist_ok=True)
        if not os.path.exists(mp):
            shutil.copy(os.path.join(KIT, 'templates', 'sources_manifest.tsv'), mp)
        sl = os.path.join(root, 'sources', 'search_log.tsv')
        if not os.path.exists(sl): shutil.copy(os.path.join(KIT, 'templates', 'search_log.tsv'), sl)
        print(f'sources manifest ready: {mp} (do not package sources/ binaries into releases)')
        return
    if mode == 'check':
        entries, errs = load_manifest(mp, root)
        for k, e in entries.items():
            if e['kind'] != 'url' and not os.path.isfile(os.path.join(root, e['target'])): u = _note_url(e['note']); print(f'MISSING {k}: {e["target"]} from {u or "no URL recorded, search by name"}: `gmk.py sources refetch {shlex.quote(k)}{"" if u else " <file>"} --root {shlex.quote(root)}`', flush=True)
        if errs: sys.exit('FAIL sources: ' + ' | '.join(errs))
        ex = sorted(k for k, e in entries.items() if e['kind'] == 'excerpt')
        print(f'sources PASS ({len(entries)} entries' + (f', {len(ex)} excerpt, not an opened document: {" ".join(ex)}' if ex else '') + ')')
        return
    page, note = '-', ''
    if '--page' in rest:
        page = _pop_opt_val(rest, '--page')
    if '--note' in rest:
        note = _pop_opt_val(rest, '--note')
    url = _pop_opt_val(rest, '--url') if '--url' in rest else ''
    if url and _note_url(url) != url: sys.exit(f'FAIL --url {url!r}: give the full http(s) address the file came from')
    new = ' '.join(_pop_opt_val(rest, '--new-version').split()) if '--new-version' in rest else None
    if new is not None and not re.search(r'\w{2}', new): sys.exit('FAIL --new-version "<reason>" needs the reason: what changed between the two files')
    undo = None
    if '--not-excerpt' in rest:
        i = rest.index('--not-excerpt'); undo = ' '.join(re.sub(r'<[^>]*>', '', (rest[i + 1:i + 2] or [''])[0]).split()); del rest[i:i + 2]
        if '--excerpt' in rest: sys.exit('FAIL --not-excerpt and --excerpt exclude each other')
        if not re.search(r'\w{2}', undo) or undo.startswith('--'): sys.exit('FAIL --not-excerpt "<reason>" needs the reason: what this file is and why --excerpt was a mistake')
    excerpt, drawing = '--excerpt' in rest, '--drawing' in rest; rest = [x for x in rest if x not in ('--excerpt', '--drawing')]
    if len(rest) != 2: sys.exit(cmd_sources.__doc__)
    if excerpt and drawing: sys.exit('FAIL --drawing and --excerpt exclude each other: an excerpt is not an opened drawing')
    if drawing and not page_ok(page): sys.exit(f'FAIL --drawing needs --page <page or sheet of the drawing> (got {page!r})')
    sid, tgt = rest
    if not os.path.exists(mp):
        os.makedirs(os.path.dirname(mp), exist_ok=True)
        shutil.copy(os.path.join(KIT, 'templates', 'sources_manifest.tsv'), mp)
    if re.match(r'https?://', tgt, re.I):
        if excerpt or drawing or undo: sys.exit(f'FAIL {"--excerpt" if excerpt else "--drawing" if drawing else "--not-excerpt"} needs a file on disk ({"the excerpt text" if excerpt else "the drawing you opened" if drawing else "the document you opened"}), not a URL')
        kind, h, rel = 'url', '-', tgt
    else:
        fp = _src_path(root, tgt, 'source file')
        root_, src_ = os.path.realpath(root), os.path.realpath(os.path.dirname(mp)); mine_ = None
        if not os.path.realpath(fp).startswith((root_ + os.sep, src_ + os.sep)):      # MP566 trial, row 1: a file from outside the project is copied in, or the manifest points at a place the project does not carry
            to = os.path.join(root, 'sources', os.path.basename(fp))
            if os.path.exists(to) and sha(to) != sha(fp): sys.exit(f'FAIL sources/{os.path.basename(fp)} is already there and is another file: rename yours, then add it')
            if not os.path.exists(to): shutil.copyfile(fp, to); mine_ = to; print(f'copied {tgt} -> sources/{os.path.basename(fp)}')
            fp = to
        kind, h, rel = 'excerpt' if excerpt else 'drawing' if drawing else 'file', sha(fp), os.path.relpath(fp, root).replace('\\', '/')
        err = drawing_err(root, rel, _ledger_text(root)) if drawing else None
        if err:
            if mine_: os.remove(mine_)
            sys.exit(f'FAIL {sid}: {err}')
    with open(mp, encoding='utf8') as fh: lines = fh.readlines()
    mine, others = [], []
    for ln in lines:
        c = [x.strip() for x in ln.split('\t')]
        if len(c) >= 7 and not c[0].startswith('#'): (mine if c[0] == sid else others).append(c)
    same = lambda c: h != '-' and c[4] not in ('', '-') and h.startswith(c[4].lower())
    fix = lambda i_: f'`gmk.py sources add {shlex.quote(i_)} {shlex.quote(rel)} --page {shlex.quote(page) if page_ok(page) else "<N>"}{" --drawing" if drawing else ""} --not-excerpt "<reason>"' + ('' if root in ('.', '') else f' --root {shlex.quote(root)}') + '`'
    if undo and not any(c[1] == 'excerpt' and same(c) for c in mine): sys.exit(f'FAIL {sid} is not recorded as an excerpt of this file: leave out --not-excerpt')
    for c in mine if not undo else ():
        if c[1] == 'excerpt' and not excerpt and (kind == 'url' or same(c)): sys.exit(f'FAIL {sid} is recorded as an excerpt' + (' and the file has not changed' if kind != 'url' else '') + ': open the source itself, save it, then add that file' + (f'. The file is that source and --excerpt was a mistake: {fix(sid)}' if kind != 'url' else ''))
    for c in others if not undo else ():                             # the same mistake under a second id: `sources check` names it until that one is corrected too
        if same(c) and (c[1] == 'excerpt') != excerpt: sys.exit(f'FAIL the same file is recorded as kind={c[1]} under {c[0]}: ' + ('an excerpt stays one under any id; open the source itself, save it, then add that file; --excerpt was a mistake: ' + fix(c[0]) if not excerpt else f'one file is one thing, change that entry: sources add {c[0]} {rel} --excerpt'))
    was = next((c for c in mine if c[1] != 'excerpt' and c[4] not in ('', '-') and not same(c)), None)      # what cites this id was read from the old file
    if was and new is None:
        if kind != 'url' and mine_: os.remove(mine_)
        sys.exit(f'FAIL {sid} records another file ({was[2]}, sha256 {was[4][:12]}; this one is {h[:12]}): add this one under a new id, or `--new-version "<reason>"` if it replaces the old one and what cites {sid} was read again')
    note = note or next((c[6] for c in mine if same(c)), '-')       # marking an entry again keeps what was written about it
    if url and url not in note: note = url + (f' | {note}' if note not in ('', '-') else '')
    if undo: note = f'was excerpt: {undo}' + (f' | {note}' if note not in ('', '-') else '')
    if was: note = f'was sha256 {was[4][:12]}: {new}' + (f' | {note}' if note not in ('', '-') else '')
    dt = datetime.date.today().isoformat()
    row = f'{sid}\t{kind}\t{rel}\t{dt}\t{h}\t{page}\t{note}\n'
    at = [i for i, ln in enumerate(lines) if ln.strip() and not ln.lstrip().startswith('#') and ln.split('\t', 1)[0].strip() == sid]; replaced = bool(at)
    if replaced: lines[at[0]] = row; lines = [ln for i, ln in enumerate(lines) if i not in at[1:]]
    else:
        if lines and not lines[-1].endswith('\n'): lines[-1] += '\n'
        lines.append(row)
    with open(mp, 'w', encoding='utf8') as f:
        f.writelines(lines)
    print(f'{"updated" if replaced else "added"} {sid} ({kind}, sha={h[:8]}) -> {mp}')
