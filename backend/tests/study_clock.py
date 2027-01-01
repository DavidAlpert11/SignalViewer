"""A computer for the tests of studies: its clock does not wait, its programs are not processes (svcore/launch/outside.py takes both from outside).

    from study_clock import no_waiting, time          # the whole file runs on it; `time` is the clock the study sees

*The clock* stands (it moves a thousandth of the real one, so that what comes later is later) while anybody works, and jumps to the next thing
somebody waits for when everybody waits: a program that sleeps 30 s, a round's time limit, a page that asks every 0.2 s. Whoever wakes first,
wakes first - and how busy this machine is changes nothing.
*A program* (python and a script, python -c, the study's own command line) is run here, in a thread of its own, with its own folder,
arguments and output; it can be stopped, may start others, may be over before its child is.

What it cannot show, and what shows it: that a process is started, ended with its children, or killed; the pool of processes; two programs that
really run at one moment; a system's own words for what went wrong. Those tests are marked `@real` and run with processes and the real clock; and
SV_REAL_RUNS=1 runs every test of every file that way, as they all were."""
import bisect
import collections
import concurrent.futures as cf
import contextlib
import gc
import io
import itertools
import os
import shutil
import subprocess
import sys
import threading
import time as _time
import traceback
import types

import pytest

from svcore.launch import outside

_WAITS = tuple(os.path.normcase(x) for x in (threading.__file__, os.path.join(os.path.dirname(threading.__file__), "queue.py"), os.path.join(os.path.dirname(threading.__file__), "selectors.py"),
                                             os.path.dirname(cf.__file__), __file__))              # (the last one: this file)
_PIDS = itertools.count(2 ** 30)                     # (numbers no process has: asked about, they are gone)
_CODE = {}
SLOWER = 1000.
_START = threading.Thread.start
_WALK = threading.Lock()
_MINE = threading.local()                            # the program a thread is


# s of the wall's: a slow machine that works for so long is still at work (2 let the clock run ahead of it: 67 s "of the study" for 25). Where the system
# does not say what a thread does (Windows, macOS: no /proc) one held by a lock looks as if it worked, and every wait would last this long: 2 there
PATIENCE = 20.0 if os.path.isdir("/proc/self/task") else 2.0


def _tick():
    """The time a file written now gets: the kernel's own tick, a little behind the clock."""
    return _time.clock_gettime(5) if sys.platform == "linux" else _time.time() // .016 * .016              # (5: CLOCK_REALTIME_COARSE)


def _cpu(thread):
    """The processor time a thread has had. (Not time.pthread_getcpuclockid: asked of a thread that just ended it brings the process down.)"""
    try:
        with open(f"/proc/self/task/{thread.native_id}/schedstat", "rb") as f:
            return f.read().split()[0]
    except (OSError, IndexError):                    # (Windows, macOS: not told)
        return None


def _runs(thread):
    """Told to go on, and not on a processor yet, or waiting for the disk (Linux says both): it works."""
    try:
        with open(f"/proc/self/task/{thread.native_id}/stat", "rb") as f:
            return f.read().rpartition(b") ")[2][:1] in (b"R", b"D")
    except OSError:
        return False


def real(test):
    """This test needs processes and the clock of the wall."""
    test.real_runs = True
    return test


class Ended(BaseException):
    """The program was stopped from outside."""


class Pipe(io.RawIOBase):
    """What a program says, as the one who started it reads it."""

    def __init__(self):
        self.data, self.over, self.said = bytearray(), False, threading.Condition()

    def put(self, b):
        with self.said:
            self.data += b
            self.said.notify_all()

    def end(self):
        with self.said:
            self.over = True
            self.said.notify_all()

    def read1(self, n=-1):
        with self.said:
            while not self.data and not self.over:
                self.said.wait()
            b = bytes(self.data[:n] if n >= 0 else self.data)
            del self.data[:len(b)]
            return b

    def read(self, n=-1):
        out = b""
        while b := self.read1():
            out += b
        return out


