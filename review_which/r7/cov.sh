for n in W1 W3 W4 W6 R2 R6; do rm -rf c_$n; git -C /home/user/SignalViewer/.claude/worktrees/agent-a390e53c084ff11fe archive 6641b89c0 backend tools docs pyproject.toml | (mkdir c_$n; tar x -C c_$n); python - $n <<'P'
import sys,re
src=open('plant.py').read().split('for n,f,a,b in F:')[0];g={};exec(src,g)
n,f,a,b=next(x for x in g['F'] if x[0].startswith(sys.argv[1]));p=f'c_{sys.argv[1]}/{f}';s=open(p).read();assert s.count(a)==1;open(p,'w').write(s.replace(a,b))
P
(cd c_$n/backend; echo "$n: $(timeout 90 python -m pytest -q -x -p no:cacheprovider tests/test_which_input.py -k 'not wrong_name and not noise and not processes and not scatter_that' 2>&1 | grep -E 'FAILED|passed|failed' | tr '\n' ' ' | cut -c1-200)"); done
