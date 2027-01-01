#!/bin/bash
# wait_ci.sh RUN: waits for a run and says what failed
R=repos/davidalpert11/signalviewer/actions; I=$1
until [ "$(gh api $R/runs/$I -q .status 2>/dev/null)" = completed ]; do sleep 45; done
gh api $R/runs/$I -q '[.id,.head_branch,.conclusion,.run_started_at,.updated_at]|@tsv'
gh api "$R/runs/$I/jobs?per_page=50" -q '.jobs[]|select(.conclusion!="success")|[.name,.conclusion]|@tsv'
for J in $(gh api "$R/runs/$I/jobs?per_page=50" -q '.jobs[]|select(.conclusion=="failure").id'); do gh api $R/jobs/$J/logs | grep -E "FAILED|E   +[A-Za-z].*(Error|assert)|WORSE|error TS" | cut -c30-300 | head -12; done
