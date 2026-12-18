"""IV8: `signalviewer-cli parted` (where two runs parted) and `changed` (what changed between two moments) - the app's own
analyses on files: the table, the JSON by docs/results.schema.json, the same answer as the routes for the same request,
the exit codes (0 found, 3 nothing, 1 a bad input) and the MCP tools."""
import contextlib
import json
import os
import sys

import numpy as np
import pytest

from signalviewer import mcp
from signalviewer.cli import main
from svcore.example_data import make_param_change as mp

ROOT = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", ".."))
EX = os.path.join(ROOT, "examples", "param_change")
A, B = os.path.join(EX, "pump_kt050.csv"), os.path.join(EX, "pump_kt055.csv")


def _run(capsys, *argv):
    rc = main(list(argv))
    got = capsys.readouterr()
    return rc, got.out, got.err


def _json(capsys, *argv):
    rc, out, _ = _run(capsys, *argv, "--json")
    return rc, json.loads(out)


def _bare(n):
    return n.split(" [")[0]


@pytest.fixture(scope="module")
def schema():
    jsonschema = pytest.importorskip("jsonschema")
    with open(os.path.join(ROOT, "docs", "results.schema.json"), encoding="utf-8") as f:
        s = json.load(f)
    return lambda doc: jsonschema.validate(doc, s)


@pytest.fixture
def opened():
    """The example pair open in the app's store, A and B as the command line takes them."""
    from app.store import store
    with contextlib.redirect_stdout(sys.stderr):         # the readers' words: not in the command's output
        ra = store.open_file(A, {}).id
        rb = store.open_file(B, {}).id
    yield ra, rb
    store.remove(ra)
    store.remove(rb)


def _client():
    from fastapi.testclient import TestClient
    from app.main import app
    return TestClient(app)


# ------------------------------------------------------------------ parted
def test_parted_the_table_says_what_differs_in_the_inputs_then_the_ranking(capsys):
    rc, out, _ = _run(capsys, "parted", A, B)
    assert rc == 0
    assert "candidate, not a cause" in out and "how a change spread" in out
    lines = out.splitlines()
    inputs = lines.index("What differs in the inputs (of every signal both have):")
    assert "param.kt" in lines[inputs + 2] and "0.05" in lines[inputs + 2] and "0.055" in lines[inputs + 2]
    first = next(i for i, ln in enumerate(lines) if ln.startswith("Parted, earliest first"))
    assert inputs < first
    ranked = lines[first + 2:first + 2 + len(mp.ORDER)]
    # the signal column: the first name in the row (the follows column names another)
    assert [min((n for n in mp.ORDER if n in ln), key=ln.find) for ln in ranked] == mp.ORDER       # the model's order
    assert "between 2.46 and 4.22 s" in ranked[1]                           # measured: the window it lies in (the screen's form)
    assert "follows" in lines[first + 1] and "motor.torque" in ranked[1].split("level")[-1]
    assert any(ln.startswith("The same in the range (2)") for ln in lines)
    assert any(ln.startswith("Left out (2)") and "constant differs" in ln for ln in lines)


@pytest.mark.parametrize("flags, body", [
    ([], {}),
    (["--from", "5", "--to", "20"], {"range": "span", "t0": 5, "t1": 20}),
    (["--event", "4.5"], {"range": "event", "event": 4.5}),
    (["--ignore-below", "0.05"], {"floor": 0.05}),
])
def test_parted_answers_as_the_route_for_the_same_request(capsys, schema, opened, flags, body):
    """Done when: an agent with only the command line gets the app's ranking."""
    rc, doc = _json(capsys, "parted", A, B, *flags)
    schema(doc)
    inv = doc["investigation"]
    ra, rb = opened
    r = _client().post("/api/divergence", json={"runsA": [ra], "runsB": [rb], **body}).json()
    assert rc == (0 if r["ranked"] else 3)
    for key in ("ranked", "already", "same"):
        assert [x["name"] for x in inv[key]] == [x["name"] for x in r[key]], key
        assert np.allclose([x.get("t", 0) for x in inv[key]], [x.get("t", 0) for x in r[key]])
        assert [x.get("follows", {}).get("name") for x in inv[key]] == [x.get("follows", {}).get("name") for x in r[key]]
        assert all("heat" not in x and "sparkA" not in x for x in inv[key])       # the screen's pictures stay out
    assert inv["groups"] == r["groups"] and inv["skipped"] == r["skipped"] and inv["range"] == pytest.approx(r["range"])
    # the rows: one observation per signal compared - the parted ones "outside", at the parting time
    out = [x for x in doc["rows"] if x["verdict"] == "outside"]
    assert [x["signal"] for x in out] == [x["name"] for x in r["ranked"] + r["already"]]
    assert doc["summary"]["state"] == "findings_only" and doc["summary"]["observations_outside"] == len(out)
    assert doc["reproduce"].startswith("signalviewer-cli parted ")


