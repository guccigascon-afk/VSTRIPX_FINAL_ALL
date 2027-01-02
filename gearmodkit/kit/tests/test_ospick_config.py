"""os-pick for a product with several switch positions, a hot preamp and an overload (exam rows 22, 24, 25):
--config "A=SET;B=SET" (as `dk bridge`) -> one verdict per config, one final line = the heaviest, readable by the release gate;
a gain above 20 dB without --vfs-in/--vfs-out -> the pair to use; every OS over -> the highest level each one still passes."""
import os, re, shutil, signal, subprocess, sys, tempfile, unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__)); TOOLS = os.path.join(os.path.dirname(HERE), 'tools'); GMK = os.path.join(TOOLS, 'gmk.py')
LIB = os.path.join(os.path.dirname(HERE), 'models', 'audio_std.lib')
sys.path.insert(0, TOOLS)
needs_cpp = unittest.skipUnless(any(map(shutil.which, ('g++', 'clang++', 'cl'))), 'no C++ compiler: the parts of os-pick that build a product are NOT tested')
# SW1=HI: a diode clipper (needs 4x at +6 dBu); SW1=LO: a plain divider (2x is enough). D3 only sets a bias far away: nobody hears it in either.
CLIP = ('.section MAIN 1\nP1 POT 10k HI=IN W=W LO=0V\nR1 R 4k7 1=W 2=OUT\nSW1 SWITCH - C=OUT HI=DN LO=-\nD1 D 1N4148 A=DN K=0V\nD2 D 1N4148 A=0V K=DN\nRL R 100k 1=OUT 2=0V\n'
        'R3 R 10k 1=V+ 2=X\nD3 D 1N4148 A=X K=0V\nR4 R 10M 1=X 2=OUT\n')
HOT = '.section MAIN 1\nR1 R 1k 1=IN 2=N\nR2 R 560k 1=N 2=OUT\nU1 NE5534 NE5534 2=N 3=0V 4=V- 6=OUT 7=V+\nRL R 10k 1=OUT 2=0V\n'      # x560 = +55 dB, rails +-15 V, output stops 2 V below them
CFG = 'CLEAN=SW1=LO;CLIP=SW1=HI'


class Base(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(prefix='gmk_ospcfg_'); self.addCleanup(t.cleanup); self.d = t.name
        for n, x in (('clip.net', CLIP), ('hot.net', HOT), ('m.tsv', 'V+\t-\trail\tUNVERIFIED\t15\nV-\t-\trail\tUNVERIFIED\t-15\n')): self.put(n, x)

    def put(self, name, text):
        p = os.path.join(self.d, name); os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, 'w', encoding='utf-8') as f: f.write(text)

    def cmd(self, net, *a): return [sys.executable, '-X', 'utf8', '-I', GMK, 'os-pick', net, '--models', LIB, '--map', 'm.tsv', '--gnd', '0V', '--in', 'IN', '--out', 'OUT', *a]

    def run_(self, net, *a):
        r = subprocess.run(self.cmd(net, *a), cwd=self.d, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=900)
        self.assertNotIn('Traceback', r.stderr); return r.returncode, r.stdout, r.stderr


