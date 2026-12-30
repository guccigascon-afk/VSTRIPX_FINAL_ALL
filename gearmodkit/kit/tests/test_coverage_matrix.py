#!/usr/bin/env python3
"""N4 (0.16.31): coverage matrix by component class. Every cell the kit does not cover must be REFUSED loudly (FAIL one line) or WARNed, never run silently.
Cells turned from silent into FAIL/WARN here (each case carries reason=):
  K  part type vs .model kind (NPN part on a PNP/TRIODE card, D on an NPN card, ZENER on a card without BV): dk + spice
  T  TRIODE/PENTODE card missing a core key (it silently inherited the 12AX7 / 6V6GT default): dk + spice
  E  `dk emit` without --config wrote an empty model (M=0, NV=0, rc 0)
  A  `audit-4b` guard for unmodelled parts in the Oracle was dead code (it read an attribute that does not exist)
  V  `check`: VERIFIED on a class with no curve-check channel (subckt) or missing curve evidence (OPTO/VCA/OTA/OPAMP/MOSFET)
  M  MOSFET: spice said the class has no dk/C++ model and no curve-check kind after it had both
  O  op-amp with no .model OPAMP and no .subckt in the lib ran on generic A0/GBW without a word
Usage: python3 -I kit/tests/test_coverage_matrix.py <path/to/gmk.py>"""
import os, re, shutil, subprocess, sys, tempfile, wave
import struct, math

GMK = os.path.abspath(sys.argv[1]); td = tempfile.mkdtemp(prefix="gmk_n4_"); fails = []

def run(cwd, *a):
    return subprocess.run([sys.executable, "-I", GMK, *a], cwd=cwd, capture_output=True, text=True, timeout=240)

def need(name, cond, reason, out=""):
    print(f"n4 {name}: {'PASS' if cond else 'FAIL'}")
    if not cond: fails.append(f"{name} (reason={reason})\n{str(out)[-600:]}")

def w(name, text):
    p = os.path.join(td, name)
    with open(p, "w", encoding="utf-8") as f:
        f.write(text)
    return p

LIB = w("m.lib", """* gmk: UNVERIFIED src=ds_x range="t"
.MODEL QOK NPN (IS=1e-14 BF=200)
* gmk: UNVERIFIED src=ds_x range="t"
.MODEL QPNP PNP (IS=1e-14 BF=200)
* gmk: UNVERIFIED src=ds_x range="t"
.MODEL DOK D (IS=1e-14 N=1.8 RS=1)
* gmk: UNVERIFIED src=ds_x range="t"
.MODEL TOK TRIODE (MU=100 EX=1.5 KG1=1315.924 KP=679.774 KVB=25690.8)
* gmk: UNVERIFIED src=ds_x range="t"
.MODEL TPART TRIODE (MU=100)
* gmk: UNVERIFIED src=ds_x range="t"
.MODEL POK PENTODE (MU=41.06 EX=1.07 KG1=647.3 KG2=2469 KP=216.3 KVB=12.15)
* gmk: UNVERIFIED src=ds_x range="t"
.MODEL PPART PENTODE (MU=41.06 EX=1.07 KG1=647.3 KP=216.3 KVB=12.15)
* gmk: UNVERIFIED src=ds_x range="t"
.MODEL NE5534 OPAMP (A0=1e5 GBW=10e6 VHR=2.0)
* gmk: UNVERIFIED src=ds_x range="t"
.MODEL MOK NMOS (VTO=2 KP=0.1)
""")
MAP = w("m.tsv", "VCC\t-\trail\tUNVERIFIED\t15\nV+\t-\trail\tUNVERIFIED\t15\nV-\t-\trail\tUNVERIFIED\t-15\n")

def bjt(card, typ="NPN"):
    return w(f"q_{typ}_{card}.net", f".section MAIN 1\nRIN R 1k 1=IN 2=B\nR1 R 100k 1=VCC 2=B\nQ1 {typ} {card} C=C B=B E=0V\nRC R 4k7 1=VCC 2=C\nRL R 10k 1=C 2=0V\n")
def tri(card):
    return w(f"v_{card}.net", f".section MAIN 1\nRIN R 1k 1=IN 2=G\nRG R 1M 1=G 2=0V\nV1 TRIODE {card} P=P G=G K=K\nRP R 100k 1=VCC 2=P\nRK R 1k5 1=K 2=0V\nRL R 1M 1=P 2=0V\n")
