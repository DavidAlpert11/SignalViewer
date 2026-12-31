"""The answer of *Why are they different?* (svcore/which_input.py) in words, English and Hebrew. Never "certain"."""
from __future__ import annotations

import math
import re
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

# the numbers of the rule that the words say too
HALF = 0.5                     # "X did it": both its effects at least this part of the gap
ONLY = 0.2                     # "only together": what it made by itself is known to be under this part of the difference
ADDS = 0.35                    # "by itself": its two effects are known to be no further apart than this
OLD_GATE = 9.5                 # an answer kept by an older version says no gate: the gap had to be this many scatters between seeds
AGAINST = 0.1                  # an input that works the other way by so much is said, with how far it is known
SPREADS = 3                    # what is left over is a finding only beyond so many of its scatters
SEEDS = 3                      # A's own and two more, for a program that is random

# ------------------------------------------------------------------ in words

WORDS = {
    "en": {
        "title": "Why are they different?", "whose": "A = run {a}, B = run {b}", "scenario": "scenario {x}", "seed": "seed {x}",
        "stale": "The program, the command or the values changed since this answer: ask again.", "chance": "chance", "and": "and", "one": "{x} did it: {p}% of the difference", "chance_one": "Chance did it: {p}% of the difference comes from the random seed",
        "part": "The largest part is {x}: {p}% of the difference", "several": "{list} did it", "together": "{list} did it together",
        "none": "No single input explains the difference", "several_at_once": "No input alone made or undid it: it takes several at once.", "share": "{x}: {p}%", "or": "or", "oneside": "{x}: {p}% of the difference, but only one side could be tried",
        "only_with": "{x} matters, but only together with others", "only_withs": "{list} matter, but only together",
        "with": "{x} matters, together with others", "withs": "{list} matter together", "both_with": "{x} matters, by itself and together with others", "both_withs": "{list} matter, together and also each by itself",
        "itself": "{x}: {p}% by itself", "also_itself": "{x}: also by itself, {p}% when only it changes in A", "either_one": "{x} is enough by itself. Others make the difference without it too: which ones is not known",
        "maybe_itself": "{x}: about {p}%, but it is known only to ±{n}%",
        "cannot_": "Cannot tell: {why}", "tried_none": "{list} could not be tried", "tried_half": "{list} could be tried from one side only",
        "tried_both": "{none} could not be tried, and {half} from one side only", "why_few": "too few of the runs gave a result", "why_crowd": "too many inputs stand out from the scatter",
        "partly": "{list} matter. How much they depend on each other is not known",
        "partly_others": "{list} matter. How much they depend on each other, and whether others matter too, is not known", "made_but": "{x} made {p}% of the difference, but {why}",
        "from_a": "{x}: {p}% when only it changes in A", "from_b": "{x}: {p}% when only it is put back in B",
        "not_tried_against": "{x} was not tried - both its mixtures gave no result - and may work the other way, by about {p}%", "known_share": "What is known: {list}", "one_side_cell": "one side only",
        "apart_more": "Ask about two runs that differ more.", "rest_lost1": "1 mixture gave no result", "rest_untried": "Not explained by what could be tried: {p}%", "either": "{list}: either one is enough",
        "cancel": "{x} ({ex}) and {y} ({ey}) nearly cancel; the difference is what is left", "sides": "{x}: {a}% when only it changes in A, {b}% when only it is put back in B",
        "against": "{x} works the other way: {p}%", "against_known": "{x} works the other way: {p}% (known to ±{n}%)",
        "against_maybe": "{x} seems to work the other way: {p}%, but it is known only to ±{n}%",
        "hidden": "Within the scatter: {n} inputs that were run once. An effect of up to about {p}% of the difference, either way, could be hidden in any of them.",
        "hidden1": "Within the scatter: {x}, which was run once. An effect of up to about {p}% of the difference, either way, could be hidden in it.", "together_cell": "only together", "rest": "Not explained by one input alone: {p}%",
        "rest_noise": "Not explained: {p}% - within the scatter between seeds (about ±{n}%), so not a finding",
        "only": "Only {x} differs: {va} in A, {vb} in B", "only_line": "Nothing else the study sends was different.",
        "only_checked": "Checked by running: A and B gave again what was recorded.", "only_unchecked": "Not checked by running.",
        "only_chance": "Only the random seed differs: it is chance",
        "alike": "No input differs between the two runs", "alike_line": "Something outside the inputs made the difference: the program, a file, the machine.",
        "same": "Run again, A and B gave the same {output}", "same_line": "The difference did not come back: something outside the inputs made it.",
        "changed": "Run {side} did not give the same result again: something outside the inputs changed",
        "changed_line": "{output} was {was}, now {now} (more than {tol} apart). No search was made.",
        "cannot": "Cannot tell: the difference is too small beside the scatter between seeds",
        "cannot_line": "The gap is {r}× the scatter between seeds; under {m}× no name is given.", "off": "On {n} seeds an effect is still known only to ±{p}% of the difference: too little to name an input.", "lost": "The runs that check an input gave a result on fewer than {n} seeds.", "loose": "within the scatter",
        "chance_too": "The two runs also had different seeds: in this pair that moved {output} by {p}% of the difference.",
        "wild": "Single runs land too far off from seed to seed to name an input.", "cannot_runs": "About {n} runs would be needed to tell.",
        "few": "Fewer than {n} seeds gave a result for both A and B.", "crowd": "{n} inputs stand out from the scatter: more than can be checked.",
        "no_repeat": "The program does not repeat itself", "no_repeat_line": "The inputs that would be named were run again and gave something else: no name is given.",
        "files": "files the program reads are not checked",
        "failed": "Run {side} did not run again", "stopped": "Stopped before the answer",
        "ran": "{n} runs", "ran1": "1 run", "scatter": "Scatter between seeds: {s} (the difference: {g})", "exact": "The same values gave the same result: no scatter between seeds was looked for.",
        "gap": "{output}: {a} in A, {b} in B", "one_side": "{x}: one of its two mixtures gave no result, so it is judged from one side", "not_tried": "Not tried: {x} - both its mixtures gave no result",
        "rest_lost": "{n} mixtures gave no result", "record_problem": "The two runs could not be recorded: {why}",
        "proof_a_with_b": "A with only {x} changed", "proof_b_with_a": "B with {x} put back",
    },
    "he": {
        "title": "למה הן שונות?", "whose": "A = ריצה {a}, ‏B = ריצה {b}", "scenario": "תרחיש {x}", "seed": "זרע {x}",
        "stale": "התוכנה, הפקודה או הערכים השתנו מאז התשובה הזו: כדאי לשאול שוב.", "chance": "מקריות", "and": "ו-", "one": "{x} גרם לזה: {p}% מההבדל", "chance_one": "המקריות גרמה לזה: {p}% מההבדל בא מהזרע האקראי",
        "part": "החלק הגדול הוא {x}: {p}% מההבדל", "several": "{list} גרמו לזה", "together": "{list} גרמו לזה יחד",
        "none": "אף קלט לבדו לא מסביר את ההבדל", "several_at_once": "אף קלט לבדו לא יצר ולא ביטל אותו: צריך כמה יחד.", "share": "{x}: {p}%", "or": "או", "oneside": "{x}: {p}% מההבדל, אבל רק צד אחד נוסה",
        "only_with": "{x} משפיע, אבל רק יחד עם אחרים", "only_withs": "{list} משפיעים, אבל רק יחד",
        "with": "{x} משפיע, יחד עם אחרים", "withs": "{list} משפיעים יחד", "both_with": "{x} משפיע, גם לבדו וגם יחד עם אחרים", "both_withs": "{list} משפיעים, יחד וגם כל אחד לבדו",
        "itself": "{x}: {p}% לבדו", "also_itself": "{x}: גם לבדו, {p}% כשרק הוא משתנה ב-A", "either_one": "{x} מספיק לבדו. ההבדל נוצר גם בלעדיו, ולא ידוע ממי",
        "maybe_itself": "{x}: בערך {p}%, אבל זה ידוע רק עד ±{n}%",
        "cannot_": "אי אפשר לדעת: {why}", "tried_none": "לא ניתן היה לנסות את {list}", "tried_half": "ניתן היה לנסות רק מצד אחד את {list}",
        "tried_both": "לא ניתן היה לנסות את {none}, ורק מצד אחד את {half}", "why_few": "מעט מדי ריצות נתנו תוצאה", "why_crowd": "יותר מדי קלטים בולטים מעל הפיזור",
        "partly": "{list} משפיעים. לא ידוע כמה הם תלויים זה בזה",
        "partly_others": "{list} משפיעים. לא ידוע כמה הם תלויים זה בזה, וגם לא אם אחרים משפיעים", "made_but": "{x} עשה {p}% מההבדל, אבל {why}",
        "from_a": "{x}: {p}% כשרק הוא משתנה ב-A", "from_b": "{x}: {p}% כשרק הוא מוחזר ב-B",
        "not_tried_against": "{x} לא נוסה - שתי התערובות שלו לא נתנו תוצאה - ואולי הוא פועל בכיוון ההפוך, בערך {p}%", "known_share": "מה שידוע: {list}", "one_side_cell": "רק צד אחד",
        "apart_more": "כדאי לשאול על שתי ריצות ששונות יותר זו מזו.", "rest_lost1": "תערובת אחת לא נתנה תוצאה", "rest_untried": "לא מוסבר על ידי מה שניתן היה לנסות: {p}%", "either": "{list}: כל אחד מהם מספיק",
        "cancel": "{x} ({ex}) ו-{y} ({ey}) כמעט מבטלים זה את זה; ההבדל הוא מה שנשאר", "sides": "{x}: {a}% כשרק הוא משתנה ב-A, ‏{b}% כשרק הוא מוחזר ב-B",
        "against": "{x} פועל בכיוון ההפוך: {p}%", "against_known": "{x} פועל בכיוון ההפוך: {p}% (ידוע עד ±{n}%)",
        "against_maybe": "נראה ש-{x} פועל בכיוון ההפוך: {p}%, אבל זה ידוע רק עד ±{n}%",
        "hidden": "בתוך הפיזור: {n} קלטים שרצו פעם אחת. בכל אחד מהם יכולה להסתתר השפעה של עד בערך {p}% מההבדל, לכל כיוון.",
        "hidden1": "בתוך הפיזור: {x}, שרץ פעם אחת. יכולה להסתתר בו השפעה של עד בערך {p}% מההבדל, לכל כיוון.", "together_cell": "רק יחד", "rest": "לא מוסבר על ידי קלט אחד לבדו: {p}%",
        "rest_noise": "לא מוסבר: {p}% - בתוך הפיזור בין הזרעים (בערך ±{n}%), ולכן זה לא ממצא",
        "only": "רק {x} שונה: {va} ב-A ו-{vb} ב-B", "only_line": "שום דבר אחר שהמחקר שולח לא היה שונה.",
        "only_checked": "נבדק בהרצה: A ו-B נתנו שוב את מה שנרשם.", "only_unchecked": "לא נבדק בהרצה.",
        "only_chance": "רק הזרע האקראי שונה: זו מקריות",
        "alike": "אף קלט לא שונה בין שתי הריצות", "alike_line": "משהו מחוץ לקלטים יצר את ההבדל: התוכנה, קובץ, המחשב.",
        "same": "בהרצה חוזרת A ו-B נתנו את אותו {output}", "same_line": "ההבדל לא חזר: משהו מחוץ לקלטים יצר אותו.",
        "changed": "ריצה {side} לא חזרה על עצמה: משהו מחוץ לקלטים השתנה",
        "changed_line": "{output} היה {was}, ועכשיו {now} (הפרש של יותר מ-{tol}). לא נעשה חיפוש.",
        "cannot": "אי אפשר לדעת: ההבדל קטן מדי לעומת הפיזור בין הזרעים",
        "cannot_line": "ההפרש הוא פי {r} מהפיזור בין הזרעים; מתחת לפי {m} לא ניתן שם.", "off": "אחרי {n} זרעים השפעה של קלט ידועה רק עד ±{p}% מההבדל: לא מספיק כדי לתת שם לקלט.", "lost": "ההרצות שבודקות קלט נתנו תוצאה בפחות מ-{n} זרעים.", "loose": "בתוך הפיזור",
        "chance_too": "לשתי הריצות היו גם זרעים שונים: בזוג הזה זה הזיז את {output} ב-{p}% מההבדל.",
        "wild": "ריצות בודדות סוטות יותר מדי בין זרעים כדי לתת שם לקלט.", "cannot_runs": "כדי לדעת צריך בערך {n} ריצות.",
        "few": "פחות מ-{n} זרעים נתנו תוצאה גם ל-A וגם ל-B.", "crowd": "{n} קלטים בולטים מעל הפיזור: יותר ממה שאפשר לבדוק.",
        "no_repeat": "התוכנה לא חוזרת על עצמה", "no_repeat_line": "הקלטים שהיו מקבלים שם הורצו שוב ונתנו תוצאה אחרת: לא ניתן שם.",
        "files": "קבצים שהתוכנה קוראת לא נבדקו",
        "failed": "ריצה {side} לא רצה שוב", "stopped": "נעצר לפני התשובה",
        "ran": "{n} ריצות", "ran1": "ריצה אחת", "scatter": "פיזור בין זרעים: {s} (ההבדל: {g})", "exact": "אותם ערכים נתנו אותה תוצאה: לא נבדק פיזור בין זרעים.",
        "gap": "‏התוצאה {output}: ‏ב-A היא {a}, וב-B היא {b}", "one_side": "רק אחת משתי ההרצות של {x} נתנה תוצאה, ולכן הוא נשפט מצד אחד", "not_tried": "לא נוסה: {x} - שתי התערובות שלו לא נתנו תוצאה",
        "rest_lost": "{n} תערובות לא נתנו תוצאה", "record_problem": "לא ניתן היה להקליט את שתי הריצות: {why}",
        "proof_a_with_b": "A כשרק {x} שונה", "proof_b_with_a": "B כש-{x} הוחזר",
    },
}