class Config(Base):
    @needs_cpp
    def test_one_verdict_per_config_and_the_heaviest_last(self):
        rc, out, err = self.run_('clip.net', '--config', CFG, '--set', 'P1=1', '--levels', '6', '--os-list', '2,4', '--save', 'evidence/os_pick_all.txt')
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(re.findall(r'(?m)^config (\S+)\s*: --os (\d+)', out), [('CLEAN', '2'), ('CLIP', '4')], out)
        last = re.findall(r'(?m)^=> os-pick: use --os (\d+)(?: --linearize (\S+))? in dk bridge', out)
        self.assertEqual(last, [('4', 'D3')], 'one final line: the heaviest OS, and only the part nobody hears in ANY config (D1, D2 are off the path in CLEAN but heard in CLIP)\n' + out)
        self.assertRegex(out, r'(?m)^  4x lighter: .*PASS', 'the lighter circuit was measured')
        with open(os.path.join(self.d, 'evidence', 'os_pick_all.txt'), encoding='utf-8') as f: body = f.read()
        self.assertEqual(len(re.findall(r'(?m)^# cmd: .*--config', body)), 1, 'one `# cmd`, the one `freeze` runs again'); self.assertEqual(body.count('# cmd:'), 1)
        # today's release gate reads it: product at 4x + D3 accepted, at 2x refused, without the --linearize refused
        from gmk.gate import _bridge_gate
        sha = re.search(r'sha256 ([0-9a-f]{8})', body).group(1)
        for k_os, emit, bad in ((4, ' --linearize D3', False), (2, ' --linearize D3', True), (4, '', True)):
            self.put('dsp/source/CompModel.h', f'#define GMK_DK_BRIDGE 1\nstatic constexpr int kOs = {k_os};\n')
            _, msgs = _bridge_gate(self.d, sha, None, f'- emit: dsp/source/x_dk.h --in IN --out OUT{emit}\n')
            self.assertEqual(any('os-pick result' in m or 'without evidence/os_pick' in m for m in msgs), bad, (k_os, emit, msgs))

    @needs_cpp
    def test_a_knob_named_in_set_is_measured_at_1_too(self):
        """H1 (blind audit): the plugin has every pot as a knob, wherever --set leaves it: `--set P1=0.1` must not release 2x when the knob at 1 needs 4x."""
        want = {}
        for st in ('P1=1', 'P1=0.1'):
            rc, out, err = self.run_('clip.net', '--set', st + ',SW1=HI', '--levels', '-6,6', '--os-list', '2,4', '--no-auto', '--save', f'evidence/{st}.txt')
            self.assertEqual(rc, 0, out + err); want[st] = re.findall(r'(?m)^=> os-pick: use --os (\d+)', out)
        self.assertEqual(want, {'P1=1': ['4'], 'P1=0.1': ['4']})

    def test_every_position_gets_every_level(self):
        import contextlib, io, numpy as np
        import gmk.ospick as osp
        seen = set()
        def oracle(g, n, o, f, xs, levels=None): seen.update((o['--set'], l) for l in levels); return [np.zeros(len(x)) for x in xs]
        class Stop: returncode = 1; stderr = 'stub'; stdout = ''
        for args, want in ((['--set', 'P1=0.1,SW1=HI'], {'P1=0.1,SW1=HI', 'SW1=HI,P1=1'}), (['--set', 'SW1=HI'], {'SW1=HI', 'SW1=HI,P1=1'}), (['--set', 'P*=0.1,SW1=HI'], {'P*=0.1,SW1=HI', 'SW1=HI,P1=1'}), (['--set', 'P1=1,SW1=HI'], {'P1=1,SW1=HI'})):
            seen.clear()
            with mock.patch.object(osp, 'oracle_runs', oracle), mock.patch.object(osp.subprocess, 'run', lambda *a, **k: Stop()), contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                try: osp._os_pick([os.path.join(self.d, 'clip.net'), '--models', LIB, '--map', os.path.join(self.d, 'm.tsv'), '--gnd', '0V', '--in', 'IN', '--out', 'OUT', *args, '--levels', '-6,6', '--os-list', '2'])
                except SystemExit: pass
            self.assertEqual(seen, {(s, l) for s in want for l in ('-6 dBu', '6 dBu')}, args)

    def pick(self, nmr, light=(), parts=None, auto=True, left=lambda *a: ''):
        """_os_pick_configs on a made-up product: nmr[config][os] = passes; parts[config] = what nobody hears there; light = the configs where the lighter circuit passes. -> (rc, stdout)"""
        import contextlib, io
        import gmk.ospick as osp
        def one(argv, memo):
            nm = argv[argv.index('--set') + 1]; memo['auto'] = lambda osf: (parts[nm], [])
            for v in map(int, argv[argv.index('--os-list') + 1].split(',')):
                if memo.get('light'): return v if nm in light and (not isinstance(light, dict) or v >= light[nm]) else None
                memo['ok'][v] = nmr[nm][v]
                if nmr[nm][v]: return v
        buf = io.StringIO(); rc = 0
        with mock.patch.object(osp, '_os_pick', one), mock.patch.object(osp, 'nothing_left', left), contextlib.redirect_stdout(buf):      # Q1..Q4 are not parts of clip.net; NothingLeft tests the real call
            try: osp._os_pick_configs(['x.net', '--vfs-in', '1'], {'--board': None, 'net': os.path.join(self.d, 'clip.net'), '--linearize': '', '--os-list': '2,4,8', '--wav': None, '--dsp': None}, [(nm, {}, nm) for nm in nmr], auto)
            except SystemExit as e: rc = e.code
        return rc, buf.getvalue()

    def test_a_config_that_fails_is_named(self):
        rc, out = self.pick({'CLEAN': {2: True}, 'CLIP': {2: False, 4: False, 8: False}})
        self.assertEqual(rc, 1); self.assertRegex(out, r'(?m)^config CLEAN : --os 2\nconfig CLIP  : no tested OS')
        self.assertRegex(out, r'(?m)^=> os-pick: no tested OS reaches the limit in config CLIP;'); self.assertNotIn('=> os-pick: use --os', out)

    def test_the_lower_os_of_each_config_is_offered(self):
        nmr = {'A': {2: True, 8: True}, 'B': {2: False, 4: False, 8: True}, 'C': {2: False, 4: True, 8: True}}
        self.assertRegex(self.pick(nmr, auto=False)[1], r'(?m)^os-pick per config: --os 8 --os-config A=2,C=4 in dk bridge')
        self.assertNotIn('per config', self.pick({'A': {2: True}, 'B': {2: True}}, auto=False)[1])
        # the lower OS was found with the full circuit: with the constant parts it is asked again, and C does not hold
        parts = {n: ['Q1'] for n in nmr}; rc, out = self.pick(nmr, light={'A': 2, 'B': 8, 'C': 8}, parts=parts); self.assertEqual(rc, 0, out)
        self.assertRegex(out, r'(?m)^config C : --os 8 \(with'); self.assertRegex(out, r'(?m)^os-pick per config: --os 8 --os-config A=2 in dk bridge')

    def test_the_os_holds_in_every_config(self):
        rc, out = self.pick({'A': {2: True, 4: False, 8: True}, 'B': {2: False, 4: True, 8: True}}, auto=False)      # A alone stops at 2x, but fails at the 4x of B
        self.assertEqual(rc, 0); self.assertRegex(out, r'(?m)^=> os-pick: use --os 8 in dk bridge')
        rc, out = self.pick({'A': {2: True, 4: False, 8: False}, 'B': {2: False, 4: True, 8: True}}, auto=False)
        self.assertEqual(rc, 1); self.assertNotIn('use --os', out)

    def test_only_parts_constant_in_every_config(self):
        nmr = {c: {2: True} for c in 'AB'}; end = lambda *a, **k: self.pick(nmr, *a, **k)[1].splitlines()[-1]
        self.assertIn('--os 2 --linearize Q2,Q3 in dk bridge', end('AB', {'A': ['Q1', 'Q2', 'Q3'], 'B': ['Q2', 'Q3', 'Q4']}))
        self.assertIn('--os 2 in dk bridge', end('AB', {'A': ['Q1'], 'B': ['Q4']}))
        self.assertIn('--os 2 in dk bridge', end('A', {'A': ['Q2'], 'B': ['Q2']}), 'the lighter circuit is heard in B: not used')

    def test_one_config_is_the_same_run_as_set(self):
        import gmk.ospick as osp
        seen = []
        with mock.patch.object(osp, 'oracle_runs', side_effect=lambda gmk, net, opt, *a, **k: seen.append(opt['--set']) or sys.exit('stop here')):
            for a in (['--config', 'A=SW1=HI', '--set', 'P1=0.3'], ['--set', 'SW1=HI,P1=0.3']):
                with self.assertRaises(SystemExit): osp._os_pick([os.path.join(self.d, 'clip.net'), '--models', LIB, '--map', os.path.join(self.d, 'm.tsv'), '--gnd', '0V', '--in', 'IN', '--out', 'OUT', '--vfs-in', '1', *a])
        self.assertEqual(len(seen), 2); self.assertEqual(seen[0], seen[1])

    def test_a_malformed_config_is_one_line(self):
        for c in ('CLEAN', 'A=SW1=LO;A=SW1=HI', '', ' ; '):      # '' used to run as if --config had not been typed
            rc, out, err = self.run_('clip.net', '--config', c)
            self.assertNotEqual(rc, 0); self.assertRegex(err, r'^FAIL --config'); self.assertEqual(len(err.strip().splitlines()), 1, err)


