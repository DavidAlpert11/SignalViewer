"""What was saved up to 1.62 still finds a time without samples, that was said with `nonFinite` then: a checks file with
`check --auto`, a filter on its names, the rig's history, a results file's row ids."""
import json

import numpy as np

from svcore import history as hi, verdicts as vd


def _csv(tmp_path):
    t = np.arange(0, 60, 0.02)
    gnss = [f"{100 + 0.1 * np.sin(x):.3f}" if i % 10 == 0 and not 20 < x < 35 else "" for i, x in enumerate(t)]
    p = tmp_path / "flight.csv"
    p.write_text("time,gnss.alt,Temp\n" + "".join(f"{x:.2f},{g},{40 + np.sin(x / 9):.3f}\n" for x, g in zip(t, gnss)))
    return str(p)


def test_a_checks_file_of_1_62_and_the_names_of_check_auto(tmp_path, capsys):
    from signalviewer.cli import main
    f = _csv(tmp_path)
    c = tmp_path / "flight.checks.json"                    # as 1.62 wrote it
    c.write_text(json.dumps({"checks": [{"name": "Height", "signal": "gnss.alt", "lo": 90, "hi": 110}, {"name": "Temperature", "signal": "Temp", "hi": 50}]}))
    assert main(["check", f, "--checks", str(c)]) == 0
    assert "PASS: 2 passed, 0 failed, 0 not evaluated" in capsys.readouterr().out
    assert main(["check", f, "--checks", str(c), "--auto", "--strict", "--json"]) == 1
    said = capsys.readouterr().out
    rows = [r for r in json.loads(said[said.index('{"files"'):])["files"][0]["results"] if r["name"] == "auto: nonFinite"]
    assert [(r["signal"], r["status"], r["level"], r["code"]) for r in rows] == [("gnss.alt", "fail", "warning", "noSamples")]
    assert "no samples for 15 s" in rows[0]["message"]
    assert main(["check", f, "--auto"]) == 0
    assert "OBSERVATION auto: nonFinite" in capsys.readouterr().out


def test_a_log_with_no_rows_there_passes_strict_as_it_did(tmp_path):
    """`check --auto --strict` never judged a time with no rows at all (a message log): it does not begin to fail now."""
    from svcore.autocheck import nonfinite
    t = np.delete(np.arange(0, 60, 0.02), np.arange(1000, 1700))
    assert nonfinite("a", t, np.sin(t)) is None
    y = np.sin(t)
    y[500] = np.nan                                         # and a bad value elsewhere is still said as one
    assert nonfinite("a", t, y)["code"] == "nonFinite" and nonfinite("a", t, y)["vals"]["n"] == 1


def test_the_history_and_the_results_ids_meet_the_old_code():
    new = {"code": "noSamples", "level": "warning", "signals": ["gnss.alt"], "vals": {}}
    old = {**new, "code": "nonFinite"}
    row = lambda name, f: {"name": name, "path": name, "findings": [hi.finding_key(f)]}      # noqa: E731
    got = hi.began([row("a.csv", old), row("b.csv", new)])
    assert got == [{"finding": "noSamples|gnss.alt", "since": "a.csv", "sincePath": "a.csv", "runs": 2}]
    a, b = (vd.from_health([f], "run", lambda f: "said")[0] for f in (old, new))
    assert a["id"] == b["id"] and b["kind"] == "noSamples"
