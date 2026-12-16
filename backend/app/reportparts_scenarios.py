"""RG8 (owner, 2026-12-16): several flights (scenarios) of one kind compared - `[[chain scenarios]]`.

What differs in the conditions (each recording's parameters file, the values that differ), the results side by side
(each stage's verdict per flight), and what changed most (every measure the chain takes of an element the flights
share, by how far apart the flights are). The tracks together and the signals that differ most are the ready report's
`[[trajectory]]` and `[[differences]]` beside it. The numbers are the chain's own (`_measures`, the same `doc_chain`
the flights' sections read - computed once per document).
"""
import math
from typing import Any, Dict, List, Optional, Tuple

from app.reportparts_base import Part, _name, table
from app.reportparts_chain import _FLOOR, _measures, _v, F, STAGE, STATUS, doc_chain, element_name
from svcore import chain as ch

W = {"en": {"one": "*The comparison of the scenarios needs two flights or more with the chain.*",
            "cond_h": "What differs in the conditions", "cond_none": "The parameters files of the flights agree in every value ({n} compared).",
            "cond_no": "No parameters file beside the flights ({files}) - what differs in their conditions is only in their names.",
            "cond_lead": "From each flight's parameters file: the {n} values that differ (of {of}); a value missing in a flight is —.",
            "param": "Parameter", "res_h": "The results side by side", "stage": "Stage",
            "res_lead": "Each stage's verdict in each flight (the worst element in it; the count of elements off or limited).",
            "most_h": "What changed most", "measure": "Measure", "spread": "Apart",
            "most_lead": "Every measure the chain takes of an element the flights share, the ones farthest apart first ({n} of {of} differ; the rest agree within their tolerance).",
            "most_none": "The flights agree in every measure they share ({of}).", "hl": "{stage} · {el} - {m}: {vals}"},
     "he": {"one": "*השוואת התרחישים דורשת שתי טיסות או יותר עם השרשרת.*",
            "cond_h": "מה שונה בתנאים", "cond_none": "קבצי הפרמטרים של הטיסות מסכימים בכל ערך ({n} הושוו).",
            "cond_no": "אין קובץ פרמטרים לצד הטיסות ({files}) - מה ששונה בתנאים שלהן הוא רק בשמות שלהן.",
            "cond_lead": "מקובץ הפרמטרים של כל טיסה: {n} הערכים השונים (מתוך {of}); ערך שחסר בטיסה הוא —.",
            "param": "פרמטר", "res_h": "התוצאות זו לצד זו", "stage": "שלב",
            "res_lead": "פסק הדין של כל שלב בכל טיסה (הרכיב הגרוע בו; מספר הרכיבים שחורגים או מוגבלים).",
            "most_h": "מה השתנה הכי הרבה", "measure": "מדד", "spread": "הפער",
            "most_lead": "כל מדד שהשרשרת מודדת ברכיב שיש לכל הטיסות, הרחוקים ביותר תחילה ({n} מתוך {of} שונים; השאר מסכימים בתוך הסבולת).",
            "most_none": "הטיסות מסכימות בכל מדד משותף ({of}).", "hl": "{stage} · {el} - {m}: {vals}"}}
TOL = 10.0          # % apart (of the larger) before two flights' measures are said to differ - as [[chain fidelity]]'s


def _heading(p: Part, text: str):
    lv = p.level + 1
    p.say(("#" * lv + " " + text) if lv <= 6 else "**%s**" % text)


def _same(a: Any, b: Any) -> bool:
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        big = max(abs(float(a)), abs(float(b)))
        return big == 0 or abs(float(a) - float(b)) <= 1e-9 * big
    return a == b


def _cell(x: Any) -> str:
    if x is None:
        return "—"
    if isinstance(x, (int, float)) and not isinstance(x, bool):
        return _v(float(x))
    return str(x)[:40]