class Said(io.TextIOBase):
    """A program's standard output: what other threads say meanwhile goes where it went."""
    encoding, errors = "utf-8", "strict"

    def __init__(self, program, to, before):
        self.program, self.to, self.before, self.buffer = program, to, before, types.SimpleNamespace(write=to, flush=lambda: None)

    def writable(self):
        return True

    def write(self, s):
        if getattr(_MINE, "program", None) is None and getattr(threading.current_thread(), "of_program", None) is None:
            return self.before.write(s)
        self.to(s.replace("\n", os.linesep).encode("utf-8", "replace"))
        return len(s)

    def flush(self):
        pass


class Program:
    """A program that runs here, as `subprocess.Popen` shows one."""

    def __init__(self, world, args, cwd, out=None, err=None, alone=False):
        self.world, self.args, self.cwd, self.pid, self.returncode, self.stopped = world, [str(a) for a in args], cwd or os.getcwd(), next(_PIDS), None, None
        self.stdout, self.stderr, self.children, self.over = out, err, [], threading.Event()
        self.run = self._what()
        self.parent = None if alone else getattr(_MINE, "program", None)
        if self.parent is not None:
            self.parent.children.append(self)
        self.globals = None                          # (folder, arguments, output) while it does not have its turn
        self.was = None
        self.thread = threading.Thread(target=self._go, daemon=True, name=f"program-{self.pid}")
        world.programs.append(self)
        self.thread.start()

    # ---- what a command starts
    def _what(self):
        from svcore.launch.basics import study_cli
        a, cli = self.args, study_cli()
        if a[:len(cli)] == cli:
            return lambda: self._cli(a[len(cli):])
        if os.path.normcase(a[0]) != os.path.normcase(sys.executable):
            if not shutil.which(a[0]) and not os.path.isfile(os.path.join(self.cwd, a[0])):
                raise FileNotFoundError(2, "No such file or directory", a[0])
            raise AssertionError(f"only Python runs on the tests' own computer, and this is {a[0]}: mark the test @real")
        if a[1:2] == ["-c"]:
            return lambda: self._script(None, a[2], ["-c", *a[3:]])
        return lambda: self._script(os.path.join(self.cwd, a[1]), None, a[1:])

    def _cli(self, argv):
        from signalviewer.study import main
        sys.argv = ["study", *argv]
        return main(argv)

    def _script(self, path, text, argv):
        sys.argv = list(argv)
        home = os.path.dirname(os.path.abspath(path)) if path else self.cwd
        if path:
            try:
                st = os.stat(path)
            except OSError:
                sys.stderr.write(f"python: can't open file '{path}': [Errno 2] No such file or directory\n")
                return 2
            key = (path, st.st_mtime_ns, st.st_size)
        else:
            key = text
        if key not in _CODE:
            with (open(path, "rb") if path else io.BytesIO(text.encode())) as f:
                _CODE[key] = compile(f.read(), path or "<string>", "exec")
        beside = {f[:-3] for f in os.listdir(home) if f.endswith(".py")} & set(sys.modules) if path else set()
        aside = {m: sys.modules.pop(m) for m in beside}                                       # (a module of the tests with the name of a file beside the program)
        had = set(sys.modules)
        sys.path.insert(0, home)
        try:
            exec(_CODE[key], {"__name__": "__main__", "__file__": path or "<string>", "__builtins__": __builtins__, "NO_PROCESS": True})
        finally:
            if home in sys.path:
                sys.path.remove(home)
            for m in set(sys.modules) - had:         # (another program's file of the same name is another module)
                f = getattr(sys.modules[m], "__file__", None)
                if f and os.path.dirname(os.path.abspath(f)) == os.path.abspath(home):
                    del sys.modules[m]
            sys.modules.update(aside)
        return 0

    # ---- its life
    def _go(self):
        _MINE.program = self
        code = None
        try:
            self.globals = (self.cwd, [""], Said(self, self._to(self.stdout), sys.stdout), Said(self, self._to(self.stderr or self.stdout), sys.stderr), list(sys.path))
            self.resume()
            try:
                code = self.run()
                code = 0 if code is None else int(code)
            except SystemExit as e:                  # (one that ends by itself as it is being stopped has ended by itself)
                code = e.code if isinstance(e.code, int) else 0 if e.code is None else 1
                if e.code is not None and not isinstance(e.code, int):
                    sys.stderr.write(f"{e.code}\n")
            except Ended:
                pass
            except BaseException:                    # noqa: BLE001 - as Python says it of a program that failed
                sys.stderr.write(traceback.format_exc())
                code = 1
            self.pause()
        finally:
            self.returncode = code if code is not None else self.stopped if self.stopped is not None else 1
            for p in {id(x): x for x in (self.stdout, self.stderr) if isinstance(x, Pipe)}.values():
                p.end()
            self.over.set()
            self.world.stir()

    @staticmethod
    def _to(out):
        return out.put if isinstance(out, Pipe) else lambda b: None

    def resume(self):
        """Its turn: programs work one at a time (a folder and arguments are the whole process's), and all of them wait at once."""
        self.world.turn.acquire()
        self.was = (os.getcwd(), sys.argv, sys.stdout, sys.stderr, list(sys.path))
        self._set(self.globals)
        if self.stopped is not None:
            self.pause()
            raise Ended

    def pause(self):
        if self.was is None:
            return
        self.globals = (os.getcwd(), sys.argv, sys.stdout, sys.stderr, list(sys.path))
        was, self.was = self.was, None
        self._set(was)
        self.world.turn.release()

    @staticmethod
    def _set(g):
        try:
            os.chdir(g[0])
        except OSError:                              # (the folder is gone)
            pass
        sys.argv, sys.stdout, sys.stderr, sys.path[:] = g[1], g[2], g[3], g[4]

    def waits(self, wait):
        """The program itself waits for something: others have their turn meanwhile."""
        self.pause()
        try:
            return wait()
        finally:
            self.resume()

    # ---- as Popen
    def poll(self):
        return self.returncode if self.over.is_set() else None

    def wait(self, timeout=None):
        if not self.world.until(None if timeout is None else self.world.now() + timeout, self.over.is_set, self.over):
            raise subprocess.TimeoutExpired(self.args, timeout)
        return self.returncode

    def terminate(self, code=-15):
        if self.stopped is None and not self.over.is_set():
            self.stopped = code
            for c in self.children:
                c.terminate(code)
            self.world.stir()

    def kill(self):
        self.terminate(-9)

    send_signal = lambda self, s: self.terminate(-int(s))                # noqa: E731

    def communicate(self, input=None, timeout=None):
        self.wait(timeout)
        return tuple(p.read() if isinstance(p, Pipe) else None for p in (self.stdout, self.stderr))