def number(v: Any, other: Any = None) -> str:
    """A value as the answer says it; other: the value it has to be told apart from."""
    if not isinstance(v, float):
        return "-" if v is None else str(v)
    digits = 6 if not math.isfinite(v) or abs(v) < 1 else min(17, max(6, int(math.log10(abs(v))) + 1))
    while digits < 17 and isinstance(other, float) and other != v and f"{v:.{digits}g}" == f"{other:.{digits}g}":
        digits += 1
    return f"{v:.{digits}g}"


def said(x: Dict[str, Any], lang: str = "en") -> Dict[str, Any]:
    """{head, lines, proofs: {role: its name}, shares: [{label, percent, chance}]}: an answer in `en` or `he`. Never "certain"."""
    W = WORDS["he" if lang == "he" else "en"]
    inputs = {i["id"]: i for i in x.get("inputs") or []}
    wrap = (lambda t: f"\u2068{t}\u2069") if lang == "he" else (lambda t: t)

    def name(i: str) -> str:
        return W["chance"] if inputs.get(i, {}).get("chance") else wrap(inputs.get(i, {}).get("label", i))

    def listed(names: Sequence[str], word: str = "and") -> str:
        if len(names) < 2:
            return "".join(names)
        glue = f" {W[word]}" if lang == "he" and word == "and" else f" {W[word]} "
        return ", ".join(names[:-1]) + glue + names[-1]

    def pct(v: float) -> str:
        return f"{round(100 * v)}"

    def ltr(t: str) -> str:                       # a number with its sign, in its own direction inside a Hebrew line
        return f"\u2066{t}\u2069" if lang == "he" else t

    def own(t: str) -> str:                       # no hyphen between a Hebrew letter that joins and a Hebrew word: "ומקריות", but "ו-kt"
        return re.sub(r"(?<![\u0590-\u05ff])(ו|ב|ל|מ|ה|כש)-(?=\u2068?[\u05d0-\u05ea])", r"\1", t) if lang == "he" else t

    out_col = wrap(x.get("output", ""))
    state, lines = x.get("state"), []
    side = {"a": "A", "b": "B"}.get(x.get("run") or "", "")
    a, b = x.get("a") or {}, x.get("b") or {}
    if state == "only":
        i = next(iter(inputs.values()))
        head = W["only_chance"] if i.get("chance") else W["only"].format(x=name(i["id"]), va=wrap(", ".join(map(number, i["a"]))), vb=wrap(", ".join(map(number, i["b"]))))
        lines.append(W["only_line"])
        if not i.get("chance"):
            lines.append(W["only_checked" if x.get("ran") else "only_unchecked"])
    elif state in ("alike", "same"):
        head = W[state].format(output=out_col)
        lines.append(W[f"{state}_line"])
    elif state == "changed":
        head = W["changed"].format(side=side)
        was, got = x.get("was"), x.get("now")
        lines.append(W["changed_line"].format(output=out_col, was=number(was, got), now=number(got, was), tol=number(x.get("tolerance"))))
    elif state == "no_repeat":
        head = W["no_repeat"]
        lines.append(W["no_repeat_line"])
    elif state == "cannot_tell":
        head = W["cannot"]
        if x.get("untried"):
            neither = {s["input"] for s in x["answer"]["shares"] if s["share"] is None}
            head = W["cannot_"].format(why=_tried(x["untried"], neither, W, name, listed))
            lines += _known(x, W, name, pct, ltr)
        elif x.get("few"):
            head = W["cannot_"].format(why=W["why_few"])
            lines.append(W["few"].format(n=SEEDS))
        elif x.get("crowd"):
            head = W["cannot_"].format(why=W["why_crowd"])
            lines.append(W["crowd"].format(n=x["crowd"]))
        elif x.get("wild"):                              # (kept by an older version)
            lines.append(W["wild"])
        elif x.get("lost"):
            head = W["cannot_"].format(why=W["why_few"])
            lines.append(W["lost"].format(n=SEEDS))
        elif x.get("off") is not None:
            lines += [W["off"].format(n=x["seeds_run"], p=pct(x["off"])), W["apart_more"]]
        elif x.get("sigma"):
            lines.append(W["cannot_line"].format(r=f"{abs(x['gap']) / x['sigma']:.2g}", m=f"{x.get('gate') or OLD_GATE:.2g}"))
        if x.get("needs"):
            lines.append(W["cannot_runs"].format(n=x["needs"]))
    elif state == "failed":
        head = W["failed"].format(side=side)
        lines.append(str(x.get("why") or ""))
    elif state == "stopped" or not x.get("answer"):
        head = W["stopped"]
    else:
        head, more = _answered(x, W, name, listed, pct, ltr, out_col)
        lines += more
    if x.get("record_problem"):
        lines.append(W["record_problem"].format(why=x["record_problem"]))
    va, vb = a.get("value"), b.get("value")
    facts = [W["gap"].format(output=out_col, a=number(va, vb), b=number(vb, va))]
    if x.get("ran"):
        facts.append(W["ran1"] if x["ran"] == 1 else W["ran"].format(n=x["ran"]))
    if x.get("random") and x.get("sigma") is not None and state == "done":
        facts.append(W["scatter"].format(s=number(x["sigma"]), g=number(x.get("gap"))))
    elif state == "done" and x.get("exact"):
        facts.append(W["exact"])
    top = ((x.get("answer") or {}).get("named") or [None])[0]
    return {"head": own(head), "lines": [own(t) for t in lines if t], "facts": facts, "whose": _whose(x, W, out_col, ltr),
            "stale": W["stale"] if x.get("stale") else "",
            "proofs": {p["role"]: own(W[f"proof_{p['role']}"].format(x=name(p["input"]))) for p in x.get("proofs") or []},
            "shares": [_cell(s, x["answer"], W, name, ltr) for s in (x.get("answer") or {}).get("shares") or []],
            "chance": bool(top and inputs.get(top, {}).get("chance"))}


