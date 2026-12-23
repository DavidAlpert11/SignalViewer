#!/bin/bash
# eyes.sh CTL_PORT '[["click",x,y],["type","text"],["key","Enter"],["scroll",x,y,dy],["hover",x,y],["double",x,y],["right",x,y],["drag",x1,y1,x2,y2],["wait",seconds]]'  -> path of a screenshot. '[]' = just look
curl -s --noproxy '*' -m 60 --data-binary "$2" http://127.0.0.1:$1/
