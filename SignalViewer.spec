# PyInstaller build definition for Signal Viewer. Everything the app needs is bundled:
# Python, all libraries, the UI (with its fonts), report assets and icons. Nothing is
# downloaded when the app runs.
#
#   pyinstaller SignalViewer.spec --noconfirm                  -> dist/SignalViewer/  (folder: fast start;
#                                                                  used by the installer and the portable zip)
#   set SV_ONEFILE=1 & pyinstaller SignalViewer.spec ...      -> dist/SignalViewer.exe (one file; slower start)
#
# build.bat / build.sh run this for you.
import os
import sys
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

ROOT = os.path.abspath(".")
ONEFILE = os.environ.get("SV_ONEFILE") == "1"
sys.path.insert(0, os.path.join(ROOT, "backend"))
from svcore.example_data import GENERATED  # noqa: E402 - the examples' recordings written by code
sys.path.insert(0, os.path.join(ROOT, "tools"))
from package_data import backend_data, example_data  # noqa: E402 - what the packages carry besides code

hidden = (
    collect_submodules("uvicorn")
    + collect_submodules("app", filter=lambda m: True)
    + collect_submodules("svcore")
    + collect_submodules("signalviewer")       # W17 / W18: `SignalViewer.exe study ...` (run.py imports it inside main)
    # UP: the update reads the .7z packages (app/update_helper.py, app/updates.py import it inside a function)
    + collect_submodules("py7zr")
    + ["scipy.io.matlab", "h5py", "docx", "pptx", "bidi", "bidi.algorithm", "multipart", "python_multipart",
       "openpyxl",   # pandas imports it by name for .xlsx
       "latex2mathml", "latex2mathml.converter",   # RE4: imported inside a function
       "matplotlib.backends.backend_agg", "matplotlib.backends.backend_pdf", "matplotlib.backends.backend_svg",
       # live MAVLink (T12): imported inside functions / by name, PyInstaller cannot see them
       "pymavlink.mavutil", "pymavlink.dialects.v20.ardupilotmega", "serial", "serial.tools.list_ports"]
)
try:                       # native window (pywebview); without it the app opens in the browser
    import webview  # noqa: F401
    hidden += collect_submodules("webview")
except ImportError:
    pass

# the backend's own data files - every file of app/, svcore/ and signalviewer/ that is not Python (JSON tables, the
# report's assets and fonts, the offline map from tools/make_basemap.py, the built-in LaTeX of RE4 when
# tools/get_tectonic.py / make_tex_bundle.py made it, the agents' skills of AG5), beside its module: tools/package_data.py.
# EX (1.58.1): listed one by one they drifted - two svcore tables were missing and no recording opened in the packages.
datas = [
    (os.path.join(ROOT, "frontend", "dist"), os.path.join("frontend", "dist")),
    (os.path.join(ROOT, "assets", "png"), os.path.join("assets", "png")),
    (os.path.join(ROOT, "assets", "icon.ico"), "assets"),          # the window icon on Windows
    (os.path.join(ROOT, "LICENSE"), "."),                          # the app's licence (T32)
    (os.path.join(ROOT, "backend", "signalviewer", "push_client.py"), "clients"),  # T39: saved for the user as a file
] + backend_data(ROOT) + collect_data_files("docx") + collect_data_files("pptx") + collect_data_files("webview")
# "Open an example" on the welcome screen - without its recordings: the app writes them on first use
# (svcore/example_data, owner 2026-11-18)
datas += example_data(ROOT, GENERATED)

a = Analysis(
    ["run.py"],
    pathex=[os.path.join(ROOT, "backend")],
    datas=datas,
    hiddenimports=hidden,
    excludes=["tkinter", "PyQt5", "PySide6", "IPython", "notebook", "pytest", "playwright",
              "can", "asammdf", "canmatrix"],   # REV B2: the optional [can] extra stays out of the packages
    noarchive=False,
)
pyz = PYZ(a.pure)
icon = os.path.join(ROOT, "assets", "icon.icns" if sys.platform == "darwin" else "icon.ico")
version_file = os.path.join(ROOT, "installer", "version_info.txt") if sys.platform == "win32" else None

if ONEFILE:
    exe = EXE(pyz, a.scripts, a.binaries, a.datas, [], name="SignalViewer", console=False, upx=False,
              icon=icon, version=version_file)
else:
    exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="SignalViewer", console=False, upx=False,
              icon=icon, version=version_file)
    coll = COLLECT(exe, a.binaries, a.datas, upx=False, name="SignalViewer")