def pen(card):
    return w(f"p_{card}.net", f".section MAIN 1\nRIN R 1k 1=IN 2=G\nRG R 1M 1=G 2=0V\nV1 PENTODE {card} P=P G2=B2 G=G K=K\nRP R 100k 1=VCC 2=P\nR2 R 1M 1=VCC 2=B2\nRK R 1k 1=K 2=0V\nRL R 1M 1=P 2=0V\n")
def opa(part):
    return w(f"o_{part}.net", f".section MAIN 1\nRIN R 10k 1=IN 2=FB\nRF R 100k 1=FB 2=VO\nU1 {part} {part} 6=VO 3=0V 2=FB 7=V+ 4=V-\nRL R 10k 1=VO 2=0V\n")

def both(net, *extra):
    """-> [(tool, rc, out)] for dk op and spice op of the same net/lib/map."""
    base = [net, "--models", LIB, "--map", MAP, "--gnd", "0V"]
    r1 = run(td, "dk", "op", *base, *extra); r2 = run(td, "spice", "op", *base, "--print", "IN", *extra)
    return [("dk op", r1.returncode, r1.stdout + r1.stderr), ("spice op", r2.returncode, r2.stdout + r2.stderr)]

try:
    # K: part type vs .model kind --------------------------------------------------------------------------------------------------------------
    for tool, rc, out in both(bjt("QPNP")):
        need(f"K1 NPN part on a PNP card -> FAIL ({tool})", rc != 0 and "FAIL" in out and "Q1" in out and "QPNP" in out,
             "polarity flipped silently: v(c) 0.085 V (NPN) became 10.2 V (PNP card)", out)
    for tool, rc, out in both(bjt("TOK")):
        need(f"K2 BJT part on a TRIODE card -> FAIL ({tool})", rc != 0 and "FAIL" in out and "Q1" in out,
             "dk ran a BJT with default parameters, the triode card ignored", out)
    for tool, rc, out in both(w("d_npn.net", ".section MAIN 1\nRIN R 1k 1=IN 2=A\nD1 D QOK A=A K=0V\nRL R 10k 1=A 2=0V\n")):
        need(f"K3 diode part on an NPN card -> FAIL ({tool})", rc != 0 and "FAIL" in out and "D1" in out, "diode ran on BJT numbers", out)
    for tool, rc, out in both(w("z_nobv.net", ".section MAIN 1\nRIN R 1k 1=IN 2=X\nD1 ZENER DOK A=0V K=X\nR2 R 10k 1=X 2=0V\n")):
        need(f"K4 ZENER part on a card without BV -> FAIL ({tool})", rc != 0 and "FAIL" in out and "D1" in out and "BV" in out,
             "a zener with no breakdown ran as a plain diode: clamp absent without a word", out)
    for tool, rc, out in both(bjt("QOK")):
        need(f"K0 control: NPN part on an NPN card passes ({tool})", rc == 0 and "FAIL" not in out, "negative control", out)
    for tool, rc, out in both(w("d_plain.net", ".section MAIN 1\nRIN R 1k 1=IN 2=A\nD1 D DOK A=A K=0V\nRL R 10k 1=A 2=0V\n")):
        need(f"K0 control: plain D part on a D card passes ({tool})", rc == 0 and "FAIL" not in out, "negative control", out)

    # T: tube card with a missing core key --------------------------------------------------------------------------------------------------------
    for tool, rc, out in both(tri("TPART")):
        need(f"T1 TRIODE card without KG1/KP/KVB/EX -> FAIL ({tool})", rc != 0 and "FAIL" in out and "TPART" in out and "KG1" in out,
             "MU=100 alone ran: the rest silently came from the built-in 12AX7 numbers", out)
    for tool, rc, out in both(pen("PPART")):
        need(f"T2 PENTODE card without KG2 -> FAIL ({tool})", rc != 0 and "FAIL" in out and "PPART" in out and "KG2" in out,
             "KG2 silently came from the built-in 6V6GT number", out)
    for tool, rc, out in both(tri("TOK")) + both(pen("POK")):
        need(f"T0 control: complete tube card passes ({tool})", rc == 0 and "FAIL" not in out, "negative control", out)

    # E: dk emit without --config -------------------------------------------------------------------------------------------------------------------
    base = [bjt("QOK"), "--models", LIB, "--map", MAP, "--gnd", "0V", "--in", "IN", "--out", "C"]
    r = run(td, "dk", "emit", *base, "--outdir", os.path.join(td, "e0"))
    need("E1 dk emit without --config -> FAIL (was rc 0, empty model M=0, NV=0)", r.returncode != 0 and "FAIL" in r.stdout + r.stderr and "--config" in r.stdout + r.stderr,
         "an empty C++ model with rc 0 reads as a finished DSP", r.stdout + r.stderr)
    r = run(td, "dk", "emit", *base, "--config", "MAIN=", "--outdir", os.path.join(td, "e1"))
    with open(os.path.join(td, "e1", "gear_dk.h"), encoding="utf-8") as f:
        e1_hdr = f.read()
    need("E0 control: dk emit --config MAIN= passes and the model is not empty", r.returncode == 0
         and "constexpr int nConfigs = 1" in e1_hdr, "negative control", r.stdout + r.stderr)

    # A: audit-4b must refuse an Oracle that lacks an unmodelled part (a MUTE relay to ground here) -------------------------------------------------
    wv = os.path.join(td, "prod.wav")
    with wave.open(wv, "wb") as f:
        f.setnchannels(1); f.setsampwidth(2); f.setframerate(48000)
        f.writeframes(b"".join(struct.pack("<h", int(3000 * math.sin(2 * math.pi * 1000 * i / 48000))) for i in range(96000)))
    rly = w("rly.net", ".section MAIN 1\nRIN R 1k 1=IN 2=OUT\nRL R 10k 1=OUT 2=0V\nK1 RELAY 5V A=OUT B=0V\n")
    nor = w("norly.net", ".section MAIN 1\nRIN R 1k 1=IN 2=OUT\nRL R 10k 1=OUT 2=0V\n")
    a4 = lambda n: run(td, "audit-4b", n, "--models", LIB, "--map", MAP, "--gnd", "0V", "--in", "IN", "--out", "OUT", "--levels", "0", "--product", wv, "--f", "1000")
    r = a4(rly); o = r.stdout + r.stderr
    need("A1 audit-4b with an unmodelled RELAY in the Oracle -> FAIL unsupported elements", r.returncode != 0 and "unsupported elements" in o and "K1" in o,
         "guard read S['model'].unsup (never set): the relay was dropped and the null compared two circuits without it", o)
    r = a4(nor); o = r.stdout + r.stderr
    need("A0 control: no unmodelled part -> the guard does not fire", "unsupported elements" not in o, "negative control", o)

    # V: check, VERIFIED without a curve channel ----------------------------------------------------------------------------------------------------
    def proj(tag, net, lib):
        P = os.path.join(td, "P_" + tag); os.makedirs(P); run(P, "init", P, "--name", "T", "--code", "T01")
        with open(os.path.join(P, "netlist", "T.net"), "w") as f:
            f.write(net)
        with open(os.path.join(P, "spice", "models.lib"), "w") as f:
            f.write(lib)
        # the drawing the wiring was read from: without one `check` warns (schematic_gate), and V0 below allows no WARN at all
        with open(os.path.join(P, "sources", "drawing.txt"), "w") as f:
            f.write("schematic of T\n")
        run(P, "sources", "add", "sch_t", "sources/drawing.txt", "--page", "1", "--drawing")
        dp = os.path.join(P, "DECISIONS.md")
        with open(dp, encoding="utf-8") as f:
            d = f.read()
        d = re.sub(r"(?m)^- schematic:.*$", "- schematic: sch_t", d)
        with open(dp, "w", encoding="utf-8") as f:
            f.write(d if "- schematic: sch_t" in d else d.replace("## Gate\n", "## Gate\n- schematic: sch_t\n", 1))
        run(P, "lock", "netlist/T.net", "--root", "."); return P
    opto_net = ".section MAIN 1\nR1 R 10k 1=IN 2=OUT\nR0 R 1k 1=IN 2=0V\nU1 OPTO VTL5C3 CP=LED CN=0V A=OUT B=0V\nR2 R 1k 1=LED 2=0V\nR3 R 1k 1=LED 2=IN\nRL R 100k 1=OUT 2=0V\n"
    opto_lib = lambda st, src: f'* gmk: {st} src={src} range="t"\n.MODEL VTL5C3 OPTO (IS_LED=1e-12 N_LED=2.0 R_LED=100 I_REF=0.01 R_DARK=1e6 R_ON=200 GAMMA=1.0 TAU_A=0.005 TAU_R=0.050)\n'
    P = proj("ver", opto_net, opto_lib("VERIFIED", "ds_pe_vtl5c3")); r = run(P, "check", "--root", "."); o = r.stdout
    need("V1 check: VERIFIED OPTO without curve evidence -> verified FAIL naming VTL5C3", r.returncode != 0 and any(l.startswith("verified") and "FAIL" in l and "VTL5C3" in l for l in o.splitlines()),
         "OPTO is now in CURVE_TYPES: VERIFIED OPTO must require evidence/curve_VTL5C3.txt", o)
    P = proj("unv", opto_net, opto_lib("UNVERIFIED", "ds_pe_vtl5c3")); r = run(P, "check", "--root", "."); o = r.stdout
    need("V0 control: UNVERIFIED OPTO -> no verified FAIL or WARN", not any(l.startswith("verified") and ("FAIL" in l or "WARN" in l) for l in o.splitlines()) and "WARN" not in o, "negative control", o)
    opamp_net = ".section MAIN 1\nR0 R 1k 1=IN 2=0V\nRVP R 10k 1=V+ 2=0V\nRVM R 10k 1=V- 2=0V\nRIN R 10k 1=IN 2=FB\nRF R 100k 1=FB 2=VO\nU1 NE5534 NE5534 6=VO 3=0V 2=FB 7=V+ 4=V-\nRL R 10k 1=VO 2=0V\n"
    opamp_lib = lambda st, src: f'* gmk: {st} src={src} range="t"\n.MODEL NE5534 OPAMP (A0=1e5 GBW=10e6 VHR=2.0)\n'
    P = proj("opamp_ver", opamp_net, opamp_lib("VERIFIED", "ti_ne5534_slos070d")); r = run(P, "check", "--root", "."); o = r.stdout
    need("V2 check: VERIFIED OPAMP without curve evidence -> verified FAIL naming NE5534", r.returncode != 0 and any(l.startswith("verified") and "FAIL" in l and "NE5534" in l for l in o.splitlines()),
         "OPAMP is now in CURVE_TYPES: VERIFIED OPAMP must require evidence/curve_NE5534.txt", o)
    P = proj("opamp_unv", opamp_net, opamp_lib("UNVERIFIED", "ti_ne5534_slos070d")); r = run(P, "check", "--root", "."); o = r.stdout
    need("V3 control: UNVERIFIED OPAMP -> no verified FAIL or WARN", not any(l.startswith("verified") and ("FAIL" in l or "WARN" in l) for l in o.splitlines()) and "WARN" not in o, "negative control", o)

    # M: MOSFET is now modelled in dk (Wave 3) -------------------------------------------------------------------------------------------------------
    mos = w("mos.net", ".section MAIN 1\nRIN R 1k 1=IN 2=G\nRG R 1M 1=G 2=0V\nM1 NMOS MOK D=D G=G S=S\nRD R 4k7 1=VCC 2=D\nRS R 1k 1=S 2=0V\nRL R 10k 1=D 2=0V\n")
    (_, rc_d, o_d), (_, rc_s, o_s) = both(mos)
    need("M1 MOSFET in spice -> no spice-only WARN (dk, C++ and curve-check have the class)", rc_s == 0 and "spice-only" not in o_s, "the note was older than kind 11", o_s)
    need("M2 MOSFET in dk -> PASS op converged (Wave 3 MOSFET kind==11)", rc_d == 0 and "op converged" in o_d, "Wave 3 dk MOSFET support", o_d)

    # O: op-amp with no model in the lib ------------------------------------------------------------------------------------------------------------
    for tool, rc, out in both(opa("NE5534A")):
        need(f"O1 op-amp without .model OPAMP or .subckt -> WARN generic ({tool})", rc == 0 and "WARN" in out and "NE5534A" in out and "generic" in out,
             "A0 1e5 / GBW 1e7 constants ran with no source and no line", out)
    for tool, rc, out in both(opa("NE5534")):
        need(f"O0 control: op-amp with a card -> no WARN ({tool})", rc == 0 and "generic" not in out, "negative control", out)
finally:
    shutil.rmtree(td, ignore_errors=True)

if fails:
    print(f"\ntest_coverage_matrix: {len(fails)} FAIL"); [print("-", f) for f in fails]; sys.exit(1)
print("\ntest_coverage_matrix: PASS")
