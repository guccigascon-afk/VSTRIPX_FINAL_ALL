#!/usr/bin/env python3
"""`gmk.py spice ac` cannot run away and sweeps parts and configs. Usage: test_spice_sweeps.py <gmk.py>.
A: a sweep shorter than one step per decade (ngspice never ends it and eats the RAM); the memory ceiling of every ngspice run.
B: --sens moves parts, map fixtures and tube/transistor parameters. C: --config / --at table. Needs ngspice for all but the ceiling itself.
Every child runs under its own 2 GB / 25 s CPU limit and in its own process group: a missing fix fails the test, it does not eat the machine."""
import math, os, re, shutil, signal, subprocess, sys, tempfile, unittest

GMK = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'tools', 'gmk.py')
TOOLS = os.path.dirname(GMK)
FX = os.path.join(os.path.dirname(os.path.dirname(TOOLS)), 'fixtures', 'bridge_suite')
NG = shutil.which('ngspice_con') or shutil.which('ngspice')
POSIX = os.name != 'nt'
needs_ng = unittest.skipUnless(NG, 'NOT RUN: ngspice not installed')
needs_linux = unittest.skipUnless(sys.platform == 'linux', 'NOT RUN: the memory ceiling is only certain on Linux (macOS may refuse it, Windows has none)')
RC = '.section M 1\nR1 R 10k 1=IN 2=OUT\nC1 C 10n 1=OUT 2=0V\n'
RUNAWAY = 'x\nV1 IN 0 dc 0 ac 1\nR1 IN OUT 10k\nC1 OUT 0 10n\n.control\nac dec 2 1000 1100\nwrdata h.txt v(out)\n.endc\n.end\n'


def rc_db(f, r=1e4, c=1e-8): return -10 * math.log10(1 + (2 * math.pi * f * r * c) ** 2)


def rd(name):
    with open(os.path.join(FX, name), encoding='utf-8') as f: return f.read()


def points(out): return [[float(x) for x in l.split(',')] for l in out.splitlines() if re.match(r'\d[\d.e+]*,', l)]


def cap():
    import resource
    resource.setrlimit(resource.RLIMIT_AS, (2_000_000 * 1024, 2_000_000 * 1024)); resource.setrlimit(resource.RLIMIT_CPU, (25, 25))


class Base(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix='gmk_sweep_'); self.addCleanup(shutil.rmtree, self.d, True)
        self.net = self.put('rc.net', RC)

    def put(self, name, text):
        p = os.path.join(self.d, name)
        with open(p, 'w', encoding='utf-8') as f: f.write(text)
        return p

    def py(self, *a, timeout=30, **env):
        p = subprocess.Popen([sys.executable, '-X', 'utf8', '-I', *a], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding='utf-8', errors='replace',
                             cwd=self.d, env={**os.environ, **env}, **({'preexec_fn': cap, 'start_new_session': True} if POSIX else {}))
        try: out, err = p.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            os.killpg(p.pid, signal.SIGKILL) if POSIX else p.kill()      # the group: ngspice must not outlive gmk.py
            p.communicate(); self.fail(f'no end after {timeout} s: {" ".join(a)[-160:]}')
        return p.returncode, out, err

    def ac(self, *a, net=None, **k): return self.py(GMK, 'spice', 'ac', net or self.net, '--in', 'IN', '--out', 'OUT', *a, **k)

    def one_line(self, rc, err, want_rc, *words):
        self.assertEqual(rc, want_rc, err[-600:])
        self.assertEqual(len(err.strip().splitlines()), 1, err[-600:])
        for w in ('FAIL', *words): self.assertIn(w, err)


