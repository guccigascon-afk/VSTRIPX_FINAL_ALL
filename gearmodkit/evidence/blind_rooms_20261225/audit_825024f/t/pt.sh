cd /home/claude/scratchV/wz/gearmodkit/kit
timeout 250 python3 -B -m pytest -q -p no:cacheprovider tests/test_bundle3_vca_hardening.py 2>&1 | tail -12 | cut -c1-260
for t in test_a2_timeout_hardening test_w10_slot1_phase20; do timeout 100 python3 -I -B tests/$t.py 2>&1 | tail -3; done
