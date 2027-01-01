W=$1; export W OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
for s in a1 v o e l2 m3 n odd z; do echo "== $s"; timeout 500 python $s.py 2>&1 | grep -v Warn; done > again_$W.txt
