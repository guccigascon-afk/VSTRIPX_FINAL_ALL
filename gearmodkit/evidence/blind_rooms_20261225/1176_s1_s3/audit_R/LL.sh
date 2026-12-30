#!/bin/bash
# L.sh ID cmd...
id=$1; shift
nice -n 5 python3 -I /root/.claude/plugins/synced/0a31a49d-ab7c-41aa-bffe-ce5fba55afac_5d88f6e5-c283-41d0-b99a-cc3b18e21fe9/legacy-adversarial-audit/skills/adversarial-audit/scripts/ledger.py run --ledger /home/claude/scratchR/ledger.jsonl --id $id --timeout 3500 --shell -- "$*"
