"""What a GNC engineer met going from a quaternion to angles and between frames on his own two files (2026-12-25): the quaternion
not known, seven boxes to fill one by one and lost on the way to the Data list, two senses with one name, a unit that was a
name, a derivative with a jump of a turn, a hover that read two instants, everything deleted in one press.

    python -m pytest tests/e2e/test_frames_person.py -q
"""
import math
import os

import pytest

pytest.importorskip("playwright.sync_api")
from test_features import S, env, open_files, pg, sig  # noqa: E402,F401


def _mul(p, q):
    (a, b, c, d), (e, f, g, h) = p, q
    return (a * e - b * f - c * g - d * h, a * f + b * e + c * h - d * g, a * g - b * h + c * e + d * f, a * h + b * g - c * f + d * e)


def _files(d):
    """att_q1..q4: scalar last, body -> NED, its sign turned over between 20 and 30 s; 38 m/s along the body; the gyros in rad/s.
    ap.csv: the same angles in degrees (a yaw bias of 2), four times slower, wrapped to +-180."""
    r = math.radians
    ang = lambda t: (20 * math.sin(0.4 * t), 8 * math.sin(0.25 * t), 120 + 8 * t)      # noqa: E731
    with open(os.path.join(d, "sim.csv"), "w") as f:
        f.write("t,att_q1,att_q2,att_q3,att_q4,vel_n,vel_e,vel_d,gyro_p_rad_s,gyro_q_rad_s,gyro_r_rad_s,lat,lon,alt\n")
        for k in range(2000):
            t = k * 0.02
            ro, pi, ya = map(r, ang(t))
            w, x, y, z = _mul(_mul((math.cos(ya / 2), 0, 0, math.sin(ya / 2)), (math.cos(pi / 2), 0, math.sin(pi / 2), 0)), (math.cos(ro / 2), math.sin(ro / 2), 0, 0))
            s = -1 if 20 <= t < 30 else 1
            dr, dp, dy = r(8 * math.cos(0.4 * t)), r(2 * math.cos(0.25 * t)), r(8)
            p, q, v = dr - dy * math.sin(pi), dp * math.cos(ro) + dy * math.sin(ro) * math.cos(pi), -dp * math.sin(ro) + dy * math.cos(ro) * math.cos(pi)
            f.write(",".join(f"{c:.9g}" for c in (t, s * x, s * y, s * z, s * w, 38 * math.cos(pi) * math.cos(ya), 38 * math.cos(pi) * math.sin(ya), -38 * math.sin(pi),
                                                  p, q, v, 32 + t * 1e-4, 34.9 + t * 1e-4, 500 + t)) + "\n")
    with open(os.path.join(d, "ap.csv"), "w") as f:
        f.write("time_s,roll_deg,pitch_deg,heading_deg\n")
        for k in range(100):
            t = k * 0.4
            a = ang(t)
            f.write(f"{t:.2f},{a[0]:.6f},{a[1]:.6f},{(a[2] + 2 + 180) % 360 - 180:.6f}\n")


@pytest.fixture()
def two(pg):
    _files(pg.env["data"])
    open_files(pg, "sim.csv", "ap.csv")
    pg.evaluate("window.__sv.setState({ startOpen: false })")
    return pg


def _made(pg):
    return S(pg, "(s.runs.find(r => r.format === 'derived') || {signals: []}).signals.map(x => ({ name: x.name, unit: x.unit, op: x.op, params: x.params, id: x.id }))")


def _create(pg, fn=None):
    pg.evaluate("window.__sv.setState({ panel: 'analysis' })")
    pg.locator(".kind-select").select_option("vector")
    if fn:
        pg.locator(".anc-fn").select_option(fn)


def _pick(pg, n, name):
    pg.locator(".anc-vector .picker-btn").nth(n).click()
    pg.keyboard.type(name)
    pg.locator(".picker-pop .pick-item", has_text=name).first.click()