class Turn:
    """A lock whose waiting is seen as waiting."""

    def __init__(self):
        self.free, self.cond = True, threading.Condition()

    def acquire(self):
        with self.cond:
            while not self.free:
                self.cond.wait()
            self.free = False

    def release(self):
        with self.cond:
            self.free = True
            self.cond.notify()


class Pool(cf.ThreadPoolExecutor):
    """The process pool's work, done here: each job a program of its own turn."""

    def __init__(self, world, workers):
        super().__init__(workers)
        self.world = world

    def submit(self, fn, *a, **k):
        return super().submit(self._job, fn, a, k)

    def _job(self, fn, a, k):
        p = Program.__new__(Program)
        p.world, p.stopped, p.was, p.children, p.parent = self.world, None, None, [], None
        p.thread, p.over = threading.current_thread(), threading.Event()
        p.globals = (os.getcwd(), list(sys.argv), sys.stdout, sys.stderr, list(sys.path))
        _MINE.program = p
        self.world.programs.append(p)
        try:
            p.resume()
            try:
                return fn(*a, **k)
            finally:
                p.pause()
        except Ended:
            raise RuntimeError("the pool's process was ended") from None
        finally:
            _MINE.program = None
            p.over.set()
            self.world.stir()


def _files(frame):
    """The files of a frame and of all that called it, of a thread that runs meanwhile. `f_back` makes the caller's frame an object, and in Python 3.11
    making it may collect garbage: what is collected (a file, a lock) lets the thread go on and leave that very frame, whose memory is then written to
    (Windows, 2026-12-31: access violation; forced on 3.11.18 by a collection at every allocation: 7 of 12 processes crashed, and none of 12 this way).
    So nothing is collected during the walk."""
    with _WALK:                                       # (one at a time: the first to end would let the other's collect)
        was, out = gc.isenabled(), []
        gc.disable()
        try:
            while frame is not None:
                out.append(frame.f_code.co_filename)
                frame = frame.f_back
        finally:
            if was:
                gc.enable()
    return out


