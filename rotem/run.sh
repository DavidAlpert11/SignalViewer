#!/bin/bash
# usage: run.sh VAR out files...
export SV_CHROMIUM=/opt/pw-browsers/chromium SV_VAR=$1; out=$2; shift 2
cd /tmp/claude-0/s/361628689404/scratchpad/rotem/A
S=$(date +%s.%N); python -m pytest -q -p no:cacheprovider --durations=0 --durations-min=0 "$@" > ../$out 2>&1; E=$(date +%s.%N)
echo "VAR=$SV_VAR wall $(echo "$E - $S" | bc) load $(cut -d' ' -f1 /proc/loadavg)"; tail -1 ../$out; python3 ../sum.py ../$out; grep "^FAILED\|^ERROR" ../$out | head -12
