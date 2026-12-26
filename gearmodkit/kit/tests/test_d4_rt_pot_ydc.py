#!/usr/bin/env python3
"""D4 regression: buildLinear() and gainAt() must evaluate DC operating point using
devdc's dynamic fields (kind==2 CORE p[4], kind==6 OPTO p[10]), not live signal-dependent
dev state. Otherwise mid-signal setPotsRt() bakes a signal-dependent ydc.
P0 (23/12): an OPTO stage asked for a --table must stay on Newton (a table has no memory for p[10]); the opto_tbl case checks
that and that the stage still settles to the quiet output after a mid-signal pot move (no permanent DC step).

Usage: python3 -I kit/tests/test_d4_rt_pot_ydc.py [path/to/gmk.py]
"""
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GMK = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(ROOT, 'tools', 'gmk.py')

OPTO_MODELS = (
    "* gmk: UNVERIFIED src=d4_fixture\n"
    ".MODEL VTL5C3 OPTO (IS_LED=1e-12 N_LED=2.0 R_LED=100 I_REF=0.01 R_DARK=1e6 R_ON=200 GAMMA=1.0 TAU_A=0.005 TAU_R=0.050)\n"
)
OPTO_MAP = "# name\texpr\tsource\tstatus\tvalue\nVB\t-\tfixture rail\thãng\t5\n"
OPTO_NET = (
    ".section MAIN 1\n"
    "R_LED_IN R 1k 1=IN 2=LED\n"
    "R_BIAS R 10k 1=VB 2=N_LDR\n"
    "U1 OPTO VTL5C3 CP=LED CN=0V A=N_LDR B=0V\n"
    "C_DUMMY C 10n 1=N_LDR 2=0V\n"
    "P1 POT 10k HI=N_LDR W=OUT LO=0V\n"
    "R_OUT R 100k 1=OUT 2=0V\n"
)

# For --table + linear pot (tblPotGrp < 0): add R_BYP so small-signal tablegen NMR passes
# at vin=0.2 V, high-Z R_OUT=10M so P1 does not perturb Km/Pdc (>1e-4), and cut OUT into
# a trivial load stage S2 so S1 holds both OPTO and live linear pot P1.
OPTO_TBL_NET = (
    ".section MAIN 1\n"
    "R_LED_IN R 1k 1=IN 2=LED\n"
    "R_BYP R 10k 1=IN 2=N_LDR\n"
    "R_BIAS R 10k 1=VB 2=N_LDR\n"
    "U1 OPTO VTL5C3 CP=LED CN=0V A=N_LDR B=0V\n"
    "C_DUMMY C 10n 1=N_LDR 2=0V\n"
    "P1 POT 10k HI=N_LDR W=OUT LO=0V\n"
    "R_OUT R 500M 1=OUT 2=0V\n"
    "R_S2 R 500M 1=OUT 2=OUT2\n"
    "R_L2 R 1G 1=OUT2 2=0V\n"
)

CORE_MODELS = "* gmk: UNVERIFIED src=d4_fixture\n"
CORE_MAP = (
    "# name\texpr\tsource\tstatus\tvalue\n"
    "T1_LM\t-\tfixture core\thãng\t0.5\n"
    "T1_SAT\t-\tfixture core\thãng\t0.005\n"
    "T1_HYST\t-\tfixture core\thãng\t0.05\n"
)
CORE_NET = (
    ".section MAIN 1\n"
    "R_IN R 100 1=IN 2=N_PRI\n"
    "T1 XFMR 1:1 P_TOP=N_PRI P_BOTTOM=0V S_TOP=N_SEC S_BOTTOM=0V\n"
    "R_SEC R 1k 1=N_SEC 2=0V\n"
    "P1 POT 10k HI=N_SEC W=OUT LO=0V\n"
    "R_OUT R 100k 1=OUT 2=0V\n"
)

