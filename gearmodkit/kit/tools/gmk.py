#!/usr/bin/env python3
"""gmk.py — Gear Mod Kit single entry point (version in ../VERSION). Python 3 + numpy (scipy for WAV only).

  gmk.py check [--root DIR] [--decisions FILE]
                                     machine-checkable gate + handoff: kit MANIFEST, netlist sha = last ledger row,
                                     structural audit, check_sync, files cited in the last block (exist, made on a
                                     ledger netlist, their verdict line). Paste the block in the reply. FAIL = not done.
                                     Ledger: --decisions FILE, else the only DECISIONS*.md in DIR (0 or 2+ = FAIL).
                                     Gate `dsp:` entry = header[+sync_map][@BOARD]; no @BOARD = the Gate `board:`.
  gmk.py lock <net> [--name R3] [--root DIR] [--decisions FILE]
                                     after a block passes: audit, append sha row + generated change table (vs the
                                     previous row's file) to the ledger. First lock = golden. No hand-typed sha.
  gmk.py ac <net> --in N[,M] --out N[,M] [--map sync_map.tsv] [--board B] [--set SW1=HI,P1=0.5] [--close U7:2-3[=25]]
            [--gnd 0V,V+,V-] [--f 10:40000:240] [--csv out.csv] [--sens 5%] [--models lib] [--load A,B=10k]
                                     small-signal FR from the netlist itself (MNA), no hand-written deck, no ngspice.
                                     FAIL when --out is not reached from --in through modelled parts (OPEN on the path).
                                     --sens TOL: every R/C/L moved +-TOL at this --set; ear verdict per ref. Refs below
                                     "ignore" need no tuning and no measurement (gap triage).
  gmk.py ear A B [--sum] [--null DB] [--align | --lag N] [--abs-gain] [--no-fr] [--ch N]
                                     B against reference A, verdict per row of the ear table (AGENTS.md):
                                     A,B = FR csv (f,dB[,deg]) or WAV pair (same input, same rate) or --thd WAV pair.
                                     THD sweep csv (in_dbu,h2..h7 from `spice thd`, or a target typed from a manual:
                                     in_dbu,thd_pct | in_dbu,thd_max_pct): harmonic rule per level, even/odd flip, THD vs spec.
                                     WAV: always prints lag, gain and polarity of B; --align removes lag + gain first
                                     (captures, oversampled DSP); --lag N: known latency, no search (sine stimulus).
                                     --abs-gain: B/A gain is part of the verdict (same stimulus, same units: 4b vs 4a).
                                     --no-fr: no FR rows (sine stimulus: B/A at harmonic bins is not a response).
                                     Polarity is reported, never removed.
  gmk.py tools [word ... | S0..S5 | USE|OPTION|UNTRIED|NO]
                                     ready-made tools for a job (kit/tools.tsv), best first: run it before writing code or reading by eye.
  gmk.py highway fetch|status        once per machine, needs a network: the pinned google/highway headers of the stereo tube kernel (tube gears run
                                     4-6x lighter). Without them the kit works offline on the scalar solver, same solution.
  gmk.py spice deck|op|thd|ac <net> [--set ..] [--models lib] [--map sync_map.tsv] [--load A,B=24k] [--in A,B] [--out C,D]
            [--f 1000] [--levels -10,0,10,20] [--csv f.csv] [--print N1,N2]
                                     ngspice deck generated from the netlist (no hand deck). Fixtures = sync_map rows
                                     `NAME - source status value` (rails named as nodes, REF_LM/REF_DCR_P/REF_DCR_S/REF_K).
                                     thd: transient per level, H2..H7 dBc csv stamped with netlist sha. Needs ngspice.
                                     ac: small-signal FR at the .op point (transistors linearised), csv like gmk ac;
                                     --f F0:F1:PER_DECADE (default 10:40000:48). No hand-swapped analysis line.
                                     ac --sens TOL: the table of `gmk ac --sens` with tubes and transistors in: every R/C/L, every map
                                     fixture and the main tube/transistor card parameters moved +-TOL, one run each, in parallel.
                                     ac --config "A=SET;B=SET" [--at 15,1000,30000]: gain in dB, one row per config, one column per
                                     frequency (default 20,1000,20000); --csv f.csv writes the curves f_A.csv, f_B.csv. Not with --sens.
                                     Every ngspice run is limited to GMK_MEM_MB (4096) MB of memory (Windows: only by --timeout).
  gmk.py dk fr|ir|op|thd|fit|match|emit <net|lib> ...
                                     nodal DK from netlist: linear H(z)/IR, nonlinear op/thd/fit/match, C++ emit.
  gmk.py sources init|add|check [--root DIR]
                                     WP1 source ledger (`sources/manifest.tsv`): init, add file (auto-sha) or url, verify.
  tools/extra/ (lệnh hiếm, chạy bằng script riêng: python3 kit/tools/extra/<file> <cmd> ...):
    s1_check.py bom-parse <partslist.pdf|.txt|.csv> -o BOM.csv [--board B]   S1: parts list -> the CSV bom-diff reads
    s1_check.py bom-diff <net> <bom.csv> [--board B] [--ignore REF,...] [--ignore-file scope.tsv] [--allow SPEC,...]   S1: netlist vs BOM
    s1_check.py op-compare <net> <tp.tsv> [--mode dk|spice] [--board B] [--set ..] [--models lib] [--map m] [--gnd GND,0V] [--tol 0.1]   S1: DC vs test point
    s1_check.py lvs <net> <second reading.net> [--board B] [--save evidence/netgen.txt]   S1: hai lần đọc schematic có ra cùng mạch (netgen-lvs)
    audit_mutate.py audit-mutate <net> [--board B]   Lớp 2: 20 ca đột biến
  gmk.py init <DIR> [--no-study] | stage [check S0|S1|S2 | next] | study [check|digest] | anchor <net> [<net2> ...] --targets ... | audit-diff <net> ...
  gmk.py os-pick <net> --models lib --map m --in A[,B] --out C[,D] [--set S | --config "A=SET;B=SET"] [--dbfs -18,0 | --levels dBu,..] [--vfs-in V --vfs-out V] [--os-list 2,4,8]
                                     lightest oversampling + the parts nobody hears as nonlinear -> the `--os N [--linearize ..]` for dk bridge.
                                     --config (as in dk bridge): one verdict per switch position, the last line holds in all of them. More than 20 dB of gain
                                     without --vfs-in/--vfs-out: prints the pair to use. Every OS over: prints the highest input level each one passes.
  gmk.py audit-4b <net> ... --dsp dsp [--set S --params JSON | --config "A=SET;B=SET"] --levels d1,d2,d3 [--f 30,1000,5000] [--neg]
                                     product against the full circuit. --config: every switch position x every --f in one evidence file, --params read from
                                     the product. --neg: with a negative control (Output +1 dB must be rejected) in the same file.
  gmk.py curve-check <lib> ... | doctor [--arsenal] | dsp-stamp [--root DIR] [--vst3 P.vst3]
  gmk.py digitize <vectors|prepare|crop|draft|run> [WPD args...] [--wpd-dir DIR] [--src ID] [--page P] [--require-overlay]
  gmk.py model-swap <net> --models <lib> --ref <REF|MODEL> --alt <ALT_MODEL> --in A[,B] --out C[,D] [--save FILE]
  gmk.py dk verify-cpp|bridge|gr ... | spice gr ... | sources plan|log|grep|fetch|attach|audit
  gmk.py run [--root DIR] [--from S3|S4|S5] [--to S3|S4|S5] [--decisions FILE] [--dry-run] [--json]
                                     run S3->S5 sequentially fail-fast (stop on first FAIL, return exact rc).
  gmk.py version | selftest [--fast]

ac model (state it in the report): R/C/L as drawn; POT HI-W-LO split x = R(LO-W)/R (circuit fraction, no taper);
RHEOSTAT x*R; TRIMMER `10k@1k5` at nominal; gang `P3=0.3` sets P3A, P3B...; SWITCH sections take position HI/MID/LO
(MID and unset = open); XFMR a:b ideal, every winding 1 mOhm (with --map: coupled windings REF_LM, REF_DCR_P/S, REF_K, same as spice); dual/single op-amps from OPAMP below as VCVS
A0 1e6, GBW 10 MHz, or the A0, GBW of its .MODEL OPAMP card with --models (spice uses the same one-pole model), rails = AC ground. Everything else (diodes, transistors, DG412, heads, regulators) is OPEN and listed:
close a path explicitly with --close REF:pinA-pinB[=ohms]. --in on an op-amp output replaces that output.
"""

