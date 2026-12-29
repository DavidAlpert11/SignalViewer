"""numpy's linear algebra takes one thread in the app and in the process that manages the rounds, and a program they start is told nothing of it. The tests
themselves run so (conftest.py), so no test had seen what the app did: Results stood for minutes on six small estimates at a time."""
import os
import subprocess
import sys

import pytest

BACKEND = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
THREADS = """
import os
was = dict(os.environ)
{load}
import numpy
from svcore.one_thread import openblas
print(*[getattr(lib, name)() for lib, name in openblas("get_num_threads")], dict(os.environ) == was)
"""


def said(load, **env):
    clean = {k: v for k, v in os.environ.items() if k not in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS")}
    return subprocess.run([sys.executable, "-c", THREADS.format(load=load)], cwd=BACKEND, env={**clean, "PYTHONPATH": BACKEND, **env}, capture_output=True, text=True, timeout=120).stdout.split()


@pytest.mark.skipif((os.cpu_count() or 1) < 2, reason="one core: one thread anyway")
@pytest.mark.parametrize("load", ["import app.main", "from signalviewer import study; study._loops()", "import signalviewer.cli"])
def test_numpy_takes_one_thread_and_the_environment_is_as_it_was(load):
    plain, got = said(""), said(load)
    if len(plain) == 1:
        pytest.skip("this numpy has another library")
    assert int(plain[0]) > 1 and got == ["1", "True"], (plain, got)


def test_what_the_user_set_is_kept():
    code = "import os\nfrom svcore.one_thread import load_numpy\nload_numpy()\nprint(os.environ['OPENBLAS_NUM_THREADS'], 'OMP_NUM_THREADS' in os.environ)"
    env = {k: v for k, v in os.environ.items() if k != "OMP_NUM_THREADS"}
    out = subprocess.run([sys.executable, "-c", code], cwd=BACKEND, env={**env, "OPENBLAS_NUM_THREADS": "3", "PYTHONPATH": BACKEND}, capture_output=True, text=True, timeout=60).stdout
    assert out.split() == ["3", "False"]
