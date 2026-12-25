"""How a combination is called, one way everywhere (the page's own: frontend/src/sweeps/naming.ts): each input and its value, and - where several
tables are looked at together - the table it is from, for the same values may be in two of them: "Kp 2.61, Ki 0.32 (design_A)"."""
import re
from typing import Any, Mapping

from svcore.sweep.columns import SOURCE
from svcore.sweep.conclude import exact, known

_FILE = re.compile(r"\.(csv|tsv|txt|xlsx?|parquet|mat|json|h5|hdf5)$", re.I)


def stem(v: Any) -> str:
    """A table by its name, without the file's ending."""
    return _FILE.sub("", str(v or ""))


def called(values: Mapping[str, Any], table: Any = None, gap: str = " ") -> str:
    of = table or next((v for k, v in values.items() if k == SOURCE), None)
    said = ", ".join(f"{k}{gap}{exact(v)}" for k, v in values.items() if k != SOURCE and known(v))
    return said + (f" ({stem(of)})" if of else "")