HARNESS = r"""#include <cmath>
#include <complex>
#include <cstdio>
#include <cstdlib>
#include <memory>
#include <sstream>
#include <string>
#include <vector>
#define private public
#include "syn_dk.h"
#undef private

static int findDev(const gmkdk::Model& m, int kind) {
    for (size_t i = 0; i < m.dev.size(); ++i)
        if (m.dev[i].kind == kind) return static_cast<int>(i);
    return -1;
}

int main(int argc, char** argv) {
    if (argc < 2) { std::printf("usage: h opto|core|opto_tbl\n"); return 2; }
    const std::string mode = argv[1];
    const double fs = 48000.0;

    gmkdk::Model mQuiet, mHot;
    mQuiet.prepare(*syn::configs[0], fs, nullptr);
    mHot.prepare(*syn::configs[0], fs, nullptr);
    if (!mQuiet.dcok || !mHot.dcok) { std::printf("DCFAIL\n"); return 2; }

    const bool isCore = (mode == "core");
    const bool isTbl = (mode == "opto_tbl");
    const int wantKind = isCore ? 2 : 6;
    const int pIdx = isCore ? 4 : 10;

    gmkdk::Model& sQuiet = isTbl ? mQuiet.subStages[0] : mQuiet;
    gmkdk::Model& sHot = isTbl ? mHot.subStages[0] : mHot;

    const int dIdx = findDev(sHot, wantKind);
    if (dIdx < 0) { std::printf("NODEV kind=%d\n", wantKind); return 2; }

    if (isTbl) {
        if (sHot.tableOn() || sQuiet.tableOn()) {
            std::printf("FAIL OPTO stage runs on a memoryless table\n");
            return 1;
        }
    }

    sQuiet.prepareGainAt();
    sHot.prepareGainAt();

    // Drive mHot with loud signal to mutate dynamic device state (p[10] or p[4]).
    for (int i = 0; i < 256; ++i) {
        mHot.process(5.0);
        mQuiet.process(0.0);
    }

    const double stateQuietBefore = sQuiet.dev[static_cast<size_t>(dIdx)].p[pIdx];
    const double stateHotBefore = sHot.dev[static_cast<size_t>(dIdx)].p[pIdx];
    std::printf("state[%d] quiet=%.12g hot=%.12g\n", pIdx, stateQuietBefore, stateHotBefore);
    if (std::fabs(stateHotBefore - stateQuietBefore) < 1e-6) {
        std::printf("NOSTATECHANGE hot did not move dynamic field p[%d]\n", pIdx);
        return 2;
    }

    const double gQuiet = sQuiet.gainAt(1000.0);
    const double gHot = sHot.gainAt(1000.0);
    std::printf("gainAt(1k) quiet=%.12g hot=%.12g diff=%.12g\n", gQuiet, gHot, std::fabs(gHot - gQuiet));

    double pNew = 0.75;
    mQuiet.setPotsRt(&pNew);
    mHot.setPotsRt(&pNew);

    const double stateHotAfter = sHot.dev[static_cast<size_t>(dIdx)].p[pIdx];
    const double stateDiff = std::fabs(stateHotAfter - stateHotBefore);
    std::printf("ydc quiet=%.12g hot=%.12g diff=%.12g\n", sQuiet.ydc, sHot.ydc, std::fabs(sHot.ydc - sQuiet.ydc));
    std::printf("live state after setPotsRt before=%.12g after=%.12g diff=%.12g\n", stateHotBefore, stateHotAfter, stateDiff);

    int bad = 0;
    if (std::fabs(sHot.ydc - sQuiet.ydc) >= 1e-9) {
        std::printf("FAIL ydc drift: %.12g\n", std::fabs(sHot.ydc - sQuiet.ydc));
        ++bad;
    }
    if (std::fabs(gHot - gQuiet) >= 1e-9) {
        std::printf("FAIL gainAt drift: %.12g\n", std::fabs(gHot - gQuiet));
        ++bad;
    }
    if (stateDiff >= 1e-12) {
        std::printf("FAIL live state wiped: %.12g\n", stateDiff);
        ++bad;
    }

    if (isTbl) {
        const long clip0 = sHot.tblClip;
        double yQuietRest = 0.0, yHotRest = 0.0;
        for (int i = 0; i < 4096; ++i) {
            yQuietRest = mQuiet.process(0.0);
            yHotRest = mHot.process(0.0);
        }
        std::printf("after 4096: tblClip delta=%ld p[%d]=%.12g quiet=%.12g hot=%.12g diff=%.12g\n",
                    sHot.tblClip - clip0, pIdx, sHot.dev[static_cast<size_t>(dIdx)].p[pIdx],
                    yQuietRest, yHotRest, std::fabs(yHotRest - yQuietRest));
        for (int i = 0; i < 48000; ++i) {
            yQuietRest = mQuiet.process(0.0);
            yHotRest = mHot.process(0.0);
        }
        const double restDiff = std::fabs(yHotRest - yQuietRest);
        std::printf("after 52096: tblClip delta=%ld p[%d]=%.12g quiet=%.12g hot=%.12g diff=%.12g\n",
                    sHot.tblClip - clip0, pIdx, sHot.dev[static_cast<size_t>(dIdx)].p[pIdx],
                    yQuietRest, yHotRest, restDiff);
        if (restDiff >= 1e-6) {
            std::printf("FAIL persistent DC step at rest: %.12g\n", restDiff);
            ++bad;
        }
    }

    std::printf(bad ? "BAD %d\n" : "OK\n", bad);
    return bad ? 1 : 0;
}
"""


