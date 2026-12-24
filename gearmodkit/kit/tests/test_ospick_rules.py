"""0.a + 0.e regression tests:
1. 0.a: nmr() adds a -60 dB (0.1%) per-harmonic error cap when a tonal fundamental < 100 Hz dominates (A21/A22).
2. 0.e: os-pick anchors default levels to V/FS (-18,0 dBFS peak) instead of unanchored -6,6 dBu, supports --dbfs and --input-gain,
   checks stability at +6 dBFS, and separates linear mag/phase offset from alias-only NMR."""
import math, os, re, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(HERE)
ROOT = os.path.dirname(KIT)
sys.path.insert(0, os.path.join(KIT, 'tools'))
GMK = os.path.join(KIT, 'tools', 'gmk.py')
FX = os.path.join(ROOT, 'fixtures', 'bridge_suite')


def main():
    import numpy as np
    import gmk.ospick as osp
    bad = 0

    def say(ok, msg):
        nonlocal bad
        print(f"{'PASS' if ok else 'FAIL'} {msg}")
        bad += not ok

    # 1. Rule 0.a: bass harmonic error cap (-60 dB / 0.1%) for f0 < 100 Hz
    fs = 48000
    n = fs
    t = np.arange(n) / fs
    s30 = np.sin(2 * math.pi * 30.0 * t)
    e_hi = 0.003 * np.sin(2 * math.pi * 90.0 * t)    # 0.3% H3 (-50.5 dB) -> must FAIL (> 0 dB)
    e_lo = 0.0005 * np.sin(2 * math.pi * 90.0 * t)   # 0.05% H3 (-66.0 dB) -> must PASS (<= 0 dB)
    v_hi, f_hi = osp.nmr(s30, e_hi, fs)
    v_lo, _ = osp.nmr(s30, e_lo, fs)
    say(v_hi > 5.0 and abs(f_hi - 90.0) < 5.0,
        f'0.a bass cap: 30 Hz + 0.3% H3 must FAIL (> +5 dB @ 90 Hz), got {v_hi:+.1f} dB @ {f_hi:.0f} Hz')
    say(v_lo <= -4.0,
        f'0.a bass cap: 30 Hz + 0.05% H3 must PASS (<= -4 dB), got {v_lo:+.1f} dB')
    pink = osp.wave('full mix (pink noise)', fs, n, fs)
    v_pink, _ = osp.nmr(pink, pink * 1e-4, fs, music=True)
    say(v_pink < -10.0,
        f'0.a negative control: broadband pink noise does not false-trigger bass cap, got {v_pink:+.1f} dB')
    # Non-integer-bin bass fundamental (41.2 Hz low E) + 0.3% H5 (206 Hz): centroid f0 must catch it
    s41 = np.sin(2 * math.pi * 41.2 * t)
    e41 = 0.003 * np.sin(2 * math.pi * (5 * 41.2) * t)
    v41, f41 = osp.nmr(s41, e41, fs)
    say(v41 > 5.0 and abs(f41 - 206.0) < 3.0,
        f'0.a non-integer-bin bass: 41.2 Hz + 0.3% H5 must FAIL (> +5 dB @ 206 Hz), got {v41:+.1f} dB @ {f41:.0f} Hz')
    # Short 43 ms frame (n=2048): tiny linear offset must not false-trigger via Hann sidelobe overlap at k=2
    t_sh = np.arange(2048) / fs; s_sh = np.sin(2 * math.pi * 30.0 * t_sh)
    v_sh, _ = osp.nmr(s_sh, s_sh * 0.001, fs, music=True)
    say(v_sh < -10.0,
        f'0.a short-frame guard (n=2048): tiny linear offset at 30 Hz must PASS, got {v_sh:+.1f} dB')

    # 0.a on the real MUSIC set (audit 18/12: no MUSIC signal ever triggered the cap, bass share 1.4%): the bass-note signal must trigger it
    bn = 'bass note 41 Hz + snare'
    say(bn in osp.MUSIC, '0.a: MUSIC contains a bass signal')
    for fso in (48000, 96000):
        w = osp.wave(bn, fso, fs, fs)
        say(len(w) == fs * (fso // fs) and float(np.abs(w).max()) <= 1.0 + 1e-9, f'bass signal at {fso} Hz: length ok, peak <= 1')
    wb = osp.wave(bn, fs, n, fs); tb = np.arange(n) / fs
    e3 = 0.003 * np.max(np.abs(wb)) * np.sin(2 * math.pi * 123.0 * tb)       # 0.3% of peak at H3
    v_b, f_b = osp.nmr(wb, e3, fs, music=True)
    say(v_b > 5.0 and abs(f_b - 123.0) < 5.0, f'0.a on MUSIC bass signal: 0.3% H3 error must FAIL (> +5 dB @ 123 Hz), got {v_b:+.1f} dB @ {f_b:.0f} Hz')
    v_b0, _ = osp.nmr(wb, wb * 1e-4, fs, music=True)
    say(v_b0 < -10.0, f'0.a on MUSIC bass signal: tiny linear offset must PASS, got {v_b0:+.1f} dB')

    # 2. Rule 0.e: linear/phase separation helper
    has_sep = hasattr(osp, 'linear_and_alias')
    if has_sep:
        s15 = np.sin(2 * math.pi * 15013.0 * t)
        droop = (10 ** (-0.5 / 20.0) - 1.0) * s15
        tone = 0.002 * np.sin(2 * math.pi * 3500.0 * t)
        d_lin = osp.linear_and_alias(s15, droop, fs)
        d_ali = osp.linear_and_alias(s15, droop + tone, fs)
        say(abs(d_lin['lin_db'] + 0.5) < 0.05 and d_lin['alias_nmr'] < -30.0 and d_ali['alias_nmr'] > 10.0,
            f"0.e linear/alias split: droop lin={d_lin['lin_db']:+.2f} dB alias={d_lin['alias_nmr']:+.1f} dB; +tone alias={d_ali['alias_nmr']:+.1f} dB")
        # Independent phase tracking: 0.05 dB mag at 1 kHz must NOT hide +20 deg phase shift at 10 kHz
        s1k = np.sin(2 * math.pi * 1000.0 * t); s10k = np.sin(2 * math.pi * 10000.0 * t)
        ref_mp = 0.5 * s1k + 0.5 * s10k
        err_mp = 0.5 * (10 ** (0.05 / 20.0) - 1.0) * s1k + 0.5 * (np.sin(2 * math.pi * 10000.0 * t + math.radians(20.0)) - s10k)
        d_mp = osp.linear_and_alias(ref_mp, err_mp, fs)
        say(abs(d_mp['lin_deg'] - 20.0) < 1.0 and abs(d_mp['lin_db'] - 0.05) < 0.02,
            f"0.e independent mag/phase tracking: lin={d_mp['lin_db']:+.2f} dB / {d_mp['lin_deg']:+.1f} deg")
    else:
        say(False, '0.e linear_and_alias helper missing in gmk.ospick')

    # 3. Rule 0.e: V/FS-anchored dBFS default on opto_comp.net picks --os 2 (old default -6,6 picked --os 4)
    #    and --dbfs + --input-gain work as specified.
    has_dbfs = hasattr(osp, 'dbfs_to_dbu')
    if has_dbfs:
        l_1v = osp.dbfs_to_dbu([-18.0, 0.0], 1.0, 0.0)
        l_22 = osp.dbfs_to_dbu([-18.0, 0.0], 13.7908, 6.0)
        say(abs(l_1v[1] - (-0.79)) < 0.02 and abs(l_22[0] - 10.0) < 0.05 and abs(l_22[1] - 28.0) < 0.05,
            f'0.e dbfs_to_dbu: 1V/FS={l_1v}, +22dBu/+6dB gain={l_22}')
    else:
        say(False, '0.e dbfs_to_dbu helper missing in gmk.ospick')

    with tempfile.TemporaryDirectory(prefix='gmk_ospick_0e_') as td:
        r = subprocess.run(
            [sys.executable, '-I', GMK, 'os-pick',
             os.path.join(FX, 'opto_comp.net'), '--models', os.path.join(FX, 'models.lib'),
             '--map', os.path.join(FX, 'sync_map.tsv'), '--gnd', '0V,GND',
             '--in', 'IN', '--out', 'OUT', '--no-auto', '--os-list', '2,4',
             '--save', os.path.join(td, 'op.txt')],
            capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=300,
        )
        m_os = re.search(r'^=> os-pick: use --os (\d+) in dk bridge', r.stdout, re.M)
        has_stab = '+6 dBFS' in r.stdout and 'dBFS' in r.stdout
        say(r.returncode == 0 and m_os is not None and m_os.group(1) == '2' and has_stab,
            f"0.e default dBFS on opto_comp (1 V/FS): want --os 2 + dBFS/+6 dBFS stability, got os={m_os.group(1) if m_os else '?'} rc={r.returncode}")

    # audit 18/12: malformed --dbfs / --input-gain / --levels: one FAIL line, no traceback
    for flag, val in (('--dbfs', '-18,abc'), ('--input-gain', '6dB'), ('--levels', ',')):
        r = subprocess.run([sys.executable, '-I', GMK, 'os-pick', os.path.join(FX, 'opto_comp.net'), '--models', os.path.join(FX, 'models.lib'),
                            '--in', 'IN', '--out', 'OUT', flag, val], capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=60)
        say(r.returncode != 0 and 'Traceback' not in r.stderr and f'FAIL os-pick {flag}' in (r.stdout + r.stderr),
            f'bad {flag} {val!r}: rc={r.returncode}, traceback={"Traceback" in r.stderr}, msg={(r.stdout + r.stderr).strip().splitlines()[-1][:80] if (r.stdout + r.stderr).strip() else "-"}')

    # H2: ospick.auto_linearize must not crash on empty/short arrays returned by oracle_runs
    sys.path.insert(0, os.path.join(KIT, 'tools'))
    import numpy as np
    from unittest import mock
    import gmk.ospick as _osp
    _fake_dev = [{'kind': 'BJT', 'ref': 'Q1'}]
    with mock.patch('gmk.dk.dk_setup', return_value={'devs': _fake_dev}):
        def _fake_runs(_gmk, _net, opt, _fs, sigs, strict=True):
            # Baseline (linearize == '') returns full-length zeros; linearized run returns empty array
            return [np.zeros_like(s) for s in sigs] if opt.get('--linearize', '') == '' else [np.array([], dtype=float) for _ in sigs]
        with mock.patch.object(_osp, 'oracle_runs', side_effect=_fake_runs):
            try:
                _keep, _lines = _osp.auto_linearize(GMK, os.path.join(FX, 'ce_bjt.net'), {'--gnd': '0V'}, [''], 2, [0.0], 1.0, ['5 kHz sine'], 0.0)
                say(len(_keep) == 0, f'H2 ospick empty array guard: kept={_keep} (want [])')
            except Exception as e:
                say(False, f'H2 ospick empty array guard raised {type(e).__name__}: {e}')

    # Task 1.5: ORACLE_CPP stderr diagnostics, --flag=val parsing, pots_not_set respects --set, >20 dB gain warn
    say('sig_idx=%d sample_idx=%ld failed_count=%d' in _osp.ORACLE_CPP, 'T1.5 ORACLE_CPP reports sig_idx/sample_idx/failed_count')
    import inspect, io
    from contextlib import redirect_stdout, redirect_stderr
    _src_os = inspect.getsource(_osp._os_pick)
    say("tok.startswith(k + '=')" in _src_os, 'T1.5 _os_pick supports --flag=val (e.g. --dbfs=-18)')
    say("pots_not_set(net, opt['--board'], opt['--set'])" in _src_os, 'T1.5 _os_pick preserves explicitly --set pots')
    say('high-gain stage detected' in _src_os, 'T1.5 _os_pick warns on >20 dB peak gain')
    say('V/FS {vin:g}/{vout:g}' in _src_os, 'T1.5 _os_pick prints V/FS clearly')
    _r_eq = subprocess.run([sys.executable, '-X', 'utf8', '-I', GMK, 'os-pick', os.path.join(FX, 'ce_bjt.net'), '--in', 'IN', '--out', 'OUT', '--dbfs=-18', '--levels=0'], capture_output=True, text=True, encoding='utf-8', errors='replace')
    say(_r_eq.returncode != 0 and 'not both' in (_r_eq.stdout + _r_eq.stderr), f'T1.5 --dbfs=-18 --levels=0 parsed via = form: rc={_r_eq.returncode}')
    # T1.5(i) behavioral RED->GREEN: oracle_runs must include (sig_idx, level, sample_idx, failed_count) when Oracle fails
    try:
        def _mock_emit(_gmk, _net, _opt, d):
            open(os.path.join(d, 'orc_dk.h'), 'w', encoding='utf-8').write('// nl ports 2\n')
            return subprocess.CompletedProcess([], 0, '', '')
        def _mock_run(_cmd, **_kw):
            return subprocess.CompletedProcess(_cmd, 0, '3\n', 'sig_idx=1 sample_idx=42 failed_count=3\n')
        with mock.patch.object(_osp, 'emit_cmd', side_effect=_mock_emit), \
             mock.patch.object(_osp, 'build_cpp', return_value=(0, '', '')), \
             mock.patch('subprocess.run', side_effect=_mock_run):
            _msg = ''
            try:
                _osp.oracle_runs(GMK, os.path.join(FX, 'ce_bjt.net'), {'--gnd': '0V'}, 48000.0, [np.zeros(8), np.zeros(8)], levels=['-18 dBu', '0 dBu'])
            except SystemExit as _e:
                _msg = str(_e.code)
        _ok_diag = all(tok in _msg for tok in ('sig_idx=1', 'level=0 dBu', 'sample_idx=42', 'failed_count=3')) and 'PASS' not in _msg
        say(_ok_diag, f'T1.5(i) oracle_runs fail diagnostic has sig_idx/level/sample_idx/failed_count and no PASS: {_msg}')
    except TypeError as _te:
        say(False, f'T1.5(i) oracle_runs missing levels param: {_te}')
    # T1.5(ii) negative-control: _os_pick must NEVER print PASS when Oracle fails
    _buf_o, _buf_e = io.StringIO(), io.StringIO()
    _fail_msg = ''
    with mock.patch.object(_osp, 'oracle_runs', side_effect=SystemExit('FAIL os-pick: Oracle failed sig_idx=0 level=0 dBu sample_idx=7 failed_count=1')), \
         mock.patch('gmk.audit.pots_not_set', return_value=[]), \
         redirect_stdout(_buf_o), redirect_stderr(_buf_e):
        try:
            _osp._os_pick([os.path.join(FX, 'ce_bjt.net'), '--in', 'IN', '--out', 'OUT', '--models', 'lib', '--map', 'm'])
        except SystemExit as _e:
            _fail_msg = str(_e.code)
    _all_out = _buf_o.getvalue() + _buf_e.getvalue() + _fail_msg
    say('FAIL os-pick' in _fail_msg and 'PASS' not in _all_out, f'T1.5(ii) negative control: no PASS printed when Oracle fails (stdout={len(_buf_o.getvalue())}B)')

    # H2 (RED->GREEN): _cpu_product() must raise SystemExit on build_cpp failure (not return None)
    with tempfile.TemporaryDirectory(prefix='gmk_h2_cpu_') as td_cpu:
        src_dir = os.path.join(td_cpu, 'source')
        os.makedirs(src_dir)
        open(os.path.join(src_dir, 'CompModel.h'), 'w', encoding='utf-8').write('// GMK_DK_BRIDGE\n')
        raised_se = False
        se_code = None
        with mock.patch.object(_osp, 'build_cpp', return_value=(1, 'compiler error: fatal', 'g++')):
            try:
                _osp._cpu_product(td_cpu)
            except SystemExit as _e:
                raised_se = True
                se_code = _e.code
        say(raised_se and se_code != 0, f'H2 _cpu_product raises SystemExit on build_cpp failure: raised={raised_se} code={se_code}')

    # H3 (RED->GREEN): cmd_os_pick() must NOT write evidence/os_pick_*.txt when exiting non-zero
    with tempfile.TemporaryDirectory(prefix='gmk_h3_save_') as td_save:
        save_path = os.path.join(td_save, 'evidence', 'os_pick_fail.txt')
        def _failing_os_pick(_args):
            print('partial output before failure')
            raise SystemExit(1)
        with mock.patch.object(_osp, '_os_pick', side_effect=_failing_os_pick):
            try:
                _osp.cmd_os_pick(['dummy.net', '--save', save_path])
            except SystemExit:
                pass
        say(not os.path.exists(save_path), f'H3 cmd_os_pick does NOT write evidence file on non-zero exit: exists={os.path.exists(save_path)}')

    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
