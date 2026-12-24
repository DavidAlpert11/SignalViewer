#!/bin/bash
# e2e.sh TREE OUTDIR test_file ...  - each e2e file in a session of its own, two at a time; ALL-GREEN only when every file has a green
# result (a killed test is not a passed one). TREE: a worktree with a built frontend/dist that nobody edits while this runs.
T=$1; O=$2; shift 2; mkdir -p "$O"; export SV_CHROMIUM=/opt/pw-browsers/chromium SV_DIST=$T/frontend/dist; cd "$T" || exit 1
printf "%s\n" "$@" | xargs -P 2 -I{} sh -c 'setsid -w python -m pytest -q tests/e2e/{}.py > '"$O"'/{}.log 2>&1; true'
bad=0; for f in "$@"; do l=$(tail -1 "$O/$f.log"); echo "$f: $l"; echo "$l" | grep -qE "^[0-9]+ passed" && ! echo "$l" | grep -qE "failed|error" || bad=1; done
grep -h "^FAILED" "$O"/*.log | cut -c1-220; [ $bad = 0 ] && echo ALL-GREEN || echo NOT-GREEN
