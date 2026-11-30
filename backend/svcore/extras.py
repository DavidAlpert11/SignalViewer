"""T59: the parts of Signal Viewer that are optional with `pip install signalviewer`.

The installer, the portable packages, `pip install signalviewer` and `pip install -r requirements.txt`
have everything (T62); `pip install signalviewer-lite` is the core (CSV, MATLAB v5, ArduPilot .bin,
CAN, binary layouts, the analysis) and the rest as extras. A reader or a report that needs a missing
part says what to install. On a Python newer than a package's ready-made builds (NO_WHEEL_FROM) that
package is left out of every install, so `pip install signalviewer` works on it, and its reader says why.
"""

from typing import List

# extra -> the packages it adds (tools/make_pypi.py builds the package's extras from this)
EXTRAS = {
    "parquet": ["pyarrow"],                                   # .parquet; also the fast CSV parser
    "hdf5": ["h5py"],                                         # .h5 / .hdf5 and MATLAB v7.3
    "mavlink": ["pymavlink", "pyserial"],                     # .tlog and live MAVLink
    "px4": ["pyulog"],                                        # .ulg
    "ros": ["mcap", "mcap-ros2-support", "lz4", "zstandard"],  # .mcap
    "reports": ["matplotlib", "python-docx", "python-bidi"],  # PDF / Word reports, images
    "excel": ["openpyxl"],                                    # Sweeps tables as .xlsx (export, open)
    "desktop": ["pywebview"],                                 # its own window instead of the browser
}
# extras that stay optional in the full package too (heavy, or need system parts)
ALWAYS_OPTIONAL = ("desktop",)

# Packages with no ready-made build (wheel) yet from this Python on: pip would compile them and fail on a computer
# with no C compiler (most Windows PCs), so the whole install failed. requirements.txt installs them only below
# it (`; python_version < '3.15'`, tools/make_pypi.py checks the two agree); the app runs without them and their
# reader says why. When a package publishes builds for the new Python, remove its line here and its marker there.
# mcap and mcap-ros2-support are pure Python, but mcap needs lz4 and zstandard.
NO_WHEEL_FROM = {
    "h5py": (3, 15),
    "lz4": (3, 15),
    "zstandard": (3, 15),
    "mcap": (3, 15),
    "mcap-ros2-support": (3, 15),
}


def marker(pkg: str) -> str:
    """The environment marker requirements.txt carries for a package of NO_WHEEL_FROM ("" for any other)."""
    v = NO_WHEEL_FROM.get(pkg)
    return f"python_version < '{v[0]}.{v[1]}'" if v else ""


def _too_new(extra: str) -> List[str]:
    """The extra's packages this Python is too new for (requirements.txt did not install them)."""
    import sys
    return [p for p in EXTRAS.get(extra, []) if p in NO_WHEEL_FROM and sys.version_info[:2] >= NO_WHEEL_FROM[p]]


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
    new = _too_new(extra)
    if new:
        import sys
        major, minor = sys.version_info[:2]
        last = min(NO_WHEEL_FROM[p] for p in new)
        return (f"It is not available for Python {major}.{minor} yet ({', '.join(new)}: no ready-made build for it), so "
                f"it was not installed. Use Python {last[0]}.{last[1] - 1} or earlier for it, or install it yourself if "
                f"this computer has a C compiler: pip install {' '.join(EXTRAS[extra])}")
    if _lite():
        return (f'Install it with: pip install "signalviewer-lite[{extra}]" (or "signalviewer-lite[all]", '
                "or the full package: pip install signalviewer).")
    return ("Install it with: pip install signalviewer (the full package has it); "
            "from the source folder: pip install -r requirements.txt.")


def missing(what: str, extra: str) -> str:
    """The message for a reader / report whose optional part is not installed."""
    return f"{what} needs a part of Signal Viewer that is not installed. {install_hint(extra)}"
