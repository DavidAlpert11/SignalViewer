import pytest
"""Test setup: Starlette's TestClient sends 'Host: testserver'. The real server accepts only
loopback names (see LocalOnlyMiddleware), so the tests add that one name on purpose."""
import os

os.environ.setdefault("SV_ALLOWED_HOSTS", "testserver")
# a worker per core (`-n auto`), each with one numpy thread: with four each, small matrices took ten times as long
for _k in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS"):
    os.environ.setdefault(_k, "1")
# P5: no test touches the real network (the ground now fetches elevation when allowed); a test that wants
# the online path removes this with monkeypatch and fakes urlopen
os.environ.setdefault("SV_OFFLINE", "1")
# no test puts a notice on the developer's screen when a study ends (test_jobs_told.py takes it away, beside a program of its own)
os.environ.setdefault("SV_NO_NOTICES", "1")
# offline is an invariant: nothing a test does may reach the internet, also where it chooses an online map (three did, and the app they ran
# asked the tile server for real). Every request that leaves this computer goes to a door that is shut; the app's servers inherit it
for _k in ("http_proxy", "https_proxy", "HTTP_PROXY", "HTTPS_PROXY", "all_proxy", "ALL_PROXY"):
    os.environ[_k] = "http://127.0.0.1:9"
os.environ["no_proxy"] = os.environ["NO_PROXY"] = "127.0.0.1,localhost,::1"

# T38: the tests' error log goes to a temporary folder, not the developer's ~/.signalviewer/logs
import shutil  # noqa: E402
import sys  # noqa: E402
import tempfile  # noqa: E402
import time  # noqa: E402

os.environ.setdefault("SV_LOG_DIR", tempfile.mkdtemp(prefix="sv-test-logs-"))

# F15: every app file (recent.json, autosave.json, uploads, push.json, templates...)
# goes to a temporary home, not the developer's real ~/.signalviewer. The app folder is computed
# from the home at import, so this must run before any test imports the app. (The e2e servers get
# a home of their own the same way.)
os.environ.setdefault("SV_TEST_REAL_HOME", os.path.expanduser("~"))   # for test_app_folder
_home = tempfile.mkdtemp(prefix="sv-test-home-")
os.environ["HOME"] = _home
os.environ["XDG_CONFIG_HOME"] = os.path.join(_home, ".config")    # SEC2: the update guard's autostart entry
os.environ["USERPROFILE"] = _home       # Windows: expanduser reads USERPROFILE
# Windows resolves the known folders (AppData) from %USERPROFILE%: a home without them fails a program that asks
# (the built-in Tectonic: "Unable to find standard directories for platform") - made as a real profile has them
for _d in (("AppData", "Roaming"), ("AppData", "Local")):
    os.makedirs(os.path.join(_home, *_d), exist_ok=True)
os.environ.setdefault("SV_CACHE_DIR", os.path.join(_home, ".signalviewer", "cache"))

# the layers: --layer core / all / system (pytest finds the hooks here by their names)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools"))
from layers import pytest_addoption, pytest_collection_modifyitems, pytest_configure, pytest_ignore_collect  # noqa: E402, F401


@pytest.fixture(autouse=True)
def _no_pause_after_equal_failures(request, monkeypatch):
    """Rule U6: a round whose first five runs fail alike waits for an answer - in a test that runs such a round in its own
    thread nobody is there to give one, and it would wait for ever. test_night.py tests the pause itself."""
    from svcore import night
    # the rounds' manager in this process (loop.start_background): what is patched here, a process of its own would not see.
    # test_rounds_manager.py takes it away: the real way
    monkeypatch.setenv("SV_ROUNDS_IN_PROCESS", "1")
    if request.module.__name__.rpartition(".")[2] != "test_night":
        monkeypatch.setattr(night, "SAME_FAILURES", 10**9)
    # a program that writes no result at all is waited for 5 s: the tests of late results wait (test_late_results.py, the walk)
    if request.module.__name__.rpartition(".")[2] not in ("test_late_results", "test_run_walk"):
        from svcore import launcher
        monkeypatch.setattr(launcher, "ARRIVE_S", .1, raising=False)
        monkeypatch.setattr(launcher, "LOOK_S", 0, raising=False)


@pytest.fixture(autouse=True, scope="module")
def _the_app_is_left_empty():
    """The app's own store is one for the whole run: what a test file left open there is closed after it. In one process, one file after
    another (GitHub's run and the build's), a made signal of one failed the counts of the next (2026-12-27)."""
    yield
    app_store = sys.modules.get("app.store")
    if app_store:
        for name in list(app_store.store.derived):
            app_store.store.remove_derived(name, edit=True)
        for rid in list(app_store.store.runs):
            app_store.store.remove(rid)


@pytest.fixture(scope="session")
def _matrix_made(tmp_path_factory):
    """The matrix of recordings (tools/recordings/make.py, a quarter of a minute of simulation) made once a run, whichever process asks first."""
    base = tmp_path_factory.getbasetemp()
    d = (base.parent if os.environ.get("PYTEST_XDIST_WORKER") else base) / "matrix-made"
    done, failed = d / "done", d / "failed"
    try:
        d.mkdir()
    except FileExistsError:                                          # another process makes it
        end = time.monotonic() + 300
        while not done.exists():
            assert not failed.exists() and time.monotonic() < end, f"the recordings were not made in {d}"
            time.sleep(.1)
        return d / "files"
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools", "recordings"))
    import make
    (d / "files").mkdir()
    was, make.H = make.H, str(d / "files")
    try:
        make.main()
        done.touch()
    except BaseException:
        failed.touch()
        raise
    finally:
        make.H = was
    return d / "files"


@pytest.fixture(scope="module")
def matrix_folder(_matrix_made, tmp_path_factory):
    """A test file's own copy of it: what one writes beside a recording no other sees."""
    return shutil.copytree(_matrix_made, tmp_path_factory.mktemp("matrix") / "files")