def test_parted_nothing_parted_is_exit_3(capsys, schema):
    rc, out, _ = _run(capsys, "parted", A, B, "--to", "2")
    assert rc == 3 and "Nothing parted in the range" in out
    rc, doc = _json(capsys, "parted", A, A)
    schema(doc)
    assert rc == 3 and not doc["investigation"]["ranked"] and doc["summary"]["observations_outside"] == 0


def test_parted_a_bad_input_says_what_to_do(capsys):
    rc, _, err = _run(capsys, "parted", A, B, "--align", "state")
    assert rc == 1 and "--state" in err
    rc, out, err = _run(capsys, "parted", A, B, "--from", "100", "--json")
    assert rc == 1 and "outside the time both runs cover (0 .. 39.98 s on B's clock)" in json.loads(out)["error"]
    # the sceptical pass: a moment after the data and a share of 200 were taken silently (the whole run / nothing parted)
    rc, _, err = _run(capsys, "parted", A, B, "--event", "500")
    assert rc == 1 and "The moment 500 s is outside the time both runs cover" in err
    rc, _, err = _run(capsys, "parted", A, B, "--ignore-below", "200")
    assert rc == 1 and "from 0 to 1 (0.01 = 1 %)" in err
    rc, _, err = _run(capsys, "parted", A, B, "--signals", "nope")
    assert rc == 1 and "nope" in err


# ------------------------------------------------------------------ changed
def test_changed_the_table_and_the_route(capsys, schema, opened):
    rc, out, _ = _run(capsys, "changed", B, "--from", "2.5", "--to", "4")
    assert rc == 0 and "candidate, not a cause" in out
    rows = out.splitlines()
    first = next(i for i, ln in enumerate(rows) if ln.startswith("Changed, earliest first"))
    assert "motor.torque" in rows[first + 2] + rows[first + 3]
    rc, doc = _json(capsys, "changed", B, "--from", "2.5", "--to", "4", "--compare", A)
    schema(doc)
    ra, rb = opened
    r = _client().post("/api/firstchange", json={"a": 2.5, "b": 4, "runs": [rb], "recording": [rb], "compare": [ra]}).json()
    inv = doc["investigation"]
    assert [(x["name"], x["status"]) for x in inv["items"]] == [(x["name"], x["status"]) for x in r["items"]]
    assert np.allclose([x.get("t", 0) for x in inv["items"]], [x.get("t", 0) for x in r["items"]])
    assert inv["base"] == pytest.approx(r["base"]) and inv["skipped"] == r["skipped"]
    assert {n: c["status"] for n, c in inv["compared"]["items"].items()} == {n: c["status"] for n, c in r["compared"]["items"].items()}
    assert inv["compared"]["name"] == "pump_kt050.csv" and inv["compared"]["shift"] == pytest.approx(0)
    assert [c["first"] for c in inv["clusters"]] == [c["first"].partition("/")[2] for c in r["clusters"]]


def test_changed_nothing_changed_is_exit_3_and_no_room_is_an_error(capsys, tmp_path):
    t = np.arange(0, 20, 0.1)
    y = 1 + 0.01 * np.sin(7 * t)
    flat = tmp_path / "flat.csv"
    flat.write_bytes(("time,a,b\n" + "".join(f"{x:.2f},{v:.6f},{2 * v:.6f}\n" for x, v in zip(t, y))).encode())
    rc, out, _ = _run(capsys, "changed", str(flat), "--from", "10", "--to", "12")
    assert rc == 3 and "Nothing changed" in out
    rc, _, err = _run(capsys, "changed", B, "--from", "0", "--to", "1")
    assert rc == 1 and "put --from later" in err
    rc, _, err = _run(capsys, "changed", B, "--from", "4", "--to", "2")
    assert rc == 1 and "the second after the first" in err


# ------------------------------------------------------------------ the MCP tools
def test_the_mcp_server_offers_both_and_answers_them():
    tools = {t["name"]: t for t in mcp.tools()}
    assert {"parted", "changed"} <= set(tools)
    p = tools["parted"]["inputSchema"]
    assert p["required"] == ["a", "b"] and p["properties"]["align"]["enum"] == ["start", "aligned", "state", "auto", "shift"]
    assert tools["changed"]["inputSchema"]["required"] == ["file", "t0", "t1"]
    assert tools["changed"]["annotations"]["readOnlyHint"] is True and "annotations" not in tools["parted"]   # --plot writes
    r = mcp.call("parted", {"a": A, "b": B})
    assert not r["isError"]
    got = json.loads(r["content"][0]["text"])
    assert [_bare(x["name"]) for x in got["investigation"]["ranked"]] == mp.ORDER
    r = mcp.call("changed", {"file": B, "t0": 2.5, "t1": 4})
    assert not r["isError"] and json.loads(r["content"][0]["text"])["investigation"]["items"][0]["status"] == "changed"
    r = mcp.call("parted", {"a": A, "b": B, "t1": 2})                 # nothing parted: an answer, with its exit code
    assert not r["isError"] and "exit code 3" in r["content"][0]["text"]


