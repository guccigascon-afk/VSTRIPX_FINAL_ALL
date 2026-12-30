cd /home/claude/scratchV/wz/gearmodkit/kit
for t in test_a2_timeout_hardening test_w10_slot1_phase20 test_selftest_contract test_bundle3_vca_hardening test_bundle3b_freeze_wrapper; do echo "== $t"; timeout 100 python3 -I -B tests/$t.py tools/gmk.py 2>&1 | grep -v "^  File" | tail -9 | cut -c1-420; echo "rc ${PIPESTATUS[0]}"; done
echo "== who runs them"; grep -n "test_\*\|tests'\|glob" tools/gmk/selftest.py | cut -c1-220 | head
