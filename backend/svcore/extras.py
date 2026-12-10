"""T59: the parts of Signal Viewer that are optional with `pip install signalviewer`.

The installer, the portable packages, `pip install signalviewer` and `pip install -r requirements.txt`
have everything (T62); `pip install signalviewer-lite` is the core (CSV, MATLAB v5, ArduPilot .bin,
CAN, binary layouts, the analysis) and the rest as extras. A reader or a report that needs a missing
part says what to install. Where a package has no ready-made build (NO_WHEEL: the newest Python, Windows on ARM) it is left out of
every install, so `pip install signalviewer` works there, and its reader says why.
"""

from typing import NamedTuple, Optional, Tuple

# extra -> the packages it adds (tools/make_pypi.py builds the package's extras from this)
EXTRAS = {
    "parquet": ["pyarrow"],                                   # .parquet; also the fast CSV parser
    "hdf5": ["h5py"],                                         # .h5 / .hdf5 and MATLAB v7.3
    "mavlink": ["pymavlink", "pyserial"],                     # .tlog and live MAVLink
    "px4": ["pyulog"],                                        # .ulg
    "ros": ["mcap", "mcap-ros2-support", "lz4", "zstandard"],  # .mcap
    "reports": ["matplotlib", "python-docx", "python-pptx", "python-bidi"],  # PDF / Word reports, PowerPoint decks, images
    "excel": ["openpyxl"],                                    # Sweeps tables as .xlsx (export, open)
    "desktop": ["pywebview"],                                 # its own window instead of the browser
    # REV B2: Vector .blf and ASAM .mf4 - python-can and asammdf are LGPL, and asammdf brings pandas / lxml /
    # canmatrix / numexpr: optional everywhere (not in requirements.txt, the installer or the portable packages)
    "can": ["python-can", "asammdf"],
}
# extras that stay optional in the full package too (need system parts): the desktop window is optional on Linux
# only (GTK / Qt) - on Windows and macOS the full package brings it (tools/make_pypi.py DESKTOP_DEFAULT)
ALWAYS_OPTIONAL = ("desktop", "can")

class Gap(NamedTuple):
    """Where a package has no ready-made build (wheel): pip would compile it there and fail on a computer with
    no C compiler (most Windows PCs), so the whole install failed."""
    python: Optional[Tuple[int, int]] = None   # from this Python on
    win_arm: bool = False                      # Windows on ARM (native ARM64 Python; x64 Python there has them)


# requirements.txt installs these only where they have builds (its markers come from marker(), tools/make_pypi.py
# checks the two agree); the app runs without them and their reader says why. When a package publishes builds
# for the new Python / for Windows on ARM, change its line here and its marker there.
# mcap and mcap-ros2-support are pure Python, but mcap needs lz4 and zstandard. python-bidi is not needed with
# matplotlib 3.11+ (it orders Hebrew itself), which Windows on ARM gets.
# Not covered (their core libraries, numpy / pandas / scipy, have no builds there): 32-bit Python on Windows,
# Python 3.9 / 3.10 on Windows on ARM, Linux older than glibc 2.28.
NO_WHEEL = {
    "h5py": Gap(python=(3, 15)),
    "lz4": Gap(python=(3, 15)),
    "zstandard": Gap(python=(3, 15)),
    "mcap": Gap(python=(3, 15)),
    "mcap-ros2-support": Gap(python=(3, 15)),
    "pyarrow": Gap(win_arm=True),
    "python-bidi": Gap(win_arm=True),
}
# Windows reports a native ARM64 Python as "ARM64"; macOS and Linux as arm64 / aarch64 (they have the builds)
WIN_ARM = "ARM64"


def marker(pkg: str) -> str:
    """The environment marker requirements.txt carries for a package of NO_WHEEL ("" for any other)."""
    g = NO_WHEEL.get(pkg)
    if not g:
        return ""
    parts = ([f"python_version < '{g.python[0]}.{g.python[1]}'"] if g.python else []) + \
            ([f"platform_machine != '{WIN_ARM}'"] if g.win_arm else [])
    return " and ".join(parts)


def _left_out(pkg: str) -> str:
    """What this computer is ("Python 3.15", "Windows on ARM") when requirements.txt left the package out, else ""."""
    import platform
    import sys
    g = NO_WHEEL.get(pkg)
    if g and g.python and sys.version_info[:2] >= g.python:
        return f"Python {sys.version_info[0]}.{sys.version_info[1]}"
    if g and g.win_arm and platform.machine() == WIN_ARM:
        return "Windows on ARM"
    return ""


def _lite() -> bool:
    """T62: installed as `signalviewer-lite` (the core + extras)?"""
    try:
        from importlib.metadata import PackageNotFoundError, distribution
    except ImportError:                                       # pragma: no cover - Python < 3.8
        return False
    try:
        distribution("signalviewer-lite")
        return True
    except PackageNotFoundError:
        return False


def install_hint(extra: str) -> str:
    gone = [(p, _left_out(p)) for p in EXTRAS.get(extra, []) if _left_out(p)]
    if gone:
        where = gone[0][1]
        if where == "Windows on ARM":
            use = "Use the 64-bit x64 Python from python.org for it (it runs on Windows on ARM too)"
        else:
            last = min(NO_WHEEL[p].python or (99, 0) for p, _ in gone)
            use = f"Use Python {last[0]}.{last[1] - 1} or earlier for it"
        return (f"It is not available for {where} yet ({', '.join(p for p, _ in gone)}: no ready-made build for it), "
                f"so it was not installed. {use}, or install it yourself if this computer can build it: "
                f"pip install {' '.join(EXTRAS[extra])}")
    if extra in ALWAYS_OPTIONAL and extra != "desktop":       # in no package: pip, then open the file again
        flavour = "signalviewer-lite" if _lite() else "signalviewer"
        return (f'It is optional (not in the installer or the portable packages). With Python: pip install "{flavour}[{extra}]"; '
                f"from the source folder: pip install {' '.join(EXTRAS[extra])}. Then start Signal Viewer again.")
    if _lite():
        return (f'Install it with: pip install "signalviewer-lite[{extra}]" (or "signalviewer-lite[all]", '
                "or the full package: pip install signalviewer).")
    return ("Install it with: pip install signalviewer (the full package has it); "
            "from the source folder: pip install -r requirements.txt.")


def missing(what: str, extra: str) -> str:
    """The message for a reader / report whose optional part is not installed."""
    return f"{what} needs a part of Signal Viewer that is not installed. {install_hint(extra)}"