import os, re, shlex, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)                      # -I không tự thêm thư mục script
from gmk.core import GMK, EXIT_TOOL_ERROR, EXTRA, REMOVED, set_cli_timeout, rel_or_abs, sha
from gmk.ac import cmd_ac
from gmk.highway import cmd_highway
from gmk.admin import cmd_doctor, cmd_dsp_stamp, cmd_tools, cmd_version
from gmk.anchor import cmd_anchor
from gmk.ospick import cmd_os_pick
from gmk.audit import cmd_audit_4b, cmd_audit_diff, cmd_curve_check
from gmk.digitize import cmd_digitize
from gmk.dk import cmd_dk
from gmk.ear import cmd_ear
from gmk.gate import cmd_check, cmd_init, cmd_lock, cmd_manifest
from gmk.freeze import cmd_freeze
from gmk.model_swap import cmd_model_swap
from gmk.runner import cmd_run
from gmk.selftest import cmd_selftest
from gmk.sources import cmd_sources
from gmk.spice import cmd_spice
from gmk.stage import cmd_stage
from gmk.study import cmd_study

def help_text(cmd, cmds):
    """`gmk.py <cmd> --help`: the blocks of the usage text that name <cmd>, then the function's docstring when it names a flag they do not (or there is no block), else all of it."""
    blocks, cur = [], None
    for l in __doc__.splitlines():
        if l.startswith('  gmk.py '): cur = [l]; blocks.append(cur)
        elif cur is not None and l.startswith('     '): cur.append(l)
        else: cur = None
    pick = [b for b in blocks if re.search(r'(^|\| )' + re.escape(cmd) + r'\b', b[0][len('  gmk.py '):].replace('[', ' ')) and cmd in cmds]
    doc = (cmds[cmd].__doc__ or '').strip() if cmd in cmds else ''; flags = lambda t: set(re.findall(r'--[a-z][a-z0-9-]*', t))
    if pick:
        body = '\n'.join('\n'.join(b) for b in pick)
        if flags(doc) - flags(body): body += '\n\n' + doc
    elif doc: body = doc
    else: body = __doc__.strip()
    return f'usage: gmk.py {cmd if cmd in cmds else "<command>"} ...\n{body}\n'


