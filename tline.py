import sys,time,os,contextlib,cProfile,pstats
root,f=sys.argv[1:3]; sys.path.insert(0,root+"/backend")
with contextlib.redirect_stdout(sys.stderr):
    from app.store import Store
    from app.run_line import line
    st=Store(); r=st.open_file(root+"/"+f).id
    p=cProfile.Profile(); t=time.process_time(); p.enable() if len(sys.argv)>3 else None; l=line(st,r,"en"); p.disable() if len(sys.argv)>3 else None; t=time.process_time()-t
print(root[-20:],f,round(t,2),"s cpu",str(l.get("head") or l)[:160])
if len(sys.argv)>3: pstats.Stats(p).sort_stats("cumulative").print_stats(28)
