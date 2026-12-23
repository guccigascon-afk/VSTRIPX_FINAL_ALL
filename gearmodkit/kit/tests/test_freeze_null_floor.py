"""0.16.31 G7: `gmk freeze` compares stored vs fresh verify-cpp rows. A null at the arithmetic floor (<= -120 dB both) is the same
verdict whether it prints -190 or -209 dB (compiler/FMA noise), so it must MATCH; a real audible null shift must still DRIFT."""
import os, sys

GMK = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.abspath(
    os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tools', 'gmk.py'))
sys.path.insert(0, os.path.dirname(GMK))
from gmk.freeze import _rows, TOL      # noqa: E402
from gmk.replay import compare         # noqa: E402

ROW = 'MAIN        : null {n:.2f} dB (PASS <= -120 dB) | dc 5.3e-12 V (PASS <= 1e-4) | CPU 3.1 ns/spl | newton=2.1'


def drift(old_n, new_n):
    return compare(_rows(ROW.format(n=old_n)), _rows(ROW.format(n=new_n)), TOL)[0]


def main():
    bad = []

    def chk(ok, msg):
        print(('PASS ' if ok else 'FAIL ') + msg)
        if not ok: bad.append(msg)
    chk(not drift(-209.36, -190.06), 'floor: stored -209.36 vs fresh -190.06 dB => MATCH (the TS500 case, 19.3 dB apart)')
    chk(not drift(-190.06, -209.36), 'floor: stored -190.06 vs fresh -209.36 dB => MATCH')
    chk(not drift(-120.0, -150.0), 'floor: -120.0 vs -150.0 => MATCH (boundary)')
    chk(not drift(-95.0, -95.2), 'normal rows still within tol => MATCH')
    chk(bool(drift(-209.36, -80.0)), 'negative control: stored -209 vs fresh -80 dB (audible regression) => DRIFT')
    chk(bool(drift(-80.0, -209.36)), 'negative control: stored -80 vs fresh -209 dB (forged) => DRIFT')
    chk(bool(drift(-95.0, -80.0)), 'negative control: -95 vs -80 dB (above floor) => DRIFT')
    chk(bool(drift(-125.0, -119.0)), 'negative control: -125 vs -119 dB (crosses the floor, 6 dB) => DRIFT')
    old_l, new_l = 'Gain tuyệt đối B/A -0.256 dB  GHI (ABX nếu cần)', 'Gain tuyệt đối B/A -0.256 dB  GHI (xem os-pick)'
    chk(not compare(old_l, new_l, TOL)[0], 'evidence written before 23/12 with the old middle label => MATCH (same verdict)')
    chk(bool(compare(old_l, new_l.replace('GHI (xem os-pick)', 'SỬA'), TOL)[0]), 'negative control: middle label vs SỬA => DRIFT')
    from gmk.ear import verdict
    chk(verdict(0.2, 0.1, 0.5) == 'GHI (xem os-pick)', 'ear: a value between "ignore" and "fix" points to os-pick')
    print('=> PASS' if not bad else f'=> FAIL ({len(bad)})')
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
