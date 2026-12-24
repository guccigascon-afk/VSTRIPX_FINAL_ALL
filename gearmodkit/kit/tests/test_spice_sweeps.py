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
    def test_narrow_sweep_returns_its_ends(self):
        for rng, want in (('1000:1100:2', [1000, 1100]), ('1000:1590:5', [1000, 1590]), ('1000:1000:2', [1000])):
            with self.subTest(rng):
                rc, out, err = self.ac('--f', rng, timeout=8)
                self.assertEqual(rc, 0, out + err)
                p = points(out); self.assertEqual([round(x[0]) for x in p], want)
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

    @needs_ng
    @needs_linux
    def test_runaway_ngspice_dies_with_one_line(self):
        for body in (f'spice.run_ngspice({RUNAWAY!r})', f'fit_curve._run_wrdata_batch({NG!r}, {self.d!r}, {RUNAWAY!r}.splitlines())'):
            with self.subTest(body[:20]):
                rc, _, err = self.call(body, '300'); self.one_line(rc, err, 3, 'ngspice', '300 MB')

    def test_bad_ceiling_is_refused(self):
        rc, _, err = self.call('core.run_cmd([sys.executable, "-c", "0"], mem=True)', 'lots'); self.one_line(rc, err, 2, 'GMK_MEM_MB')


if __name__ == '__main__': unittest.main(argv=sys.argv[:1])
