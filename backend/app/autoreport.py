"""A report without the app (1.50, owner 2026-12-09: "the command line makes a report"): the automatic report of
the files given - the app's *Automatic report - everything found*, the same parts under the same headings - or a
report the user wrote (Markdown with [[parts]], [[plot A, B]] and {{ values }}), made of ONE set of open files.

    signalviewer-cli report --auto run_*.csv --out report.html
    signalviewer-cli report --doc my_report.md flight.bin --out flight.pdf

TM0: `ready_text` is THE builder of every ready report - the page asks it (/api/report/ready), the command line calls
it (`auto_text`). `prepare` does for a written text what the page's
prepareDoc does (frontend/src/reportDoc.ts) for what needs no session: the ready-made parts, plots from signal names
and values; a tab, the notes or the verdict of a session is said in place as only the app's. The drawing is
app/reportdoc.py's, as for a report made in the app.
"""
import os
import re
from typing import Any, Dict, List, Optional, Sequence, Tuple

from app.report_words import WORDS
from app.reportparts_base import PALETTE, PARTS, recording_of
from svcore.palette import color_by_recording

FORMATS = {"html": ".html", "pdf": ".pdf", "docx": ".docx", "pptx": ".pptx", "md": ".md"}   # RP 8: + the HTML deck ("deck", .html) by --format only
# the parts' own words in what `prepare` says of a reference only the app can fill
ONLY_APP = {"en": "The part \"{ref}\" is not in this page: only the app fills it, from an open session (a tab, notes, a verdict, Sweeps).",
            "he": "החלק \"{ref}\" לא נמצא בדף הזה: רק האפליקציה ממלאת אותו, מתוך סשן פתוח (לשונית, הערות, הכרעה, Sweeps)."}
NO_TABLE = {"en": "No results table given with --sweep is named \"{name}\".", "he": "אף טבלת תוצאות שניתנה ב-‎--sweep אינה בשם \"{name}\"."}
NO_SIGNAL = {"en": "No open file has a signal named \"{name}\".", "he": "באף קובץ פתוח אין סיגנל בשם \"{name}\"."}
_MARK = "\u27e6%d\u27e7"


# N16: the chain's stages in order (svcore/chain.py STAGES)
CHAIN_STAGES = ("sixdof", "model", "sensors", "navigation", "guidance", "control", "actuators", "mixer", "mission")
# TR18: [[differences]]'s own defaults (app/reportparts.py differences): top 6, the same under 2 %
DIFF_TOP, DIFF_SMALL = 6, 2


def _usable(names: Sequence[str]) -> List[str]:
    """A table's name a part can carry: not empty, no bracket, bar or line break."""
    return [n for n in names if n and not re.search(r"[\[\]|\n]", n)]


def sweep_lines(names: Sequence[str]) -> List[str]:
    """AR 4: the Sweeps tables read with no question - `[[sweep auto]]` for one, a section per table for several."""
    usable = _usable(names)
    if len(usable) <= 1:
        return ["[[sweep auto]]"]
    return [x for n in usable for x in ("### " + n, "[[sweep %s auto]]" % n)]


def _sweep_answers(names: Sequence[str], sub: str = "###") -> List[str]:
    """RT1: Sweeps' answer - plain [[sweep]] (the active table) for one table, else a section per table by its name."""
    usable = _usable(names)
    if len(usable) <= 1:
        return ["[[sweep]]"]
    return [x for n in usable for x in ("%s %s" % (sub, n), "[[sweep %s]]" % n)]


def check_args(files: Sequence[Dict[str, Any]]) -> str:
    """"How to reproduce": the files by name (the load order changes from one run to the next - lecturer's review
    3.4), numbers in order, a name with a space quoted."""
    def key(n: str) -> List[Any]:
        return [(0, int(x), "") if x.isdigit() else (1, 0, x.lower()) for x in re.split(r"(\d+)", n) if x]
    names = sorted((f["name"] for f in files), key=key)
    return " ".join('"%s"' % n if re.search(r"[\s\"'&|<>()]", n) else n for n in names) or "<files>"


def _num(x: float) -> str:
    """A number as the page's JavaScript writes it (+x.toFixed(3)): 10, 0.5."""
    v = round(float(x), 3)
    return str(int(v)) if v == int(v) else repr(v)


def _diff_options(scan: Dict[str, Any], choice: Dict[str, Any], *more: str) -> str:
    """TR18: [[differences]]'s options - the baseline when another than the guessed one, the top N and the change
    tolerance when other than the part's own; `more` after them."""
    o: List[str] = []
    base = choice.get("base")
    guessed = scan.get("base") or (scan["files"][0]["name"] if scan["files"] else None)
    if base and base != guessed:
        o.append("base " + base)
    top = choice.get("top")
    if top and top != DIFF_TOP:
        o.append("top %d" % round(top))
    small = choice.get("small")
    if small is not None and small == small and abs(small) != float("inf") and small != DIFF_SMALL:
        o.append("small %s%%" % _num(small))
    o.extend(more)
    return " | " + ", ".join(o) if o else ""


def _base_only(opts: str) -> str:
    """[[comparison]] takes the baseline of [[differences]]'s options, not its top N or tolerance."""
    import re as _re
    m = _re.search(r"base ([^,]+)", opts)
    return " | base " + m.group(1).strip() if m else ""


# RP-1 (owner, 2026-12-22: "keep only what is needed"): the ready reports offered - four; the ids taken out of the list
# ("runs", "lab" without a checks file, "combined") still build (a saved choice, the command line's --runs)
READY_IDS = ("auto", "debrief", "chain", "compare", "runs", "lab", "sweeps", "combined")
CAMPAIGN_FROM = 3                 # files: from here the automatic report is the several-runs one (no per-file parts)
CPK_FROM = 30                     # runs: the capability index is computed from here ([[campaign cpk]])


