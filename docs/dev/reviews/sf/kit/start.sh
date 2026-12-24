#!/bin/bash
# start.sh TREE PORT HOMEDIR - the built app of TREE on its own port and a clean home; its pid in HOMEDIR/pid (stop only that one)
(exec 3<>/dev/tcp/127.0.0.1/$2) 2>/dev/null && { echo "PORT $2 IS TAKEN: choose another"; exit 1; }
mkdir -p "$3"; cd "$1" || exit 1
HOME="$3" setsid nohup python run.py --no-build --no-open --port "$2" > "$3/app.log" 2>&1 & echo $! > "$3/pid"
for i in $(seq 60); do curl -s -o /dev/null http://127.0.0.1:$2/ && echo "up on $2 pid $(cat "$3/pid")" && exit 0; sleep .5; done; tail -20 "$3/app.log"; exit 1
