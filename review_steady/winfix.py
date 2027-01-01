import re
s=open("win.py").read()
s=s.replace('listed.set(); time.sleep(.1); os._exit(1)','kids=real(["ps","--ppid",str(os.getpid()),"-o","pid="],capture_output=True,text=True).stdout.split(); time.sleep(.6); [os.system("kill -9 "+k+" 2>/dev/null") for k in kids]; os._exit(1)').replace("listed.wait(5)","time.sleep(.4)")
open("win_new.py","w").write(s)
s=s.replace('"new/backend"','"v3/backend"'); s=re.sub(r'(?m)^outside\.begun.*',r'''outside.begun(["sh","-c",f"sleep .5; echo x > {sys.argv[1]}"],start_new_session=True); time.sleep(3)''',s)
open("win_v3.py","w").write(s)
