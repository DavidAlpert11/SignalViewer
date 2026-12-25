"""NC2 (2026-12-25): three loggers of one engine run, opened together by an engineer who saw only the screen."""
import json
import os
import urllib.request

import numpy as np
import pytest

pytest.importorskip("playwright.sync_api")
from test_features import S, env, open_files, pg, settled  # noqa: E402,F401


def rig(d):
    """The controller (100 Hz), the DAQ started 2.4 s later (its own name, rad/s; ends early), the fuel cart (2 Hz, lb/h, °F)."""
    w = lambda n, head, cols: np.savetxt(os.path.join(d, n), np.column_stack(cols), delimiter=",", header=head, comments="", fmt="%.6f")  # noqa: E731
    r = np.random.default_rng(4)
    at, by = np.sort(r.uniform(5, 100, 9)), r.uniform(-400, 700, 9)
    v = lambda t: 1500 + sum(b * np.clip((t - a) / 3, 0, 1) for a, b in zip(at, by))                                                   # noqa: E731
    t, td, tf = np.arange(0, 120, 0.01), np.arange(0, 110, 0.005), np.arange(0, 119, 0.5)
    w("ctrl3.csv", "time,Speed setpoint [rpm],Engine speed [rpm],Throttle [%]", [t, v(t + .3), v(t), v(t) / 40])
    w("daq3.csv", "time,ShaftSpeed_radps,Torque_Nm", [td, v(td + 2.4) * np.pi / 30, 20 + v(td + 2.4) / 90])
    w("fuel3.csv", "time,fuel_flow_lb_per_h,exhaust_temp_F", [tf, 3 + v(tf) / 900, 300 + v(tf) / 9])


def test_opened_lined_up_converted_and_made(pg):
    rig(pg.env["data"])
    open_files(pg, "ctrl3.csv", "daq3.csv", "fuel3.csv")
    # D: they do not start together, and that is said - by the shaft's speed, whatever its name and unit
    said = pg.locator(".toast", has_text="do not start together")
    said.wait_for(timeout=20000)
    assert "daq3.csv +2.400 s" in said.inner_text() and "No automatic match for fuel3.csv" in said.inner_text()
    # C: nothing about a template nobody asked for
    assert pg.locator(".toast.error").count() == 0, pg.locator(".toast.error").all_inner_texts()
    said.get_by_role("button", name="Line them up").click()
    pg.wait_for_function("Math.abs((window.__sv.state().runs.find(r => r.name === 'daq3.csv').timeOffset ?? 0) - 2.4) < 0.02")
    c, d, f = (S(pg, f"s.runs.find(r => r.name === '{n}3.csv').id") for n in ("ctrl", "daq", "fuel"))

    # D: two different quantities are a match in shape, never "reliable"
    pg.evaluate(f"window.__sv.setState({{ syncFor: '{f}' }})")
    pg.locator(".sync-list", has_text="No automatic match").wait_for()
    pickers = pg.locator(".sync-manual-body .afield")                    # the way that is left stands open
    assert pickers.count() == 2
    pg.keyboard.press("Escape")

    # G: engine speed and shaft speed are not two runs compared: two colours, both solid
    pg.evaluate("window.__sv.setState({ toasts: [] })")
    for sig in (f"{c}/Speed setpoint [rpm]", f"{c}/Engine speed [rpm]", f"{d}/ShaftSpeed_radps"):
        pg.locator(f'.sig[aria-label="{sig.split("/", 1)[1]}"]').click()
    pg.wait_for_function("window.__sv.state().ws.tabs[0].plots[0].signals.length === 3")
    look = S(pg, "s.ws.tabs[0].plots[0].signals.map(x => [x.color, x.autoStyle ?? null])")
    assert len({x[0] for x in look}) == 3 and all(x[1] is None for x in look), look

    # ... and by recording when a person asks for it, in the plot's menu - on and off
    def by_recording():
        pg.locator(".plot").first.locator(".plot-more").click()
        pg.locator(".menu.ctx button", has_text="View").first.hover()
        pg.locator(".menu.ctx button", has_text="Colour by recording").click()
    by_recording()
    pg.wait_for_function("window.__sv.state().ws.tabs[0].plots[0].byRecording === true")
    files = S(pg, "s.runs.map(r => r.color.toUpperCase())")
    assert [x[0].upper() for x in S(pg, "s.ws.tabs[0].plots[0].signals.map(x => [x.color])")] == [files[0], files[0], files[1]]
    by_recording()
    assert S(pg, "s.ws.tabs[0].plots[0].signals.map(x => [x.color, x.autoStyle ?? null])") == look
    pg.evaluate("window.__sv.setState({ toasts: [] })")

    # E: rad/s -> rpm in two clicks, and the name does not keep the unit it had
    pg.evaluate(f"window.__sv.setState({{ transformTargets: ['{d}/ShaftSpeed_radps'] }})")
    pg.locator(".tf-units select").select_option(label="rad/s → rpm")
    pg.locator(".tf-dialog .btn.primary").click()
    pg.locator(".chip", has_text="ShaftSpeed [rpm]").wait_for()
    assert "radps" not in pg.locator(".chip").nth(2).inner_text()

    # G: nothing is read after the file has ended
    r = json.loads(urllib.request.urlopen(urllib.request.Request(pg.env["url"] + "/api/cursor", json.dumps(
        {"signals": [f"{d}/ShaftSpeed_radps", f"{c}/Engine speed [rpm]"], "t": 119.0}).encode(), {"Content-Type": "application/json"})).read())["values"]
    assert r[f"{d}/ShaftSpeed_radps"] is None and r[f"{c}/Engine speed [rpm]"] is not None

    # F: a name without its unit, the unit each input is taken in, and an integral of a rate per hour
    pg.click("[aria-label='Create signals']")
    pg.locator(".analysis select.kind-select").select_option("fx")
    box = pg.locator(".fx .fx-input")
    box.fill("{Speed setpoint} - {ShaftSpeed [rpm]}")
    inputs = pg.locator(".fx-inputs")
    inputs.wait_for()
    assert "ShaftSpeed_radps rpm" in inputs.inner_text() and pg.locator(".fx-err").count() == 0, inputs.inner_text()
    box.fill("integ(fuel_flow_lb_per_h)")
    pg.locator(".fx-rate button").click()
    assert box.input_value() == "integ(fuel_flow_lb_per_h)/3600"

    # G: a message takes no click meant for the plot under it
    pg.evaluate("window.__sv.state().toast({ kind: 'info', text: 'Made something.', ms: 60000 })")
    b = pg.locator(".toast-text", has_text="Made something.").bounding_box()
    hit = pg.evaluate("([x, y]) => !!document.elementFromPoint(x, y)?.closest('.toast')", [b["x"] + 10, b["y"] + b["height"] / 2])
    assert not hit
    pg.locator(".toast", has_text="Made something.").locator("button").last.click()                  # its own button still works
    pg.locator(".toast", has_text="Made something.").wait_for(state="detached")