def _whose(x: Dict[str, Any], W: Dict[str, str], output: str, ltr: Callable[[str], str]) -> str:
    """Which two runs an answer is about: their numbers, the output, scenario and seed, the date."""
    a, b = x.get("a") or {}, x.get("b") or {}
    seeds = x.get("seeds") or []

    def held(cols_of_seed: bool) -> str:
        each = [", ".join(f"{k} {number(v)}" for k, v in (side.get("scenario") or {}).items() if (k in seeds) == cols_of_seed) for side in (a, b)]
        return ltr(" / ".join(dict.fromkeys(e for e in each if e)))

    parts = [W["whose"].format(a=a.get("run_index") or "?", b=b.get("run_index") or "?"), output]
    parts += [W[kind].format(x=held(kind == "seed")) for kind in ("scenario", "seed") if held(kind == "seed").strip("\u2066\u2069")]
    return " · ".join([*parts, *([f"{str(x['when'])[:10]} ({W['files']})"] if x.get("when") else [])])


def _cell(s: Dict[str, Any], r: Dict[str, Any], W: Dict[str, str], name: Callable[[str], str], ltr: Callable[[str], str]) -> Dict[str, Any]:
    """An input's line of the list: {label, percent (the bar), text (what stands beside it), named}."""
    i, share = s["input"], s["share"]
    percent = None if share is None else round(100 * share)
    if s.get("loose") and share is not None:                                   # (run once, and moved nothing that stands out)
        percent, text = 0, W["loose" if s["from_a"] is not None and s["from_b"] is not None else "one_side_cell"]
    elif i in r.get("sides", []):
        text = ltr(f"{round(100 * s['from_a'])}% / {round(100 * s['from_b'])}%")
    elif percent == 0 and i in r["named"]:
        text = W["together_cell"]
    else:
        text = "" if percent is None else ltr(f"{percent}%") + ("" if None not in (s["from_a"], s["from_b"]) else f" ({W['one_side_cell']})")
    return {"input": i, "label": name(i), "percent": percent, "text": text, "named": i in r["named"]}


