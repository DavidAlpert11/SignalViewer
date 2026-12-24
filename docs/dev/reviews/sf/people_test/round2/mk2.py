exec(open("mk.py").read().split("run(\"study-new\"")[0])
run("study-set",P,"--column","azimuth=param:40, 50, 60, 70, 80, 120, 160"); run("study-loop",P,"--yes","--max-rounds","1"); run("study-show",P)
