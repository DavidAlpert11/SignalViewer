#!/bin/bash
# start.sh PORT HOMEDIR  - the app on its own port and clean home; prints when it answers
mkdir -p "$2"; cd /home/user/SignalViewer
HOME="$2" setsid nohup python run.py --no-build --no-open --port "$1" > "$2/app.log" 2>&1 & echo $! > "$2/pid"
for i in $(seq 60); do curl -s -o /dev/null http://127.0.0.1:$1/ && echo "up on $1 pid $(cat $2/pid)" && exit 0; sleep .5; done; tail -20 "$2/app.log"; exit 1
