"""SF-1: a table a study keeps (`next/collected_T1.csv`) opened on its own takes its roles from the study - the study says
what is searched and what is a scenario, so nothing is guessed. The page does it from the open study; the command line and
the automatic report find the study beside the table's folder."""
import glob
import os
from dataclasses import replace
from typing import Dict, List, Optional, Tuple

import pandas as pd

_AREA = {"shared": "param", "local": "param", "scenario": "hold", "output": "output", "mc_seed": "mc_seed"}
LEVELS = 3                                   # next/round_01/collected_T1.csv: the study is three folders up at most


def study_of(path: str) -> Optional[Tuple[str, str]]:
    """(study file, table id) of the study that names this file as one of its tables; None when none does."""
    from svcore import study as studies
    from svcore.launcher import whole_path
    full = os.path.abspath(path)
    folder = os.path.dirname(full)
    for _ in range(LEVELS):
        for f in sorted(glob.glob(os.path.join(glob.escape(folder), "*" + studies.STUDY_SUFFIX))):
            try:
                s = studies.load(f)
                # (the final table is beside the rounds' folders, not one of `paths`)
                hit = next((t.id for t in s.tables if full in s.table_files(t) or s.history and full == whole_path(s, t.id)), None)
            except Exception:                # a study that cannot be read says nothing about this table
                continue
            if hit is not None:
                return f, hit
        up = os.path.dirname(folder)
        if up == folder:
            break
        folder = up
    return None


def roles_from_study(path: str, df: pd.DataFrame, cols: List[Dict]) -> Optional[Dict]:
    """{study, table, roles} for a table a study keeps: each column's role as the study has it, over the guess `cols`
    (svcore/sweep describe). None when no study beside it names the table, or its columns are not the study's."""
    found = study_of(path) if os.path.isfile(path) else None
    if found is None:
        return None
    from svcore import study as studies
    from svcore.sweeps_common import load_tables
    f, tid = found
    s = studies.load(f)
    spec = s.table(tid)
    # rule K: the final table has the study's names already; a round's own file has the program's
    spec = replace(spec, rename={o: c for o, c in spec.rename.items() if o in df.columns or c not in df.columns})
    try:
        td = load_tables(replace(s, tables=[spec]), {tid: df.copy()})[0]
    except Exception:                        # its columns are not what the study says: the guess stands
        return None
    back = {v: k for k, v in td.spec.rename.items()}
    roles = {c["name"]: c["role"] for c in cols}
    for c, r in td.roles.items():
        name = back.get(c, c)
        if name in roles:
            was = roles[name]
            # what the study has no word for (an id, a recording, an empty column) stays as guessed
            roles[name] = _AREA.get(r) or (was if was in ("id", "recording") else "ignore")
            if was == "ignore" and name not in td.spec.roles and c not in td.shared:
                roles[name] = "ignore"
    return {"study": f, "table": tid, "roles": roles}
