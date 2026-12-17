"""Many requests at once on big files (owner, 2026-11-18: "can it crash?"). A stress test with 48 threads found
two things: listing the signals while another request made one failed ("dictionary changed size during
iteration", a 500), and heavy computations all at once took the server past 9 GB until the system killed it."""
import asyncio
import os
import sys
import threading
import time

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app import common  # noqa: E402
from app.store import Store  # noqa: E402


def test_heavy_computations_run_a_few_at_a_time():
    running, most = 0, 0
    lock = threading.Lock()

    def job(_i):
        nonlocal running, most
        with lock:
            running += 1
            most = max(most, running)
        time.sleep(0.02)
        with lock:
            running -= 1
        return _i

    async def main():
        return await asyncio.gather(*(common.heavy(job, i) for i in range(30)))

    assert asyncio.run(main()) == list(range(30))                  # every one done, in order
    assert most == common.HEAVY_JOBS and 2 <= common.HEAVY_JOBS <= 4  # never more at once


def test_the_list_holds_while_signals_are_made(tmp_path):
    st = Store()
    f = tmp_path / "r.csv"
    t = np.arange(2000) / 100
    f.write_text("time,a\n" + "".join(f"{x},{np.sin(x)}\n" for x in t))
    rid = st.open_file(str(f)).id
    errors = []

    def make():
        for _ in range(60):
            try:
                st.add_derived("abs", [f"{rid}/a"], {})
            except Exception as e:                   # noqa: BLE001 - any failure is the finding
                errors.append(e)

    def read():
        for _ in range(300):
            try:
                st.list()
            except Exception as e:                   # noqa: BLE001
                errors.append(e)

    ts = [threading.Thread(target=make) for _ in range(3)] + [threading.Thread(target=read) for _ in range(3)]
    for x in ts:
        x.start()
    for x in ts:
        x.join()
    assert errors == []
    assert len(st.list()[-1]["signals"]) == 180


def test_a_report_never_holds_a_plots_slot():
    """RG11 (owner, 2026-12-16: "the reports must not slow the app"): reports work in a lane of their own, one at a
    time - while one is being made (here: held), every plot's heavy computation still runs at once; a second report
    waits for the first"""
    hold = threading.Event()
    order = []

    def report(name):
        hold.wait(5)
        order.append(name)
        return name

    def plot(i):
        order.append("plot%d" % i)
        return i

    async def main():
        r1 = asyncio.ensure_future(common.heavy(report, "r1", lane="report"))
        r2 = asyncio.ensure_future(common.heavy(report, "r2", lane="report"))
        await asyncio.sleep(0.05)
        plots = await asyncio.wait_for(asyncio.gather(*(common.heavy(plot, i) for i in range(common.HEAVY_JOBS * 2))), 2.0)
        # none waited for the report; the plots' own order is the thread pool's (a loaded machine swaps neighbours)
        assert sorted(order) == sorted("plot%d" % i for i in range(common.HEAVY_JOBS * 2))
        hold.set()
        return plots, await r1, await r2

    plots, a, b = asyncio.run(main())
    assert plots == list(range(common.HEAVY_JOBS * 2)) and (a, b) == ("r1", "r2") and order[-2:] == ["r1", "r2"]