def test_the_quaternion_is_asked_about_once_and_known_after(two):
    pg = two
    ask = pg.locator(".quat-ask")
    ask.wait_for(timeout=20000)
    said = "".join(c for c in ask.inner_text() if not "\u2066" <= c <= "\u2069")
    assert "att_q1 … att_q4 are a quaternion" in said and "The scalar is last (att_q4)" in said and "from body to reference" in said, said
    assert "as the gyros measured" in said and "38, 0, 0" in said and "change sign 2 times" in said, said
    pg.evaluate("""() => { const st = window.__sv.state(), r = st.runs.find(x => x.name === 'sim.csv').id; st.commit((ws) => { const p = ws.tabs[0].plots[0]; p.mode = '3d'; p.signals = [];
      p.objects = [{ id: 'o', name: 'sim', kind: 'uav', color: '#2266cc', trail: true, attitudeSource: 'motion', lat: r + '/lat', lon: r + '/lon', alt: r + '/alt' }]; return ws; }); }""")
    ask.locator(".qa-yes").click()
    ask.wait_for(state="detached")
    pg.wait_for_function("window.__sv.state().ws.tabs[0].plots[0].objects[0].qw?.endsWith('att_q4')", timeout=10000)
    o = S(pg, "s.ws.tabs[0].plots[0].objects[0]")
    assert [o[k].split("/")[1] for k in ("qx", "qy", "qz")] == ["att_q1", "att_q2", "att_q3"] and "attitudeSource" not in o
    # everywhere after: one pick in Create fills the four, with what was answered
    _create(pg, "attconv")
    pg.locator(".anc-vector .seg button", has_text="Quaternion").click()
    _pick(pg, 0, "att_q3")
    assert [x.strip() for x in pg.locator(".anc-vector .picker-val").all_inner_texts()] == ["att_q1", "att_q2", "att_q3", "att_q4"]
    assert pg.locator(".att-qlast").is_checked() and not pg.locator(".att-rev").is_checked()


def test_a_form_is_still_there_after_the_data_list_and_two_senses_have_two_names(two):
    pg = two
    pg.locator(".quat-ask .qa-yes").click()
    _create(pg, "attconv")
    pg.locator(".anc-vector .seg button", has_text="Quaternion").click()
    assert "Choose w…" in pg.locator(".anc-vector").inner_text()
    _pick(pg, 0, "att_q1")
    pg.evaluate("window.__sv.setState({ panel: 'data' })")
    pg.wait_for_timeout(300)
    pg.evaluate("window.__sv.setState({ panel: 'analysis' })")
    assert pg.locator(".kind-select").input_value() == "vector"
    assert [x.strip() for x in pg.locator(".anc-vector .picker-val").all_inner_texts()] == ["att_q1", "att_q2", "att_q3", "att_q4"]
    # the panel stays where it is while a picker is open
    left = pg.locator(".kind-select").bounding_box()["x"]
    pg.locator(".anc-vector .picker-btn").first.click()
    pg.wait_for_timeout(200)
    assert pg.locator(".kind-select").bounding_box()["x"] == left
    pg.keyboard.press("Escape")
    pg.locator(".anc-create").click()
    pg.wait_for_function("(window.__sv.state().runs.find(r => r.format === 'derived')?.signals.length ?? 0) >= 3")
    assert [m["unit"] for m in _made(pg)] == ["deg"] * 3
    pg.locator(".att-rev").check()                                             # the wrong sense, on purpose
    pg.locator(".anc-create").click()
    pg.wait_for_function("(window.__sv.state().runs.find(r => r.format === 'derived')?.signals.length ?? 0) >= 6")
    chips = pg.locator(".plot .nm").all_inner_texts()
    assert len(set(chips)) == len(chips), chips
    assert any("(reference → body)" in c for c in chips) and any("(body → reference)" in c for c in chips), chips
    conv = pg.locator(".dsig-conv").all_inner_texts()
    assert any("scalar last" in c and "reference → body" in c and "3-2-1, deg" in c for c in conv), conv