class Calibration(Base):
    def before_the_oracle(self, net, *a):
        """stderr up to the line that announces the slow Oracle, then the run is stopped."""
        kw = {} if os.name == 'nt' else {'start_new_session': True}
        p = subprocess.Popen(self.cmd(net, *a), cwd=self.d, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, encoding='utf-8', errors='replace', **kw); got = []
        for l in p.stderr:
            if l.startswith('os-pick: Oracle (full circuit'): break
            got.append(l)
        p.kill() if os.name == 'nt' else os.killpg(p.pid, signal.SIGKILL); p.wait(); p.stderr.close()
        self.assertNotIn('Traceback', ''.join(got)); return ''.join(got)

    def pair(self, text):
        m = re.search(r'--vfs-in (\S+) --vfs-out (\S+)', text); self.assertIsNotNone(m, text); return tuple(map(float, m.groups()))

    def test_a_hot_preamp_gets_its_pair_before_the_slow_part(self):
        out = self.before_the_oracle('hot.net'); vin, vout = self.pair(out)
        self.assertEqual(len([l for l in out.splitlines() if l.startswith('WARN os-pick: high-gain stage')]), 1, out); self.assertAlmostEqual(float(re.search(r'([+-][\d.]+) dB at 1 kHz', out).group(1)), 55.0, delta=0.2)
        self.assertTrue(8.0 <= vout <= 13.5, f'the op-amp stops 2 V below 15 V rails, and x560 leaves little loop gain: 1 % from about 9 V: {out}')
        self.assertAlmostEqual(vout / vin / 560.0, 1.0, delta=0.03, msg='the pair takes the gain of the circuit out again')

    def test_the_hottest_config_sets_the_pair(self):
        self.put('two.net', HOT.replace('R2 R 560k 1=N 2=OUT', 'R2 R 560k 1=N 2=F\nR4 R 5k6 1=N 2=S\nSW1 SWITCH - C=OUT HI=F LO=S'))
        for cfg in ('LOW=SW1=LO;HIGH=SW1=HI', 'HIGH=SW1=HI;LOW=SW1=LO'):
            out = self.before_the_oracle('two.net', '--config', cfg); vin, vout = self.pair(out)
            self.assertAlmostEqual(vout / vin / 560.0, 1.0, delta=0.03, msg=out); self.assertIn('SW1=HI', out)
            self.assertRegex(out, r'(?m)^  WARN LOW: .*far below its distortion', 'Rude Tube: overdrive 1 % at 0.5 mV, clean path at 113 mV; with one pair the clean path is a straight wire and nobody said so')

    def test_the_middle_setting_sets_the_pair_and_every_setting_is_named(self):
        """MP566 exam, S4: gains of 28/48/68 dB; the pair of the hottest one (8 mV) left LOW and MID 20 and 40 dB below their first distortion: no tube was heard there. 0 dBFS = 1 % in the MIDDLE setting."""
        self.put('three.net', HOT.replace('R2 R 560k 1=N 2=OUT', 'R2 R 560k 1=N 2=F\nR4 R 56k 1=N 2=M\nR5 R 5k6 1=N 2=S\nSW1 SWITCH - C=OUT HI=F MID=M LO=S'))
        for cfg in ('LOW=SW1=LO;MID=SW1=MID;HIGH=SW1=HI', 'HIGH=SW1=HI;LOW=SW1=LO;MID=SW1=MID'):
            out = self.before_the_oracle('three.net', '--config', cfg); vin, vout = self.pair(out)
            self.assertTrue(0.19 <= vin <= 0.25, f'x56 clips at 13 V out: 0.23 V in\n{out}'); self.assertAlmostEqual(vout / vin / 56.0, 1.0, delta=0.05, msg=out)
            for nm, db, at in (('LOW', 15.0, 20.0), ('MID', 35.0, 0.0), ('HIGH', 55.0, -22.0)):      # HIGH: little loop gain left, 1 % comes 3 dB earlier
                m = re.search(rf'(?m)^  {nm} *: gain ([+-][\d.]+) dB, 1 % distortion at ([+-][\d.]+) dBu in = ([+-][\d.]+) dBFS', out); self.assertIsNotNone(m, (nm, out))
                self.assertAlmostEqual(float(m.group(1)), db, delta=0.3); self.assertAlmostEqual(float(m.group(3)), at, delta=1.5)
            self.assertNotIn('far below its distortion', out)

    def test_a_level_the_solver_cannot_do_does_not_spoil_the_next_one(self):
        """The model counts its failed samples over all runs: a circuit x100 not solved above 20 mV in must give the highest level it is solved at (2 V out), not the last one before the first failure (1 V)."""
        import contextlib, io, types
        import numpy as np, gmk.dk, gmk.ospick as osp
        m = types.SimpleNamespace(stats={'fail': 0}, dc_ok=True)
        def run(u): m.stats['fail'] += np.abs(u).max() > 0.02; return 100 * u
        m.run = run; buf = io.StringIO()
        with mock.patch.object(gmk.dk, 'dk_setup', return_value={'model': m}), contextlib.redirect_stderr(buf): osp.vfs_advice('x.net', {}, [''], [])
        vin, vout = self.pair(buf.getvalue()); self.assertAlmostEqual(vin, 0.02, delta=0.0025); self.assertAlmostEqual(vout, 2.0, delta=0.25)

    def test_no_advice_when_not_needed(self):
        self.assertNotIn('--vfs-out', self.before_the_oracle('clip.net', '--set', 'P1=1,SW1=HI'), 'a circuit without gain')
        self.assertNotIn('--vfs-out', self.before_the_oracle('hot.net', '--vfs-in', '0.02', '--vfs-out', '13'), 'the user gave the pair')