def _answered(x: Dict[str, Any], W: Dict[str, str], name: Callable[[str], str], listed: Callable[..., str], pct: Callable[[float], str],
              ltr: Callable[[str], str], output: str) -> Tuple[str, List[str]]:
    """The sentence and its lines, of a search that reached its end."""
    r, lines = x["answer"], []
    share = {s["input"]: s for s in r["shares"]}
    named, verdict = r["named"], r["verdict"]
    chance = {i["id"] for i in x.get("inputs") or [] if i.get("chance")}
    if r.get("untried"):                                 # (half or more from both ends; what the others did is not known)
        head = W["made_but"].format(x=name(named[0]), p=pct(share[named[0]]["share"]), why=_tried(r["untried"], {s["input"] for s in r["shares"] if s["share"] is None}, W, name, listed))
        lines += [t for t in _known(x, W, name, pct, ltr, but=named[0])]
        return head, lines
    if verdict in ("one", "part", "oneside"):
        i = named[0]
        head = W["chance_one"].format(p=pct(share[i]["share"])) if i in chance and verdict != "oneside" else W[verdict].format(x=name(i), p=pct(share[i]["share"]))
    elif verdict == "none":
        head = W["none"]
        if r["unexplained"] - SPREADS * (r.get("unexplained_noise") or 0.0) > HALF:          # (and no one of them did: only several together can have)
            lines.append(W["several_at_once"])
    elif verdict == "cancel":
        up = next(share[i] for i in named if share[i]["share"] > 0)
        down = next(share[i] for i in named if share[i]["share"] < 0)

        def moved(s: Dict[str, Any]) -> str:
            v = s["share"] * x["gap"]
            return ltr(f"{'+' if v > 0 else ''}{v:.6g}")
        head = W["cancel"].format(x=name(up["input"]), ex=moved(up), y=name(down["input"]), ey=moved(down))
    elif verdict == "either":
        head = W["either"].format(list=listed([name(i) for i in named], "or")) if len(named) > 1 else W["either_one"].format(x=name(named[0]))
        lines += _by_themselves(r, W, name, pct, ltr, named)
    elif verdict == "together":
        head, more = _together(r, W, name, listed, pct, ltr)
        lines += more
    else:
        others = len([i for i in x.get("inputs") or [] if not i.get("chance")]) > len(named)
        head = W["several" if not r.get("partly") else "partly_others" if others else "partly"].format(list=listed([name(i) for i in named]))
        lines.append(" · ".join(W["share"].format(x=name(i), p=pct(share[i]["share"])) for i in named))
    lines += [W["sides"].format(x=name(i), a=pct(share[i]["from_a"]), b=pct(share[i]["from_b"])) for i in r.get("sides") or []]
    if verdict in ("one", "part", "oneside", "several", "none"):           # (only there do the shares add up to something)
        u, spread = r["unexplained"], r.get("unexplained_noise") or 0.0
        known = r.get("known")                           # (a random program: how far an effect may be off)
        for s in r["shares"]:
            if (s["share"] or 0) <= -(min(AGAINST, r["floor"]) if known else r["floor"]) and not s.get("loose") and s["input"] not in chance:
                how = "against" if not known else "against_known" if s["share"] <= -max(r["floor"], known) else "against_maybe"
                lines.append(W[how].format(x=name(s["input"]), p=ltr(pct(s["share"])), n=pct(known or 0)))
        if spread and abs(u) <= SPREADS * spread:
            if abs(u) > r["floor"]:
                lines.append(W["rest_noise"].format(p=pct(u), n=pct(2 * spread)))
        elif u > (r["floor"] if known else 0.05):          # (less is under the least effect that counts: rounded results, a scatter not seen)
            lines.append(W["rest_untried" if any(None in (s["from_a"], s["from_b"]) for s in r["shares"]) else "rest"].format(p=pct(u)))
    loose = [s["input"] for s in r["shares"] if s.get("loose") and s["from_a"] is not None and s["from_b"] is not None]
    if loose and (r.get("hidden") or 0) >= r["floor"]:
        lines.append(W["hidden1" if len(loose) == 1 else "hidden"].format(x=name(loose[0]), n=len(loose), p=pct(r["hidden"])))
    lines += [W["chance_too"].format(output=output, p=ltr(pct(s["share"]))) for s in r["shares"] if s["input"] in chance and s["input"] not in named and abs(s["share"] or 0) >= r["floor"]]
    return head, lines + _lost(x, W, name)


