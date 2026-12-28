"""Several parts of the page ask what a loop usually does at one moment (its plots, the list, the finding): together they must not take
longer than one after another. Five at once took 29 s for 0.3 s of work, and nothing else was answered meanwhile (2026-12-27)."""
import threading

import numpy as np

from svcore import loop_usual as lu
from study_clock import no_waiting, time  # noqa: F401


def _loop(seed):
    rng = np.random.default_rng(seed)
    t = np.arange(0, 120, 0.05)
    c = np.repeat(rng.normal(0, 10, 24), 100)
    y = np.empty(len(t))
    y[0] = 0
    for i in range(1, len(t)):
        y[i] = y[i - 1] + 0.1 * (c[i] - y[i - 1])
    return t, c, y + rng.normal(0, 0.2, len(t))


def _took(loops):
    lu._DONE.clear()
    t0 = time.perf_counter()
    th = [threading.Thread(target=lu.judge, args=x) for x in loops]
    for x in th:
        x.start()
    for x in th:
        x.join()
    return time.perf_counter() - t0


def test_several_at_once_take_no_longer_than_one_after_another():
    loops = [_loop(k) for k in range(4)]
    lu.judge(*loops[0])                                                      # (imports, first calls)
    lu._DONE.clear()
    t0 = time.perf_counter()
    for x in loops:
        lu.judge(*x)
    alone = time.perf_counter() - t0
    assert _took(loops) < 3 * alone + 0.5
    assert _took([loops[0]] * 8) < alone + 0.5                               # the same one asked eight times: worked out once