def test_rates_course_and_units_are_ready_made(two):
    pg = two
    pg.locator(".quat-ask .qa-yes").click()
    pg.keyboard.press("Control+k")
    pg.locator(".palette input, .cmdk input, [role=dialog] input").first.fill("euler rate")
    pg.locator("[role=option], .cmd-row, .pal-row", has_text="rates of roll, pitch, yaw").first.click()
    assert pg.locator(".anc-fn").input_value() == "eulerrates"
    _pick(pg, 0, "gyro_p_rad_s")
    pg.locator(".anc-vector .seg button", has_text="Quaternion").click()
    _pick(pg, 3, "att_q1")
    pg.locator(".anc-create").click()
    pg.wait_for_function("(window.__sv.state().runs.find(r => r.format === 'derived')?.signals.length ?? 0) >= 3")
    pg.locator(".anc-fn").select_option("course")
    pg.wait_for_timeout(200)
    pg.evaluate("window.__sv.setState({ panel: 'data' })"); pg.evaluate("window.__sv.setState({ panel: 'analysis' })")
    for i, n in enumerate(("vel_n", "vel_e", "vel_d")):
        _pick(pg, i, n)
    pg.locator(".anc-create").click()
    pg.wait_for_function("(window.__sv.state().runs.find(r => r.format === 'derived')?.signals.length ?? 0) >= 6")
    by = {m["name"].split(".")[-1]: m for m in _made(pg)}
    assert by["yaw_rate"]["unit"] == "rad/s" and by["course"]["unit"] == "deg" and set(by) == {"roll_rate", "pitch_rate", "yaw_rate", "ground_speed", "course", "flight_path"}


def test_the_hover_reads_both_files_at_one_instant_and_a_heading_has_a_rate_without_a_jump(two):
    pg = two
    r = pg.evaluate("""async () => { const s = window.__sv.state(), id = n => s.runs.find(r => r.name === n).id; const q = [1,2,3,4].map(k => id('sim.csv') + '/att_q' + k);
      const make = async (op, sources, params, name, unit) => { const r = await fetch('/api/derived', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ op, sources, params, name, unit }) }).then(r => r.json());
        window.__sv.setState({ runs: r.runs }); return r.id; };
      const yaw = await make('vector', q, { fn: 'attconv', att: 'quat', qlast: true, out: 'euler', out_order: '321', unit: 'deg', axis: 2, group: 'g' }, 'g.yaw');
      const h = id('ap.csv') + '/heading_deg', rate = await make('derivative', [h], {}, '', 'auto');
      const st = window.__sv.state(), line = (sig, color) => ({ sig, color, width: 1.5, scale: 1, offset: 0 });
      st.commit((ws) => { const p = ws.tabs[0].plots[0]; p.mode = 'time'; p.signals = [line(yaw, '#1F6FC5'), line(h, '#D55E00')]; return ws; });
      return { yaw, h, rate }; }""")
    rate = next(m for m in _made(pg) if m["id"] == r["rate"])
    assert rate["params"].get("angle") == [360] and "deg/s" in (rate["unit"] or rate["name"])
    pg.wait_for_selector(".plot .u-over")
    pg.wait_for_timeout(1200)
    b = pg.locator(".plot .u-over").first.bounding_box()
    off = []
    for k in range(12):
        pg.mouse.move(b["x"] + b["width"] * (0.12 + 0.011 * k), b["y"] + b["height"] / 2)
        pg.wait_for_timeout(120)
        v = S(pg, "s.hover && s.hover.vals")
        if v and v[r["yaw"]] is not None and v[r["h"]] is not None:
            off.append((v[r["h"]] - v[r["yaw"]] + 180) % 360 - 180)
    assert len(off) > 6 and max(abs(x - 2) for x in off) < 0.01, off            # the bias is 2.00 at every place, not 2.3 at some


def test_deleting_everything_made_asks_by_name_and_count(two):
    pg = two
    pg.evaluate("""async () => { const s = window.__sv.state(), h = s.runs.find(r => r.name === 'ap.csv').id; for (const op of ['abs', 'negate']) { const r = await fetch('/api/derived', { method: 'POST',
      headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ op, sources: [h + '/roll_deg'], params: {}, name: op + '_roll' }) }).then(r => r.json()); window.__sv.setState({ runs: r.runs }); }
      window.__sv.setState({ panel: 'analysis' }); }""")
    pg.locator(".bulk-undo button", has_text="Delete all derived").click()
    ask = pg.locator(".dialog", has_text="abs_roll")
    ask.wait_for(timeout=5000)
    assert "2 made signals" in ask.inner_text() and "negate_roll" in ask.inner_text() and len(_made(pg)) == 2
    ask.locator("button", has_text="Cancel").click()
    assert len(_made(pg)) == 2