def _tried(untried: Sequence[str], neither: Any, W: Dict[str, str], name: Callable[[str], str], listed: Callable[..., str]) -> str:
    """Which inputs gave nothing at all, and which from one side only."""
    none, half = ([name(i) for i in untried if (i in neither) == want] for want in (True, False))
    return W["tried_none"].format(list=listed(none)) if not half else W["tried_half"].format(list=listed(half)) if not none else \
        W["tried_both"].format(none=listed(none), half=listed(half))


def _lost(x: Dict[str, Any], W: Dict[str, str], name: Callable[[str], str]) -> List[str]:
    """What gave no result."""
    lines = []
    for s in x["answer"]["shares"]:
        if s["share"] is None and x["answer"]["named"] and x["answer"]["unexplained"] <= -AGAINST:
            lines.append(W["not_tried_against"].format(x=name(s["input"]), p=f"{round(-100 * x['answer']['unexplained'])}"))
        elif s["share"] is None:
            lines.append(W["not_tried"].format(x=name(s["input"])))
        elif s["from_a"] is None or s["from_b"] is None:
            lines.append(W["one_side"].format(x=name(s["input"])))
    n = len(x.get("failed") or [])
    return [*lines, *([W["rest_lost1"] if n == 1 else W["rest_lost"].format(n=n)] if n else [])]