class Pretend(outside.Outside):
    def __init__(self):
        self.lock = threading.Lock()
        self.turned = threading.Condition(self.lock)
        self.went = [(_tick(), _time.time(), SLOWER)]                    # from when on (by the wall) it is what time, and goes so much slower
        self.wakes, self.moved = collections.Counter(), 0
        self.turn, self.programs, self.still, self.asleep = Turn(), [], {}, set()
        self.me, self.others = threading.current_thread(), set(threading.enumerate())

    # ---- the time
    @staticmethod
    def _by(wall, went):
        at, time, slower = went
        return time + max(0.0, wall - at) / slower

    def now(self):
        return self._by(_time.time(), self.went[-1])

    tick = now

    def of_file(self, mtime):
        i = bisect.bisect_right(self.went, (mtime + 1e-6, float("inf"))) - 1
        return self._by(mtime + .01, self.went[i]) if i >= 0 else mtime             # (.01: the kernel's tick is behind)

    def _goes(self, time, slower):
        """(under the lock)"""
        self.went.append((_tick(), time, slower))
        self.moved += 1
        self.turned.notify_all()

    @contextlib.contextmanager
    def on_the_wall(self):
        """It goes as the wall's does, and does not jump: a process of its own takes part. How far ahead of the wall's it is."""
        with self.lock:
            self._goes(self.now(), 1.)
        try:
            yield self.now() - _time.time()
        finally:
            with self.lock:
                self._goes(self.now(), SLOWER)

    def stir(self):
        with self.turned:
            self.moved += 1
            self.turned.notify_all()

    def _busy(self):
        """Whether a thread of the test works. One that starts works; one that waits for a real process too (its time is the wall's); one that waits for
        a lock is seen by its processor time, that stands."""
        me, frames, at = threading.get_ident(), sys._current_frames(), _time.monotonic()
        for t in threading.enumerate():
            if t.ident == me or (t in self.others and t is not self.me):
                continue
            f = frames.get(t.ident)
            if f is None:
                return True
            name = os.path.normcase(f.f_code.co_filename)
            waits = t.ident in self.asleep if name == _WAITS[-1] else name.startswith(_WAITS)
            if (not waits or name in (_WAITS[0], _WAITS[2])) and subprocess.__file__ in _files(f):
                return True
            if not waits:
                now = (id(f), f.f_lasti, _cpu(t))
                was = self.still.get(t.ident)
                if was is None or was[0] != now or now[2] is None:
                    self.still[t.ident] = (now, at)
                    return True
                if at - was[1] < .06:
                    return True
            if _runs(t):
                return True
        return False

    def until(self, wake, there, event=None):
        """Waits until `there()` or the moment `wake` (None: no such moment); whether it is there. When all wait, the clock goes to the next moment anybody waits for."""
        if there():
            return True
        if wake is None:
            while not there():
                event.wait(1)
            return True
        me = threading.get_ident()
        with self.lock:
            self.wakes[wake] += 1
            self.asleep.add(me)
        try:
            quiet, seen, tick, patience = 0, None, 0.0, _time.monotonic() + PATIENCE + 10 * max(0, wake - self.now())
            while not there():
                if self.now() >= wake:
                    return False
                if min(list(self.wakes)) < wake:                        # somebody wakes before: only the first one watches
                    with self.turned:
                        self.turned.wait(.02)
                    continue
                _time.sleep(.004 if seen is not None and not quiet else .0007)
                quiet = quiet + 1 if seen == self.moved and not self._busy() else 0
                seen, tick = self.moved, tick if quiet else _tick()
                given_up = _time.monotonic() > patience                 # (somebody works for very long, or waits for a real process: time goes on all the same)
                if self.went[-1][2] == 1.:
                    continue
                if given_up or quiet >= 3 and _tick() > tick:           # (what was written before the jump is told from what is written after it)
                    with self.lock:
                        if min(self.wakes) == wake and seen == self.moved and self.now() < wake:
                            self._goes(wake, SLOWER)
                    quiet = 0
            return True
        finally:
            with self.lock:
                self.asleep.discard(me)
                self.wakes[wake] -= 1
                if not self.wakes[wake]:
                    del self.wakes[wake]
                self.moved += 1
                self.turned.notify_all()

    def start_thread(self, thread):
        """A thread a program starts is that program's (what it prints; its sleep)."""
        thread.of_program = getattr(_MINE, "program", None) or getattr(threading.current_thread(), "of_program", None)
        _START(thread)

    def sleep(self, seconds):
        p = getattr(_MINE, "program", None)
        if p is None:
            self.until(self.now() + seconds, lambda: False)
        else:
            p.waits(lambda: self.until(self.now() + seconds, lambda: p.stopped is not None))

    def wait(self, event, seconds):
        return self.until(self.now() + seconds, event.is_set)

    # ---- the programs
    def start(self, args, cwd, env=None, tree=False, shown=False):
        return Program(self, args, cwd, Pipe())

    def run(self, args, cwd, out=None, timeout=None):
        a = Pipe()
        b = a if out is not None else Pipe()
        p = Program(self, args, cwd, a, b)
        try:
            p.wait(timeout)
        except subprocess.TimeoutExpired:
            p.kill()
            p.wait()
            raise
        said = [x.read().decode("utf-8", "replace").replace("\r\n", "\n") for x in ((a,) if out is not None else (a, b))]
        if out is not None:
            out.write(said[0])
            out.flush()
            return subprocess.CompletedProcess(args, p.returncode)
        return subprocess.CompletedProcess(args, p.returncode, *said)

    def pool(self, workers):
        return Pool(self, workers)

    def close(self):
        for p in self.programs:
            if p.stopped is None and not p.over.is_set():
                p.stopped = -9
        self.stir()
        for p in self.programs:
            if p.thread is not threading.current_thread() and p.thread.name.startswith("program-"):
                p.thread.join(5)
        left = [p.args for p in self.programs if p.thread is not threading.current_thread() and p.thread.name.startswith("program-") and p.thread.is_alive()]
        assert not left, f"a program of this test still works 5 s after it: {left} (mark the test @real, or let the program wait now and then)"