def _emit_and_run(cxx, td, sub, net, models, mp, mode, partition=False, out_node='OUT', extra_args=()):
    wd = os.path.join(td, sub)
    os.makedirs(wd, exist_ok=True)
    for name, text in (('c.net', net), ('models.lib', models), ('map.tsv', mp), ('h.cpp', HARNESS)):
        with open(os.path.join(wd, name), 'w', encoding='utf-8') as f:
            f.write(text)
    if partition:
        cmd = [
            sys.executable, '-I', GMK, 'dk', 'partition', 'c.net',
            '--cut', 'OUT', '--cut-check', 'warn',
            '--models', 'models.lib', '--map', 'map.tsv',
            '--in', 'IN', '--out', out_node, '--gnd', '0V',
            '--set', 'P1=0.5', '--name', 'syn', '--outdir', 'o',
            *extra_args,
        ]
    else:
        cmd = [
            sys.executable, '-I', GMK, 'dk', 'emit', 'c.net',
            '--models', 'models.lib', '--map', 'map.tsv',
            '--in', 'IN', '--out', out_node, '--gnd', '0V',
            '--config', 'MAIN=P1=0.5', '--name', 'syn', '--outdir', 'o',
            *extra_args,
        ]
    p = subprocess.run(cmd, cwd=wd, capture_output=True, text=True, encoding='utf-8', errors='replace')
    assert p.returncode == 0, f'{mode}: emit rc={p.returncode}\n{p.stdout}\n{p.stderr}'
    exe = os.path.join(wd, 'h' + ('.exe' if os.name == 'nt' else ''))
    c = subprocess.run([cxx, '-O1', '-std=c++17', '-Io', 'h.cpp', '-o', exe], cwd=wd, capture_output=True, text=True)
    assert c.returncode == 0, f'{mode}: compile failed\n{c.stderr[-2000:]}'
    r = subprocess.run([exe, mode], cwd=wd, capture_output=True, text=True)
    return r