def _known(x: Dict[str, Any], W: Dict[str, str], name: Callable[[str], str], pct: Callable[[float], str], ltr: Callable[[str], str], but: str = "") -> List[str]:
    """What is still known when some could not be tried: what each made, and from which side. but: the one the head tells of."""
    r, one = x["answer"], []
    for s in r["shares"]:
        a, b = s["from_a"], s["from_b"]
        if s["share"] is None or s.get("loose") or s["input"] == but or max(abs(a or 0), abs(b or 0)) < r["floor"]:
            continue
        if a is None or b is None:
            one.append(W["from_b" if a is None else "from_a"].format(x=name(s["input"]), p=ltr(pct(s["share"]))))
        elif abs(a - b) > min(r["floor"], 0.01 if not r.get("known") else r["floor"]):
            one.append(W["sides"].format(x=name(s["input"]), a=pct(a), b=pct(b)))
        else:
            one.append(W["share"].format(x=name(s["input"]), p=ltr(pct(s["share"]))))
    return [*([W["known_share"].format(list=" · ".join(one))] if one else []), *_lost(x, W, name)]


def _by_themselves(r: Dict[str, Any], W: Dict[str, str], name: Callable[[str], str], pct: Callable[[float], str], ltr: Callable[[str], str],
                   told: Sequence[str]) -> List[str]:
    """Beside inputs that need each other: those that add by themselves, the same from both ends; and what is not known well enough to say so."""
    out = []
    for s in r["shares"]:
        if s["input"] in told or s.get("loose") or s["from_a"] is None or s["from_b"] is None or s["input"] not in r["alone"] and not r.get("known"):
            continue
        if s["input"] in r["alone"] and abs(s["from_a"] - s["from_b"]) + (r.get("known") or 0.0) > ADDS:          # (it may depend on them too: the two numbers, no more)
            out.append(W["sides"].format(x=name(s["input"]), a=pct(s["from_a"]), b=pct(s["from_b"])))
        elif s["input"] in r["alone"]:
            out.append(W["itself"].format(x=name(s["input"]), p=ltr(pct(s["share"]))))
        elif abs(s["share"]) >= AGAINST:
            out.append(W["maybe_itself"].format(x=name(s["input"]), p=ltr(pct(s["share"])), n=pct(r["known"])))
    return out