# ------------------------------------------------------------------ what a program imports

class _Stand(types.ModuleType):
    """A module as it is, but for what a program that runs here must get from the tests' computer."""

    def __init__(self, mod, **mine):
        super().__init__(mod.__name__)
        self.__dict__.update(mine)
        self.__dict__["_mod"] = mod

    def __getattr__(self, name):
        return getattr(self.__dict__["_mod"], name)


def _world():
    return outside._IT


def _program():
    return getattr(_MINE, "program", None)


def _sleep(s):
    if _program() is None and getattr(threading.current_thread(), "of_program", None) is None:
        return _time.sleep(s)
    _world().sleep(s)


def _popen(args, stdout=None, stderr=None, stdin=None, cwd=None, start_new_session=False, **k):
    p = _program()
    if p is None:
        return subprocess.Popen(args, stdout=stdout, stderr=stderr, stdin=stdin, cwd=cwd, start_new_session=start_new_session, **k)
    return Program(p.world, args, cwd or os.getcwd(), Pipe() if stdout == subprocess.PIPE else None, Pipe() if stderr == subprocess.PIPE else None, alone=start_new_session)


def _run(args, capture_output=False, text=False, check=False, cwd=None, timeout=None, stdout=None, stderr=None, **k):
    p = _program()
    if p is None:
        return subprocess.run(args, capture_output=capture_output, text=text, check=check, cwd=cwd, timeout=timeout, stdout=stdout, stderr=stderr, **k)
    a, b = Pipe(), Pipe()
    q = Program(p.world, args, cwd or os.getcwd(), a, a if stderr == subprocess.STDOUT else b)
    p.waits(lambda: q.wait(timeout))
    out = [x.read() for x in (a, b if q.stderr is b else Pipe0())]
    done = subprocess.CompletedProcess(args, q.returncode, *([x.decode("utf-8", "replace").replace("\r\n", "\n") for x in out] if text or k.get("encoding") else out))
    if check:
        done.check_returncode()
    return done


