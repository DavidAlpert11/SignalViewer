"""LF2 (e): a memory check before a big file is read - its size against the free memory, said in words instead of
the computer swapping for minutes. The need is a rough estimate per format (what the read file takes in memory
against its size on disk); only a file that clearly does not fit is refused."""
import ctypes
import os
import sys
from typing import Optional

# memory used per byte of the file, by format: text numbers become float64 (about as big as their text); a flight
# log's packed records grow when unpacked into columns; Parquet / HDF5 / .mat are compressed
NEED = {".csv": 1.0, ".txt": 1.0, ".tsv": 1.0, ".dat": 1.0, ".bin": 2.5, ".tlog": 2.5, ".ulg": 2.5, ".mcap": 2.0,
        ".parquet": 4.0, ".pq": 4.0, ".h5": 1.5, ".hdf5": 1.5, ".mat": 1.5}
SMALL = 256 * 1024 ** 2        # files under this are never checked


def available() -> Optional[int]:
    """Free memory in bytes (what can be used without swapping), or None when it cannot be told."""
    try:
        if sys.platform.startswith("linux"):
            with open("/proc/meminfo") as fh:
                for line in fh:
                    if line.startswith("MemAvailable:"):
                        return int(line.split()[1]) * 1024
        elif sys.platform == "win32":
            class MS(ctypes.Structure):
                _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                            ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                            ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                            ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                            ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
            ms = MS()
            ms.dwLength = ctypes.sizeof(MS)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(ms)):  # type: ignore[attr-defined]
                return int(ms.ullAvailPhys)
        elif sys.platform == "darwin":
            import subprocess
            out = subprocess.run(["vm_stat"], capture_output=True, text=True, timeout=2).stdout
            page = 4096
            free = 0
            for line in out.splitlines():
                if "page size of" in line:
                    page = int(line.split("page size of")[1].split()[0])
                elif line.startswith(("Pages free", "Pages inactive", "Pages speculative")):
                    free += int(line.split(":")[1].strip().rstrip("."))
            return free * page if free else None
    except Exception:
        return None
    return None


def need(path: str, size: Optional[int] = None) -> int:
    ext = os.path.splitext(path)[1].lower()
    size = os.path.getsize(path) if size is None else size
    return int(size * NEED.get(ext, 1.0))


def short_of(path: str) -> Optional[tuple]:
    """(needed, free) in bytes when the file clearly does not fit in the free memory, else None.
    SV_NO_MEMCHECK=1 skips the check (a machine whose free memory is told wrong)."""
    if os.environ.get("SV_NO_MEMCHECK") == "1":
        return None
    try:
        size = os.path.getsize(path)
    except OSError:
        return None
    if size < SMALL:
        return None
    free = available()
    want = need(path, size)
    if free is None or want <= free:
        return None
    return want, free


def gb(n: int) -> str:
    return f"{n / 1024 ** 3:.1f}"
