"""TM1: the verdict rows of the open runs (svcore/verdicts.py) - each run's checks file (requirements: normative) and
the automatic check (observations; the user's own check profiles: normative) - and the `<report>.results.json` written
beside a report: the configuration it depends on, how to make it again, the one summary, every row."""
import os
from typing import Any, Dict, List, Sequence, Tuple

from svcore import verdicts as vd


def rows_of(store, rids: Sequence[str], lang: str = "en") -> Tuple[List[Dict[str, Any]], List[str]]:
    """(every row of these runs, the checks files used). A checks file in a folder made for other recordings (none of
    its checks could run here) does not count - as in the report's [[requirements]]."""
    from app.checks import ChecksError, checks_file_for, in_language, load_checks, run_checks
    from app.reportparts_health import findings, sentence
    rows: List[Dict[str, Any]] = []
    used: List[str] = []
    for rid in rids:
        lr = store.get(rid)
        path = lr.run.file_path
        cf = checks_file_for(path) if path else None
        if cf:
            try:
                checks = in_language(load_checks(cf), lang)
            except ChecksError:
                checks = []
            res = run_checks(path, checks, store, rid)["results"] if checks else []
            if any(r["status"] in ("pass", "fail") for r in res):
                rows += vd.from_requirements(res, checks, lr.name, "%s %s" % (os.path.basename(cf), vd.file_hash(cf, 8) or ""))
                if cf not in used:
                    used.append(cf)
        try:
            found = findings(store, rid)["findings"]
        except KeyError:
            found = []
        rows += vd.from_health(found, lr.name, lambda f: sentence(f, lang))
    return rows, used


def results(store, rids: Sequence[str], lang: str = "en", command: str = "") -> Dict[str, Any]:
    """The results file's content for these runs (deterministic: no time in it)."""
    from app.version import __version__
    from app.reportparts_verdicts import data_quality, gated
    rows, used = rows_of(store, rids, lang)
    paths = [store.get(r).run.file_path or store.get(r).name for r in rids]
    doc = vd.results_doc(rows, vd.configuration(paths, __version__, used), command)
    quality = {store.get(r).name: data_quality(store, r) for r in rids}
    doc["summary"] = gated(doc["summary"], quality)          # A5: the same state as the report's opening
    doc["quality"] = quality
    return doc


def results_path(report: str) -> str:
    """Where a report's results file goes: beside it, `<report name>.results.json`."""
    return os.path.splitext(report)[0] + ".results.json"


def write_beside(store, rids: Sequence[str], report: str, lang: str = "en", command: str = "") -> str:
    """Write the results file beside a report; its path."""
    path = results_path(report)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(vd.dumps(results(store, rids, lang, command)))
    return path
