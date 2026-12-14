"""TM1: the verdict rows of the open runs (svcore/verdicts.py) - each run's checks file (requirements: normative) and
the automatic check (observations; the user's own check profiles: normative) - and the `<report>.results.json` written
beside a report: the configuration it depends on, how to make it again, the one summary, every row."""
import os
import re
from typing import Any, Dict, List, Optional, Sequence, Tuple

from svcore import verdicts as vd


def pick_profile(store, rids: Sequence[str], want: str = "") -> Optional[Dict[str, Any]]:
    """TM4: the profile these runs are judged with - {"profile", "chosen", "label"}. `want`: a kind, or the name of a
    user's profile file with a "base"; empty: guessed from the names (a suggestion - chosen False); None when nothing
    says what the vehicle is."""
    from svcore import autocheck, profiles
    want = (want or "").strip()
    if want:
        user = next((u for u in autocheck.user_profiles() if u.get("base") and str(u.get("name", "")).lower() == want.lower()), None)
        prof = profiles.load(want.lower() if user is None else str(user["base"]), user)
        return {"profile": prof, "chosen": True}
    names: List[str] = []
    for rid in rids:
        names += list(store.get(rid).run.signals)
    kind = profiles.guess(names)
    return {"profile": profiles.load(kind), "chosen": False} if kind else None


def profile_rows(store, rid: str, pick: Optional[Dict[str, Any]], lang: str = "en") -> Tuple[List[Dict[str, Any]], List[str]]:
    """(the rows a profile gives one run, the roles it asks that the recording lacks). A flying kind is judged in the
    airborne / armed window (A6). Chosen: basis "profile" (can fail); guessed: observations."""
    from app.checks import run_checks
    from app.validity import active_window
    from svcore import profiles
    if not pick or not pick["profile"]["checks"]:
        return [], []
    prof = pick["profile"]
    lr = store.get(rid)
    crit, missing = profiles.criteria(prof, list(lr.run.signals), lang)
    if not crit:
        return [], missing
    w = active_window(store, rid) if prof["flies"] else None
    if w:
        crit = [{**c, "t0": w["t0"], "t1": w["t1"]} for c in crit]
    res = run_checks(lr.run.file_path or lr.name, crit, store, rid)["results"]
    label = profiles.WORDS.get(lang, profiles.WORDS["en"])["kind"].get(prof["kind"], prof["kind"])
    src = "%s %s v%s, %s" % (profiles.WORDS.get(lang, profiles.WORDS["en"]).get("profile", "profile"), prof["id"], prof["version"],
                             profiles.WORDS.get(lang, profiles.WORDS["en"]).get("chosen" if pick["chosen"] else "suggested",
                                                                               "chosen" if pick["chosen"] else "suggested"))
    return vd.from_requirements(res, crit, lr.name, src, basis="profile" if pick["chosen"] else None), missing


def rows_of(store, rids: Sequence[str], lang: str = "en", pick: Optional[Dict[str, Any]] = None) -> Tuple[List[Dict[str, Any]], List[str]]:
    """(every row of these runs, the checks files used). A checks file in a folder made for other recordings (none of
    its checks could run here) does not count - as in the report's [[requirements]]. `pick`: the profile (TM4)."""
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
        rows += profile_rows(store, rid, pick, lang)[0]
    from app.reportparts_fidelity import rows as fidelity_rows, tolerances_file
    got = fidelity_rows(store, rids)                     # TM6: a simulation against a test, against declared tolerances
    if got:
        rows += got
        tf = tolerances_file(store, rids)
        if tf and tf not in used:
            used.append(tf)
    return rows, used


def results(store, rids: Sequence[str], lang: str = "en", command: str = "", profile: str = "",
            against: str = "") -> Dict[str, Any]:
    """The results file's content for these runs (deterministic: no time in it)."""
    from app.version import __version__
    from app.reportparts_verdicts import data_quality, gate_rows, gated
    pick = pick_profile(store, rids, profile)
    rows, used = rows_of(store, rids, lang, pick)
    quality = {store.get(r).name: data_quality(store, r) for r in rids}
    rows = gate_rows(rows, quality, lang)             # A5: the same per-check gate as the report
    paths = [store.get(r).run.file_path or store.get(r).name for r in rids]
    doc = vd.results_doc(rows, vd.configuration(paths, __version__, used, profile_ref(pick)), command)
    doc["summary"] = gated(doc["summary"], quality)          # A5: the same state as the report's opening
    doc["quality"] = {k: {x: y for x, y in q.items() if x != "per"} for k, q in quality.items()}
    if against:                                          # TM5: the change against the baseline, for CI and the archive
        import json
        try:
            with open(against, encoding="utf-8") as fh:
                g = vd.regression(rows, json.load(fh))
            doc["against"] = {"baseline": g["baseline"]["hash"], "counts": g["counts"],
                              "newlyFailing": [x["now"]["id"] for x in g["new_fail"]], "fixed": [x["now"]["id"] for x in g["fixed"]]}
        except (OSError, ValueError) as e:
            doc["against"] = {"error": str(e) or e.__class__.__name__}
    return doc


def results_path(report: str) -> str:
    """Where a report's results file goes: beside it, `<report name>.results.json`."""
    return os.path.splitext(report)[0] + ".results.json"


def profile_ref(pick: Optional[Dict[str, Any]]) -> Optional[Dict[str, str]]:
    """What the configuration names of a profile (A11): which, chosen or suggested, its limits."""
    if not pick:
        return None
    p = pick["profile"]
    return {"id": p["id"], "kind": p["kind"], "version": p["version"], "chosen": "yes" if pick["chosen"] else "suggested",
            "limits": "; ".join("%s %g..%g" % c for c in p["checks"])}


AGAINST_MARK = re.compile(r"\[\[\s*regression\s+([^\]|]+?)\s*(\|[^\]]*)?\]\]", re.I)


def against_in(text: str) -> str:
    """The baseline a document compares with ([[regression base.results.json]]), else ''."""
    m = AGAINST_MARK.search(text or "")
    return m.group(1).strip().strip('"') if m else ""


PROFILE_MARK = re.compile(r"\[\[\s*profile\s+([^\]|]+?)\s*\]\]", re.I)


def profile_in(text: str) -> str:
    """The profile a document names ([[profile drone]]), else ''."""
    m = PROFILE_MARK.search(text or "")
    return m.group(1).strip() if m else ""


def write_beside(store, rids: Sequence[str], report: str, lang: str = "en", command: str = "", profile: str = "",
                 against: str = "", opening: Optional[List[Dict[str, Any]]] = None) -> str:
    """Write the results file beside a report; its path."""
    path = results_path(report)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        doc = results(store, rids, lang, command, profile, against)
        if opening is not None:                          # page 1's items with their ids (the same ids as the report's)
            uniq: Dict[str, Dict[str, Any]] = {}
            for x in opening:
                uniq.setdefault(x["id"], x)
            doc["opening"] = list(uniq.values())
        fh.write(vd.dumps(doc))
    return path
