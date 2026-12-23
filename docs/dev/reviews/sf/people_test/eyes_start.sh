#!/bin/bash
# eyes_start.sh APP_PORT CTL_PORT DIR LANG
D=/tmp/claude-0/s/674001051928/scratchpad; mkdir -p $3/shots; $D/kit/start.sh $1 $3/home; cd $D/kit
setsid nohup python eyes_server.py $1 $2 $3/shots $4 > $3/eyes.log 2>&1 & echo $! > $3/eyes.pid
for i in $(seq 60); do grep -q ready $3/eyes.log && echo "eyes ready" && exit 0; sleep .3; done; cat $3/eyes.log; exit 1