def test_a_quaternion_written_the_other_way_turns_the_map_the_right_way_and_one_nothing_shows_is_asked(pg):
    d = pg.env["data"]
    _files(d)
    rows = [ln.split(",") for ln in open(os.path.join(d, "sim.csv")).read().split("\n")[:-1]]
    with open(os.path.join(d, "rev.csv"), "w") as f:                                  # reference -> body: the vector part negated
        f.write("\n".join(",".join([*r[:1], *(v if i == 0 else f"{-float(v):.9g}" for v in r[1:4]), *r[4:]]) for i, r in enumerate(rows)) + "\n")
    with open(os.path.join(d, "bare.csv"), "w") as f:                                 # nothing beside the four
        f.write("\n".join(",".join(r[:5]) for r in rows).replace("att_q", "nav_q") + "\n")          # (other names: the answer above is kept for att_q1..4)
    open_files(pg, "rev.csv")
    pg.evaluate("window.__sv.setState({ startOpen: false })")
    ask = pg.locator(".quat-ask")
    ask.wait_for(timeout=20000)
    assert "from reference to body" in ask.inner_text() and "38, 0, 0" in ask.inner_text(), ask.inner_text()
    pg.evaluate("""() => { const st = window.__sv.state(), r = st.runs[0].id; st.commit((ws) => { const p = ws.tabs[0].plots[0]; p.mode = '3d'; p.signals = [];
      p.objects = [{ id: 'o', name: 'rev', kind: 'uav', color: '#2266cc', trail: true, attitudeSource: 'motion', lat: r + '/lat', lon: r + '/lon', alt: r + '/alt' }]; return ws; }); }""")
    ask.locator(".qa-yes").click()
    pg.wait_for_function("window.__sv.state().ws.tabs[0].plots[0].objects[0].qw?.startsWith('derived/')", timeout=15000)
    o = S(pg, "s.ws.tabs[0].plots[0].objects[0]")
    r = S(pg, "s.runs[0].id")
    v = pg.evaluate("ids => fetch('/api/cursor', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ signals: ids, t: 4 }) }).then(r => r.json())",
                    [o["qw"], o["qx"], o["qy"], o["qz"], *(f"{r}/att_q{k}" for k in (4, 1, 2, 3))])["values"]
    v = list(v.values())
    assert v[:4] == pytest.approx([v[4], -v[5], -v[6], -v[7]], abs=1e-6) and abs(v[7]) > 0.5         # made from body to reference: the vector part negated back
    open_files(pg, "bare.csv")
    ask = pg.locator(".quat-ask", has_text="nothing else in the recording shows")
    ask.wait_for(timeout=20000)
    assert ask.locator(".qa-yes").count() == 0 and ask.locator(".qa-change").count() == 1


def test_deleting_everything_made_and_undo_brings_everything_back(two):
    """The question and the server's Undo together: what is made of a made one, an edit on it, the plots, their order; and again."""
    pg = two
    pg.evaluate("""async () => { const s = window.__sv.state(), h = s.runs.find(r => r.name === 'ap.csv').id, post = (u, b) => fetch(u, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(b) }).then(r => r.json());
      await post('/api/derived', { op: 'abs', sources: [h + '/roll_deg'], params: {}, name: 'one' }); await post('/api/derived', { op: 'negate', sources: ['derived/one'], params: {}, name: 'two' });
      const r = await post('/api/derived', { op: 'abs', sources: [h + '/pitch_deg'], params: {}, name: 'three' }); window.__sv.setState({ runs: r.runs, panel: 'analysis' });
      window.__sv.state().commit((ws) => { ws.tabs[0].plots[0].signals = ['derived/one', 'derived/two'].map((sig) => ({ sig, color: '#aa3377', width: 1.5, scale: 1, offset: 0 })); return ws; }); }""")
    sigs = "s.ws.tabs[0].plots[0].signals.map(x => x.sig)"
    for how in ("message", "keys"):
        pg.locator(".bulk-undo button", has_text="Delete all derived").click()
        pg.locator(".dialog .btn", has_text="made signal").click()
        pg.wait_for_function("!(window.__sv.state().runs.find(r => r.format === 'derived')?.signals ?? []).length")
        assert S(pg, sigs) == []
        if how == "message":
            pg.locator(".toast", has_text="derived signal").locator("button", has_text="Undo").click()
        else:
            pg.locator(".plot").first.hover()
            pg.keyboard.press("Control+z")
        pg.wait_for_function("(window.__sv.state().runs.find(r => r.format === 'derived')?.signals ?? []).length === 3", timeout=15000)
        assert [m["name"] for m in _made(pg)] == ["one", "two", "three"] and S(pg, sigs) == ["derived/one", "derived/two"]


