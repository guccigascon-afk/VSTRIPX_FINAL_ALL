REAL = '''=== Validation Report: MP566 (ABCDEF019182FAEB5664616E4D353636) ===
  [PASS] ABI & Extensions   | Descriptor & Extension VTable Integrity       (0.00 ms)
         -> 8/12 extensions implemented with valid function tables
  [PASS] Ports              | Audio & Note Port Topology                    (0.01 ms)
         -> 2 audio ports, 0 note ports verified
  [PASS] Parameters         | Parameter Bounds, Uniqueness & Text Formatting (0.05 ms)
         -> Audited 7 parameters
  [PASS] State & Determinism | State Save/Load Roundtrip & Reset Determinism (18.88 ms)
         -> State bytes: 356, post-reset max sample delta: 0.00e0
  [PASS] DSP Invariance     | Variable Block-Size Invariance (1, 17, 64, 512) (7.68 ms)
         -> Max delta across block sizes: 0.00e0
  [PASS] Numerical Health   | Subnormal, +24 dBFS Overload & Recovery Health (84.79 ms)
         -> NaNs: 0, Infs: 0, Subnormals: 0 | Nom(-12dB) Gain=-11.7dB | Hot(+24dB) Gain=-20.9dB (TP=1.8dBTP) | Recovery delta=10.44dB
         WARN: Extended post-overload release/tail decay: output at -12 dBFS differed from pre-overload nominal by 10.44 dB after 128 ms
  [PASS] Real-Time Safety   | Zero-Allocation Audio Thread & Thread-Check Audit (87.11 ms)
         -> RT allocs: 0, RT frees: 0, bytes: 0, thread violations: 0
  [PASS] Bypass & Smoothing | Bypass Null-Test & Parameter Zipper-Noise Audit (28.09 ms)
         -> Bypass null residual: -400.0 dBFS | Max step slew: 2.0941/sample
         WARN: Param 'Drive dB' exhibited high step discontinuity (slew=2.094/sample; consider parameter smoothing)
  [PASS] Extended Contracts | Format-Specific Extended Host & Plugin Contracts (0.02 ms)
         -> IHostApplication::createInstance (IMessage + IAttributeList), IComponentHandler2 (setDirty & groupEdit)

Summary: 9/9 checks passed (0 failed)
'''
def ed(*prs):
    s = REAL
    for a, b in prs:
        assert s.count(a) == 1, a; s = s.replace(a, b)
    return s
RT_BAD = (('RT allocs: 0, RT frees: 0, bytes: 0', 'RT allocs: 1, RT frees: 1, bytes: 80'), ('[PASS] Real-Time', '[FAIL] Real-Time'), ('9/9 checks passed (0 failed)', '8/9 checks passed (1 failed)'))
HEAP = '# heap calls inside process(): same thread %d, other threads 12\n'
def ev(report=REAL, heap=HEAP % 0, rc=0, end='=> PASS\n'): return f'# vst3 MP566.vst3 sha256 {"0" * 16}\n# hph validate MP566.vst3 (rc {rc})\n{heap}{report}{end}'      # the file hph_check.py writes
BLK, RST = 'across block sizes: 0.00e0', 'sample delta: 0.00e0'