if __name__ == '__main__':
    for _s in (sys.stdout, sys.stderr):
        if hasattr(_s, 'reconfigure'):
            _s.reconfigure(encoding='utf-8', errors='replace')
    argv = list(sys.argv[1:])
    timeout_val = None
    filtered = []
    ti = 0
    while ti < len(argv):
        arg = argv[ti]
        if arg == '--':
            filtered.extend(argv[ti:])
            break
        if arg == '--timeout':
            if timeout_val is not None:
                print('FAIL duplicate --timeout flag', file=sys.stderr)
                sys.exit(EXIT_TOOL_ERROR)
            if ti + 1 >= len(argv):
                print('FAIL --timeout requires a value in seconds', file=sys.stderr)
                sys.exit(EXIT_TOOL_ERROR)
            timeout_val = argv[ti + 1]
            ti += 2
        elif arg.startswith('--timeout='):
            if timeout_val is not None:
                print('FAIL duplicate --timeout flag', file=sys.stderr)
                sys.exit(EXIT_TOOL_ERROR)
            val = arg.split('=', 1)[1]
            if not val:
                print('FAIL --timeout requires a value in seconds', file=sys.stderr)
                sys.exit(EXIT_TOOL_ERROR)
            timeout_val = val
            ti += 1
        else:
            filtered.append(arg)
            ti += 1
    if timeout_val is not None:
        set_cli_timeout(timeout_val)
    argv = filtered
    cmds = {'highway': cmd_highway, 'freeze': cmd_freeze, 'init': cmd_init, 'stage': cmd_stage, 'study': cmd_study, 'anchor': cmd_anchor, 'audit-4b': cmd_audit_4b, 'os-pick': cmd_os_pick, 'audit-diff': cmd_audit_diff, 'curve-check': cmd_curve_check, 'model-swap': cmd_model_swap, 'digitize': cmd_digitize, 'dk': cmd_dk, 'sources': cmd_sources, 'check': cmd_check, 'lock': cmd_lock, 'spice': cmd_spice, 'ac': cmd_ac, 'ear': cmd_ear, 'manifest': cmd_manifest, 'version': cmd_version, 'doctor': cmd_doctor, 'dsp-stamp': cmd_dsp_stamp, 'tools': cmd_tools, 'run': cmd_run, 'selftest': cmd_selftest}
    if argv and (argv[0] in ('--help', '-h') or (argv[0] in cmds and (len(argv) > 1 and argv[1] in ('--help', '-h') or argv[0] != 'dk' and ('--help' in argv or '-h' in argv)))):
        print(help_text(argv[0], cmds), end=''); sys.exit(0)             # help: usage on stdout, rc 0, the command is NOT run (doctor, selftest)
    if argv and argv[0] in REMOVED:
        print(f'FAIL `{argv[0]}` was removed from the kit: {REMOVED[argv[0]]}', file=sys.stderr); sys.exit(2)
    if argv and argv[0] in EXTRA:
        print(f'moved: python3 kit/tools/extra/{EXTRA[argv[0]]} {argv[0]}'); sys.exit(2)
    if not argv or argv[0] not in cmds:
        print(__doc__, file=sys.stderr)
        sys.exit(2)
    if argv[0] == 'audit-diff':                                          # its report says which netlist it is of: `check --release` refuses one of another circuit
        for f in argv[1:]:
            if f.endswith('.net') and os.path.isfile(f):
                try:
                    fsha = sha(f, 8)
                except OSError:
                    pass
                else:
                    print('# cmd: python3 -I ' + ' '.join(shlex.quote(x) for x in [rel_or_abs(GMK, '.').replace('\\', '/'), *argv]))      # #70
                    print(f'# netlist {f} sha256 {fsha}', flush=True)
                break
    try:
        cmds[argv[0]](argv[1:])
    except subprocess.TimeoutExpired as e:
        t_s = f'{e.timeout:g}' if getattr(e, 'timeout', None) is not None else '?'
        print(f'FAIL timeout after {t_s}s', file=sys.stderr)
        sys.exit(EXIT_TOOL_ERROR)
    except FileNotFoundError as e:
        print(f'FAIL tool not found: {e}', file=sys.stderr)
        sys.exit(EXIT_TOOL_ERROR)
    except ModuleNotFoundError as e:
        mod = (e.name or '').split('.')[0]
        if mod not in ('numpy', 'scipy'): raise                          # a missing module of the kit is a bug: keep the traceback
        print(f'FAIL {mod} is not installed for this Python: "{sys.executable}" -m pip install {mod}', file=sys.stderr)
        sys.exit(EXIT_TOOL_ERROR)