def ready_list(scan: Dict[str, Any], lang: str = "en", sweeps: Sequence[str] = ()) -> List[Dict[str, str]]:
    """The ready reports that fit what was found, each with its label and hint: the automatic one (of the recordings;
    of nothing at all), the chain's where one was found, the comparison for exactly two files, the lab sheet where a
    checks file is beside a recording, the Sweeps report when tables are open."""
    W = WORDS.get(lang, WORDS["en"])
    files = scan["files"]
    ids = ["auto"] if files or not sweeps else []       # tables and no recording: the Sweeps report is the automatic one
    apart = len(scan.get("kinds") or []) > 1             # recordings of different things: no comparison is offered
    if files and len(files) <= 2 and not apart and (scan["pairs"] or two_in_one(scan)):
        ids.append("debrief")                            # WA-13: what went wrong and what came with it
    if scan.get("chain"):
        ids.append("chain")
    if len(files) == 2 and not apart:
        ids.append("compare")
    if files and scan.get("checks"):
        ids.append("lab")
    if sweeps:
        ids.append("sweeps")
    key = {"auto": "rpReadyAuto", "debrief": "rpReadyDebrief", "chain": "rpReadyChain", "compare": "rpReadyCompare", "lab": "rpReadyLab", "sweeps": "rpReadySweeps"}
    return [{"id": i, "label": W[key[i]], "hint": W[key[i] + "Hint"]} for i in ids]


def two_in_one(scan: Dict[str, Any]) -> bool:
    """[[navigation]] compares the objects of ONE recording: two files with a GPS each have nothing to compare (an
    object with no `file` - an older page's scan - counts as before)."""
    per: Dict[str, int] = {}
    for o in scan["objects"]:
        per[o.get("file", "")] = per.get(o.get("file", ""), 0) + 1
    return max(per.values(), default=0) >= 2


