"""AR 4 (owner, 2026-12-10): a Sweeps results table read with no question asked - svcore/sweep/auto.py's numbers on a
table whose answer is known, the report part `[[sweep auto]]` (and `[[sweep]]` with no goal set), the command line."""
import os
import subprocess
import sys

import numpy as np
import pandas as pd
import pytest

from svcore.sweep import auto

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))


def known(missing: int = 0) -> pd.DataFrame:
    """kp (3) x filt (3) x wind (2 scenarios), twice each: the error made by kp, the time by the wind; a crash only at
    kp 0.1 in strong wind; the best kp (0.3) at the edge of the range tried."""
    rng = np.random.default_rng(1)
    rows = []
    for rep in range(2):
        for kp in (0.1, 0.2, 0.3):
            for filt in (10, 20, 40):
                for wind in ("calm", "strong"):
                    rows.append({"kp": kp, "filt": filt, "wind": wind, "rep": rep,
                                 "track_error_deg": 10 - 20 * kp + rng.normal(0, 0.05),
                                 "settle_time_s": (3.0 if wind == "strong" else 1.0) + rng.normal(0, 0.02),
                                 "crashed": int(kp == 0.1 and wind == "strong" and filt == 10)})
    df = pd.DataFrame(rows)
    if missing:
        df.loc[:missing - 1, ["track_error_deg", "settle_time_s", "crashed"]] = np.nan
    return df


ROLES = {"kp": "param", "filt": "param", "wind": "hold", "rep": "ignore", "track_error_deg": "output", "settle_time_s": "output",
         "crashed": "output"}


def test_the_numbers_of_a_known_table():
    a = auto.analyse(known(), ROLES)
    assert a["rows"] == 36 and a["grid"] == {"combos": 18, "full": 18, "repeats": 2.0}
    err = a["drivers"]["track_error_deg"]
    assert err["shares"][0]["input"] == "kp" and err["shares"][0]["share"] > 0.99 and err["shares"][0]["kind"] == "param"
    tm = a["drivers"]["settle_time_s"]
    assert tm["shares"][0]["input"] == "wind" and tm["shares"][0]["kind"] == "hold" and tm["shares"][0]["share"] > 0.99
    assert [v["value"] for v in err["effect"]["values"]] == [0.1, 0.2, 0.3] and err["effect"]["values"][0]["n"] == 12
    f = a["failures"][0]
    assert f["name"] == "crashed" and f["count"] == 2 and f["rate"] == pytest.approx(2 / 36)
    assert f["where"][0]["input"] in ("kp", "wind", "filt") and max(x["rate"] for x in f["where"][0]["per"]) > f["rate"]
    s = a["sets"]
    assert s["count"] == 9 and s["scenarios"] == 2 and s["primary"] == "track_error_deg" and s["neverFail"] == 8
    best = s["best"][0]
    assert best["values"]["kp"] == 0.3 and best["failRate"] == 0 and best["runs"] == 4 and best["scenarios"] == 2
    assert best["worst"]["track_error_deg"] == pytest.approx(4.0, abs=0.2)          # the worst case over the scenarios
    # SF-8: nine sets are too few to say more than that the best is at an end (a chance best is there 41 % of the time)
    assert "kp" in a["at_end"] and a["said"] == [] and a["next"] == []


def test_directions_failures_and_what_has_no_result():
    assert auto.direction("roll_error_deg") == "min" and auto.direction("phase_margin_deg") == "max" and auto.direction("x") is None
    y = np.array([0, 1, 1, np.nan])
    assert auto.failure_of("crashed", y).tolist() == [False, True, True, False]
    assert auto.failure_of("success", y).tolist() == [True, False, False, False]
    assert auto.failure_of("count", y) is None and auto.failure_of("crashed", np.array([0, 2.0])) is None
    a = auto.analyse(known(missing=3), ROLES)
    assert a["missing"] == 3
    df = known().drop(index=[0, 1])                      # two runs never made: the grid is not complete
    assert auto.analyse(df, ROLES)["grid"]["combos"] == 18
    df = known()
    df = df[~((df.kp == 0.2) & (df.filt == 20))]
    a = auto.analyse(df, ROLES)
    assert a["grid"]["combos"] == 16 and {"kind": "gaps", "missing": 2, "full": 18} in a["next"]


def test_the_roles_guessed_or_the_studys():
    df = known().drop(columns=["rep"])
    assert auto.roles_of(df, {"roles": {"kp": "param"}}) == {"kp": "param"}
    r = auto.roles_of(df)
    assert r["track_error_deg"] == "output" and r["kp"] == "param" and r["wind"] == "hold"


