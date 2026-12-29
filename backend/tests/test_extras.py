"""T59: with `pip install signalviewer` (no extras) an optional reader or report says which
extra brings it, instead of a stack trace or "damaged file". The modules are hidden with
sys.modules[name] = None (import then raises ImportError, as when the package is missing)."""
import os

import pytest

from app.store import LoadError, Store

EX = os.path.join(os.path.dirname(__file__), "..", "..", "examples")


@pytest.fixture(autouse=True)
def lite(monkeypatch):
    """As installed with `pip install signalviewer-lite` (T62): the messages name its extras."""
    import svcore.extras as ex
    monkeypatch.setattr(ex, "_lite", lambda: True)


def test_full_install_or_source_says_reinstall(monkeypatch):
    import svcore.extras as ex
    monkeypatch.setattr(ex, "_lite", lambda: False)
    m = ex.missing("Reading Parquet", "parquet")
    assert "pip install signalviewer " in m and "requirements.txt" in m and "lite" not in m


def hide(monkeypatch, *mods):
    for m in mods:
        monkeypatch.setitem(__import__("sys").modules, m, None)


def test_parquet_names_its_extra(tmp_path, monkeypatch):
    import pyarrow as pa
    import pyarrow.parquet as pq
    p = tmp_path / "t.parquet"
    pq.write_table(pa.table({"time": [0.0, 1.0], "x": [1.0, 2.0]}), str(p))
    hide(monkeypatch, "pyarrow", "pyarrow.parquet")
    with pytest.raises(LoadError, match=r'signalviewer-lite\[parquet\]'):
        Store().open_file(str(p))


def test_tlog_names_its_extra(tmp_path, monkeypatch):
    import subprocess
    import sys
    import svcore.tlog_loader as tl
    p = tmp_path / "t.tlog"
    tool = os.path.join(os.path.dirname(__file__), "..", "..", "tools", "make_test_tlog.py")
    subprocess.run([sys.executable, tool, str(p), "--seconds", "2"], check=True, capture_output=True)
    monkeypatch.setattr(tl, "_MAV", None)
    hide(monkeypatch, "pymavlink", "pymavlink.dialects", "pymavlink.dialects.v20",
         "pymavlink.dialects.v20.ardupilotmega")
    with pytest.raises(LoadError, match=r'signalviewer-lite\[mavlink\]'):
        Store().open_file(str(p))


def test_mat73_names_its_extra(tmp_path, monkeypatch):
    p = tmp_path / "v73.mat"
    p.write_bytes(b"MATLAB 7.3 MAT-file, Platform: GLNXA64" + b" " * 90 + b"\x00" * 512)
    hide(monkeypatch, "h5py")
    with pytest.raises(LoadError, match=r'signalviewer-lite\[hdf5\]'):
        Store().open_file(str(p))


def test_reports_name_their_extra(tmp_path, monkeypatch):
    from app import report, report_office
    hide(monkeypatch, "docx", "matplotlib", "matplotlib.pyplot")
    st = Store()
    lr = st.open_file(os.path.join(EX, "run_012.csv"))
    body = {"title": "t", "lang": "en", "theme": "light", "notes": [], "intro": "", "summary": "",
            "tabs": [{"name": "A", "plots": [{"title": "", "caption": "", "mode": "time", "xSignal": None, "xLabel": "",
                      "range": None, "signals": [{"id": f"{lr.id}/RPM", "label": "RPM", "color": "#3D8BFD", "width": 1.5,
                                                  "scale": 1, "offset": 0, "state": False, "tOffset": 0}]}]}]}
    with pytest.raises(report.ReportNeedsExtra, match=r'signalviewer-lite\[reports\]'):
        report_office.build_docx(st, body, str(tmp_path / "r.docx"))
    with pytest.raises(report.ReportNeedsExtra, match=r'signalviewer-lite\[reports\]'):
        report_office.build_pdf(st, body, str(tmp_path / "r.pdf"))
    assert "<html" in report.build_html(st, body).lower()         # HTML of time plots needs neither


def test_extras_cover_requirements():
    """Every package extras.py names is in requirements.txt (the full install keeps everything) - but the [can]
    extra (REV B2), in no package: requirements-dev.txt has it for the tests, the PyInstaller spec excludes it."""
    from svcore.extras import EXTRAS
    import re
    root = os.path.join(os.path.dirname(__file__), "..", "..")
    req = "".join(open(os.path.join(root, f), encoding="utf-8").read() for f in ("requirements.txt",))
    names = {re.split(r"[<>=!~ ]", line.split("#")[0].strip())[0] for line in req.splitlines() if line.split("#")[0].strip()}
    assert {p for k, ps in EXTRAS.items() if k != "can" for p in ps} <= names
    assert not set(EXTRAS["can"]) & names
    dev = open(os.path.join(root, "requirements-dev.txt"), encoding="utf-8").read()
    spec = open(os.path.join(root, "SignalViewer.spec"), encoding="utf-8").read()
    assert all(p in dev for p in EXTRAS["can"]) and all(f'"{m}"' in spec for m in ("can", "asammdf"))