class NothingLeft(Base):
    """An amplifier whose every curve became a constant is no model of that amplifier: the levels were too low (MP566 exam, S4)."""

    def test_onset_none_fails_closed(self):
        sys.path.insert(0, os.path.dirname(GMK))
        import gmk.dk as dk_mod
        import gmk.ospick as ospick_mod
        with mock.patch.object(dk_mod, 'dk_setup', return_value={'devs': [{'ref': 'V1', 'kind': 'TRIODE'}]}), \
             mock.patch.object(ospick_mod, '_onset', return_value=None):
            msg = ospick_mod.nothing_left('dummy.net', {}, ['S=1'], 'V1')
        self.assertTrue(msg.startswith('FAIL os-pick:'), f'Expected FAIL closed, got: {msg!r}')
        self.assertIn('V1', msg)
        self.assertIn('S=1', msg)

    def test_a_circuit_clean_up_to_10_v_is_not_refused(self):
        """a follower on +-15 V rails: the op-amp may become a constant, there is no curve to lose"""
        net = '.section MAIN 1\nRI R 100k 1=IN 2=0V\nU1 NE5534 NE5534 2=OUT 3=IN 4=V- 6=OUT 7=V+\nRL R 10k 1=OUT 2=0V\n'
        import gmk.ospick as osp
        seen, real = [], osp._onset
        with mock.patch.object(osp, '_onset', side_effect=lambda *x: seen.append(real(*x)) or seen[-1]): self.assertEqual(self.said(net, 'U1A', name='f.net'), '')
        self.assertEqual((seen[0][1:]), (10.0, ''), 'the probe did run, clean to 10 V')
    def said(self, net, lin, sets=('',), name='hot.net', **o):
        import gmk.ospick as osp
        self.put(name, net); opt = {'--board': None, '--models': LIB, '--map': os.path.join(self.d, 'm.tsv'), '--gnd': '0V', '--in': 'IN', '--out': 'OUT', '--set': '', '--close': '', '--load': '', '--rs': '0', '--core': 'on', '--fit': '', '--linearize': '', **o}
        return osp.nothing_left(os.path.join(self.d, name), opt, list(sets), lin)

    def test_an_amplifier_without_a_curve_is_refused_and_told_the_level(self):
        w = self.said(HOT, 'U1A'); self.assertRegex(w, r'^FAIL os-pick: .*U1A'); m = re.search(r'--vfs-in (\S+) --vfs-out (\S+)', w); self.assertIsNotNone(m, w); self.assertTrue(0.014 <= float(m.group(1)) <= 0.025, w)
        tube = '.section MAIN 1\nC1 C 100n 1=IN 2=G\nRG R 1M 1=G 2=0V\nV1 TRIODE 12AX7 P=P G=G K=K\nRP R 100k 1=B+ 2=P\nRK R 1k5 1=K 2=0V\nC2 C 100n 1=P 2=OUT\nRL R 1M 1=OUT 2=0V\n'
        self.put('m.tsv', 'B+\t-\trail\tUNVERIFIED\t250\n'); self.assertRegex(self.said(tube, 'V1', name='tube.net'), r'^FAIL os-pick: .*V1')

    def test_controls_that_must_not_be_refused(self):
        self.assertEqual(self.said(HOT, ''), '', 'the op-amp still clips')
        self.assertEqual(self.said('.section MAIN 1\nR1 R 1k 1=IN 2=OUT\nR2 R 1k 1=OUT 2=0V\n', '', name='r.net'), '', 'no part with a curve')
        self.assertEqual(self.said(CLIP, 'D1,D2,D3', ['P1=1,SW1=LO'], name='clip.net'), '', 'diodes only: a protection diode that never conducts is no amplifier')

    def test_both_kinds_of_run_ask(self):
        import gmk.ospick as osp
        with mock.patch.object(osp, 'nothing_left', return_value='FAIL os-pick: stub') as m:
            rc, out = Config.pick(self, {c: {2: True} for c in 'AB'}, 'AB', {'A': ['Q1'], 'B': ['Q1']}, left=m); self.assertEqual(rc, 1); self.assertIn('FAIL os-pick: stub', out); self.assertNotIn('=> os-pick: use', out); self.assertEqual(m.call_args[0][3], 'Q1')

    @needs_cpp
    def test_a_whole_run_ends_in_fail_and_the_gate_reads_it(self):
        self.put('low.net', HOT.replace('560k', '5k6')); rc, out, err = self.run_('low.net', '--os-list', '4', '--vfs-in', '0.02', '--vfs-out', '0.112', '--dbfs', '-18,0', '--save', 'evidence/os_pick_low.txt')
        self.assertEqual(rc, 1, out + err); self.assertRegex(out, r'(?m)^FAIL os-pick: .*U1A'); self.assertNotIn('=> os-pick: use', out)
        from gmk.gate.bridge_gate import _ospick_run_bad
        with open(os.path.join(self.d, 'evidence', 'os_pick_low.txt'), encoding='utf-8') as f: self.assertIn('holds a run that failed', _ospick_run_bad(f.read()))