def test_parted_plot_answers_the_picture_too(capsys, tmp_path):
    png = str(tmp_path / "parted.png")
    rc, doc = _json(capsys, "parted", A, B, "--plot", png, "--plot-top", "2")
    assert rc == 0 and doc["investigation"]["plot"] == png
    with open(png, "rb") as f:
        assert f.read(4) == b"\x89PNG"
    r = mcp.call("parted", {"a": A, "b": B, "plot": png})
    assert r["content"][1]["type"] == "image"                          # an agent that can see gets it with the answer
    rc, out, err = _run(capsys, "parted", A, B, "--plot", str(tmp_path / "p.jpg"))
    assert rc == 1 and ".png or an .svg" in err
    rc, _, _ = _run(capsys, "parted", A, B, "--to", "2", "--plot", str(tmp_path / "none.png"))
    assert rc == 3 and not os.path.exists(tmp_path / "none.png")       # nothing parted: no picture


def test_what_differs_in_the_inputs_whatever_signals_are_asked(capsys, opened):
    rc, out, _ = _run(capsys, "parted", A, B, "--signals", "pump.flow")
    assert rc == 0 and "param.kt [N*m/A]  0.05  0.055" in out
    rc, doc = _json(capsys, "parted", A, B, "--signals", "pump.flow")
    assert doc["investigation"]["inputs"] == [{"name": "param.kt [N*m/A]", "a": pytest.approx(0.05), "b": pytest.approx(0.055)}]
    ra, rb = opened
    r = _client().post("/api/divergence", json={"runsA": [ra], "runsB": [rb], "signals": ["pump.flow [l/min]"]}).json()
    assert r["inputs"] == doc["investigation"]["inputs"] and not r["skipped"]          # skipped: as before, the asked only
    r = _client().post("/api/divergence", json={"runsA": [ra], "runsB": [rb], "signals": ["nothing"]})
    assert r.status_code == 400 and "Both have" in r.json()["detail"]


def test_no_common_name_says_what_each_side_has_and_what_to_do(capsys, tmp_path):
    t = np.arange(0, 5, 0.1)
    for name, cols in (("sim.csv", "sim.x,sim.y"), ("meas.csv", "x,y")):
        (tmp_path / name).write_bytes((f"time,{cols}\n" + "".join(f"{v:.1f},{v:.3f},{2 * v:.3f}\n" for v in t)).encode())
    rc, out, err = _run(capsys, "parted", str(tmp_path / "sim.csv"), str(tmp_path / "meas.csv"))
    assert rc == 1 and "A has sim.x, sim.y (2)" in err and "B has x, y (2)" in err
    assert "prefix 'sim.' in A" in err and "same names in both files" in err and "not supported yet" in err


def test_changed_outside_the_file_says_where_the_file_is(capsys):
    """The sceptical pass: --from 50 --to 60 on a 40 s file answered 'Nothing changed: every signal stayed within its
    usual level' (exit 3)."""
    rc, _, err = _run(capsys, "changed", B, "--from", "50", "--to", "60")
    assert rc == 1 and "50 .. 60 s is outside pump_kt055.csv, which runs from 0 to 39.98 s" in err


def test_parted_two_recordings_sharing_few_names_say_so_first(capsys):
    """Finding 22 (decided): the pump against a vehicle (1 name of 9 and 31 in common) is still analysed, but the
    answer says first that they may not be runs of one system - the Join question's test (half the smaller side)."""
    nav = os.path.join(EX, "..", "nav_fault", "ref.csv")
    rc, out, _ = _run(capsys, "parted", A, nav)
    assert rc == 0
    lines = out.splitlines()
    i = next(k for k, ln in enumerate(lines) if "share only 1 signal name (A has 9, B has 31)" in ln)
    assert i < next(k for k, ln in enumerate(lines) if ln.startswith("What differs in the inputs"))
    rc, doc = _json(capsys, "parted", A, nav)
    assert doc["investigation"]["fewShared"] == {"common": 1, "a": 9, "b": 31}
    rc, out, _ = _run(capsys, "parted", A, B)
    assert "share only" not in out
