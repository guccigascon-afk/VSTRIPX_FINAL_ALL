"""P0 `gmk freeze`: (a) an evidence file counts as ACCEPTed only through the gate's own parser (_has_valid_accept: sha of this file, reason >= 15 chars,
last block, outside code fences); (b) the return code and stderr of the re-run command are read; (c) cpu evidence without a `# dsp sha256` stamp FAILs;
(d) with --allow-accept an ACCEPT that no human approved never ends in a plain `=> FROZEN`.
The re-run processes are replaced by canned results (check --release passes), so only freeze's own judgement is under test."""
import contextlib, hashlib, io, os, subprocess, sys, tempfile

GMK = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.abspath(
    os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tools', 'gmk.py'))
sys.path.insert(0, os.path.dirname(GMK))
from gmk import freeze                      # noqa: E402
from gmk.core import dsp_stamp_line, sha    # noqa: E402

RERUN_CPU = freeze._rerun_cpu

NAME = 'audit4b_X.txt'
CMD = '# cmd: python3 -I kit/tools/gmk.py audit-4b netlist/x.net --in IN --out OUT --dsp dsp\n'
LEVEL = ('=== 4B vs 4A ORACLE (48000 samples @ 48000 Hz, 1000 Hz @ {} dBu, Oracle 8x) ===\n'
         'Null (B-A re A rms)            {} dB  {} (ngưỡng -60)\nGain tuyệt đối B/A             +0.000 dB  PASS\n'
         'H2   -90.0 /   -90.0 dBc  BỎ QUA\nH3   -90.0 /   -90.0 dBc  BỎ QUA\n=> {}\n')
GOOD = ''.join(LEVEL.format(l, '-80.0', 'PASS', 'BỎ QUA') for l in ('-20', '-10', '-6'))
BAD = GOOD + LEVEL.format('4', '-40.0', 'FAIL', 'SỬA')
CPU = 'CPU stereo 48 kHz: 100.0 ns/stereo_spl | 0.0048 s/s | 0.48% CPU\n'
REASON = 'lý do đủ dài để người ký chịu trách nhiệm'


def run(evidence, accept='', rc=0, stderr='', name=NAME, fresh=None, verdict='=> PASS'):
    """-> (exit code, printed text) of cmd_freeze on a one-evidence Project whose re-run prints `fresh` (default: the stored text)"""
    with tempfile.TemporaryDirectory(prefix='gmk_frz_') as td:
        os.makedirs(os.path.join(td, 'tests')); os.makedirs(os.path.join(td, 'dsp'))
        def w(rel, t):
            with open(os.path.join(td, rel), 'w', encoding='utf-8') as f:
                f.write(t)
        w('dsp/x.h', '// dsp\n')
        w('DECISIONS.md', '# T\n\n## Gate\n- dsp: dsp/x.h\n- dsp_src: dsp/x.h\n\n## Block\n### Block 1 — PASS\n')
        stamp = dsp_stamp_line(td)
        assert stamp.startswith('# dsp sha256 '), stamp
        evidence = evidence.replace('@STAMP@', stamp)
        fp = os.path.join(td, 'tests', name); w('tests/' + name, evidence)
        with open(os.path.join(td, 'DECISIONS.md'), 'a', encoding='utf-8') as f:
            f.write(f'- tests/{name}\n' + accept.replace('@SHA@', sha(fp, 8)) + '\n')
        out_fresh = evidence if fresh is None else fresh

        def fake(cmd, **k):
            if 'check' in cmd: return subprocess.CompletedProcess(cmd, 0, f'bằng chứng  tests/{name}\n{verdict}\n', '')
            return subprocess.CompletedProcess(cmd, rc, out_fresh, stderr)
        real, buf, code = subprocess.run, io.StringIO(), None
        real_cpu = freeze._rerun_cpu
        freeze.subprocess.run = fake
        freeze._rerun_cpu = lambda *a, **_k: (out_fresh, None)
        try:
            with contextlib.redirect_stdout(buf): freeze.cmd_freeze(['--root', td])
        except SystemExit as e: code = e.code
        finally: freeze.subprocess.run = real; freeze._rerun_cpu = real_cpu
        return code, buf.getvalue()


def main():
    bad = []

    def chk(ok, msg, out=''):
        print(('PASS ' if ok else 'FAIL ') + msg + ('' if ok else '\n' + out))
        if not ok: bad.append(msg)

    head = CMD + '@STAMP@\n'
    import shutil
    if shutil.which('g++') or shutil.which('clang++'):
        for code in (0, 3):                       # a bench that prints its CPU line and then dies is not a measurement
            with tempfile.TemporaryDirectory(prefix='gmk_rc_') as td:
                with open(os.path.join(td, 'b.cpp'), 'w', encoding='utf-8') as f:
                    f.write('#include <cstdio>\nint main(){ std::puts("CPU stereo 48 kHz: 100.0 ns/stereo_spl | 0.0048 s/s | 0.48% CPU"); return ' + str(code) + '; }\n')
                out, err = RERUN_CPU('g++ -O2 b.cpp -o b && ./b', td, 120)
                chk((err is None and '0.48' in out) if code == 0 else (out is None and 'rc=3' in (err or '')), f'cpu bench rc={code} is read', f'{out!r} {err!r}')
    acc = f'- ACCEPT tests/{NAME} sha256=@SHA@: {REASON}'
    c, o = run(head + GOOD); chk(c == 0, 'control: clean evidence, rc 0 => FROZEN', o)
    c, o = run(head + BAD, rc=1); chk(c == 1, 'control: failing evidence without ACCEPT => NOT FROZEN', o)
    c, o = run(head + BAD, acc, rc=1); chk(c == 0, 'control: valid ACCEPT, re-run gives the same failing verdict with rc 1 => FROZEN', o)
    # (a)
    for tag, line in (('stale/wrong sha', acc.replace('@SHA@', hashlib.sha256(b'other').hexdigest()[:8])),
                      ('inside a code fence', '```\n' + acc + '\n```'),
                      ('reason too short', f'- ACCEPT tests/{NAME} sha256=@SHA@: ok'),
                      ('in an older block', acc + '\n\n### Block 2 — PASS\n- tests/' + NAME)):
        c, o = run(head + BAD, line, rc=0); chk(c == 1, f'ACCEPT {tag} => NOT FROZEN', o)
    # (b)
    c, o = run(head + GOOD, rc=3, stderr='boom-detail\n')
    chk(c == 1 and 'rc 3' in o and 'boom-detail' in o, 're-run rc 3 although stdout looks clean => NOT FROZEN, stderr shown', o)
    c, o = run(head + BAD, acc, rc=1, stderr='Traceback (most recent call last):\nValueError: crash-detail\n')
    chk(c == 1 and 'crash-detail' in o, 'valid ACCEPT does not excuse a crashed re-run (traceback)', o)
    c, o = run(head + BAD, acc, rc=1, fresh='', stderr='FAIL audit-4b: no-verdict-detail\n')
    chk(c == 1 and 'no-verdict-detail' in o, 'valid ACCEPT does not excuse a re-run that printed no verdict', o)
    # (c)
    ccmd = '# cmd: g++ -O2 tests/b.cpp -o b && ./b\n'
    c, o = run(ccmd + '@STAMP@\n' + CPU, name='cpu_X.txt'); chk(c == 0, 'control: stamped cpu evidence => FROZEN', o)
    c, o = run(ccmd + CPU, name='cpu_X.txt'); chk(c == 1 and 'no `# dsp sha256` stamp' in o, 'cpu evidence without a stamp => NOT FROZEN', o)
    # (d) `check --release --allow-accept` ends with the count; freeze must not drop it (attack Y15)
    last = lambda t: t.strip().splitlines()[-1]
    c, o = run(head + BAD, acc, rc=1, verdict='=> PASS KÈM 2 ACCEPT CHƯA DUYỆT (agent không tự ký: người duyệt bằng `--approvals FILE` ngoài Project)')
    chk(c == 2 and last(o) == '=> FROZEN WITH 2 UNAPPROVED ACCEPT', 'ACCEPT that no human approved => rc 2, the last line counts them', o)
    c, o = run(head + GOOD, rc=3, verdict='=> PASS KÈM 2 ACCEPT CHƯA DUYỆT (x)'); chk(c == 1 and last(o).startswith('=> NOT FROZEN'), 'a failing re-run beside an unapproved ACCEPT => NOT FROZEN, rc 1', o)
    c, o = run(head + BAD, acc, rc=1, verdict='=> PASS (1 ACCEPT đã duyệt)'); chk(c == 0 and last(o) == '=> FROZEN', 'control: approved ACCEPT => FROZEN, rc 0', o)
    print('=> PASS' if not bad else f'=> FAIL ({len(bad)})')
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
