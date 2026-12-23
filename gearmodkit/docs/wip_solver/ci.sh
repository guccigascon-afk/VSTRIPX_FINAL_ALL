#!/bin/bash
# ci.sh repo "subject" "body"
cd "$1" && git add -A && git commit -q -F - <<M && git push -q origin HEAD 2>&1 | tail -2; git log -1 --oneline; git status -sb | head -2
$2

$3

Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_01CYuYe3MLANfSyq6qSJPumU
M