class Pipe0:
    def read(self):
        return b""


_TIME = _Stand(_time, sleep=_sleep, time=lambda: _world().now(), monotonic=lambda: _world().tick(), time_ns=lambda: int(_world().now() * 1e9))
_SUB = _Stand(subprocess, Popen=_popen, run=_run)


def going(folder):
    """How many programs work in this folder now, of those that are no processes."""
    world = _world()
    return sum(not p.over.is_set() and os.path.realpath(p.cwd) == os.path.realpath(folder) for p in getattr(world, "programs", []) if hasattr(p, "cwd"))


def on_the_wall():
    """While a process of its own takes part: the clock the study sees goes as the wall's. Gives how far it is ahead of the wall's."""
    world = _world()
    return world.on_the_wall() if isinstance(world, Pretend) else contextlib.nullcontext(0.0)


wall = _time                                         # the clock of the wall, for a test that waits for a process of its own


class time:                                          # noqa: N801 - it stands where the tests had the module `time`
    """The clock the study sees, for the tests: the real one in a test marked `@real`."""
    time, monotonic, time_ns = staticmethod(outside.now), staticmethod(outside.tick), staticmethod(lambda: int(outside.now() * 1e9))
    perf_counter = monotonic

    @staticmethod
    def sleep(seconds):
        """Asked again and again (`while not ...: time.sleep(.05)`), each look costs what it costs and the time between them nothing: not more than a few in a second."""
        outside.sleep(seconds if type(_world()) is outside.Outside else max(seconds, .15))

    strftime, localtime = staticmethod(_time.strftime), staticmethod(_time.localtime)


@pytest.fixture(autouse=True)
def no_waiting(request):
    if getattr(request.function, "real_runs", False) or os.environ.get("SV_REAL_RUNS"):
        yield None
        return
    world = Pretend()
    had = {k: sys.modules[k] for k in ("time", "subprocess")}
    cwd, argv, path = os.getcwd(), list(sys.argv), list(sys.path)
    sys.modules.update(time=_TIME, subprocess=_SUB)
    threading.Thread.start = lambda self: world.start_thread(self)
    try:
        with outside.use(world):
            yield world
            world.close()
    finally:
        threading.Thread.start = _START
        sys.modules.update(had)
        os.chdir(cwd)                                # (a program works in the test's own process: what it left is not the next test's)
        sys.argv[:], sys.path[:] = argv, path
