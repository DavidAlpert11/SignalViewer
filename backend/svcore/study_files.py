"""SAVE-1 A7: a file a study names that is not where it says - named with its full path, never read as "no rows"."""
from __future__ import annotations

import os
from typing import Dict, List

from svcore import study as studies
from svcore import study_templates


def full_in(p: str, folder: str) -> str:
    """A path as a study says it, from its folder, in full ("/")."""
    return os.path.normpath(p if os.path.isabs(p) or study_templates.full_path(p) else os.path.join(folder, p)).replace("\\", "/")


def is_pattern(p: str) -> bool:
    return any(c in p for c in "*?[")


def missing(s: studies.Study) -> List[Dict[str, str]]:
    """The files the study names that are not there: [{table, path (as the study says it), full, name}]. A pattern counts
    when runs came back and no file of the table is found."""
    if s.demo is not None:
        return []
    came = any(p.state in ("done", "partly done") for r in s.history for p in r.proposals)
    out: List[Dict[str, str]] = []

    def say(table: str, p: str) -> None:
        full = full_in(p, s.folder)
        out.append({"table": table, "path": p, "full": full, "name": os.path.basename(full)})

    for t in s.tables:
        have = bool(s.table_files(t))
        for p in t.paths:
            if is_pattern(p):
                if came and not have:
                    say(t.id, p)
            elif not os.path.isfile(full_in(p, s.folder)):
                say(t.id, p)
    for x in s.extra.get("ready_tables") or []:
        if isinstance(x, dict) and x.get("path") and not os.path.isfile(full_in(str(x["path"]), s.folder)):
            say(str(x.get("table") or (s.tables[0].id if s.tables else "")), str(x["path"]))
    return out


def not_found(gone: List[Dict[str, str]]) -> str:
    """The missing files in words."""
    first = gone[0]
    more = f" (and {len(gone) - 1} more)" if len(gone) > 1 else ""
    return f"{first['name']} was not found at {first['full']}{more}. Locate it (choose its folder), or leave it out of the study."