class Range(Base):
    @needs_ng
    def test_the_decade_sweep_keeps_its_ends_in_every_position(self):
        """9 of the 360 ranges f0:10*f0:1 (all of them by hand once): one step per decade is one step at each f0."""
        for f0 in (1.1, 1.3, 1.9, 2.3, 47, 110, 330, 1300, 7700):
            with self.subTest(f0):
                rc, out, err = self.ac('--f', f'{f0}:{10 * f0!r}:1', timeout=8)
                self.assertEqual((rc, [x[0] for x in points(out)]), (0, [f0, 10 * f0]), out + err)

    @needs_ng
    def test_narrow_sweep_returns_its_ends(self):
        for rng, want in (('1000:1100:2', [1000, 1100]), ('100:1000:1', [100, 1000]), ('1000:1590:5', [1000, 1590]), ('1000:1000:2', [1000]),
                          # one step on paper, a hair under it in floating point (ngspice reads the 12 printed digits)
                          ('1.2:12:1', [1.2, 12]), ('1000:2154.4346900318843:3', [1000, 2154.4346900318843]), ('1000:1258.9254117941673:10', [1000, 1258.9254117941673]),
                          ('1000:1584.893192461114:5', [1000, 1584.893192461114]), ('1000:1000.0000001:2', [1000, 1000.0000001]), ('1000:1000.0000000001:2', [1000])):
            with self.subTest(rng):
                rc, out, err = self.ac('--f', rng, timeout=8)
                self.assertEqual(rc, 0, out + err)
                p = points(out); self.assertEqual([x[0] for x in p], [float(f'{f:.6g}') for f in want])
                for f, db, _ in p: self.assertAlmostEqual(db, rc_db(f), delta=0.001)

    @needs_ng
    def test_wide_sweep_keeps_its_grid(self):
        rc, out, err = self.ac('--f', '10:10000:48')
        self.assertEqual((rc, len(points(out))), (0, 145), err)

    def test_bad_range_is_one_line(self):
        for rng in ('1100:1000:2', '0:100:2', '1000:1100:x', '1000:1100', '10:40000:4000'):
            with self.subTest(rng):
                rc, _, err = self.ac('--f', rng, timeout=8); self.one_line(rc, err, 2, '--f')


class Ceiling(Base):
    BIG = "import sys\ntry: bytearray(600 * 2**20)\nexcept MemoryError: sys.exit(\"can't allocate\")\nprint('ok')"

    def call(self, body, mb):
        return self.py('-c', f'import sys; sys.path.insert(0, {TOOLS!r}); import fit_curve; from gmk import core, spice; ' + body, GMK_MEM_MB=mb)

    @needs_linux
    def test_child_is_limited_not_the_kit(self):
        run = f'r = core.run_cmd([sys.executable, "-c", {self.BIG!r}], mem=True, exit_on_error=True); print(r.stdout.strip())'
        rc, _, err = self.call(run, '300'); self.one_line(rc, err, 3, '300 MB', 'GMK_MEM_MB')
        rc, out, err = self.call(run, '1500'); self.assertEqual((rc, out.strip()), (0, 'ok'), err)

    @unittest.skipUnless(POSIX, 'NOT RUN: needs /bin/sh')
    def test_no_ceiling_no_claim(self):
        """out of memory where no ceiling was set (Windows; a system that refuses `ulimit -v`): the line must not name one."""
        die = 'r = core.run_cmd([sys.executable, "-c", "import sys; sys.exit(\\"cannot allocate\\")"], mem=True, exit_on_error=True)'
        rc, _, err = self.call(die, '1500'); self.one_line(rc, err, 3, 'ran out of memory')
        if sys.platform == 'linux': self.assertIn('1500 MB', err)
        rc, _, err = self.call('import resource; resource.setrlimit(resource.RLIMIT_AS, (1900 * 2**20,) * 2); ' + die, '3000')       # /bin/sh cannot raise the limit it inherits: refused
        self.one_line(rc, err, 3, 'ran out of memory', 'no ceiling'); self.assertNotIn('3000 MB', err)
        rc, _, err = self.call('import os; os.name = "nt"; ' + die, '1500')
        self.one_line(rc, err, 3, 'ran out of memory', 'no ceiling'); self.assertNotIn('1500 MB', err)

    @needs_ng
    @needs_linux
    def test_runaway_ngspice_dies_with_one_line(self):
        for body in (f'spice.run_ngspice({RUNAWAY!r})', f'fit_curve._run_wrdata_batch({NG!r}, {self.d!r}, {RUNAWAY!r}.splitlines())'):
            with self.subTest(body[:20]):
                rc, _, err = self.call(body, '300'); self.one_line(rc, err, 3, 'ngspice', '300 MB')

    def test_bad_ceiling_is_refused(self):
        rc, _, err = self.call('core.run_cmd([sys.executable, "-c", "0"], mem=True)', 'lots'); self.one_line(rc, err, 2, 'GMK_MEM_MB')