def test_two_quaternions_held_number_by_number_offer_the_angle_between_them(pg):
    """The same attitude in two files, one with all its signs turned over: q4 - q4 is up to 2, the angle between them is 0."""
    _files(pg.env["data"])
    d = pg.env["data"]
    rows = [ln.split(",") for ln in open(os.path.join(d, "sim.csv")).read().split("\n")[:-1]]
    with open(os.path.join(d, "sim2.csv"), "w") as f:
        f.write("\n".join(",".join([r[0], *(v if i == 0 else f"{-float(v):.9g}" for v in r[1:5]), *r[5:]]) for i, r in enumerate(rows)) + "\n")
    open_files(pg, "sim.csv", "sim2.csv")
    pg.evaluate("window.__sv.setState({ startOpen: false })")
    pg.locator(".quat-ask .qa-yes").click()
    pg.wait_for_function("window.__sv.state().quatAsk.length === 0", timeout=5000)     # one question for the two files: the same names, the same reading
    pg.wait_for_timeout(2500)                                                     # (the vectors' chunk loads on idle)
    ids = S(pg, "s.runs.filter(r => r.format !== 'derived').map(r => r.id + '/att_q4')")
    line = "(sig, i) => ({ sig, color: i ? '#D55E00' : '#1F6FC5', width: 1.5, scale: 1, offset: 0 })"
    pg.evaluate("ids => window.__sv.state().commit((ws) => { ws.tabs[0].plots[0].signals = ids.map(" + line + "); return ws; })", ids)
    # the plot that holds both
    pg.keyboard.press("Control+k")
    pg.locator("[role=dialog] input").first.fill("angle between two quaternions")
    pg.locator(".pal-item[data-cmd='sel-quat-angle']").wait_for()
    pg.keyboard.press("Escape")
    pg.locator(".plot .iconbtn[aria-haspopup], .plot-head .iconbtn").last.click()
    menu = pg.locator(".menu")
    if not menu.get_by_text("Angle between the attitudes").count():
        menu.get_by_text("Lines", exact=False).first.hover()
    pg.get_by_text("Angle between the attitudes").first.click()
    pg.wait_for_function("(window.__sv.state().runs.find(r => r.format === 'derived')?.signals ?? []).length === 1", timeout=15000)
    m = _made(pg)[0]
    assert m["unit"] == "deg" and m["params"]["fn"] == "attangle" and "·A" in m["name"] and "·B" in m["name"], m
    v = pg.evaluate("id => fetch('/api/cursor', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ signals: [id], t: 7 }) }).then(r => r.json())", m["id"])["values"][m["id"]]
    assert abs(v) < 1e-3
    # Compare: the card of the signal chosen
    pg.evaluate("window.__sv.setState({ panel: 'compare' })")
    pg.locator(".sim-row", has_text="att_q4").first.click(timeout=30000)
    pg.locator(".cmp-quat", has_text="same attitude").wait_for(timeout=15000)
    pg.locator(".cmp-quat-angle").click()
    pg.wait_for_function("(window.__sv.state().runs.find(r => r.format === 'derived')?.signals ?? []).filter(x => x.params?.fn === 'attangle').length === 2", timeout=15000)