def _together(r: Dict[str, Any], W: Dict[str, str], name: Callable[[str], str], listed: Callable[..., str], pct: Callable[[float], str],
              ltr: Callable[[str], str]) -> Tuple[str, List[str]]:
    """Which of them need each other. *Only* together: those known to have made nothing when only they changed in A; what an input made by
    itself is on a line of its own. (An answer kept by an older version says no `alone`: its words are as they were.)"""
    named, alone = r["named"], r.get("alone")
    if alone is None:
        return W["only_with"].format(x=name(named[0])) if len(named) == 1 else W["only_withs"].format(list=listed([name(i) for i in named])), []
    depend = r["sides"] or named                          # (no two ends apart: each did it all, and together they did not do more)
    off = r.get("known") or 0.0
    some = [i for i in depend if alone.get(i) is not None and abs(alone[i]) >= r["floor"]]
    rest = [i for i in depend if i not in some]
    only = [i for i in rest if alone.get(i) is not None and abs(alone[i]) + off <= ONLY]
    head = rest or some
    what = "only_with" if rest and rest == only else "with" if rest else "both_with"
    return (W[what].format(x=name(head[0])) if len(head) == 1 else W[what + "s"].format(list=listed([name(i) for i in head])),
            [*(W["also_itself"].format(x=name(i), p=ltr(pct(alone[i]))) for i in some if rest), *_by_themselves(r, W, name, pct, ltr, depend)])