def _expand(text, items, lang="en"):
    from app.reportparts import expand_all
    from app.store import Store
    return expand_all(Store(), text, items, lang)[0]


def test_the_part_answers_first(tmp_path):
    path = tmp_path / "gains.csv"
    known().drop(columns=["rep"]).to_csv(path, index=False)
    items = [{"kind": "part", "part": "answer", "arg": "", "opts": []},
             {"kind": "part", "part": "sweep", "arg": "auto", "opts": [], "sweep": {"file": str(path)}}]
    md = _expand("# Sweeps\n\n⟦0⟧\n\n⟦1⟧", items)
    assert md.index("**The answer:** the best combination by its worst case: kp 0.3 · filt") < md.index("## The table")
    assert "one point to check - crashed: 2 of 36 runs" in md and "At a glance:** Runs **36** · Combinations **9** · Scenarios **2**" in md
    assert "| track_error_deg | kp 100 %" in md and "| settle_time_s | wind 100 %" in md
    assert "## What moves each result" in md and "## The combinations that meet the limits" in md and "Nothing stands out in these runs." in md
    assert "*From gains.csv.*" in md                     # which table: a report may hold several
    assert "data:image/png;base64," in md and not [it for it in items if it.get("kind") == "error"]
    # under a section of its own: its headings one level down; [[sweep]] with no goal set reads the table the same way
    items = [{"kind": "part", "part": "sweep", "arg": "", "opts": [], "sweep": {"file": str(path), "table": {"question": {}}}}]
    md = _expand("# R\n\n## The tuning\n\n⟦0⟧", items)
    assert "### What moves each result" in md and "## What moves" not in md.replace("### What moves", "")
    md = _expand("# R\n\n⟦0⟧", [{"kind": "part", "part": "sweep", "arg": "auto", "opts": [], "sweep": {"file": str(path)}}], "he")
    assert "*מתוך gains.csv.*" in md and "## מה מזיז כל תוצאה" in md and "הצירוף הטוב ביותר לפי המקרה הגרוע שלו בכל התרחישים: **kp 0.3" in md


def test_a_success_column_says_0_is_the_failure(tmp_path):
    # `success` (1 = it worked) is read the other way round - its description said "1 = failed"
    path = tmp_path / "gains.csv"
    known().drop(columns=["rep"]).assign(success=lambda d: 1 - d["crashed"]).drop(columns=["crashed"]).to_csv(path, index=False)
    md = _expand("# R\n\n⟦0⟧", [{"kind": "part", "part": "sweep", "arg": "auto", "opts": [], "sweep": {"file": str(path)}}])
    assert "success (a failure: 0 = failed)" in md and "1 = failed" not in md


def test_the_command_line(tmp_path):
    path = tmp_path / "gains.csv"
    known().drop(columns=["rep"]).to_csv(path, index=False)
    out = tmp_path / "r.html"
    env = {**os.environ, "SV_OFFLINE": "1"}
    run = lambda *args: subprocess.run([sys.executable, "-m", "signalviewer.cli", "report", *args], cwd=os.path.join(ROOT, "backend"),
                                       env=env, capture_output=True, text=True)
    r = run("--auto", "--sweep", str(path), "--out", str(out))
    assert r.returncode == 0, r.stderr
    page = out.read_text(encoding="utf-8")
    assert "Sweeps report" in page and "The answer:" in page and "What moves each result" in page
    r = run("--auto", "--sweep", str(path), "--out", str(tmp_path / "folder"))
    assert r.returncode == 1 and "one report" in r.stderr
    r = run("--auto", "--sweep", str(tmp_path / "none.csv"), "--out", str(out))
    assert r.returncode == 1 and "no such results table" in r.stderr


def test_its_deck_carries_the_figures(tmp_path):
    """The figures a part draws (pictures in the text) go on their slides as pictures, not as their alt text."""
    from pptx import Presentation
    path = tmp_path / "gains.csv"
    known().drop(columns=["rep"]).to_csv(path, index=False)
    out = tmp_path / "r.pptx"
    r = subprocess.run([sys.executable, "-m", "signalviewer.cli", "report", "--auto", "--sweep", str(path), "--out", str(out)],
                       cwd=os.path.join(ROOT, "backend"), env={**os.environ, "SV_OFFLINE": "1"}, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    deck = Presentation(str(out))
    pics = sum(1 for s in deck.slides for sh in s.shapes if sh.shape_type == 13)
    texts = " ".join(sh.text_frame.text for s in deck.slides for sh in s.shapes if sh.has_text_frame)
    assert pics >= 2 and "[What moves each result]" not in texts and "[Failures]" not in texts
