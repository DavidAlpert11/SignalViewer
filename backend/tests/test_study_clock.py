"""The studies' own clock (study_clock.py), where it reads what other threads do."""
import gc
import subprocess
import sys
import threading
import time

import study_clock


def test_nothing_is_collected_while_another_threads_frames_are_walked():
    """In Python 3.11 a collection there lets the thread leave a frame that is just made an object: the process crashed (study_clock._files)."""
    class Code:
        co_filename = "a.py"

    class Frame:
        f_code, collects = Code, []

        def __init__(self, callers):
            self.callers = callers

        @property
        def f_back(self):
            self.collects.append(gc.isenabled())
            return Frame(self.callers - 1) if self.callers else None
    assert gc.isenabled()
    assert study_clock._files(Frame(3)) == ["a.py"] * 4 and Frame.collects == [False] * 4
    assert gc.isenabled()                                             # and it is let go of again


def test_a_thread_that_waits_for_a_real_process_is_seen_by_its_callers():
    proc = subprocess.Popen([sys.executable, "-c", "input()"], stdin=subprocess.PIPE)
    th = threading.Thread(target=proc.wait)
    th.start()
    try:
        end = time.monotonic() + 20
        while subprocess.__file__ not in study_clock._files(sys._current_frames()[th.ident]):
            assert time.monotonic() < end
            time.sleep(.01)
    finally:
        proc.communicate(b"\n")
        th.join()
