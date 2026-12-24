import json,os,subprocess,sys
W="/tmp/claude-0/s/674001051928/scratchpad/people/omer/project"; B="/home/user/sfp/backend"; C=[sys.executable,"-m","signalviewer.cli"]; P=W+"/wing.svstudy.json"
run=lambda *a: print("$",a[0],subprocess.run(C+list(a),cwd=B,capture_output=True,text=True).stdout[-260:].strip())
run("study-new",P,"--from-command","./Program -o stat/run1 -per 1 -perdata 5 azimuth 45 ../model/config.xml:distance 1500 ../model/config.xml:gain 1 ../model/config.xml:payload 100 wind 0","--in",W+"/bin","--input","azimuth=param:20, 40, 60, 80, 120, 160","--input","distance=param:1250, 1500, 1750","--input","gain=param:1, 1.4, 1.8","--input","wind=hold:0, 5","--input","payload=param:100")
run("study-set",P,"--column","miss=output","--goal","miss:min","--condition","miss <= 30")
run("study-loop",P,"--yes","--max-rounds","1"); run("study-set",P,"--strategy","near","--batch","6"); run("study-loop",P,"--yes","--max-rounds","1"); run("study-show",P)
