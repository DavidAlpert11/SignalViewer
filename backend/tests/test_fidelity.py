"""TM6 (spec ★): a simulation against a test - aligned on a command, each signal's NRMSE, largest difference, lag and
correlation; a verdict only against declared tolerances; Theil's split folded."""
import os
import shutil

import numpy as np

from signalviewer.cli import main
from svcore import fidelity as fd

SVF = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "examples", "sim_vs_flight"))
FILES = [os.path.join(SVF, "sim_attitude_doublets.mat"), os.path.join(SVF, "flight_attitude_doublets.bin")]


def test_the_lag_and_theils_split():
    t = np.arange(0, 20, 0.01)
    lg = fd.lag(t, np.sin(t), t, np.sin(t - 0.025))
    assert lg is not None and abs(lg["seconds"] - 0.025) < 0.002 and lg["corr"] > 0.99      # between samples
    th = fd.theil(t, np.sin(t), t, np.sin(t) + 0.3)
    assert th is not None and th["UM"] > 0.99                                                 # an offset: all bias
    assert fd.lag(t, np.ones(len(t)), t, np.sin(t)) is None                                   # a side that does not move


def test_the_model_against_its_flight(tmp_path):
    out = tmp_path / "svf.md"
    assert main(["report", "--auto", *FILES, "--out", str(out)]) == 0
    md = out.read_text(encoding="utf-8")
    top = md.split("## Results")[0]
    assert "✖ **FAIL** - 2 of 7 declared criteria failed." in top and "tolerances.json (7 criteria)" in top
    sec = md.split("## The reference against the test")[1].split("\n## ")[0]
    assert "aligned by -104.4 s on ATT.DesRoll" in sec
    assert "| ✖ | ATT.Roll |" in sec and "| ✔ | ATT.Pitch |" in sec                          # roll is less damped, pitch as the model
    assert "| 0.026 |" in sec                                                                # the vehicle answers ~25 ms later
    assert "> [!MORE] Theil U" in sec and sec.count("![") == 2


def test_without_tolerances_nothing_fails(tmp_path):
    for f in FILES:
        shutil.copy(f, tmp_path / os.path.basename(f))
    doc = tmp_path / "d.md"
    doc.write_text("# T\n\n[[bottomline]]\n\n[[fidelity | align ATT.DesRoll]]\n", encoding="utf-8")
    out = tmp_path / "r.md"
    assert main(["report", "--doc", str(doc), *[str(tmp_path / os.path.basename(f)) for f in FILES], "--out", str(out)]) == 0
    md = out.read_text(encoding="utf-8")
    assert "No declared criteria - observations only" in md and "No tolerances file beside the recordings" in md
    assert "| ✖ |" not in md


def test_one_recording_twice_or_a_reference_not_open_is_said():
    """Follow-up 18: the same recording twice raised StopIteration; a `ref` naming no file was English only."""
    from app.reportparts import expand_all
    from app.store import Store
    st = Store()
    a, b = st.open_file(FILES[0]).id, st.open_file(FILES[1]).id
    for runs, opts, en, he in (([a, a], [], "was given sim_attitude_doublets.mat twice", "פעמיים"),
                               ([a, b], ["ref nothing"], 'No open recording is named like "nothing"', 'אין הקלטה פתוחה בשם כמו "nothing"')):
        for lang, want in (("en", en), ("he", he)):
            items = [{"kind": "part", "part": "fidelity", "arg": "", "opts": opts, "runs": runs}]
            expand_all(st, "⟦0⟧", items, lang)
            assert items[0]["kind"] == "error" and want in items[0]["error"], items[0]