class HighestLevel(Base):
    @needs_cpp
    def test_every_os_over_prints_the_level_that_passes(self):
        rc, out, err = self.run_('clip.net', '--set', 'P1=1,SW1=HI', '--no-auto', '--os-list', '2', '--dbfs', '-18,6')
        self.assertEqual(rc, 1, out + err); self.assertRegex(out, r'(?m)^=> os-pick: no tested OS reaches the limit \(closest: --os 2')
        m = re.search(r'(?m)^  2x: up to ([-+.\d]+) dBFS \(([-+.\d]+) dBu\), over at ([-+.\d]+) dBFS$', out); self.assertIsNotNone(m, out)
        ev = os.path.join(self.d, 'evidence'); files = os.listdir(ev); self.assertEqual(len(files), 1, 'the failing run left its evidence')
        with open(os.path.join(ev, files[0]), encoding='utf-8') as f: body = f.read()
        from gmk.gate import _bridge_gate
        self.put('dsp/source/CompModel.h', '#define GMK_DK_BRIDGE 1\nstatic constexpr int kOs = 2;\n'); sha = re.search(r'sha256 ([0-9a-f]{8})', body).group(1); said = lambda: [x for x in _bridge_gate(self.d, sha, None)[1] if x.startswith(files[0])]
        self.assertEqual(len(said()), 1); self.assertIn('no tested OS reaches the limit', said()[0]); self.assertRegex(body, r'(?m)^# took \d+ s$')
        lo, dbu, hi = map(float, m.groups()); self.assertTrue(-18 <= lo < hi <= 6 and hi - lo <= 1.0, out); self.assertAlmostEqual(dbu - lo, -0.79, delta=0.02)
        rc, out, err = self.run_('clip.net', '--set', 'P1=1,SW1=HI', '--no-auto', '--os-list', '2', f'--dbfs=-18,{lo:g}'); self.assertEqual(rc, 0, 'the same command up to that level passes\n' + out + err); self.assertEqual((os.listdir(ev), said()), (files, []), 'the passing run of the same netlist and setting takes the place of the failing file')

    def limits(self, top, tested, **kw):
        """level_limits on made-up products that pass up to top[os] dBFS -> ({os: (passes, over)}, levels asked)"""
        import gmk.ospick as osp
        asked = []
        def judge(lev, oss): asked.append(lev); return {v: lev <= top[v] for v in oss}
        return osp.level_limits({v: {l: l <= t for l in tested} for v, t in top.items()}, judge, **kw), asked

    def test_bisection(self):
        r, asked = self.limits({8: -5.3}, (-18.0, 0.0)); lo, hi = r[8]
        self.assertTrue(lo <= -5.3 < hi and hi - lo <= 1.0, r); self.assertLessEqual(len(asked), 6)
        r, asked = self.limits({2: -16.2, 4: -9.4, 8: -8.8}, (-18.0, 0.0))                       # one Oracle run serves every OS whose range holds that level
        self.assertLessEqual(len(asked), 6); self.assertTrue(all(lo <= t < hi for (lo, hi), t in ((r[2], -16.2), (r[4], -9.4), (r[8], -8.8))), r)
        self.assertLessEqual(max(hi - lo for lo, hi in r.values()), 3.0, r)
        r, asked = self.limits({4: -25.0}, (-18.0, 0.0)); lo, hi = r[4]                          # even the lowest tested level is over: it looks below
        self.assertTrue(lo <= -25.0 < hi and hi - lo <= 1.0, r); self.assertLessEqual(len(asked), 6)

    def test_nothing_passes(self):
        r, asked = self.limits({2: -999.0, 4: -3.2}, (-18.0, 12.0)); self.assertEqual(r[2], (None, -30.0)); self.assertLessEqual(len(asked), 6)
        self.assertTrue(r[4][0] <= -3.2 < r[4][1] and r[4][1] - r[4][0] <= 1.0, f'an OS that is over at any level (a filter error, not the level) must not use up the runs of the others: {r}')
        r, _ = self.limits({2: -10.0}, (-18.0, -6.0, 0.0)); self.assertTrue(r[2][0] <= -10.0 < r[2][1] <= -6.0, r)


    def test_the_level_is_cleared_only_where_the_device_is_linear(self):
        """C9: one try 12 dB lower and then `the level is not the cause`, for a clipping op-amp that passes a few dB below that. Now it goes on down until the full circuit is linear there, or the runs are used up."""
        r, asked = self.limits({2: -24.0}, (-1.2,), linear=lambda lev: lev < -40); self.assertEqual(asked[:2], [-13.2, -25.2]); self.assertTrue(-25.2 <= r[2][0] <= -24.0 < r[2][1], r); self.assertLessEqual(len(asked), 6)
        r, asked = self.limits({2: -999.0, 4: -24.0}, (0.0,), linear=lambda lev: lev < -40); self.assertEqual(r[2], (None, -48.0)); self.assertTrue(-36.0 <= r[4][0] < r[4][1] <= -12.0, r)      # 2x: a real filter error
        r, asked = self.limits({2: -999.0}, (0.0,), linear=lambda lev: False); self.assertEqual((r[2], len(asked)), ((None, -72.0), 6))                                                           # never linear: it stops, and may claim nothing

    @needs_cpp
    def test_a_clipper_is_not_told_that_the_level_is_innocent(self):
        rc, out, err = self.run_('clip.net', '--set', 'P1=1,SW1=HI', '--no-auto', '--os-list', '2', '--dbfs', '30')      # the diodes still clip at +18 dBFS
        self.assertEqual(rc, 1, out + err); self.assertNotIn('not the cause', out); m = re.search(r'(?m)^  2x: up to ([-+.\d]+) dBFS', out); self.assertIsNotNone(m, out); self.assertLess(float(m.group(1)), 18.0)


