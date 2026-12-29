#!/usr/bin/env python3
"""Live ngspice-39 verification bench for W8-T3: EQP-1A & LA-2A T4B.

Executes all SPICE netlists inside tempfile.TemporaryDirectory() and emits
structured JSON measurements to stdout. Reads kit Koren triode model cards
from gearmodkit/kit/models/audio_std.lib in read-only mode.

Honest provenance note:
- EQP-1A passive LCR values and 12AX7/12AU7 makeup biasing are MODEL_NOMINAL
  (108 MB Pultec EQP-1A manual PDF not yet digitized for S1 component lock).
- Kit audio_std.lib provides 12AX7 and 12AU7 Koren cards; 12BH7A and 6AQ5A
  (used in LA-2A) are absent from audio_std.lib and flagged as gaps.
- LA-2A T4B EL+CdS attenuator uses a separate dual-stage memory model (never
  substituting VTL5C3); sample-to-sample spread parameters are marked BOUND /
  MODEL_NOMINAL.
"""
import argparse
import json
import math
import os
import re
import shutil
import subprocess
import tempfile
from typing import Dict, List, Optional, Tuple

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
AUDIO_STD_LIB = os.path.join(REPO_ROOT, "gearmodkit", "kit", "models", "audio_std.lib")

# Classic EQP-1A passive network nominal values (MODEL_NOMINAL)
EQP1A_PASSIVE_NOMINAL = {
    "r_src": 600.0,
    "r_ser": 1000.0,
    "r_div_top": 9000.0,
    "r_div_bot": 1111.0,
    "r_load": 100000.0,
    # LF Boost/Cut (60 Hz nominal Pultec trick interaction)
    "c_lf_boost": 220e-9,
    "c_lf_cut": 470e-9,
    "r_lf_boost_max": 10000.0,
    "r_lf_cut_max": 10000.0,
    # HF Boost (5 kHz nominal resonant bell) & HF Cut (10 kHz shelf)
    "l_hf": 0.15,
    "c_hf": 6.8e-9,
    "r_bw_sharp": 120.0,
    "r_bw_broad": 600.0,
    "r_hf_boost_max": 10000.0,
    "c_hf_cut": 22e-9,
    "r_hf_cut_max": 10000.0,
}

# LA-2A T4B nominal parameters (MODEL_NOMINAL / BOUND; NOT VTL5C3)
T4B_NOMINAL = {
    "r_ser": 68000.0,
    "r_dark": 10e6,
    "r_on_eff": 2000.0,
    "gamma": 1.6,
    "tau_a": 0.0045,       # ~10 ms class step attack (90% ~ 2.3 * tau_a)
    "tau_r1": 0.060,       # ~60 ms fast initial release
    "tau_m_chg": 0.150,    # slow CdS memory charge buildup
    "tau_r2": 1.200,       # ~1.2 s slow memory release tail
    "w_fast": 0.72,
    "w_slow": 0.28,
}


def find_ngspice() -> str:
    exe = shutil.which("ngspice")
    if not exe:
        raise RuntimeError("ngspice executable not found in PATH")
    return exe


def get_ngspice_version() -> str:
    exe = find_ngspice()
    proc = subprocess.run([exe, "--version"], capture_output=True, text=True, check=False)
    for line in (proc.stdout + proc.stderr).splitlines():
        if "ngspice-" in line:
            return line.strip("* ").split(":")[0].strip()
    return "unknown"