def ready_text(rid: str, scan: Dict[str, Any], lang: str = "en", choice: Optional[Dict[str, Any]] = None,
               notes: bool = False, for_file: bool = False) -> str:
    """TM0: THE builder of every ready report - the page asks it (/api/report/ready), the command line's `report
    --auto` calls it. RP-1: findings first, paperwork last - the title, the question, the opening (the verdict, what
    stands out, the key numbers), then only the parts that have something to find, each under its heading; what was
    judged and how (coverage, the profile, the method with the hashes, how to reproduce, the sign-off line) at the end.
    Three files or more: the several-runs report (`runs` is the same text) - nothing per file.
    `for_file`: nobody will write in it - no prompts, no empty Conclusion."""
    W = WORDS.get(lang, WORDS["en"])
    choice = choice or {}
    if rid in ("sweeps", "combined"):
        return _template_text(rid, scan, W, choice, notes, for_file)
    if rid == "chain":
        return _chain_text(scan, W, notes, for_file, choice)
    if rid == "debrief":
        return _debrief_text(scan, W, notes, for_file)
    if rid == "lab":
        return _lab_text(scan, W, for_file)
    groups = scan.get("kinds") or []
    if rid == "auto" and len(groups) > 1:                # recordings of different things: each by itself (app/report_kinds.py)
        return _apart_text(scan, W, lang, choice, notes, for_file)
    sweeps = list(choice.get("sweeps") or [])
    if rid == "auto" and sweeps and not scan["files"]:          # AR 4: a report of tables only
        return "\n\n".join(["# " + W["rpTitleSweeps"], "[[answer]]"] + sweep_lines(sweeps)) + "\n"
    ref_chosen = bool(choice.get("reference") and choice["reference"] != scan.get("reference"))
    ref = " | ref " + choice["reference"] if ref_chosen else ""
    base = _diff_options(scan, choice)
    names = [f["name"] for f in scan["files"]]
    files = W["rpFilesMany"].format(n=len(names), first=names[0], last=names[-1]) if len(names) > 3 else ", ".join(names)
    n = len(names)
    campaign = rid == "runs" or (rid == "auto" and n >= CAMPAIGN_FROM)
    kind = "runs" if campaign else rid
    crit = bool(scan.get("checks") or choice.get("profile"))    # something declared: a checks file, a chosen profile
    streams = bool(scan.get("streams"))
    tol = n == 2 and bool(scan.get("tolerances"))        # TM6: a simulation and a test with declared tolerances
    out = ["# %s%s" % (W[{"auto": "rpTitleAuto", "compare": "rpTitleCompare", "runs": "rpTitleRuns"}[kind]], " - " + files if files else ""),
           ]
    if not for_file:
        out.append(W["rpIntro"])
    out += ["[[bottomline]]"]                            # one rule for one run, two and many: the answer, then what was asked
    if kind != "auto":
        out.append("*%s*" % W[{"compare": "rpQCompare", "runs": "rpQRuns"}[kind]])
    top_map = rid == "auto" and not campaign and scan["tracks"] > 0
    if top_map:                                          # WA-9: who gets the report sees the run first - live, in 3D, not folded
        out += ["[[trajectory | map]]"]
    if rid != "compare" and sweeps:
        out += ["## " + W["rpHTuning"]] + sweep_lines(sweeps)
    results = ["## " + W["rpHResults"], "[[verdicts]]"] if crit else []
    if crit and scan.get("checks") and rid != "compare":
        results.append("[[requirements | failures, plots]]")
    against = ["## " + W["rpHAgainst"], "[[regression %s]]" % choice["against"]] if choice.get("against") and rid != "compare" else []   # TM5
    quality = ["## " + W["rpHQuality"], "[[quality | quiet]]"]     # only when a recording is in doubt or a verdict was affected
    if campaign:
        out += ["## " + W["rpHCampaign"], "[[campaign]]"] + against + results + quality
        out += ["## " + W["rpHRuns"], "[[runs]]"] + (["## " + W["rpHRunsWhy"], "[[runs why]]"] if n >= 5 else [])
        out += ["## " + W["rpHObservations"], "[[health | quiet, table]]"]      # one table over the runs, not a block per run
        if streams:
            out += ["## " + W["rpHMessages"], "[[messages]]"]
        if scan["tracks"] > 0:
            out += ["## " + W["rpHTracksTogether"], "[[trajectory | map]]"]
        if n >= 2 and not streams:
            out += ["## " + W["rpHCompare"], "[[differences%s]]" % base]
        if n >= CPK_FROM:                                # C: Cpk only with 30 runs or more - under it, it is not computed
            out += ["## " + W["rpHCapability"], "[[campaign cpk]]"]
    else:
        pair = n == 2
        if pair and tol and rid == "auto":               # a model and its test: [[fidelity]] judges the pair, on the aligned clock
            out += ["## " + W["rpHFidelity"], "[[fidelity]]"]
        elif rid == "compare" or (pair and not streams and scan.get("alike", True)):  # what changed first: a pair is read for it
            out += ["## " + W["rpHCompare"], "[[differences%s]]" % base, "## " + W["rpHComparison"], "[[comparison%s]]" % _base_only(base)]
            if pair and choice.get("runs"):               # two runs of one set-up (the page's looksLikeRuns): where they parted
                out += ["## " + W["rpHParted"], "[[parted | top 10]]"]     # ten rows: the table and its heat map stay a page
        out += against + results + quality
    ref_part: List[str] = []                             # what a reader looks up, not what they are told: folded at the end
    if rid == "auto" and not campaign:
        # three people in a row (2026-12-26) found it too long: the first page, the map and the plot of each finding are the report; every other
        # table is a press away under *Details* (an appendix in PDF / Word: reportdoc.DETAILS) - moved, nothing is left out
        obs = ["## " + W["rpHGaps"], "[[gaps | quiet]]"]
        ref_part += ["### " + W["rpHMoments"], "[[moments | run, quiet]]"]
        if streams:
            obs += ["## " + W["rpHMessages"], "[[messages]]"]
        if not scan.get("chain") and scan.get("site"):   # no chain, yet something to keep away from or to inspect: judged on the way flown
            obs += ["## " + W["gncStage_mission"], "[[chain mission]]"]
        if scan["pairs"]:
            ref_part += ["### " + W["rpHTracking"], "[[tracking]]"]
        out += obs
        # REP (2026-12-25, a manager who read it: "what is written because it can be"): nothing is thrown away, it is moved behind
        if scan.get("chain"):
            ref_part += ["### " + W["rpHChainTable"], W["rpChainGlance"], "[[chain table | recorded]]"]
        ref_part += ["### " + W["rpHObservations"], "[[health | quiet]]"]
        if not crit:                                     # no Results table: what a suggested profile's limits saw is said here
            ref_part.append("[[verdicts | observations]]")
        if two_in_one(scan) or (ref_chosen and len(scan["objects"]) >= 2):
            ref_part += ["### " + W["rpHNav"], "[[navigation%s]]" % ref]
        if scan["tracks"] > 0 or (scan["states"] and n == 1):   # the track, and the states along it
            ref_part.append("### " + W["rpHScenario"])
        if scan["tracks"] > 0:                           # two files: their tracks on one map (the numbers are At a glance's)
            ref_part.append("[[trajectory | table]]")    # its picture is at the top
        if scan["states"] and n == 1:                    # two files: where their states differ is Differences'
            ref_part.append("[[states | times]]")        # the means per mode are [[states]]'s, for who asks (2026-12-25)
        ref_part += ["### " + W["rpHAppendix"], "[[overview | table]]"]
    if notes:
        out += ["## " + W["rpHNotes"], "[[notes]]"]
    if not for_file:
        out += ["## " + W["rpHConclusion"], W["rdSummaryHint"]]
    # the paperwork, last: what was judged, by what, how to make it again, who signs
    h = "### " if ref_part else "## "
    paper: List[str] = []
    if crit:
        paper += [h + W["rpHCoverage"], "[[coverage]]"]
    if rid != "compare" and scan.get("checks"):   # TM0: what Verification had - the same verdict again outside the app (CI)
        paper += [h + W["rpHReproduce"], W["rpReproduce"], "```\nsignalviewer-cli check " + check_args(scan["files"]) + "\n```"]
    prof = choice.get("profile") or ""
    paper += [h + W["rpHMethod"]] + (["[[profile%s]]" % (" " + prof if prof else "")] if prof or scan.get("profile") else []) + ["[[method]]"]
    if ref_part:
        out += ["## " + W["rpHReference"]] + ref_part
    out += paper
    return "\n\n".join(out) + "\n"


def part_name(name: str) -> str:
    """A recording's name as `| of NAME` carries it: what would end the option or the part stands as "_"."""
    return re.sub(r"[\[\]|,\n\"]", "_", name).strip()


def _of_some(text: str, names: Sequence[str], drop: Sequence[str]) -> str:
    """A ready report of these recordings as ONE section of a longer one: no title, no prompt, its headings a level under and
    named after them (a heading's words are its anchor), each part read of them alone; `drop`: the sections said once for all."""
    of = ", ".join("of " + part_name(n) for n in names)
    who = names[0] if len(names) == 1 else "%s … %s" % (names[0], names[-1])
    out: List[str] = []
    skip = 0                                             # the level of the section left out
    for block in text.split("\n\n")[1:]:
        m = re.match(r"(#{2,5}) (.+)$", block)
        if m:
            level = len(m.group(1))
            if skip and level > skip:
                continue
            skip = level if m.group(2) in drop else 0
            if not skip:
                out.append("#%s %s · %s" % (m.group(1), m.group(2), who))
        elif not skip and not (block.startswith("*") and block.endswith("*")):        # (a kind's own question: the opening asks one for all)
            out.append(re.sub(r"\[\[([^\]|]+?)\s*(?:\|\s*([^\]]+))?\]\]", lambda q: "[[%s | %s%s]]" % (q[1], q[2].strip() + ", " if q[2] else "", of), block))
    return "\n\n".join(out).strip()


