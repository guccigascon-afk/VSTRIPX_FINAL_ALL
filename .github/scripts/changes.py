#!/usr/bin/env python3
"""CI scope: from the changed files decide which jobs run. Usage: changes.py [BASE HEAD]; no args or a bad range = run everything.
Writes key=value lines to $GITHUB_OUTPUT (or stdout). Add a gear = add a root dir `<name>_gate/` (optional `CI_ARGS` = args for `gmk.py check`); no edit here."""
import glob, json, os, re, subprocess, sys

IGNORE = [r'^START_HERE\.md$', r'^gearmodkit/STATE\.md$', r'^gearmodkit/refs/', r'^gearmodkit/evidence/',
          r'^gearmodkit/docs/(?!HANDOFF\.md$)', r'/CASE_STUDY\.md$']          # nothing in CI reads these (selftest reads docs/HANDOFF.md)
PRODUCT = [r'^vstripx_src/', r'^mp573_gate/', r'^donors/', r'^gearmodkit/kit/templates/', r'^gearmodkit/VDLTS500_0_1_6/']
TS500WIN = [r'^gearmodkit/VDLTS500_0_1_6/']
BRIDGEWIN = [r'^gearmodkit/kit/', r'^gearmodkit/fixtures/']
SELFTEST_EXTRA = [r'^mp573_gate/']        # selftest F10 copies mp573_gate (test_audit_fixes.py)

def hit(pats, files): return any(re.search(p, f) for p in pats for f in files)

def changed(argv):
    if len(argv) == 3 and not set(argv[1]) <= {'0'}:
        r = subprocess.run(['git', 'diff', '--name-only', argv[1], argv[2]], capture_output=True, text=True)
        if r.returncode == 0: return [f for f in r.stdout.split('\n') if f]
    return None

files = changed(sys.argv)
gears_all = sorted(os.path.basename(d) for d in glob.glob('*_gate') if os.path.isdir(d))
if files is None or any(f.startswith('.github/') for f in files):
    out = dict(kit='true', gears=gears_all, product='true', ts500win='true', bridgewin='true')
else:
    files = [f for f in files if not hit(IGNORE, [f])]
    core = any(f.startswith('gearmodkit/') for f in files)
    out = dict(kit=core or hit(SELFTEST_EXTRA, files), product=hit(PRODUCT, files), ts500win=hit(TS500WIN, files), bridgewin=hit(BRIDGEWIN, files),
               gears=gears_all if core else [g for g in gears_all if any(f.startswith(g + '/') for f in files)])
res = {k: (json.dumps(v) if k == 'gears' else str(bool(v)).lower() if not isinstance(v, str) else v) for k, v in out.items()}
lines = [f'{k}={v}' for k, v in res.items()]
print('\n'.join(lines))
if os.environ.get('GITHUB_OUTPUT'):
    open(os.environ['GITHUB_OUTPUT'], 'a').write('\n'.join(lines) + '\n')