def run_ngspice_deck(deck_text: str, timeout: int = 30) -> Tuple[str, str]:
    exe = find_ngspice()
    with tempfile.TemporaryDirectory(prefix="gmk_w8_t3_") as tmpdir:
        cir_path = os.path.join(tmpdir, "deck.cir")
        with open(cir_path, "w", encoding="utf-8") as fh:
            fh.write(deck_text)
        proc = subprocess.run(
            [exe, "-b", cir_path],
            cwd=tmpdir,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        if proc.returncode != 0:
            raise RuntimeError(
                f"ngspice exited with rc={proc.returncode}\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
            )
        return proc.stdout, proc.stderr


def load_koren_triode_params(model_name: str, lib_path: str = AUDIO_STD_LIB) -> Dict[str, float]:
    pattern = re.compile(
        rf"^\s*\.MODEL\s+{re.escape(model_name)}\s+TRIODE\s*\(([^)]+)\)",
        re.IGNORECASE,
    )
    with open(lib_path, "r", encoding="utf-8") as fh:
        for line in fh:
            m = pattern.match(line)
            if m:
                params: Dict[str, float] = {}
                for tok in m.group(1).split():
                    if "=" in tok:
                        k, v = tok.split("=", 1)
                        params[k.upper()] = float(v)
                for req in ("MU", "EX", "KG1", "KP", "KVB"):
                    if req not in params:
                        raise RuntimeError(f"Model {model_name} missing required parameter {req}")
                return params
    raise RuntimeError(f"Triode model {model_name} not found in {lib_path}")


def koren_triode_subckt(name: str, p: Dict[str, float]) -> str:
    """Standard Norman Koren triode behavioral subcircuit compatible with ngspice-39.

    Pins: 1=Plate (P), 2=Grid (G), 3=Cathode (K).
    Uses max(1e-12, ...) and safe log(1+exp(...)) clamping for robust DC/AC convergence.
    """
    mu = p["MU"]
    ex = p["EX"]
    kg1 = p["KG1"]
    kp = p["KP"]
    kvb = p["KVB"]
    return "\n".join([
        f".SUBCKT {name} 1 2 3",
        f"* Koren triode from audio_std.lib: MU={mu} EX={ex} KG1={kg1} KP={kp} KVB={kvb}",
        f"B_E1 e1 0 V={{ V(1,3)/{kp} * log(1 + exp( min(40, {kp}*(1/{mu} + V(2,3)/sqrt({kvb} + V(1,3)*V(1,3)))) )) }}",
        f"B_IP 1 3 I={{ (pow( max(1e-12, V(e1)), {ex} ) / {kg1}) * (1 + sgn(V(e1))) / 2 }}",
        "R_P 1 3 1e9",
        "R_G 2 3 1e9",
        "R_K 3 0 1e12",
        f".ENDS {name}",
    ])


def _parse_print_ac_table(stdout: str) -> List[Tuple[float, float, float]]:
    """Parse ngspice `print frequency vm(out) vp(out)` rows."""
    rows: List[Tuple[float, float, float]] = []
    num_re = re.compile(r"^\s*\d+\s+([0-9eE+\-.]+)\s+([0-9eE+\-.]+)\s+([0-9eE+\-.]+)")
    for line in stdout.splitlines():
        m = num_re.match(line)
        if m:
            f = float(m.group(1))
            mag = float(m.group(2))
            phs = float(m.group(3))
            rows.append((f, mag, phs))
    return rows


def _parse_print_tran_table(stdout: str, ncols: int) -> List[Tuple[float, ...]]:
    rows: List[Tuple[float, ...]] = []
    pat = r"^\s*\d+\s+" + r"\s+".join([r"([0-9eE+\-.]+)"] * ncols)
    num_re = re.compile(pat)
    for line in stdout.splitlines():
        m = num_re.match(line)
        if m:
            rows.append(tuple(float(m.group(i + 1)) for i in range(ncols)))
    return rows


def _parse_meas(stdout: str, name: str) -> float:
    m = re.search(rf"^\s*{re.escape(name)}\s*=\s*([0-9eE+\-.]+)", stdout, re.MULTILINE | re.IGNORECASE)
    if not m:
        raise RuntimeError(f"Could not parse .meas value '{name}' from ngspice output:\n{stdout}")
    return float(m.group(1))


def _mag_to_db(mag: float) -> float:
    return 20.0 * math.log10(max(mag, 1e-18))


def _interp_db_at_freq(rows: List[Tuple[float, float, float]], target_hz: float) -> float:
    if not rows:
        raise RuntimeError("Empty AC table")
    for i in range(len(rows) - 1):
        f0, m0, _ = rows[i]
        f1, m1, _ = rows[i + 1]
        if f0 <= target_hz <= f1:
            t = (math.log10(target_hz) - math.log10(f0)) / max(1e-12, math.log10(f1) - math.log10(f0))
            return _mag_to_db(m0) * (1.0 - t) + _mag_to_db(m1) * t
    closest = min(rows, key=lambda r: abs(r[0] - target_hz))
    return _mag_to_db(closest[1])


def _eqp1a_passive_deck(
    lf_boost: float = 0.0,
    lf_cut: float = 0.0,
    hf_boost: float = 0.0,
    hf_bw: float = 0.5,
    hf_cut: float = 0.0,
    short_lf_boost_cap: bool = False,
    short_hf_inductor: bool = False,
) -> str:
    """Classic coupled Pultec EQP-1A passive boost/cut LCR network.

    Topology (single nodal passive ladder):
    - Input divider sets ~ -20 dB flat insertion loss with 600 ohm source and 100k load.
    - LF Boost: series C_lb in parallel with top resistor portion of the attenuation ladder
      (lifts low shelf starting ~120 Hz down toward DC).
    - LF Cut: parallel C_lc across a higher-corner RC shunt leg inside the ladder so that
      simultaneous LF Boost + LF Cut creates the classic Pultec low-mid dip (~200-400 Hz)
      with low-end bass bump (~30-70 Hz).
    - HF Boost: series LCR resonant bell (L_hf + C_hf + R_bw) bridging the upper leg.
    - HF Cut: shunt C_hc via R_hc to ground.
    """
    p = EQP1A_PASSIVE_NOMINAL
    r_src = p["r_src"]
    r_load = p["r_load"]

    # LF boost leg: variable series bypass resistance across C_lb (lower R = more boost)
    # Use a shunt-plus-series Pultec divider:
    #   n_in -- R_top(10k) -- n_a -- R_bot_ser -- n_b -- R_gnd(1.11k) -- 0
    # At flat (all 0): R_top = 10k, R_gnd = 1.111k -> 1.111 / 11.711 ≈ 0.095 ≈ -20.4 dB
    #
    # LF boost raises impedance of shunt leg at low frequencies via L? No, classic Pultec
    # puts C_lb across the upper attenuation pot leg (Wait: cap in parallel with upper R
    # boosts HIGHS; cap in parallel with LOWER R boosts LOWS!).
    #
    # Exact nodal truth for Pultec EQP-1A LF stage:
    #   - Upper leg (series): n_in -- R_up -- n_out
    #   - Lower leg (shunt):  n_out -- [R_lb_ser + (R_lb_par || C_lb)] -- n_mid -- R_gnd -- 0
    # Wait:
    #   - At high freq, C_lb shorts R_lb_par -> lower leg impedance is small -> more attenuation!
    #   - At low freq, C_lb is open -> lower leg impedance is LARGER -> LESS attenuation (LF BOOST)!
    #   - LF Cut places C_lc across a second upper series resistor R_lc:
    #     At high freq, C_lc shorts R_lc -> normal loss!
    #     At low freq, C_lc opens -> MORE series resistance -> LF CUT!
    #
    # Because R_lb_par < R_lc (different RC corners: f_boost < f_cut), simultaneous
    # LF Boost + LF Cut produces a DIP in the overlap band (boost hasn't risen yet,
    # cut has already started!) and a net BUMP at deep bass (where boost takes over).
    #
    # That's the true passive LCR/RC physics of the Pultec trick!

    c_lb = 1e-18 if short_lf_boost_cap else 680e-9   # upper zero w/ Rgnd=1.11k at ~211 Hz (below LF cut)
    c_lc = 22e-9                                      # cut onset w/ Rup=10k at ~723 Hz (low-mid dip)

    # Scale pot resistances smoothly from 0..1
    r_lb_par = max(1.0, lf_boost * 22000.0)           # 0 -> shorted (flat), 1 -> 22k (max LF boost)
    r_lc_par = max(1.0, lf_cut * 47000.0)             # 0 -> shorted (flat), 1 -> 47k (max LF cut)

    # Series upper resistor baseline = 10k (gives ~ -20 dB with 1.1k shunt)
    r_up = 10000.0
    r_gnd = 1111.0

    # HF Boost resonant bell bridging upper resistor r_up:
    # Active only when hf_boost > 0
    l_hf = 1e-12 if short_hf_inductor else 0.15
    c_hf = 6.8e-9                                     # f0 = 1/(2pi*sqrt(0.15*6.8nF)) ≈ 4985 Hz
    r_bw = 150.0 + hf_bw * 1500.0                     # sharp (150 ohm) vs broad (1650 ohm)
    r_hb_pot = 100e6 if hf_boost <= 1e-6 else (1.0 - hf_boost) * 20000.0 + 50.0

    # HF Cut shunt to ground
    c_hc = 15e-9
    r_hc_pot = 100e6 if hf_cut <= 1e-6 else (1.0 - hf_cut) * 15000.0 + 220.0

    lines = [
        "* EQP-1A Classic Passive Coupled RC/LCR Filter (MODEL_NOMINAL)",
        "Vin in 0 DC 0 AC 1",
        f"Rsrc in n0 {r_src}",
        # Upper series leg: R_up bypassed by HF Boost LCR bell, in series with LF Cut RC
        f"Rup n0 n1 {r_up}",
        f"Rlc n1 out {r_lc_par}",
        f"Clc n1 out {c_lc}",
        # HF Boost resonant LCR bell bridging n0..n1 (upper leg)
        f"Rhbp n0 nh1 {r_hb_pot}",
        f"Lhf nh1 nh2 {l_hf}",
        f"Chf nh2 nh3 {c_hf}",
        f"Rbw nh3 n1 {r_bw}",
        # Lower shunt leg: R_gnd in series with LF Boost parallel RC (gives LF shelf boost)
        f"Rgnd out nlf {r_gnd}",
        f"Rlb nlf 0 {r_lb_par}",
        f"Clb nlf 0 {c_lb}",
        # HF Cut shunt leg
        f"Rhc out nhc {r_hc_pot}",
        f"Chc nhc 0 {c_hc}",
        # Tube grid input load
        f"Rload out 0 {r_load}",
        ".control",
        "ac dec 60 10 20000",
        "print frequency vm(out) vp(out)",
        "quit 0",
        ".endc",
        ".end",
    ]
    return "\n".join(lines) + "\n"


def _extract_bw_3db(rows: List[Tuple[float, float, float]], peak_f: float, peak_db: float) -> float:
    target = peak_db - 3.0
    left = rows[0][0]
    right = rows[-1][0]
    for f, m, _ in rows:
        if f < peak_f and _mag_to_db(m) <= target:
            left = f
    for f, m, _ in rows:
        if f > peak_f and _mag_to_db(m) <= target:
            right = f
            break
    return right - left


def run_eqp1a_passive_bench(
    short_lf_boost_cap: bool = False,
    short_hf_inductor: bool = False,
) -> Dict[str, object]:
    # 1. Flat bypass
    out_flat, _ = run_ngspice_deck(_eqp1a_passive_deck())
    rows_flat = _parse_print_ac_table(out_flat)
    flat_1k_db = _interp_db_at_freq(rows_flat, 1000.0)
    flat_dbs = [_mag_to_db(m) for _, m, _ in rows_flat]
    flat_ripple_db = max(flat_dbs) - min(flat_dbs)

    # 2. LF Boost only
    out_lfb, _ = run_ngspice_deck(
        _eqp1a_passive_deck(lf_boost=1.0, short_lf_boost_cap=short_lf_boost_cap)
    )
    rows_lfb = _parse_print_ac_table(out_lfb)
    lfb_40_rel = _interp_db_at_freq(rows_lfb, 40.0) - _interp_db_at_freq(rows_lfb, 1000.0)

    # 3. LF Cut only
    out_lfc, _ = run_ngspice_deck(_eqp1a_passive_deck(lf_cut=1.0))
    rows_lfc = _parse_print_ac_table(out_lfc)
    lfc_40_rel = _interp_db_at_freq(rows_lfc, 40.0) - _interp_db_at_freq(rows_lfc, 1000.0)

    # 4. Simultaneous LF Boost + LF Cut ("Pultec trick")
    out_trick, _ = run_ngspice_deck(
        _eqp1a_passive_deck(lf_boost=1.0, lf_cut=1.0, short_lf_boost_cap=short_lf_boost_cap)
    )
    rows_trick = _parse_print_ac_table(out_trick)
    trick_1k = _interp_db_at_freq(rows_trick, 1000.0)
    trick_30 = _interp_db_at_freq(rows_trick, 30.0) - trick_1k
    # Find deepest dip between 100 Hz and 1000 Hz
    dip_band = [(f, _mag_to_db(m) - trick_1k) for f, m, _ in rows_trick if 100.0 <= f <= 1000.0]
    trick_dip_f, trick_dip_db = min(dip_band, key=lambda x: x[1])
    trick_bump_above_dip_db = trick_30 - trick_dip_db

    # 5. HF Boost (5 kHz bell): sharp vs broad BW
    out_hfb_s, _ = run_ngspice_deck(
        _eqp1a_passive_deck(hf_boost=1.0, hf_bw=0.0, short_hf_inductor=short_hf_inductor)
    )
    rows_hfb_s = _parse_print_ac_table(out_hfb_s)
    hfb_s_1k = _interp_db_at_freq(rows_hfb_s, 1000.0)
    hf_band_s = [(f, _mag_to_db(m) - hfb_s_1k) for f, m, _ in rows_hfb_s if 1000.0 <= f <= 20000.0]
    hf_peak_s_f, hf_peak_s_db = max(hf_band_s, key=lambda x: x[1])
    hf_bw_s_hz = _extract_bw_3db(rows_hfb_s, hf_peak_s_f, hf_peak_s_db + hfb_s_1k)

    out_hfb_b, _ = run_ngspice_deck(
        _eqp1a_passive_deck(hf_boost=1.0, hf_bw=1.0, short_hf_inductor=short_hf_inductor)
    )
    rows_hfb_b = _parse_print_ac_table(out_hfb_b)
    hfb_b_1k = _interp_db_at_freq(rows_hfb_b, 1000.0)
    hf_band_b = [(f, _mag_to_db(m) - hfb_b_1k) for f, m, _ in rows_hfb_b if 1000.0 <= f <= 20000.0]
    hf_peak_b_f, hf_peak_b_db = max(hf_band_b, key=lambda x: x[1])
    hf_bw_b_hz = _extract_bw_3db(rows_hfb_b, hf_peak_b_f, hf_peak_b_db + hfb_b_1k)

    # 6. HF Cut (10 kHz shelf)
    out_hfc, _ = run_ngspice_deck(_eqp1a_passive_deck(hf_cut=1.0))
    rows_hfc = _parse_print_ac_table(out_hfc)
    hfc_20k_rel = _interp_db_at_freq(rows_hfc, 20000.0) - _interp_db_at_freq(rows_hfc, 1000.0)

    return {
        "flat_1k_db": round(flat_1k_db, 3),
        "flat_ripple_db": round(flat_ripple_db, 4),
        "lf_boost_40hz_rel_db": round(lfb_40_rel, 3),
        "lf_cut_40hz_rel_db": round(lfc_40_rel, 3),
        "pultec_trick_30hz_rel_db": round(trick_30, 3),
        "pultec_trick_dip_hz": round(trick_dip_f, 1),
        "pultec_trick_dip_rel_db": round(trick_dip_db, 3),
        "pultec_trick_bump_above_dip_db": round(trick_bump_above_dip_db, 3),
        "hf_boost_sharp_peak_hz": round(hf_peak_s_f, 1),
        "hf_boost_sharp_peak_rel_db": round(hf_peak_s_db, 3),
        "hf_boost_sharp_bw_hz": round(hf_bw_s_hz, 1),
        "hf_boost_broad_peak_hz": round(hf_peak_b_f, 1),
        "hf_boost_broad_peak_rel_db": round(hf_peak_b_db, 3),
        "hf_boost_broad_bw_hz": round(hf_bw_b_hz, 1),
        "hf_cut_20khz_rel_db": round(hfc_20k_rel, 3),
    }


def run_eqp1a_makeup_bench(b_plus_volts: float = 250.0) -> Dict[str, object]:
    """EQP-1A two-stage tube makeup amp using kit audio_std.lib 12AX7 + 12AU7 cards."""
    p_12ax7 = load_koren_triode_params("12AX7")
    p_12au7 = load_koren_triode_params("12AU7")

    deck = "\n".join([
        "* EQP-1A 12AX7 + 12AU7 Tube Makeup Stage (kit audio_std.lib Koren params, MODEL_NOMINAL)",
        koren_triode_subckt("T12AX7", p_12ax7),
        koren_triode_subckt("T12AU7", p_12au7),
        f"VBPLUS bplus 0 DC {b_plus_volts}",
        "Vin in 0 DC 0 AC 1",
        "Rg1 in 0 1meg",
        "Ra1 bplus p1 100k",
        "Rk1 k1 0 1.5k",
        "Ck1 k1 0 22u",
        "XV1 p1 in k1 T12AX7",
        "Cc1 p1 g2 0.1u",
        "Rg2 g2 0 470k",
        "Rk2 k2 0 10k",
        "XV2 bplus g2 k2 T12AU7",
        "Cout k2 out 10u",
        "Rload out 0 10k",
        ".control",
        "op",
        "print v(p1) v(k1) v(k2)",
        "ac dec 20 20 20000",
        "print frequency vm(out) vp(out)",
        "quit 0",
        ".endc",
        ".end",
    ]) + "\n"

    stdout, _ = run_ngspice_deck(deck)

    def _op_val(name: str) -> float:
        m = re.search(rf"^\s*{re.escape(name)}\s*=\s*([0-9eE+\-.]+)", stdout, re.MULTILINE | re.IGNORECASE)
        if not m:
            raise RuntimeError(f"Missing OP value {name} in output:\n{stdout}")
        return float(m.group(1))

    v_p1 = _op_val("v(p1)")
    v_k1 = _op_val("v(k1)")
    v_k2 = _op_val("v(k2)")
    ia1_ma = (b_plus_volts - v_p1) / 100.0 if b_plus_volts > 0 else 0.0
    ia2_ma = v_k2 / 10.0

    ac_rows = _parse_print_ac_table(stdout)
    gain_1k_db = _interp_db_at_freq(ac_rows, 1000.0)
    gain_20_db = _interp_db_at_freq(ac_rows, 20.0)
    gain_20k_db = _interp_db_at_freq(ac_rows, 20000.0)

    return {
        "b_plus_v": b_plus_volts,
        "v_p1_v": round(v_p1, 3),
        "v_k1_v": round(v_k1, 3),
        "ia1_ma": round(ia1_ma, 4),
        "v_k2_v": round(v_k2, 3),
        "ia2_ma": round(ia2_ma, 4),
        "gain_1khz_db": round(gain_1k_db, 3),
        "gain_20hz_db": round(gain_20_db, 3),
        "gain_20khz_db": round(gain_20k_db, 3),
        "models_source": "gearmodkit/kit/models/audio_std.lib (12AX7, 12AU7)",
        "missing_kit_models": ["12BH7A", "6AQ5A"],
    }


def _t4b_r_cell_expr(state_node: str, invert: bool = False) -> str:
    t = T4B_NOMINAL
    r_dark = t["r_dark"]
    r_on_eff = t["r_on_eff"]
    gamma = t["gamma"]
    s = f"min(1, max(0, V({state_node})))"
    if not invert:
        return f"1 / (1/{r_dark} + pow({s}, {gamma})/{r_on_eff})"
    # Deliberate mutation: resistance INCREASES with optical drive instead of decreasing
    return f"{r_dark} * (1 + 10 * {s})"


def run_la2a_t4b_bench(invert_resistance: bool = False) -> Dict[str, object]:
    """LA-2A T4B EL+CdS optical attenuator DC/tran bench (NOT VTL5C3)."""
    t = T4B_NOMINAL

    # 1. DC transfer sweep across normalized EL drive state s in [0..1]
    drive_points = [0.0, 0.05, 0.1, 0.2, 0.4, 0.6, 0.8, 1.0]
    dc_deck = "\n".join([
        "* LA-2A T4B Opto-Attenuator DC Gain Reduction Sweep (MODEL_NOMINAL / BOUND)",
        "Vin in 0 DC 1",
        "Vdrv drv 0 DC 0",
        f"Rser in out {t['r_ser']}",
        f"B_cell out 0 I={{ V(out) / ({_t4b_r_cell_expr('drv', invert=invert_resistance)}) }}",
        ".control",
        "dc Vdrv 0 1 0.05",
        "print v(drv) v(out)",
        "quit 0",
        ".endc",
        ".end",
    ]) + "\n"
    dc_out, _ = run_ngspice_deck(dc_deck)
    dc_rows = _parse_print_tran_table(dc_out, 3)
    sweep_map = {}
    for _, drv, vout in dc_rows:
        for dp in drive_points:
            if abs(drv - dp) < 1e-3:
                sweep_map[round(dp, 2)] = round(_mag_to_db(vout), 3)

    gr_dark_db = sweep_map.get(0.0, 0.0)
    gr_full_db = sweep_map.get(1.0, 0.0)

    # 2. Transient dual-stage attack + fast/slow release bench
    # Sidechain drive pulse: 0 V (0..10 ms), 1.0 V (10..210 ms), 0 V (210..1500 ms)
    # Fast branch: charge tau_a = 4.5 ms (~10 ms class step attack), decay tau_r1 = 60 ms
    # Slow memory branch: charge tau_m_chg = 150 ms, decay tau_r2 = 1.2 s
    tran_deck = "\n".join([
        "* LA-2A T4B Dual-Stage Attack & Fast/Slow Memory Release (MODEL_NOMINAL / BOUND)",
        "Vin in 0 DC 1",
        "Vsc sc 0 PULSE(0 1 10m 0.5m 0.5m 200m 2)",
        # Asymmetric RC state for fast branch
        "C_fast vf 0 1u",
        f"B_fast 0 vf I={{ (V(sc) - V(vf)) > 0 ? (V(sc) - V(vf))/{t['tau_a']*1e6} : (V(sc) - V(vf))/{t['tau_r1']*1e6} }}",
        "R_fast_gnd vf 0 1e12",
        # Asymmetric RC state for slow CdS memory branch
        "C_slow vs 0 1u",
        f"B_slow 0 vs I={{ (V(sc) - V(vs)) > 0 ? (V(sc) - V(vs))/{t['tau_m_chg']*1e6} : (V(sc) - V(vs))/{t['tau_r2']*1e6} }}",
        "R_slow_gnd vs 0 1e12",
        # Combined optical state s = w_fast * vf + w_slow * vs
        f"B_state st 0 V={{ {t['w_fast']}*V(vf) + {t['w_slow']}*V(vs) }}",
        "R_st_gnd st 0 1e9",
        # Audio divider
        f"Rser in out {t['r_ser']}",
        f"B_cell out 0 I={{ V(out) / ({_t4b_r_cell_expr('st', invert=invert_resistance)}) }}",
        ".control",
        "set width=256",
        "tran 1m 1.5s uic",
        "print time v(out) v(st) v(vf) v(vs)",
        "quit 0",
        ".endc",
        ".end",
    ]) + "\n"
    tran_out, _ = run_ngspice_deck(tran_deck)
    tran_rows = _parse_print_tran_table(tran_out, 5)
    if not tran_rows:
        raise RuntimeError("Empty T4B transient output")

    def _row_at(target_s: float) -> Tuple[float, ...]:
        return min(tran_rows, key=lambda r: abs(r[0] - target_s))

    peak_row = _row_at(0.209)
    peak_gr_db = _mag_to_db(peak_row[1])
    peak_st = peak_row[2]
    peak_vf = peak_row[3]

    # Attack time to 90% of peak on fast EL/CdS branch (~10 ms class)
    t_90_ms: Optional[float] = None
    for tm, _, _, vf, _ in tran_rows:
        if 0.010 <= tm <= 0.210 and vf >= 0.90 * peak_vf:
            t_90_ms = (tm - 0.010) * 1000.0
            break

    # Release progression after pulse ends at t=0.210s
    rel_80ms_row = _row_at(0.290)
    rel_400ms_row = _row_at(0.610)
    rel_1200ms_row = _row_at(1.410)

    gr_rel_80ms = _mag_to_db(rel_80ms_row[1])
    gr_rel_400ms = _mag_to_db(rel_400ms_row[1])
    gr_rel_1200ms = _mag_to_db(rel_1200ms_row[1])

    # Instantaneous optical state decay fractions (proves dual-stage fast vs slow tail)
    frac_80ms = rel_80ms_row[2] / max(1e-9, peak_st)
    frac_400ms = rel_400ms_row[2] / max(1e-9, peak_st)
    frac_1200ms = rel_1200ms_row[2] / max(1e-9, peak_st)

    return {
        "r_ser_ohms": t["r_ser"],
        "r_dark_ohms": t["r_dark"],
        "r_on_eff_ohms": t["r_on_eff"],
        "gr_dark_db": round(gr_dark_db, 4),
        "gr_full_drive_db": round(gr_full_db, 3),
        "dc_sweep_gr_db": {str(k): v for k, v in sorted(sweep_map.items())},
        "peak_tran_gr_db": round(peak_gr_db, 3),
        "attack_90pct_ms": round(t_90_ms, 2) if t_90_ms is not None else None,
        "gr_rel_80ms_db": round(gr_rel_80ms, 3),
        "gr_rel_400ms_db": round(gr_rel_400ms, 3),
        "gr_rel_1200ms_db": round(gr_rel_1200ms, 3),
        "state_frac_80ms": round(frac_80ms, 4),
        "state_frac_400ms": round(frac_400ms, 4),
        "state_frac_1200ms": round(frac_1200ms, 4),
        "status_note": "MODEL_NOMINAL / BOUND (T4B sample-to-sample spread unmeasured; NOT VTL5C3)",
    }


def run_all_benches() -> Dict[str, object]:
    return {
        "ngspice_version": get_ngspice_version(),
        "eqp1a_passive": run_eqp1a_passive_bench(),
        "eqp1a_makeup": run_eqp1a_makeup_bench(),
        "la2a_t4b": run_la2a_t4b_bench(),
    }


def write_metrics_tsv(results: Dict[str, object], out_path: str) -> None:
    p = results["eqp1a_passive"]
    m = results["eqp1a_makeup"]
    t = results["la2a_t4b"]
    rows = [
        ("EQP1A", "passive_ac", "flat_insertion_loss_1kHz", p["flat_1k_db"], "dB", "MODEL_NOMINAL", "PASS" if -22.0 <= p["flat_1k_db"] <= -18.0 else "FAIL"),
        ("EQP1A", "passive_ac", "flat_ripple_20_20kHz", p["flat_ripple_db"], "dB", "MODEL_NOMINAL", "PASS" if p["flat_ripple_db"] <= 0.5 else "FAIL"),
        ("EQP1A", "passive_ac", "lf_boost_40Hz_rel_1kHz", p["lf_boost_40hz_rel_db"], "dB", "MODEL_NOMINAL", "PASS" if p["lf_boost_40hz_rel_db"] >= 8.0 else "FAIL"),
        ("EQP1A", "passive_ac", "lf_cut_40Hz_rel_1kHz", p["lf_cut_40hz_rel_db"], "dB", "MODEL_NOMINAL", "PASS" if p["lf_cut_40hz_rel_db"] <= -8.0 else "FAIL"),
        ("EQP1A", "passive_ac", "pultec_trick_30Hz_rel_1kHz", p["pultec_trick_30hz_rel_db"], "dB", "MODEL_NOMINAL", "INFO"),
        ("EQP1A", "passive_ac", "pultec_trick_dip_freq", p["pultec_trick_dip_hz"], "Hz", "MODEL_NOMINAL", "INFO"),
        ("EQP1A", "passive_ac", "pultec_trick_dip_rel_1kHz", p["pultec_trick_dip_rel_db"], "dB", "MODEL_NOMINAL", "PASS" if p["pultec_trick_dip_rel_db"] <= -1.5 else "FAIL"),
        ("EQP1A", "passive_ac", "pultec_trick_bump_above_dip", p["pultec_trick_bump_above_dip_db"], "dB", "MODEL_NOMINAL", "PASS" if p["pultec_trick_bump_above_dip_db"] >= 2.0 else "FAIL"),
        ("EQP1A", "passive_ac", "hf_boost_sharp_peak_freq", p["hf_boost_sharp_peak_hz"], "Hz", "MODEL_NOMINAL", "INFO"),
        ("EQP1A", "passive_ac", "hf_boost_sharp_peak_rel_1kHz", p["hf_boost_sharp_peak_rel_db"], "dB", "MODEL_NOMINAL", "PASS" if p["hf_boost_sharp_peak_rel_db"] >= 8.0 else "FAIL"),
        ("EQP1A", "passive_ac", "hf_boost_sharp_bw_3dB", p["hf_boost_sharp_bw_hz"], "Hz", "MODEL_NOMINAL", "PASS" if p["hf_boost_sharp_bw_hz"] < p["hf_boost_broad_bw_hz"] else "FAIL"),
        ("EQP1A", "passive_ac", "hf_boost_broad_bw_3dB", p["hf_boost_broad_bw_hz"], "Hz", "MODEL_NOMINAL", "INFO"),
        ("EQP1A", "passive_ac", "hf_cut_20kHz_rel_1kHz", p["hf_cut_20khz_rel_db"], "dB", "MODEL_NOMINAL", "PASS" if p["hf_cut_20khz_rel_db"] <= -6.0 else "FAIL"),
        ("EQP1A", "makeup_op", "v_p1_12ax7_plate", m["v_p1_v"], "V", "MEASURED_NGSPICE", "PASS" if 100.0 <= m["v_p1_v"] <= 190.0 else "FAIL"),
        ("EQP1A", "makeup_op", "ia1_12ax7_plate", m["ia1_ma"], "mA", "MEASURED_NGSPICE", "PASS" if 0.5 <= m["ia1_ma"] <= 2.0 else "FAIL"),
        ("EQP1A", "makeup_op", "v_k2_12au7_cathode", m["v_k2_v"], "V", "MEASURED_NGSPICE", "PASS" if 5.0 <= m["v_k2_v"] <= 50.0 else "FAIL"),
        ("EQP1A", "makeup_ac", "gain_1kHz", m["gain_1khz_db"], "dB", "MEASURED_NGSPICE", "PASS" if m["gain_1khz_db"] >= 20.0 else "FAIL"),
        ("LA2A", "t4b_dc", "gr_dark", t["gr_dark_db"], "dB", "MODEL_NOMINAL", "PASS" if -0.2 <= t["gr_dark_db"] <= 0.0 else "FAIL"),
        ("LA2A", "t4b_dc", "gr_full_drive", t["gr_full_drive_db"], "dB", "MODEL_NOMINAL", "PASS" if t["gr_full_drive_db"] <= -20.0 else "FAIL"),
        ("LA2A", "t4b_tran", "peak_tran_gr", t["peak_tran_gr_db"], "dB", "BOUND", "PASS" if t["peak_tran_gr_db"] <= -15.0 else "FAIL"),
        ("LA2A", "t4b_tran", "attack_90pct", t["attack_90pct_ms"], "ms", "BOUND", "PASS" if (t["attack_90pct_ms"] is not None and 5.0 <= t["attack_90pct_ms"] <= 20.0) else "FAIL"),
        ("LA2A", "t4b_tran", "gr_rel_80ms", t["gr_rel_80ms_db"], "dB", "BOUND", "INFO"),
        ("LA2A", "t4b_tran", "gr_rel_400ms", t["gr_rel_400ms_db"], "dB", "BOUND", "INFO"),
        ("LA2A", "t4b_tran", "gr_rel_1200ms", t["gr_rel_1200ms_db"], "dB", "BOUND", "INFO"),
        ("LA2A", "t4b_tran", "state_frac_80ms", t["state_frac_80ms"], "ratio", "BOUND", "PASS" if t["state_frac_80ms"] < 0.6 else "FAIL"),
        ("LA2A", "t4b_tran", "state_frac_400ms", t["state_frac_400ms"], "ratio", "BOUND", "PASS" if 0.05 <= t["state_frac_400ms"] <= 0.35 else "FAIL"),
    ]
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write("unit\tbench\tmetric\tvalue\tunits\tprovenance\tstatus\n")
        for r in rows:
            fh.write("\t".join(str(x) for x in r) + "\n")


def main() -> int:
    parser = argparse.ArgumentParser(description="Live ngspice bench for EQP-1A and LA-2A T4B")
    parser.add_argument("--write-tsv", default="", help="Optional output path for metrics_w8.tsv")
    args = parser.parse_args()
    results = run_all_benches()
    if args.write_tsv:
        write_metrics_tsv(results, args.write_tsv)
    print(json.dumps(results, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