def _only(scan: Dict[str, Any], names: Sequence[str]) -> Dict[str, Any]:
    """What was found in these recordings alone."""
    own = lambda xs: [x for x in xs if x.get("file") in names]                                    # noqa: E731
    per = [(scan.get("each") or {}).get(n) or {} for n in names]
    objects = own(scan["objects"])
    return {**scan, "files": [f for f in scan["files"] if f["name"] in names], "pairs": own(scan["pairs"]), "objects": objects, "tracks": len(objects), "states": own(scan["states"]),
            "streams": own(scan.get("streams") or []), "chain": [n for n in scan.get("chain") or [] if n in names], "kinds": [list(names)], "base": None, "reference": None,
            "checks": sum(x.get("checks") or 0 for x in per), "site": any(x.get("site") for x in per), "tolerances": False, "profile": next((x["profile"] for x in per if x.get("profile")), None)}


def _apart_text(scan: Dict[str, Any], W: Dict[str, str], lang: str, choice: Dict[str, Any], notes: bool, for_file: bool) -> str:
    """Recordings that hold different things (a navigation log and a servo's bench): the opening says each in a line, then a
    section per recording - the same report it has alone. Nothing is compared but recordings of one kind, with each other."""
    names = [f["name"] for f in scan["files"]]
    out = ["# %s - %s" % (W["rpTitleAuto"], W["rpFilesMany"].format(n=len(names), first=names[0], last=names[-1]) if len(names) > 3 else ", ".join(names))]
    if not for_file:
        out.append(W["rpIntro"])
    out.append("[[bottomline]]")
    if choice.get("sweeps"):
        out += ["## " + W["rpHTuning"]] + sweep_lines(choice["sweeps"])
    once = [W[k] for k in ("rpHConclusion", "rpHNotes", "rpHMethod", "rpHReproduce", "rpHTuning")]
    mine = {k: v for k, v in choice.items() if k in ("profile", "top", "small")}
    for group in scan["kinds"]:
        for some in [group] if len(group) >= CAMPAIGN_FROM else [[n] for n in group]:
            who = some[0] if len(some) == 1 else W["rpFilesMany"].format(n=len(some), first=some[0], last=some[-1])
            out += ["## " + who, _of_some(ready_text("auto", _only(scan, some), lang, mine, False, True), some, once)]
        if len(group) == 2:
            out += ["## " + W["rpHCompare"] + ": " + ", ".join(group), "[[differences | %s]]" % ", ".join("of " + part_name(n) for n in group)]
    if notes:
        out += ["## " + W["rpHNotes"], "[[notes]]"]
    if not for_file:
        out += ["## " + W["rpHConclusion"], W["rdSummaryHint"]]
    if scan.get("checks"):
        out += ["## " + W["rpHReproduce"], W["rpReproduce"], "```\nsignalviewer-cli check " + check_args(scan["files"]) + "\n```"]
    return "\n\n".join(out + ["## " + W["rpHMethod"], "[[method]]"]) + "\n"


def _debrief_text(scan: Dict[str, Any], W: Dict[str, str], notes: bool, for_file: bool) -> str:
    """WA-13 (owner, 2026-12-24: "sometimes the debrief is to focus on whether there were faults and their causes"): the
    bottom line, the run in 3D, every gap with what came and went with it, the automatic checks - nothing else."""
    names = ", ".join(f["name"] for f in scan["files"])
    out = ["# %s - %s" % (W["rpTitleDebrief"], names), "*%s*" % W["rpQDebrief"], "[[bottomline]]"]
    if scan["tracks"]:
        out.append("[[trajectory | map]]")
    out += ["## " + W["rpHGaps"], "[[gaps]]", "## " + W["rpHObservations"], "[[health | quiet]]", "## " + W["rpHMoments"], "[[moments | run, quiet]]"]
    if notes:
        out += ["## " + W["rpHNotes"], "[[notes]]"]
    if not for_file:
        out += ["## " + W["rpHConclusion"], W["rdSummaryHint"]]
    return "\n\n".join(out + ["## " + W["rpHMethod"], "[[method]]"]) + "\n"


def _lab_text(scan: Dict[str, Any], W: Dict[str, str], for_file: bool) -> str:
    """Lecturer review 4 - a lab sheet: the question, an empty *Your answer*, the requirements judged on the student's
    own file and the response against its command."""
    out = ["# " + W["rpTitleLab"], "**%s** %s" % (W["rpLabQ"], W["rpLabQText"]), "## " + W["rpHLabAnswer"], W["rpLabAnswerText"],
           "## " + W["rpHReq"], "[[requirements]]"]
    if scan["pairs"]:
        out += ["## " + W["rpHTracking"], "[[tracking]]"]
    out += ["## " + W["rpHRecording"], "[[overview | table]]"]
    if not for_file:
        out += ["## " + W["rpHConclusion"], W["rdSummaryHint"]]
    return "\n\n".join(out) + "\n"


def _secs(x: float) -> str:
    return ("%.1f" % x).rstrip("0").rstrip(".") if abs(x) < 100 else "%.0f" % x