def table(out):
    """rows of the --sens table: {ref: [value, broad, peak, dip, verdict]}"""
    rows = {}
    for l in out[out.index('# sens '):].splitlines()[2:]:
        if l.startswith('#'): break
        f = l.split(maxsplit=5)
        if len(f) == 6 and f[0] != '...': rows[f[0]] = [float(x) for x in f[1:5]] + [f[5]]
    return rows


@needs_ng
class Sens(Base):
    PASSIVE = ('.section M 1\nRS R 600 1=IN 2=A\nC1 C 100n 1=A 2=B\nL1 L 100m 1=B 2=C\nR2 R 1k 1=C 2=0V\nC2 C 47n 1=C 2=0V\n'
               'T1 XFMR 1:2 P1_TOP=C P1_BOTTOM=0V S1_TOP=OUT S1_BOTTOM=0V\nRL R 10k 1=OUT 2=0V\n')
    MAP = 'T1_LM\t-\tt\tt\t2\nT1_DCR_P\t-\tt\tt\t50\nT1_DCR_S\t-\tt\tt\t200\nT1_K\t-\tt\tt\t0.999\nV_ELSE\t-\tt\tt\t15\n'

    def dev(self, a, b):
        """broad / peak / dip of FR b against FR a, computed by the kit's `ear` rule on two csv files."""
        rc, out, err = self.py('-c', f'import sys; sys.path.insert(0, {TOOLS!r}); from gmk.ear import fr_dev, read_fr; A = read_fr({a!r}); B = read_fr({b!r}); '
                               '_, _, w, n = fr_dev(A[0], A[1], B[0], B[1]); print(abs(w).max(), max(n.max(), 0), max(-n.min(), 0))')
        self.assertEqual(rc, 0, err); return [float(x) for x in out.split()]

    def test_passive_equals_gmk_ac_sens(self):
        net, mp = self.put('p.net', self.PASSIVE), self.put('m.tsv', self.MAP)
        rc, a, err = self.py(GMK, 'ac', net, '--map', mp, '--in', 'IN', '--out', 'OUT', '--sens', '20%'); self.assertEqual(rc, 0, err)
        rc, b, err = self.ac('--map', mp, '--sens', '20%', net=net); self.assertEqual(rc, 0, b + err)
        ta, tb = table(a), table(b)
        self.assertEqual({'RS', 'C1', 'L1', 'R2', 'C2', 'RL'} & set(ta), {'RS', 'C1', 'L1', 'R2', 'C2', 'RL'} & set(tb), b)
        self.assertGreaterEqual(len(set(ta) & set(tb)), 5)
        for r in set(ta) & set(tb):
            for x, y in zip(ta[r][:4], tb[r][:4]): self.assertAlmostEqual(x, y, delta=0.01, msg=r)
            self.assertEqual(ta[r][4], tb[r][4])
        self.assertIn('T1_K', b); self.assertIn('T1_LM', b)              # map fixtures are moved too, K by its leakage (1 + 20 % would be a coupling above 1)
        self.assertNotIn('V_ELSE', tb); self.assertRegex(b, r'without effect[^\n]*V_ELSE')

    def test_tube_stage_equals_runs_on_edited_files(self):
        f = {n: rd(n) for n in ('triode_12ax7.net', 'models.lib', 'sync_map.tsv')}
        def run(tag, *extra, **ch):
            t = {n: ch[n.split('.')[-1]](x) if n.split('.')[-1] in ch else x for n, x in f.items()}
            for n, new in t.items(): self.assertTrue(new != f[n] or n.split('.')[-1] not in ch, f'{tag}: edit did nothing')
            p = {n: self.put(f'{tag}_{n}', x) for n, x in t.items()}; csv = os.path.join(self.d, tag + '.csv')
            rc, out, err = self.ac('--models', p['models.lib'], '--map', p['sync_map.tsv'], '--csv', csv, *extra, net=p['triode_12ax7.net'], timeout=60)
            self.assertEqual(rc, 0, out + err); return csv, out
        base, out = run('base', '--sens', '20%'); t = table(out)
        card = re.search(r'(?im)^\.model 12AX7 .*$', f['models.lib']).group(0); mu = float(re.search(r'\bMU=([\d.]+)', card).group(1))
        edits = {'RP': ('net', lambda k: lambda x: x.replace('RP R 100k', f'RP R {round(100 * k)}k')),
                 '12AX7.MU': ('lib', lambda k: lambda x: x.replace(card, card.replace(f'MU={mu:g}', f'MU={mu * k:.9g}'))),
                 'BPLUS': ('tsv', lambda k: lambda x: x.replace('UNVERIFIED\t250', f'UNVERIFIED\t{250 * k:g}'))}
        for ref, (part, ed) in edits.items():
            self.assertIn(ref, t, out)
            d = [self.dev(base, run(f'e{k}', **{part: ed(k)})[0]) for k in (1.2, 0.8)]
            for i in range(3): self.assertAlmostEqual(t[ref][1 + i], max(x[i] for x in d), delta=0.002, msg=ref)
        self.assertGreater(t['12AX7.MU'][1], 0.5)

    def test_what_is_not_moved_is_named(self):
        """a part or map row without a row in the table is not a part without influence: each one is named."""
        net = self.put('n.net', '.section M 1\nR1 R 10k 1=IN 2=A\nC1 C 10n 1=A 2=0V\nR9 R 10k 1=A 2=-\nP1 POT 10k HI=A W=B LO=0V\nU1 TL071 TL071 2=OUT 3=B 4=V- 6=OUT 7=V+\n'
                       'T1 XFMR 1:2 P1_TOP=OUT P1_BOTTOM=0V S1_TOP=O2 S1_BOTTOM=0V\nT2 XFMR 1:1 P1_TOP=O2 P1_BOTTOM=0V S1_TOP=O3 S1_BOTTOM=0V\nRL R 10k 1=O3 2=0V\n')
        mp = self.put('n.tsv', 'T1_LM\t-\tt\tt\t2\nT1_K\t-\tt\tt\t1\nT1_DCR_P\t-\tt\tt\t0\nV_ELSE\t-\tt\tt\t15\n')
        rc, out, err = self.py(GMK, 'spice', 'ac', net, '--in', 'IN', '--out', 'O3', '--map', mp, '--sens', '20%'); self.assertEqual(rc, 0, out + err)
        self.assertRegex(out, r'(?m)^# parts not in the table: P1 R9 T2 U1( |$)'); self.assertRegex(out, r'(?m)^# map rows at 0 or K = 1[^\n]*: T1_K T1_DCR_P$')
        self.assertRegex(out, r'without effect[^\n]*: V_ELSE$|without effect[^\n]*: V_ELSE\n')

    def test_transistor_card_is_moved(self):
        a = [os.path.join(FX, 'ce_bjt.net'), '--models', os.path.join(FX, 'models.lib'), '--map', os.path.join(FX, 'sync_map.tsv')]
        rc, out, err = self.ac(*a[1:], '--sens', '20%', net=a[0], timeout=60)
        self.assertEqual(rc, 0, out + err); self.assertIn('2N3904.BF', out); self.assertIn('RC', table(out))

    def test_gmk_ac_names_the_command_for_a_tube(self):
        tube = os.path.join(FX, 'triode_12ax7.net'); bridged = self.put('t.net', rd('triode_12ax7.net') + 'RX R 10M 1=G 2=P\n')
        want = lambda n: f'`gmk.py spice ac {n} --in IN --out OUT --models <lib> --map m.tsv --sens 20%`'       # the tube cuts the path / lies on it
        self.put('m.tsv', 'BPLUS\t-\tt\tt\t250\n')
        for net, code in ((tube, 1), (bridged, 2)):
            rc, _, err = self.py(GMK, 'ac', net, '--in', 'IN', '--out', 'OUT', '--map', 'm.tsv', '--sens', '20%')
            self.assertEqual(rc, code, err); self.assertIn('V1', err); self.assertIn(want(net), err)

    def test_bad_tolerance_is_one_line(self):
        for tol in ('abc', '20', '100%', '0', '-5%', 'nan'):
            for cmd in (('ac',), ('spice', 'ac')):
                with self.subTest((tol, cmd)):
                    rc, _, err = self.py(GMK, *cmd, self.net, '--in', 'IN', '--out', 'OUT', '--sens', tol); self.one_line(rc, err, 1, '--sens')

    def test_a_variant_without_a_result_is_not_silent(self):
        body = ('from gmk import spice; real = spice.ac_run\n'
                'def ac_run(text):\n    if "CC1 OUT 0 1.2e-08" in text: raise SystemExit("FAIL ngspice:")\n    return real(text)\n'
                f'spice.ac_run = ac_run; spice.cmd_spice(["ac", {self.net!r}, "--in", "IN", "--out", "OUT", "--sens", "20%"])')
        rc, out, err = self.py('-c', f'import sys; sys.path.insert(0, {TOOLS!r}); ' + body)
        self.one_line(rc, err, 1, 'C1'); self.assertIn('R1', table(out))


