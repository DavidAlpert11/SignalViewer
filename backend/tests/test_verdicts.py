"""TM1 (spec docs/dev/SPEC_TEST_METHOD.md ★): one verdict model - a Fail only against a declared criterion, partial never
a pass, one function that counts, numbers without exponent noise, and a results file that is the same bytes every time."""
import json
import os
import shutil

import numpy as np
import pandas as pd

from svcore import verdicts as vd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))


def test_a_fail_only_against_a_declared_criterion():
    req = vd.row("Roll", vd.FAIL, basis="requirement", severity=1)
    obs = vd.row("Vibration above 30", vd.FAIL, severity=1)           # the app's own threshold: an observation
    assert req["normative"] and req["severity"] == 1
    assert not obs["normative"] and obs["severity"] is None             # severity 1 is never the app's to decide
    s = vd.summary([req, obs])
    assert s["state"] == vd.FAIL and s["counts"][vd.FAIL] == 1 and s["observations"] == 1 and s["observations_outside"] == 1
    only = vd.summary([obs])
    assert only["state"] == "findings_only" and only["total"] == 0      # no requirements: findings only, no compliance verdict


def test_partial_is_never_a_pass_and_worst_wins():
    servo = vd.row("Servo 1", vd.PASS, basis="profile", partial=True, reason="no feedback recorded")
    assert servo["verdict"] == vd.NOT_EVALUATED
    rows = [vd.row("a", vd.PASS, basis="requirement"), servo, vd.row("w", vd.FAIL, basis="requirement")]
    rows[2]["verdict"] = vd.WAIVED
    s = vd.summary(rows)
    assert s["state"] == vd.NOT_EVALUATED and s["partial"] == 1 and s["counts"][vd.WAIVED] == 1 and s["evaluated"] == 1
    assert vd.summary(rows + [vd.row("i", vd.INCONCLUSIVE, basis="requirement")])["state"] == vd.INCONCLUSIVE


def test_requirements_become_rows_with_criterion_measured_limit_margin_source():
    checks = [{"signal": "Roll", "lo": -30, "hi": 30}, {"kind": "overshoot", "signal": "Pos", "max_pct": 10},
              {"signal": "Temp", "hi": 90, "waived": "sensor replaced - NCR-12"}, {"signal": "Gone", "hi": 1}]
    res = [{"name": "Roll", "signal": "Roll", "lo": -30, "hi": 30, "status": "fail", "worst": 2.5, "worstT": 12.0, "first": 11.0},
           {"name": "Pos overshoot", "kind": "overshoot", "status": "fail", "value": 20.2, "limit": 10, "at": 1.74},
           {"name": "Temp", "signal": "Temp", "hi": 90, "status": "fail", "worst": 1, "worstT": 3},
           {"name": "Gone", "status": "error", "message": "no signal Gone"}]
    rows = vd.from_requirements(res, checks, "run.csv", "checks.json a1b2c3d4")
    r, o, w, g = rows
    assert (r["measured"], r["limit"], r["margin"], r["at"], r["criterion"]) == (32.5, 30, -2.5, 12.0, "Roll ∈ [-30, 30]")
    assert (o["measured"], o["limit"], o["margin"], o["criterion"]) == (20.2, 10, -10.2, "Pos overshoot ≤ 10 %")
    assert w["verdict"] == vd.WAIVED and "NCR-12" in w["reason"]
    assert g["verdict"] == vd.NOT_EVALUATED and g["reason"] == "no signal Gone"
    assert all(x["source"] == "checks.json a1b2c3d4" and x["basis"] == "requirement" for x in rows)
    assert len({x["id"] for x in rows}) == 4


def test_numbers_of_a_row_never_print_exponent_noise():
    # the copter's tracking row: rms 7.05, max 107.2, mean error -4.712e-09 -> 0
    assert vd.fmt_row([7.05, 107.2, -4.712e-09]) == ["7.05", "107.2", "0"]
    assert vd.fmt_row([0, 0, 2.538e-16, 25]) == ["0", "0", "0", "25"]
    assert vd.fmt_row([-1.5, 2.489, 4.591e-05, 0.679]) == ["-1.5", "2.489", "0", "0.679"]
    assert vd.fmt_row([None, 3, "n/a"]) == ["—", "3", "n/a"]
    assert vd.fmt(120.8) == "120.8" and vd.fmt(120.800) == "120.8" and vd.fmt(0.000123) == "0.000123"
    assert "e" not in vd.fmt(1.5e-6)


def _bench(tmp_path):
    t = np.arange(0, 10, 0.01)
    pd.DataFrame({"time": t, "Roll": 35 * np.sin(t), "Temp": 20 + t}).to_csv(tmp_path / "bench.csv", index=False)
    (tmp_path / "bench.checks.json").write_text(json.dumps({"checks": [
        {"signal": "Roll", "lo": -30, "hi": 30}, {"signal": "Temp", "hi": 90}]}), encoding="utf-8")
    return str(tmp_path / "bench.csv")