class Saved(Base):
    def pick(self, text, code, *a):
        import contextlib, io
        import gmk.ospick as osp
        def one(_):
            print(text)
            if code: sys.exit(code)
        cwd = os.getcwd(); os.chdir(self.d)
        try:
            with mock.patch.object(osp, '_os_pick', one), mock.patch.object(sys, '__stdout__', io.StringIO()), contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as c: osp.cmd_os_pick(['netlist/clip.net', '--in', 'IN', *a])
        finally: os.chdir(cwd)
        ev = os.path.join(self.d, 'evidence')
        if not os.path.isdir(ev): return c.exception.code, {}
        res = {}
        for f in sorted(os.listdir(ev)):
            with open(os.path.join(ev, f), encoding='utf-8') as fh: res[f] = fh.read()
        return c.exception.code, res
    BAD, GOOD = '=> os-pick: no tested OS reaches the limit (closest: --os 8, +4.2 dB); raise', '=> os-pick: use --os 8 in dk bridge'

    def test_one_file_per_netlist_and_setting(self):
        rc, f = self.pick(self.BAD, 1, '--set', 'SW1=HI,P1=1', '--dbfs', '0'); self.assertEqual((rc, len(f)), (1, 1)); nm, = f; self.assertTrue(nm.startswith('os_pick_clip_') and nm.endswith('.txt') and self.BAD in f[nm], f)
        rc, f = self.pick(self.GOOD, 0, '--set', 'SW1=LO,P1=1'); self.assertEqual(len(f), 2, 'a pass at another switch position must not hide the failure'); self.assertIn(self.BAD, f[nm])
        rc, f = self.pick(self.GOOD, 0, '--set', 'SW1=HI,P1=1', '--dbfs', '-6'); self.assertEqual(len(f), 2); self.assertNotIn(self.BAD, f[nm]); self.assertIn(self.GOOD, f[nm])
        n = len(self.pick(self.BAD, 1, '--config', 'A=SW1=LO;B=SW1=HI')[1]); f = self.pick(self.GOOD, 0, '--config=B=SW1=HI;A=SW1=LO', '--dbfs', '-6')[1]; self.assertEqual((n, len(f)), (3, 3)); self.assertTrue(any(re.fullmatch(r'os_pick_clip_IN_A-B_[0-9a-f]{8}\.txt', x) for x in f), f)
        self.pick(self.GOOD, 0, '--set', ','.join(f'P{i}=0.5' for i in range(90))); self.assertTrue(any(re.fullmatch(r'os_pick_clip_IN_[0-9a-f]{8}\.txt', x) for x in self.pick(self.GOOD, 0)[1]))
    def test_the_name_is_the_circuit_and_its_setting(self):
        from gmk.ospick import _save_path as P
        N = ['netlist/x.net', '--in', 'A,B', '--out', 'C,D']; base = [*N, '--set', 'SW1=HI,P1=1']
        for name, a in (('order of --set', [*N, '--set', 'P1=1,SW1=HI']), ('blanks', [*N, '--set', ' SW1=HI , P1=1 ']), ('1.0', [*N, '--set', 'SW1=HI,P1=1.0']), ('--set=', [*N, '--set=SW1=HI,P1=1']), ('order of the flags', ['--set', 'P1=1,SW1=HI', '--out', 'C,D', '--in', 'A,B', './netlist/x.net']),
                        ('one --config is a --set', [*N, '--config', 'LOW=P1=1,SW1=HI']), ('a default said out loud', [*base, '--rs', '0']), ('other levels, OS and parts: the run that replaces the failed one', [*base, '--dbfs', '-6', '--os-list', '8', '--linearize', 'Q1', '--models', 'm.lib'])): self.assertEqual(P(a), P(base), name)
        cf = [*N, '--config', 'A=SW1=LO,P1=1;B=SW1=HI,P1=1']; self.assertEqual(P(cf), P([*N, '--config', 'B=SW1=HI;A=SW1=LO', '--set', 'P1=1']), 'the same configs')
        other = {'sign': [*N, '--set', 'P1=-1,SW1=HI'], 'plus': [*N, '--set', 'P1=1,SW1=HI,TR=+3dB'], 'minus': [*N, '--set', 'P1=1,SW1=HI,TR=-3dB'], 'point': [*N, '--set', 'P1=0.5'], 'comma': [*N, '--set', 'P1=0,5=1'], 'board A': [*base, '--board', 'A'], 'board B': [*base, '--board', 'B'],
                 'in': ['netlist/x.net', '--in', 'L', '--out', 'C,D', '--set', 'SW1=HI,P1=1'], 'out': ['netlist/x.net', '--in', 'A,B', '--out', 'C', '--set', 'SW1=HI,P1=1'], 'folder': ['netlist/old/x.net', *base[1:]], 'load': [*base, '--load', 'C:10k'], 'rs': [*base, '--rs', '600'], 'close': [*base, '--close', 'K1:1-2'],
                 'configs': cf, 'configs, same names': [*N, '--config', 'A=SW1=MID,P1=1;B=SW1=HI,P1=1'], 'no setting': N, 'base': base}
        got = {k: P(a) for k, a in other.items()}; self.assertEqual(len({x.lower() for x in got.values()}), len(got), got)
        for x in got.values(): self.assertRegex(x.replace('\\', '/'), r'^evidence/os_pick_[\w.-]+\.txt$')      # `check` reads names of these letters in the ledger
        self.assertIn('_A_', got['board A']); self.assertIn('A-B_C-D', got['base']); self.assertIn('P1--1', got['sign']); self.assertIn('P1-0.5', got['point']); self.assertEqual(P([*base, '--save', 'z.txt']), 'z.txt')
        for a in ([], ['--set'], ['x.net', '--config', 'A'], ['x.net', '--config', ' ; '], ['x.net', '--set', 'SW1']): self.assertTrue(P(a).endswith('.txt'), a)      # a mistyped command is judged by os-pick, not by a traceback here
    def test_a_circuit_that_stops_solving_is_seen_too(self):
        rc, f = self.pick('# cmd: x\n  2x: worst NMR -9 dB | NOT SOLVED: the full circuit at 2x', 'FAIL os-pick: the Oracle did not solve every sample'); from gmk.gate.bridge_gate import _ospick_bad
        self.assertEqual((rc, len(f)), (1, 1)); body, = f.values(); self.assertIn('FAIL os-pick: the Oracle did not solve', body); self.assertTrue(_ospick_bad('x.txt', body))
    def test_nothing_measured_nothing_written(self):
        for text, code in (('usage', 2), ('', 'FAIL os-pick: base not found'), ('partial output', 1)): self.assertEqual(self.pick(text, code)[1], {})


class Help(unittest.TestCase):
    def test_help_names_the_flags(self):
        r = subprocess.run([sys.executable, '-X', 'utf8', '-I', GMK, 'os-pick', '--help'], capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=60)
        self.assertEqual(r.returncode, 0)
        for w in ('--config', '--vfs-in', '--dbfs'): self.assertIn(w, r.stdout)


if __name__ == '__main__': unittest.main(argv=sys.argv[:1])
