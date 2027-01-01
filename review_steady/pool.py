import sys,os,time,tempfile,random
v=sys.argv[1]; sys.path.insert(0,v+"/backend"); os.environ["PYTHONPATH"]=os.path.abspath(v+"/backend")
if __name__=="__main__":
    os.environ["HOME"]=tempfile.mkdtemp()
    from svcore import study_lock
    from svcore.launch import outside,remote,processes
    d=sys.argv[2]; p=d+"/a.svstudy.json"; open(p,"w").write("{}")
    f=study_lock.acquire(p,token="T",by=study_lock.MANAGER); remote.live_on(p,"T",{"id":"x","study":p,"pid":os.getpid()})
    with outside.pool(1) as ex:
        time.sleep(random.random())
        may=getattr(outside,"may",None) or outside._may
        may(); j=ex.submit(processes._pool_job,["sh","-c","echo x > ran.txt; sleep 1; echo x > whole.txt"],d,d+"/log"); may()
        os.unlink(f)       # asleep here, taken back, awake (a suspended computer's clocks stand still)
        j.result()
    print("went to its end")
