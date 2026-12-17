"""What the PyInstaller packages carry besides Python code (SignalViewer.spec reads this; standard library only).

EX (1.58.1): the spec once listed the app's data files one by one, and two that svcore reads (chain_names.json,
chain_model_template.json) were never added - the source, the Windows portable and pip copy whole folders and had
them, the installed app and the Linux / macOS packages did not, and every recording failed to open there. Now every
file of backend/app, backend/svcore and backend/signalviewer that is not Python goes in, beside its module, where
the code finds it (`os.path.dirname(__file__)`); backend/tests/test_package_data.py checks the two stay in step.
"""
import os
from typing import Iterable, List, Tuple

PACKAGES = ("app", "svcore", "signalviewer")      # the backend's packages, bundled as modules by the spec
SKIP_DIRS = {"__pycache__", "tests"}
CODE = (".py", ".pyc", ".pyo")


def backend_data(root: str) -> List[Tuple[str, str]]:
    """(source file, folder inside the bundle) for every data file of the backend's packages - JSON tables, the
    report's assets and fonts, the offline map, the built-in LaTeX when it is there (backend/app/tex), the skills."""
    out: List[Tuple[str, str]] = []
    backend = os.path.join(root, "backend")
    for pkg in PACKAGES:
        for d, dirs, names in os.walk(os.path.join(backend, pkg)):
            dirs[:] = sorted(x for x in dirs if x not in SKIP_DIRS and not x.startswith("."))
            for n in sorted(names):
                if n.endswith(CODE) or n.startswith("."):
                    continue
                out.append((os.path.join(d, n), os.path.relpath(d, backend)))
    return out


def example_data(root: str, generated: Iterable[str]) -> List[Tuple[str, str]]:
    """The examples' files, without the recordings the app writes on first use (svcore/example_data GENERATED,
    owner 2026-11-18) - into examples/ of the bundle, where run.py points SV_EXAMPLES."""
    gen = set(generated)
    ex = os.path.join(root, "examples")
    out: List[Tuple[str, str]] = []
    for d, dirs, names in os.walk(ex):
        dirs[:] = sorted(x for x in dirs if x != "__pycache__")
        for n in sorted(names):
            rel = os.path.relpath(os.path.join(d, n), ex).replace(os.sep, "/")
            if rel not in gen and not n.endswith(".pyc"):
                out.append((os.path.join(d, n), os.path.join("examples", os.path.dirname(rel))))
    return out