def test_the_results_file_is_the_same_bytes_every_time_and_counts_one_way(tmp_path):
    from app import autoreport, verdict_rows
    from app.store import Store
    path = _bench(tmp_path)
    texts = []
    for k in range(2):
        st = Store()
        rid = st.open_file(path).id
        out = str(tmp_path / ("r%d.md" % k))
        made = autoreport.make(st, [rid], out, "md")
        with open(made["results"], "rb") as f:
            texts.append(f.read().replace(("r%d.md" % k).encode(), b"R.md"))
        assert made["results"] == verdict_rows.results_path(out)
    assert texts[0] == texts[1]                               # deterministic: no time stamp, keys sorted
    doc = json.loads(texts[0])
    s = doc["summary"]
    assert s["state"] == "fail" and s["counts"]["fail"] == 1 and s["counts"]["pass"] == 1
    assert {k: v for k, v in s.items() if k != "doubt"} == vd.summary(doc["rows"]) and s["doubt"] is False                       # THE count, and the file agrees with it
    cfg = doc["configuration"]
    assert cfg["inputs"][0]["name"] == "bench.csv" and len(cfg["inputs"][0]["sha256"]) == 12 and len(cfg["hash"]) == 8
    assert cfg["checks"][0]["name"] == "bench.checks.json"
    assert doc["reproduce"] == "signalviewer-cli report --auto bench.csv --out R.md"
    assert doc["deficiencies"] == [r["id"] for r in doc["rows"] if r["normative"] and r["verdict"] == "fail"]
    # the app's own findings are observations - they never fail the run
    assert all(not r["normative"] for r in doc["rows"] if r["source"] == "automatic check")


def test_a_changed_input_changes_the_configuration_hash(tmp_path):
    p = tmp_path / "a.csv"
    p.write_bytes(b"time,x\n0,1\n1,2\n")
    a = vd.configuration([str(p)], "9.9")
    p.write_bytes(b"time,x\n0,1\n1,3\n")
    b = vd.configuration([str(p)], "9.9")
    assert a["hash"] != b["hash"] and a["inputs"][0]["sha256"] != b["inputs"][0]["sha256"]


def test_reference_report_homework_has_no_exponent_noise_and_one_count(tmp_path):
    """TM8 grows this: the reference reports (copter, homework, two runs, CAN) are kept free of what the five reviewers
    called untrustworthy. TM1: the verdict rows' numbers and the one count."""
    src = os.path.join(ROOT, "examples", "homework")
    work = tmp_path / "hw"
    shutil.copytree(src, work)
    from app import verdict_rows
    from app.store import Store
    st = Store()
    rids = [st.open_file(str(work / f)).id for f in sorted(os.listdir(work)) if f.endswith((".csv", ".mat"))]
    doc = verdict_rows.results(st, rids)
    assert {k: v for k, v in doc["summary"].items() if k != "doubt"} == vd.summary(doc["rows"])
    for r in doc["rows"]:
        for k in ("measured", "limit", "margin"):
            if r[k] is not None:
                assert "e" not in vd.fmt(r[k]), (r["name"], k, r[k])


def test_an_event_spans_the_time_its_rows_were_outside():
    """Engineer, sign-off round 6 (A3 / A7): a failed check carries when it was outside (first - last), and its event
    spans that time, not only the worst instant; m/s² written one way, the id that of the name as given."""
    a = vd.row("|vibration| at most 30 m/s/s · VibeZ", vd.FAIL, run="r", at=140.4, measured=67.0, unit="m/s/s",
               outside=(29.6, 231.6, 190.0), basis="profile")
    b = vd.row("Clipping", vd.FAIL, run="r", at=150.0)
    c = vd.row("Late", vd.FAIL, run="r", at=240.0)
    assert (a["first"], a["last"], a["outside_s"]) == (29.6, 231.6, 190.0) and a["unit"] == "m/s²"
    assert "m/s/s" not in a["name"] and a["id"] == vd._id("r", "|vibration| at most 30 m/s/s · VibeZ")
    ev = vd.events([a, b, c])
    assert [(e["t0"], e["t1"], e["merged"]) for e in ev] == [(29.6, 231.6, 2), (240.0, 240.0, 1)]
    assert vd.row("x", vd.PASS, at=1.0, outside=(0.5, 2.0, 1.0))["first"] is None          # only a failure was outside


def test_results_json_follows_its_published_schema(tmp_path):
    """FD: docs/results.schema.json (on the site, for tools and agents that read reports) describes the file the
    reports write - a findings-only, a judged and an --against report validate."""
    jsonschema = __import__("pytest").importorskip("jsonschema")
    from signalviewer.cli import main
    root = os.path.join(os.path.dirname(__file__), "..", "..")
    with open(os.path.join(root, "docs", "results.schema.json"), encoding="utf-8") as f:
        schema = json.load(f)
    ex = os.path.join(root, "examples")
    runs = [(["--auto", os.path.join(ex, "copter_flight.bin")], "a"), (["--auto", os.path.join(ex, "run_012.csv")], "b"),
            (["--auto", os.path.join(ex, "run_013.csv"), "--against", str(tmp_path / "b.results.json")], "c")]
    for args, name in runs:
        assert main(["report", *args, "--out", str(tmp_path / (name + ".md"))]) == 0
        with open(tmp_path / (name + ".results.json"), encoding="utf-8") as f:
            jsonschema.validate(json.load(f), schema)