MANY = r"""#include <cmath>
#include <cstdio>
#include <vector>
#include "syn_dk.h"
int main() {      // what setPotsRt gives must be what a fresh build at the same knob positions gives
    const auto& c = *syn::configs[0]; std::vector<double> x((size_t)c.npotgroups);
    gmkdk::Model rt, fresh; rt.prepare(c, 48000.0, nullptr); double y0 = 0, y1 = 0, y2 = 0;
    for (int i = 0; i < 2000; ++i) y0 = rt.process(1.0);
    for (size_t g = 0; g < x.size(); ++g) x[g] = 0.1 + 0.8 * double(g % 3) / 2;
    rt.setPotsRt(x.data()); fresh.prepare(c, 48000.0, x.data());
    for (int i = 0; i < 2000; ++i) { y1 = rt.process(1.0); y2 = fresh.process(1.0); }
    std::printf("%d elements: before %.9g, setPotsRt %.9g, fresh %.9g\n", (int)c.pots.size(), y0, y1, y2);
    const bool ok = std::fabs(y1 - y2) < 1e-6 * std::fabs(y2) && std::fabs(y1 - y0) > 0.1 * std::fabs(y0); std::puts(ok ? "OK" : "FAIL dead knobs"); return !ok;
}
"""

ENDS = r"""#include <cmath>
#include <cstdio>
#include "syn_dk.h"
int main() {
    int bad = 0;
    for (double from : {0.0, 1e-3, 0.5, 1.0}) for (double to : {0.6, 1.0, 0.0}) {
        gmkdk::Model rt, fresh; const double a[2] = {from, 0.5}, b[2] = {to, 0.5}; rt.prepare(*syn::configs[0], 96000.0, a); fresh.prepare(*syn::configs[0], 96000.0, b);
        rt.setPotsRt(b); const double y = rt.process(1.0), z = fresh.process(1.0); const bool ok = std::fabs(y - z) < 1e-6 && rt.fails == 0; bad += !ok;
        std::printf("5M pot %.3f -> %.1f: setPotsRt %.6f fresh %.6f %s\n", from, to, y, z, ok ? "ok" : "FAIL");
    }
    return bad;
}
"""

def _many_net(n):
    """n pots with two live halves each (2n elements), in a ladder"""
    l = ['.section MAIN 1']
    for i in range(n): a, b = 'IN' if i == 0 else f'N{i}', 'OUT' if i == n - 1 else f'N{i + 1}'; l += [f'P{i + 1} POT 10k HI={a} W={b} LO=0V']
    return '\n'.join(l + ['R_OUT R 100k 1=OUT 2=0V', 'C1 C 1n 1=OUT 2=0V', ''])

