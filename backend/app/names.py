"""REV-S3: the names file of an open run (svcore/names) - what the app guessed from the signals' names, corrected.
The command line's `--names FILE` holds for every recording of the call."""
import weakref
from typing import Any, Dict, Optional

from svcore import names as nm
from svcore import reportparts as rp

EXPLICIT: Optional[str] = None


def names_of(store, rid: str) -> Dict[str, Any]:
    from app.thresholds import recording_of
    return nm.resolve(recording_of(store, rid), EXPLICIT)


_STORES: "weakref.WeakSet[Any]" = weakref.WeakSet()


def _of(rid: str) -> Optional[Dict[str, Any]]:
    for st in list(_STORES):
        if rid in st.runs:
            return names_of(st, rid)
    return None


def install(store) -> None:
    """every pair finder (reportparts.setpoint_pairs: the chain, Checks, the report's parts) reads the files of the
    runs open in this store (the app's, a batch's, the command line's)"""
    _STORES.add(store)
    rp.NAMES_OF = _of