def conditions(p: Part, rs: List[Dict], names: List[str], V: Dict[str, str]):
    """the parameters files' values that differ between the flights"""
    _heading(p, V["cond_h"])
    models: List[Optional[Dict[str, Any]]] = []
    for r in rs:
        mf = r["plan"].get("modelFile")
        try:
            models.append(ch.model_from_file(mf) if mf else None)
        except (OSError, ValueError):
            models.append(None)
    if not any(models):
        p.say(V["cond_no"].format(files=", ".join(names)))
        return
    keys = sorted({k for m in models if m for k in m})
    rows: List[Tuple[float, List[str]]] = []
    for k in keys:
        vals = [(m or {}).get(k) for m in models]
        if all(_same(vals[0], v) for v in vals[1:]):
            continue
        nums = [float(v) for v in vals if isinstance(v, (int, float)) and not isinstance(v, bool)]
        spread = (max(nums) - min(nums)) / max(max(abs(x) for x in nums), 1e-12) if len(nums) >= 2 else 1.0
        rows.append((spread if math.isfinite(spread) else 1.0, [k] + [_cell(v) for v in vals]))
    if not rows:
        p.say(V["cond_none"].format(n=len(keys)))
        return
    rows.sort(key=lambda x: -x[0])
    p.say(V["cond_lead"].format(n=len(rows), of=len(keys)))
    p.say(table([V["param"]] + names, [x[1] for x in rows[:40]]))


def results(p: Part, rs: List[Dict], names: List[str], V: Dict[str, str], L: str):
    """each stage's verdict per flight"""
    _heading(p, V["res_h"])
    p.say(V["res_lead"])
    rows = []
    for s in ch.STAGES:
        if not any(s in r["stages"] for r in rs):
            continue
        cells = []
        for r in rs:
            st = r["stages"].get(s)
            if not st:
                cells.append("—")
                continue
            bad = sum(1 for e in st["elements"] if e["status"] in ("error", "limit", "doubt"))
            cells.append(STATUS[L].get(st["status"], st["status"]) + (" (%d)" % bad if bad else ""))
        rows.append([STAGE[L][s]] + cells)
    p.say(table([V["stage"]] + names, rows))


def changed(p: Part, rs: List[Dict], names: List[str], V: Dict[str, str], L: str, top: int):
    """the measures the flights share, farthest apart first"""
    _heading(p, V["most_h"])
    ms = [_measures(p.store, r) for r in rs]
    shared = [k for k in ms[0] if all(k in m for m in ms[1:])]
    rows: List[Tuple[float, List[str], Tuple[str, str], str]] = []
    total = 0
    for key in shared:
        for m in ms[0][key]:
            vals = [x[key].get(m) for x in ms]
            if any(v is None for v in vals):
                continue
            nums = [float(v) for v in vals if v is not None]
            total += 1
            big = max(abs(v) for v in nums)
            diff = max(nums) - min(nums)
            floor = _FLOOR.get(m, 0.0)
            if m == "bias":                              # a bias inside the sensor's own noise is not a bias
                floor = max([floor] + [x[key]["noise"] for x in ms if "noise" in x[key]])
            if diff <= floor or big <= 0 or diff / big * 100.0 <= TOL:
                continue
            rows.append((diff / big, [STAGE[L][key[0]], element_name(key[1], L), F[L]["measure"].get(m, m)] + [_v(v) for v in nums], key, m))
    if not rows:
        p.say(V["most_none"].format(of=total))
        return
    rows.sort(key=lambda x: -x[0])
    p.say(V["most_lead"].format(n=len(rows), of=total))
    p.say(table([V["stage"], "", V["measure"]] + names, [x[1] for x in rows[:top]]))
    for x in rows[:3]:
        p.hl("info", 3 + 3 * min(1.0, x[0]), V["hl"].format(stage=x[1][0], el=x[1][1], m=x[1][2], vals=" / ".join(x[1][3:])))


def scenarios(p: Part, files: List[str], L: str, o: Dict):
    V = W[L]
    if len(files) < 2:
        p.say(V["one"])
        return
    rs = [doc_chain(p, f, L) for f in files]
    names = [_name(p.store, f) for f in files]
    conditions(p, rs, names, V)
    results(p, rs, names, V, L)
    changed(p, rs, names, V, L, int(o.get("top", 15)))