def test_requirements_markers_follow_no_wheel_from():
    """A package with no ready-made build somewhere (the newest Python, Windows on ARM) carries its marker in
    requirements.txt (pip leaves it out there instead of compiling it and failing); no other package carries one."""
    from svcore.extras import NO_WHEEL, marker
    import re
    root = os.path.join(os.path.dirname(__file__), "..", "..")
    marks = {}
    for line in open(os.path.join(root, "requirements.txt"), encoding="utf-8"):
        spec = line.split("#")[0].strip()
        if spec:
            marks[re.split(r"[<>=!~ ;]", spec)[0]] = spec.split(";", 1)[1].strip() if ";" in spec else ""
    assert set(NO_WHEEL) <= set(marks)
    assert marks["pyarrow"] == "platform_machine != 'ARM64'" and marks["h5py"] == "python_version < '3.15'"
    for name, mark in marks.items():
        assert mark == marker(name), name


def test_too_new_python_says_so(tmp_path, monkeypatch):
    """On a Python a package has no build for, the reader says that - not "install signalviewer" (it is)."""
    import svcore.extras as ex
    import sys
    monkeypatch.setitem(ex.NO_WHEEL, "h5py", ex.Gap(python=sys.version_info[:2]))
    p = tmp_path / "v73.mat"
    p.write_bytes(b"MATLAB 7.3 MAT-file, Platform: GLNXA64" + b" " * 90 + b"\x00" * 512)
    hide(monkeypatch, "h5py")
    with pytest.raises(LoadError) as e:
        Store().open_file(str(p))
    m = str(e.value)
    assert f"not available for Python {sys.version_info[0]}.{sys.version_info[1]}" in m and "h5py" in m
    assert f"Python {sys.version_info[0]}.{sys.version_info[1] - 1} or earlier" in m and "lite" not in m
    assert "not available" not in ex.missing("Reading Parquet", "parquet")      # other parts as before


def test_h5_export_names_its_extra(tmp_path, monkeypatch):
    import numpy as np
    from svcore.subset import Subset, SubsetError, write
    hide(monkeypatch, "h5py")
    sub = Subset(t=np.arange(3.0), cols={"x": np.ones(3)}, units={})
    with pytest.raises(SubsetError, match=r'signalviewer-lite\[hdf5\]'):
        write(str(tmp_path / "o.h5"), sub, sidecar=False)
    assert not (tmp_path / "o.h5").exists()


ON_ARM = """
import platform, sys
class NoArrow:                                                  # not there from the start, as on such a computer: hidden once pandas had loaded
    def find_spec(self, name, path=None, target=None):          # half of it, pandas looked for the rest of it in the middle of a file
        if name.split(".")[0] == "pyarrow":
            raise ModuleNotFoundError(f"No module named {name!r}", name=name)
sys.meta_path.insert(0, NoArrow())
platform.machine = lambda: "ARM64"
from app.filecheck import LoadError
from app.store import Store
import svcore.extras as ex
try:
    Store().open_file(sys.argv[1])
except LoadError as e:
    print(e)
print("other:", ex.missing("Reading MATLAB v7.3 files", "hdf5"))
print("signals:", *Store().open_file(sys.argv[2]).run.signals)
"""


def test_windows_on_arm_says_so(tmp_path):
    """Windows on ARM (a native ARM64 Python) gets no pyarrow: Parquet says why and which Python has it; CSV
    still reads (the pandas parser)."""
    import subprocess
    import sys
    import pyarrow as pa
    import pyarrow.parquet as pq
    p = tmp_path / "t.parquet"
    pq.write_table(pa.table({"time": [0.0, 1.0], "x": [1.0, 2.0]}), str(p))
    backend = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    r = subprocess.run([sys.executable, "-c", ON_ARM, str(p), os.path.abspath(os.path.join(EX, "run_012.csv"))], cwd=backend,
                       env={**os.environ, "PYTHONPATH": backend}, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
    assert r.returncode == 0, r.stderr
    m, rest = r.stdout.split("other:")
    other, signals = rest.split("signals:")
    assert "not available for Windows on ARM" in m and "pyarrow" in m and "x64 Python" in m
    assert "Windows on ARM" not in other                         # h5py has ARM builds
    assert "Speed" in signals


def test_full_package_opens_its_own_window_on_windows_and_macos():
    """1.40.1: `pip install signalviewer` brings pywebview on Windows and macOS (its own window by default, the
    browser with --browser); on Linux it stays the [desktop] extra (GTK / Qt). The lite package keeps it an extra."""
    import importlib.util
    root = os.path.join(os.path.dirname(__file__), "..", "..")
    spec = importlib.util.spec_from_file_location("make_pypi", os.path.join(root, "tools", "make_pypi.py"))
    mp = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mp)
    req, extra = mp.requirements()
    deps, opt = mp.flavour_metadata("signalviewer", req, extra)
    web = [d for d in deps if d.startswith("pywebview")]
    assert web == ["pywebview>=5.0; sys_platform == 'win32' or sys_platform == 'darwin'"]
    assert opt["desktop"] == ["pywebview>=5.0"]                       # Linux: pip install "signalviewer[desktop]"
    deps, opt = mp.flavour_metadata("signalviewer-lite", req, extra)
    assert not any(d.startswith("pywebview") for d in deps) and opt["desktop"] == ["pywebview>=5.0"]