def _span_words(span: Sequence[float], W: Dict[str, str]) -> str:
    t0, t1 = float(span[0]), float(span[1])
    d = t1 - t0
    dur = W["rpFlightMins"].format(m=int(d // 60), s="%02d" % round(d % 60)) if d >= 120 else W["rpFlightSecs"].format(n=_secs(d))
    return W["rpFlightSpan"].format(t0=_secs(t0), t1=_secs(t1), d=dur)


def _who(f: Dict[str, Any], W: Dict[str, str]) -> str:
    m = f.get("members") or []
    what = W["rpFlightJoined"].format(name=f["name"], n=len(m), files=", ".join(m)) if len(m) > 1 else W["rpFlightOne"].format(name=f["name"])
    return what + (" · " + _span_words(f["span"], W) if f.get("span") else "")


def _flight_line(scan: Dict[str, Any], W: Dict[str, str], only: Sequence[str] = ()) -> str:
    """RG5: what the recording is - its name, its files when it was joined from several, its span - and where the
    chain was found, under the title (the reader knows what they read before the first answer)"""
    chain = list(only) or scan.get("chain") or []
    files = sorted(scan["files"], key=lambda f: chain.index(f["name"]) if f["name"] in chain else len(chain))
    lines = [_who(f, W) for f in files if not chain or f["name"] in chain]
    return "\n".join("*%s*" % x for x in lines[:6])


def _flights(scan: Dict[str, Any], choice: Dict[str, Any]) -> List[str]:
    """RG8: the flights the report checks - those chosen (the library's ticks), else every recording with the chain;
    the baseline first (the comparison reads each against it)"""
    chain = list(scan.get("chain") or [])
    want = [f for f in (choice.get("flights") or []) if f in chain]
    out = want or chain
    base = scan.get("base")
    return ([base] if base in out else []) + [f for f in out if f != base]


def _flight_body(scan: Dict[str, Any], W: Dict[str, str], of: str, h: str, sfx: str) -> List[str]:
    """one flight's sections in the owner's order; `of` the part's option for one flight of several, `h` the level of
    the stages' headings, `sfx` what makes them one flight's (a heading's anchor is its words)"""
    out = ["[[chain strip%s]]" % of] if h == "###" else []
    subs = h == "##"                  # a flight's own sections are ###: theirs would not fold
    if scan["states"] or scan["tracks"]:
        out.append("%s %s%s" % (h, W["rpHTrajectory"], sfx))
        if scan["tracks"]:
            out += (["%s# %s" % (h, W["rpHTrack"])] if subs else []) + ["[[trajectory | 3d%s]]" % of.replace(" |", ",")]
        if scan["states"]:
            out += (["%s# %s" % (h, W["rpHStates"])] if subs else []) + ["[[states%s]]" % of]
    # WA-13 (owner, 2026-12-24): the navigation when it went away, then its sensors; guidance and control - were the commands
    # closed; the 6-DOF model's own soundness LAST
    for s in ("navigation", "sensors", *CHAIN_STAGES[4:]):        # IN1: the mission only where a site file says what it was
        if s != "mission" or scan.get("site"):
            out += ["%s %s%s" % (h, W["gncStage_" + s], sfx), "[[chain %s%s]]" % (s, of)]
    out += ["%s %s%s" % (h, W["gncStage_sixdof"], sfx), "[[chain sixdof%s]]" % of]
    out += (["%s# %s" % (h, W["gncStage_model"])] if subs else []) + ["[[chain model%s]]" % of]
    out += ["%s %s%s" % (h, W["rpHChainTable"], sfx), "[[chain table%s]]" % of]
    return out


def _chain_text(scan: Dict[str, Any], W: Dict[str, str], notes: bool, for_file: bool, choice: Optional[Dict[str, Any]] = None) -> str:
    """RG5 (owner, 2026-12-16): *Flight end to end* - the title says what the recording is (its files, its span); the
    answer; then in the owner's order: the trajectory (the track, the states along it), the 6-DOF (its soundness and its
    properties), the sensors, the navigation, the guidance, the control and what follows them; the final table, how
    each stage was checked. Every `##` and `###` folds on the page (reportdoc._folded, Open all / Close all).
    RG8: several flights (the chosen ones) - each its own `##` section with its stages under it, then the comparison
    of the scenarios: the conditions, the results side by side, what changed most, the tracks together, the signals."""
    choice = choice or {}
    chain = scan.get("chain") or []
    flights = _flights(scan, choice)
    many = len(flights) > 1
    one = " | of %s" % flights[0] if len(flights) == 1 and len(chain) > 1 else ""      # one chosen of several
    title = W["rpTitleFlights"].format(n=len(flights)) + ": " + ", ".join(flights) if many else ", ".join(flights or chain)
    out = ["# %s%s" % (W["rpTitleChain"], " - " + title if title else "")]
    who = _flight_line(scan, W, flights)
    if who:
        out.append(who)
    out += ["[[answer]]"] + ([] if many else ["[[chain strip%s]]" % one]) + ["[[summary]]"]
    if not for_file:                  # what a person adds stands under what was found, never in place of it
        out.append(W["rpIntroChain"])
    if not many:
        out += _flight_body(scan, W, one, "##", "")
    else:
        for f in flights:
            out += ["## " + f] + _flight_body(scan, W, " | of " + f, "###", " · " + f)
        of_all = "".join(" | of " + f for f in flights).replace(" | of ", ", of ").lstrip(", ")
        out += ["## " + W["rpHScenarios"], "[[chain scenarios | %s]]" % of_all]
        if scan["tracks"]:
            out += ["### " + W["rpHTracksTogether"], "[[trajectory | map, %s]]" % of_all]
        out += ["### " + W["rpHSignalsDiffer"], "[[differences | base %s, %s]]" % (flights[0], of_all)]
    if len(flights) == 2:             # IN4: the model against reality with two recordings
        two = " | of %s, of %s" % (flights[0], flights[1])
        out += ["## " + W["rpChainFidelity"], "[[chain fidelity%s]]" % two, "## " + W["rpChainIdentify"], "[[chain identify%s]]" % two]
    out += ["## " + W["rpChainChecked"], "[[chain method%s]]" % ("" if many else one)]
    if not for_file:                  # marked in the app; the command line has no session to mark them in
        out += ["## " + W["rpHMarked"], W["rpMarkedHint"], "[[findings]]"]
    if notes:
        out += ["## " + W["rpHNotes"], "[[notes]]"]
    if not for_file:
        out += ["## " + W["rpHConclusion"], W["rdSummaryHint"]]
    return "\n\n".join(out) + "\n"


def _template_text(rid: str, scan: Dict[str, Any], W: Dict[str, str], choice: Dict[str, Any], notes: bool,
                   for_file: bool) -> str:
    """RT1: Sweeps' answer for each open table, alone or with everything the recordings have. Every part is generic -
    a template kept from it works with the next flight too."""
    ref = " | ref " + choice["reference"] if choice.get("reference") and choice["reference"] != scan.get("reference") else ""
    base = _diff_options(scan, choice)
    sweeps = list(choice.get("sweeps") or ([choice["sweep"]] if choice.get("sweep") else []))
    combined = rid == "combined"
    out = ["# " + W["rpTitleCombined" if combined else "rpTitleSweeps"]]
    if not for_file:
        out.append(W["rpIntroCombined" if combined else "rpIntroSweeps"])
    out.append("[[answer]]")
    if combined:
        out.append("[[summary]]")
    out += ["## " + W["rpHTuning" if combined else "rpHSweeps"]] + _sweep_answers(sweeps)
    if combined:
        out += ["## " + W["rpHRecording"], "[[overview]]"]
        if scan.get("checks"):
            out += ["## " + W["rpHReq"], "[[requirements]]"]
        out += ["## " + W["rpHHealth"], "[[health]]", "## " + W["rpHScenario"]]
        if scan["states"]:
            out.append("[[states]]")
        if scan["tracks"]:
            out.append("[[trajectory]]")
        out += ["### " + W["rpHMoments"], "[[moments]]"]
        if scan["pairs"]:
            out += ["## " + W["rpHTracking"], "[[tracking]]"]
        if len(scan["objects"]) >= 2:
            out += ["## " + W["rpHNav"], "[[navigation%s]]" % ref]
        if scan.get("chain"):
            out += ["## " + W["rpTitleChain"], "[[chain]]"]
        if scan.get("streams"):
            out += ["## " + W["rpHMessages"], "[[messages]]"]
        if len(scan["files"]) >= 2:
            out += ["## " + W["rpHCompare"], "[[differences%s]]" % base]
    if notes:
        out += ["## " + W["rpHNotes"], "[[notes]]"]
    if combined and scan.get("checks"):
        out += ["## " + W["rpHReproduce"], W["rpReproduce"], "```\nsignalviewer-cli check " + check_args(scan["files"]) + "\n```"]
    if not for_file:
        out += ["## " + W["rpHConclusion"], W["rdSummaryHint"]]
    return "\n\n".join(out) + "\n"


def auto_text(scan: Dict[str, Any], lang: str = "en", kind: str = "auto", for_file: bool = False,
              sweeps: Sequence[str] = (), profile: str = "", against: str = "") -> str:
    """The command line's `report --auto`: the automatic report (`kind` "runs": the several-runs one) - ready_text."""
    return ready_text(kind, scan, lang, {"sweeps": list(sweeps), "profile": profile, "against": against}, for_file=for_file)


def _code_ranges(text: str) -> List[Tuple[int, int]]:
    return [(m.start(), m.end()) for m in re.finditer(r"^(```|~~~)[^\n]*\n[\s\S]*?(^\1[^\n]*$|\Z)|`[^`\n]+`", text, re.M)]


def _signal_ids(store, rids: Sequence[str], name: str) -> List[str]:
    """A signal by its name as people write it: exact, else without its unit, else in any case - from every file that
    has it; `{file:name}` one file's."""
    from svcore.naming import without_unit
    pool = list(rids)
    m = re.fullmatch(r"\{([^:}]+):([^}]+)\}", name)
    if m:
        pool = [r for r in rids if store.get(r).name == m.group(1).strip() or r == m.group(1).strip()]
        name = m.group(2).strip()
    name = name.strip("{}").strip()
    for key in (lambda s: s, without_unit, lambda s: without_unit(s).casefold()):
        hits = [f"{r}/{n}" for r in pool for n in store.get(r).run.signals if key(n) == key(name)]
        if hits:
            return hits
    return []


def _plot_item(store, rids: Sequence[str], body: str, opts: Sequence[str], lang: str, raw: str) -> Dict[str, Any]:
    xy = bool(re.match(r"xy\s", body, re.I))                # `plot xy X, Y`: an X-Y, as the app's (reportDoc.ts plotRefItem)
    if xy:
        body = body[3:].strip()
    ids: List[str] = []
    for name in [x.strip() for x in body.split(",") if x.strip()]:
        hits = _signal_ids(store, rids, name)
        if not hits:
            return {"kind": "error", "error": NO_SIGNAL.get(lang, NO_SIGNAL["en"]).format(name=name), "src": raw}
        ids += [h for h in hits if h not in ids]
    rng = None
    tbl = "none"
    for o in opts:
        w = re.fullmatch(r"(-?[\d.]+)\s*(?:\.\.|–|-|to)\s*(-?[\d.]+)\s*s?", o)
        a = re.fullmatch(r"around\s+(-?[\d.]+)\s*s?", o)
        if w and float(w.group(2)) > float(w.group(1)):
            rng = [float(w.group(1)), float(w.group(2))]
        elif a:
            rng = [float(a.group(1)) - 10, float(a.group(1)) + 10]
        elif o in ("table", "table only"):
            tbl = "only"
        elif o not in ("all", "no table", "notable"):
            return {"kind": "error", "error": "%s?" % o, "src": raw}
    if xy and len(ids) < 2:
        return {"kind": "error", "error": "plot xy X, Y: %s?" % body, "src": raw}
    xs, ids = (ids[0], ids[1:]) if xy else (None, ids)
    many = len({i.split("/", 1)[0] for i in ids}) > 1
    lines = [{"id": i, "label": ("%s: %s" % (store.get(i.split("/", 1)[0]).name, i.split("/", 1)[1])) if many else i.split("/", 1)[1],
              "color": PALETTE[k % len(PALETTE)], "width": 1.5, "scale": 1, "offset": 0, "state": bool(store.labels(i)), "tOffset": 0}
             for k, i in enumerate(ids)]
    color_by_recording(lines, lambda sid: recording_of(store, sid), styles=not xs)     # MR2: as the app colours them
    title = ", ".join(dict.fromkeys(i.split("/", 1)[1] for i in ids))
    plot: Dict[str, Any] = {"title": title, "caption": "", "mode": "xy" if xs else "time", "range": rng, "signals": lines}
    if xs:
        plot.update(xSignal=xs, xLabel=xs.split("/", 1)[1])
    return {"kind": "plots", "plots": [plot], "table": tbl, "tab": "", "src": raw}


_FMT = re.compile(r"\s:\s*([<>^=]?[+\- ]?#?0?\d*[,_]?(?:\.\d+)?[bcdeEfFgGnosxX%]?)\s*$")


def _value_item(store, rids: Sequence[str], raw: str, vars_: List[str]) -> Dict[str, Any]:
    """{{ max(Roll) }} -> the server's value item: signal names (the longest first; a name in braces as written)
    become v0, v1... with their ids. A name in several files is read from the first that has it."""
    from svcore.naming import without_unit
    body, fmt_, assign = raw.strip(), "", None
    f = _FMT.search(body)
    if f and f.group(1) and not re.search(r"[{}]", f.group(1)):
        fmt_, body = f.group(1), body[:f.start()].strip()
    a = re.fullmatch(r"([A-Za-z_\u0590-\u05FF][\w\u0590-\u05FF]*)\s*=(?!=)\s*([\s\S]+)", body)
    if a:
        assign, body = a.group(1), a.group(2)
    names: Dict[str, str] = {}                              # how it may be written -> its id (the first file wins)
    for r in rids:
        for n in store.get(r).run.signals:
            for w in (n, without_unit(n)):
                names.setdefault(w, f"{r}/{n}")
    sources: List[str] = []
    shown: Dict[str, str] = {}

    def var(sid: str) -> str:
        if sid not in sources:
            sources.append(sid)
            shown["v%d" % sources.index(sid)] = sid.split("/", 1)[1]
        return "v%d" % sources.index(sid)

    strings: List[str] = []

    def keep(m: "re.Match[str]") -> str:                   # a quoted name (a condition's) is not a signal
        strings.append(m.group(0))
        return "\ue000%d\ue000" % (len(strings) - 1)

    def braced(m: "re.Match[str]") -> str:
        w = m.group(1).strip()
        if w in names:
            return var(names[w])
        # {file.csv:Roll} - one file's signal, as the app writes it when several files have the name (and [[plot]] reads it)
        hits = _signal_ids(store, rids, m.group(0)) if ":" in w else []
        return var(hits[0]) if hits else m.group(0)

    expr = re.sub(r'"[^"]*"|\'[^\']*\'', keep, body)
    expr = re.sub(r"\{([^{}]+)\}", braced, expr)
    for w in sorted(names, key=len, reverse=True):
        if w in expr:
            sid = names[w]
            expr = re.sub(r"(?<![\w.\]\ue001])%s(?![\w.\[(])" % re.escape(w), lambda _m: "\ue001" + var(sid), expr)
    expr = expr.replace("\ue001", "")
    expr = re.sub("\ue000(\\d+)\ue000", lambda m: strings[int(m.group(1))], expr)
    item: Dict[str, Any] = {"kind": "value", "expr": expr, "sources": sources, "conds": {}, "names": shown, "fmt": fmt_, "src": raw}
    if assign:
        item["assign"] = assign
        vars_.append(assign)
    return item


def prepare(store, text: str, rids: Sequence[str], lang: str = "en", sweeps: Sequence[str] = ()) -> Tuple[str, List[Dict[str, Any]], List[str]]:
    """The text with every [[...]] / {{...}} replaced by a marker, what each stands for, and what could not be
    filled (said in place in the report too)."""
    text = re.sub(r"^[ \t]*<!--[\s\S]*?-->[ \t]*(\n|$)|<!--[\s\S]*?-->", "", text, flags=re.M)
    prompts = {WORDS[l][k] for l in WORDS for k in ("rpIntro", "rdSummaryHint")}
    text = "\n".join(ln for ln in text.split("\n") if ln.strip() not in prompts)
    code = _code_ranges(text)
    items: List[Dict[str, Any]] = []
    problems: List[str] = []
    vars_: List[str] = []
    server = [p for p in PARTS if p != "sweep"]

    def one(m: "re.Match[str]") -> str:
        if any(a <= m.start() < b for a, b in code):
            return m.group(0)
        k = len(items)
        if m.group(1) is not None:
            raw = m.group(1)
            target, _, rest = raw.partition("|")
            name = target.strip()
            head = name.split()[0].lower() if name.split() else ""
            opts = [x.strip() for x in rest.split(",") if x.strip()]
            if head == "sweep" and sweeps:               # AR 4: a results table given on the command line - read with no question
                arg = name[len(head):].strip()
                bits = arg.split()
                if bits and bits[-1].lower() == "auto":
                    want = " ".join(bits[:-1]).strip().lower()
                    pick = [s for s in sweeps if want in (os.path.basename(s).lower(), os.path.splitext(os.path.basename(s))[0].lower())] if want else list(sweeps[:1])
                    if pick:
                        items.append({"kind": "part", "part": "sweep", "arg": "auto", "opts": opts, "runs": [], "sweep": {"file": pick[0]}, "src": raw})
                    else:
                        items.append({"kind": "error", "error": NO_TABLE.get(lang, NO_TABLE["en"]).format(name=want), "src": raw})
                else:
                    items.append({"kind": "error", "error": ONLY_APP.get(lang, ONLY_APP["en"]).format(ref=raw.strip()), "src": raw})
            elif head in server:
                items.append({"kind": "part", "part": head, "arg": name[len(head):].strip(), "opts": opts, "runs": list(rids), "src": raw})
            elif head == "plot" and len(name) > 5:
                items.append(_plot_item(store, rids, name[5:].strip(), [o.lower() for o in opts], lang, raw))
            else:
                items.append({"kind": "error", "error": ONLY_APP.get(lang, ONLY_APP["en"]).format(ref=raw.strip()), "src": raw})
        else:
            items.append(_value_item(store, rids, m.group(2), vars_))
        if items[k].get("error"):
            problems.append("%s: %s" % (m.group(0)[:60], items[k]["error"]))
        return _MARK % k

    out = re.sub(r"\[\[((?:[^\]\n]|\](?!\](?!\])))+)\]\]|\{\{(?!\{)([\s\S]+?)\}\}", one, text)
    return out, items, problems


def make(store, rids: Sequence[str], out: str, fmt: Optional[str] = None, lang: str = "en", theme: str = "light",
         title: Optional[str] = None, doc: Optional[str] = None, kind: str = "auto", deck: str = "short",
         sweeps: Sequence[str] = (), profile: str = "", against: str = "") -> Dict[str, Any]:
    """One report of the open runs `rids` written to `out`: the automatic report (`kind` "auto" / "runs"), or the
    text `doc` (Markdown); as a presentation (`fmt` deck / pptx, RP 8) its `deck` reading - short or lecture.
    `profile` (TM4): the vehicle profile to judge against; `against` (TM5): a baseline results file. Returns {report, format, parts, plots, problems}."""
    from app import reportdoc
    from app.reportparts import scan
    fmt = fmt or {v: k for k, v in FORMATS.items()}.get(os.path.splitext(out)[1].lower(), "html")
    if fmt not in FORMATS and fmt != "deck":
        raise ValueError("The report is .html, .pdf, .docx, .pptx (a presentation; --format deck: one HTML page of slides) or .md (Markdown).")
    names = [os.path.splitext(os.path.basename(s))[0] for s in sweeps]
    from app.verdict_rows import profile_in
    against = os.path.abspath(against) if against else ""
    text = doc if doc is not None else auto_text(scan(store, rids), lang, kind, for_file=True, sweeps=names, profile=profile,
                                                 against=against)
    if profile and not profile_in(text):                 # a written report judged with the profile asked for
        text = text.rstrip() + "\n\n[[profile %s]]\n" % profile
    if against and "[[regression" not in text:
        text = text.rstrip() + "\n\n[[regression %s]]\n" % against
    body, items, problems = prepare(store, text, rids, lang, sweeps)
    m = re.search(r"^#\s+(.+)$", text, re.M)
    req: Dict[str, Any] = {"path": out, "format": fmt, "title": title or (m.group(1).strip() if m else ""), "lang": lang, "theme": theme,
           "text": body if not title or not m else body.replace(m.group(0), "# " + title, 1), "items": items, "notes": [], "assets": {}, "deck": deck}
    os.makedirs(os.path.dirname(os.path.abspath(out)) or ".", exist_ok=True)
    from app import verdict_rows
    from app.reportparts_verdicts import OPENING, REPRODUCE
    cmd = ""
    if rids:                     # TM1 (spec ★ A11): how to make it again - the same command in the report and results.json
        files = [{"name": os.path.basename(store.get(r).run.file_path or store.get(r).name)} for r in rids]
        prof = profile_in(text)
        base = verdict_rows.against_in(text)
        cmd = "signalviewer-cli report %s %s%s%s --out %s" % (
            "--runs" if kind == "runs" else "--auto" if doc is None else "--doc <report.md>", check_args(files),
            " --profile %s" % prof if prof else "", " --against %s" % os.path.basename(base) if base else "", os.path.basename(out))
    token, shown = REPRODUCE.set(cmd), OPENING.set([])
    try:
        page = reportdoc.build_doc(store, req, fmt, out)
        opening = list(OPENING.get() or [])
    finally:
        REPRODUCE.reset(token)
        OPENING.reset(shown)
    if page is not None:
        with open(out, "w", encoding="utf-8") as fh:
            fh.write(page)
    made = {"report": out, "format": fmt, "parts": sum(1 for it in items if it.get("kind") == "part"),
            "plots": sum(len(it.get("plots") or []) for it in items if it.get("kind") == "plots"), "problems": problems}
    if rids:                     # TM1 (spec ★ A11): the verdicts beside the report - what it depends on, how to make it again
        made["results"] = verdict_rows.write_beside(store, rids, out, lang, cmd, prof,
                                                    base if not base or os.path.isabs(base) else os.path.abspath(base), opening)
    return made
