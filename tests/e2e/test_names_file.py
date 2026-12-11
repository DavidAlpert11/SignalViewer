"""REV-S3 (owner, 2026-12-11): one place to correct what was guessed from the names - Checks ▸ What the names told
lists the commanded / measured pairs with where each came from; *Add a pair…* and *Not a pair* write the recording's
names file, which the checks, the chain, the report and the page's own pair finder then read; the section's Undo puts
the file back as it was; *Remove the names file* guesses again."""
import json
import os

import pytest

pytest.importorskip("playwright.sync_api")
from test_features import S, env, open_files, pg  # noqa: E402,F401

SEC = "aside.log-panel .chk-names"


def _csv(path, n=400):
    with open(path, "w", newline="\n") as f:
        f.write("time,cmd_roll_rate,RATE.R,ATT.DesYaw,ATT.Yaw\n")
        for i in range(n):
            t = i * 0.02
            c = 10.0 if t > 2 else 0.0
            r = 10.0 * min(1.0, max(0.0, (t - 2) / 0.2)) if t > 2 else 0.0
            f.write(f"{t:.3f},{c},{r:.4f},{c},{r:.4f}\n")


def _sec(pg, **want):
    cond = " && ".join(f"e.dataset.{k} === '{v}'" for k, v in want.items()) or "true"
    pg.wait_for_function(f"(() => {{ const e = document.querySelector('{SEC}'); return e && {cond}; }})()", timeout=20000)
    return pg.locator(SEC)


def test_pairs_corrected_in_checks_go_to_the_names_file(pg):
    rec = os.path.join(pg.env["data"], "names_flight.csv")
    nf = os.path.join(pg.env["data"], "names_flight.names.json")
    _csv(rec)
    if os.path.exists(nf):
        os.remove(nf)
    open_files(pg, "names_flight.csv")
    rid = S(pg, "s.runs.find(r => r.name.includes('names_flight')).id")
    pg.locator(".rail button[aria-label='Checks']").click()
    sec = _sec(pg, nmFile="", nmFound="1")
    row = sec.locator("[data-nm-pair='ATT.DesYaw|ATT.Yaw']")
    assert row.get_attribute("data-by") == "guess" and "guessed from the names" in row.inner_text()
    # a pair the names do not tell
    sec.locator("[data-testid=nm-add]").click()
    sec.locator("[data-testid=nm-cmd]").select_option("cmd_roll_rate")
    sec.locator("[data-testid=nm-resp]").select_option("RATE.R")
    sec.locator("[data-testid=nm-add-ok]").click()
    sec = _sec(pg, nmFile="names_flight.names.json", nmFound="2")
    assert sec.locator("[data-nm-pair='cmd_roll_rate|RATE.R']").get_attribute("data-by") == "names"
    with open(nf, encoding="utf-8") as f:
        assert json.load(f)["pairs"] == [["cmd_roll_rate", "RATE.R"]]
    # the page's own finder reads it (the runs' info carries the file)
    pg.wait_for_function(f"(window.__sv.state().runs.find(r => r.id === '{rid}').names || {{}}).pairs?.length === 1")
    # a guessed pair that is not one
    sec.locator("[data-nm-pair='ATT.DesYaw|ATT.Yaw'] [data-testid=nm-not]").click()
    sec = _sec(pg, nmFound="1")
    assert sec.locator("[data-nm-out='ATT.DesYaw|ATT.Yaw']").count() == 1
    # Undo: the left-out pair back; Undo again: the file as before the first change (none)
    sec.locator("[data-testid=nm-undo]").click()
    sec = _sec(pg, nmFound="2")
    sec.locator("[data-testid=nm-undo]").click()
    sec = _sec(pg, nmFile="", nmFound="1")
    assert not os.path.exists(nf)
    # Put back / Remove: add then remove the file
    sec.locator("[data-nm-pair='ATT.DesYaw|ATT.Yaw'] [data-testid=nm-not]").click()
    sec = _sec(pg, nmFile="names_flight.names.json", nmFound="0")
    assert "No commanded / measured pair" in sec.inner_text()
    sec.locator("[data-testid=nm-remove]").click()
    _sec(pg, nmFile="", nmFound="1")
    assert not os.path.exists(nf)


def test_a_signal_left_out_or_named_a_state_in_checks(pg):
    """*Mark a signal…*: left out (no pair, no loop) or a state (read in steps) - written to the names file; Put back."""
    rec = os.path.join(pg.env["data"], "names_roles.csv")
    nf = os.path.join(pg.env["data"], "names_roles.names.json")
    _csv(rec)
    if os.path.exists(nf):
        os.remove(nf)
    open_files(pg, "names_roles.csv")
    pg.locator(".rail button[aria-label='Checks']").click()
    sec = _sec(pg, nmFile="", nmFound="1")
    sec.locator("[data-testid=nm-mark]").click()
    sec.locator("[data-testid=nm-sig]").select_option("ATT.Yaw")
    sec.locator("[data-testid=nm-role]").select_option("ignore")
    sec.locator("[data-testid=nm-mark-ok]").click()
    sec = _sec(pg, nmFile="names_roles.names.json", nmFound="0")
    assert sec.locator("[data-nm-role=ignore][data-nm-sig='ATT.Yaw']").count() == 1
    with open(nf, encoding="utf-8") as f:
        assert json.load(f)["ignore"] == ["ATT.Yaw"]
    sec.locator("[data-nm-role=ignore][data-nm-sig='ATT.Yaw'] [data-testid=nm-unmark]").click()
    sec = _sec(pg, nmFile="", nmFound="1")
    assert not os.path.exists(nf)