class Config(Base):
    """An RC low-pass whose C is picked by a switch and whose level is a pot: the gain at any frequency has a closed form."""
    NET = '.section M 1\nR1 R 10k 1=IN 2=A\nSW1 SWITCH - C=A HI=X LO=Y\nC1 C 10n 1=X 2=0V\nC2 C 47n 1=Y 2=0V\nP1 POT 1G HI=A W=OUT LO=0V\n'
    AT = (15, 1000, 30000)

    def setUp(self):
        super().setUp(); self.sw = self.put('sw.net', self.NET)

    def want(self, c, x, f): return rc_db(f, 1e4, c) + 20 * math.log10(x)

    def rows(self, out): return {f[0]: [float(x) for x in f[1:]] for f in (l.split() for l in out.splitlines()) if len(f) == 4 and re.fullmatch(r'[+-]\d+\.\d+', f[1])}

    @needs_ng
    def test_one_row_per_config(self):
        rc, out, err = self.ac('--config', 'DARK=SW1=LO;OPEN=SW1=HI,P1=0.1', '--set', 'P1=0.5', '--at', '15,1000,30000', '--csv', 'fr.csv', '--f', '10:100000:24', net=self.sw)
        self.assertEqual(rc, 0, out + err); t = self.rows(out)
        self.assertEqual(list(t), ['DARK', 'OPEN'], out); self.assertRegex(out, r'config +15 Hz +1000 Hz +30000 Hz')
        for name, c, x in (('DARK', 47e-9, 0.5), ('OPEN', 10e-9, 0.1)):                 # --set is the default, a config's own value wins (same as dk bridge)
            for f, db in zip(self.AT, t[name]): self.assertAlmostEqual(db, self.want(c, x, f), delta=0.01, msg=(name, f))
            with open(os.path.join(self.d, f'fr_{name}.csv'), encoding='utf-8') as fh: txt = fh.read()
            self.assertIn(f'P1={x}', txt.splitlines()[0]); p = points(txt); self.assertEqual(len(p), 97)
            for f, db, _ in p[::12]: self.assertAlmostEqual(db, self.want(c, x, f), delta=0.01)
        self.assertFalse(os.path.exists(os.path.join(self.d, 'fr.csv')))

    @needs_ng
    def test_at_alone_is_one_row(self):
        rc, out, err = self.ac('--at', '15,1000,30000')
        self.assertEqual(rc, 0, out + err); (row,) = self.rows(out).values()
        for f, db in zip(self.AT, row): self.assertAlmostEqual(db, rc_db(f), delta=0.001)

    def test_bad_requests_are_one_line(self):
        for a, words in ((('--config', 'A=SW1=HI', '--sens', '20%'), ('--sens', '--config')), (('--at', '1000', '--sens', '20%'), ('--sens', '--at')), (('--config', 'A'), ('--config', 'NAME=SET')),
                         (('--config', 'A=SW1=HI;A=SW1=LO'), ('--config', 'twice')), (('--config', '../A=SW1=HI'), ('--config',)), (('--config', 'A=SW1'), ('--config',)),
                         (('--at', '15,x'), ('--at',)), (('--at', '0'), ('--at',))):
            with self.subTest(a):
                rc, _, err = self.ac(*a, net=self.sw); self.one_line(rc, err, 2, *words)

    @needs_ng
    def test_a_wrong_config_is_named(self):
        rc, _, err = self.ac('--config', 'GOOD=SW1=HI;BAD=SW9=HI', '--at', '1000', net=self.sw); self.one_line(rc, err, 1, 'BAD', 'SW9')


if __name__ == '__main__': unittest.main(argv=sys.argv[:1])
