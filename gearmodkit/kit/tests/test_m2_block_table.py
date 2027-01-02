#!/usr/bin/env python3
"""M2 P3: value table of the last DECISIONS block vs the locked netlist. Usage: python3 -I test_m2_block_table.py <gmk.py>"""
import os, re, shutil, subprocess, sys, tempfile
GMK = os.path.abspath(sys.argv[1]); td = tempfile.mkdtemp(prefix="gmk_m2b_"); fails = []

def run(cwd, *a): return subprocess.run([sys.executable, "-I", GMK, *a], cwd=cwd, capture_output=True, text=True, timeout=180)
def need(name, cond, out=""):
    print(f"m2 {name}: {'PASS' if cond else 'FAIL'}")
    if not cond: fails.append(f"{name}\n{str(out)[-600:]}")

def proj(n, table):
    P = os.path.join(td, n); os.makedirs(P); run(P, "init", P, "--name", "T", "--code", "T01")
    with open(os.path.join(P, "netlist", "T.net"), "w") as f:
        f.write(".section MAIN 1\nRIN R 1M 1=IN 2=0V\nC_LPF C 680p 1=IN 2=N1\nR_L1 R 182 1=N1 2=0V\nP1 POT 10k 1=IN 2=N1 W=N1\n")
    run(P, "lock", "netlist/T.net", "--root", ".")
    d = os.path.join(P, "DECISIONS.md")
    with open(d, encoding="utf8") as f:
        t = f.read()
    i = t.index("\n## CPU")
    with open(d, "w", encoding="utf8") as f:
        f.write(t[:i].rstrip("\n") + "\n\n### R1 · test block\n\n" + table + "\n" + t[i:])
    return P

def bt(P):
    r = run(P, "check", "--root", "."); return r, [l for l in r.stdout.splitlines() if l.startswith("block-table")]

H = "| Ref | Cũ → mới | Pin | Lý do |\n|---|---|---|---|\n"
try:
    P = proj("bad", H + "| C_LPF | 1n5 → 68n | 1: A | x |\n| R_L1 | — → 182 | added | ok |\n| RIN | 1M → 1M | - | ok |\n")
    r, v = bt(P)
    need("P3 C_LPF 68n vs 680p -> FAIL ref + both values + file:line", len(v) == 1 and "C_LPF" in v[0] and "68n" in v[0] and "680p" in v[0] and re.search(r"DECISIONS\.md:\d+", v[0]) and re.search(r"T\.net:3", v[0]) and r.returncode != 0, r.stdout)
    P = proj("ok", H + "| C_LPF | 1n5 → 680p | 1: A | x |\n| R_L1 | — → 182 | added | ok |\n| RIN | 1M → 1M | - | ok |\n| P1 | 10k → 10kA | w | pot value is not compared |\n| C_GONE | — → 1u | added | ref not in netlist |\n| C_LPF2 | 1n → — | removed | removed |\n")
    r, v = bt(P); need("P3 control: matching table -> no block-table FAIL", not v, r.stdout)
    P = proj("val", "| Ref | Giá trị | Ghi chú |\n|---|---|---|\n| C_LPF | 68n | x |\n")
    r, v = bt(P); need("P3 `Giá trị` column also checked", len(v) == 1, r.stdout)
    P = proj("unk", "| Tên | Mô tả |\n|---|---|\n| C_LPF | 68n |\n\n| Ref | Cũ → mới |\n|---|---|\n| C_LPF | 1n5 → spec TBD |\n| R_L1 | ghi chú tự do |\n")
    r, v = bt(P); need("P3 control: unrecognised table / unparsable value -> not checked", not v, r.stdout)
finally:
    shutil.rmtree(td, ignore_errors=True)
if fails: print("\n".join(fails)); sys.exit(1)
print("m2 block-table: PASS")