def test_many_pots():
    """exam 1176LN (26/12/2026): above 8 pot elements setPotsRt put the old value back without a word; every gate passed with dead knobs"""
    cxx = os.environ.get('CXX') or shutil.which('g++') or shutil.which('clang++')
    with tempfile.TemporaryDirectory(prefix='gmk_pots_') as td:
        for n in (4, 5, 16, 17):      # 8, 10, 32 and 34 elements; 32 is the limit of the runtime
            wd = os.path.join(td, str(n)); os.makedirs(wd)
            for name, text in (('c.net', _many_net(n)), ('models.lib', CORE_MODELS), ('map.tsv', '# name\texpr\tsource\tstatus\tvalue\n'), ('h.cpp', MANY)):
                with open(os.path.join(wd, name), 'w', encoding='utf-8') as f: f.write(text)
            p = subprocess.run([sys.executable, '-I', GMK, 'dk', 'emit', 'c.net', '--models', 'models.lib', '--map', 'map.tsv', '--in', 'IN', '--out', 'OUT', '--gnd', '0V',
                                '--config', 'MAIN=' + ','.join(f'P{i + 1}=0.5' for i in range(n)), '--name', 'syn', '--outdir', 'o'], cwd=wd, capture_output=True, text=True, encoding='utf-8', errors='replace')
            if n == 17: assert p.returncode != 0 and '34 pot elements' in p.stdout + p.stderr, f'34 elements must be refused by name: rc={p.returncode} {p.stdout[-400:]} {p.stderr[-400:]}'; print('34 elements: refused'); continue
            assert p.returncode == 0, p.stdout + p.stderr
            exe = os.path.join(wd, 'h' + ('.exe' if os.name == 'nt' else '')); c = subprocess.run([cxx, '-O1', '-std=c++17', '-Io', 'h.cpp', '-o', exe], cwd=wd, capture_output=True, text=True); assert c.returncode == 0, c.stderr[-2000:]
            r = subprocess.run([exe], capture_output=True, text=True); print(r.stdout.rstrip()); assert r.returncode == 0, f'{2 * n} elements: {r.stdout}'
        # dk partition has the same limit, and a pot at its end when the session opens can leave it again (5M volume)
        wd = os.path.join(td, '17'); p = subprocess.run([sys.executable, '-I', GMK, 'dk', 'partition', 'c.net', '--cut', 'N16', '--cut-check', 'warn', '--models', 'models.lib', '--map', 'map.tsv', '--in', 'IN', '--out', 'OUT', '--gnd', '0V', '--set', ','.join(f'P{i + 1}=0.5' for i in range(17)), '--name', 'syn', '--outdir', 'o'], cwd=wd, capture_output=True, text=True, encoding='utf-8', errors='replace')
        assert p.returncode != 0 and 'pot elements' in p.stdout + p.stderr, p.stdout + p.stderr
        wd = os.path.join(td, 'end'); os.makedirs(wd)
        for name, text in (('c.net', '.section MAIN 1\nP1 POT 5M HI=IN W=OUT LO=0V\nR1 R 10M 1=OUT 2=0V\nP2 POT 10k HI=IN W=X LO=0V\nR2 R 100k 1=X 2=0V\n'), ('models.lib', CORE_MODELS), ('map.tsv', '# name\texpr\tsource\tstatus\tvalue\n'), ('h.cpp', ENDS)):
            with open(os.path.join(wd, name), 'w', encoding='utf-8') as f: f.write(text)
        p = subprocess.run([sys.executable, '-I', GMK, 'dk', 'emit', 'c.net', '--models', 'models.lib', '--map', 'map.tsv', '--in', 'IN', '--out', 'OUT', '--gnd', '0V', '--config', 'MAIN=P1=0,P2=0.5', '--name', 'syn', '--outdir', 'o'], cwd=wd, capture_output=True, text=True, encoding='utf-8', errors='replace'); assert p.returncode == 0, p.stdout + p.stderr
        exe = os.path.join(wd, 'h' + ('.exe' if os.name == 'nt' else '')); c = subprocess.run([cxx, '-O1', '-std=c++17', '-Io', 'h.cpp', '-o', exe], cwd=wd, capture_output=True, text=True); assert c.returncode == 0, c.stderr[-2000:]
        r = subprocess.run([exe], capture_output=True, text=True); print(r.stdout.rstrip()); assert r.returncode == 0, r.stdout
    print('PASS test_many_pots')


def test_d4_rt_pot_ydc():
    cxx = os.environ.get('CXX') or shutil.which('g++') or shutil.which('clang++')
    assert cxx, 'no C++ compiler'
    fails = []
    with tempfile.TemporaryDirectory(prefix='gmk_d4_') as td:
        cases = [
            ('opto', OPTO_NET, OPTO_MODELS, OPTO_MAP, False, 'OUT', ()),
            ('core', CORE_NET, CORE_MODELS, CORE_MAP, False, 'OUT', ()),
            ('opto_tbl', OPTO_TBL_NET, OPTO_MODELS, OPTO_MAP, True, 'OUT2', ('--table', '1,1,64', '--table-fs', '48000', '--table-vin', '0.2')),
        ]
        for mode, net, models, mp, part, out_node, extra in cases:
            r = _emit_and_run(cxx, td, mode, net, models, mp, mode, part, out_node, extra)
            print(f'--- [{mode}] rc={r.returncode} ---')
            print(r.stdout.rstrip())
            if r.stderr:
                print(r.stderr.rstrip())
            if r.returncode != 0 or 'OK' not in r.stdout:
                fails.append(f'{mode}: rc={r.returncode}')
    if fails:
        raise AssertionError('D4 FAIL: ' + ', '.join(fails))
    print('PASS test_d4_rt_pot_ydc')


if __name__ == '__main__':
    test_d4_rt_pot_ydc(); test_many_pots()
