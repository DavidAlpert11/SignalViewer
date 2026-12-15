"""GN5: the mixer's round trip - svcore/chain_mix.py and chain.mixer_round_trip on known mixers"""
import numpy as np

from svcore import chain as ch
from svcore import chain_mix as cm

AX = ("roll", "pitch", "yaw", "thrust")
QUAD = {"m1": {"x": 0.2, "y": 0.2, "spin": 1}, "m2": {"x": -0.2, "y": -0.2, "spin": 1},
        "m3": {"x": 0.2, "y": -0.2, "spin": -1}, "m4": {"x": -0.2, "y": 0.2, "spin": -1}}


def flat(d):
    return {f"mixer.{o}.{k}": v for o, c in d.items() for k, v in c.items()}


def test_geometry_quad_x_round_trip_is_each_axis_alone():
    ref = cm.model_mixer({"mass": 2.0, **flat(QUAD)}, AX)
    assert ref["form"] == "geometry"
    M = np.array([[ref["rows"][o][a] for a in AX] for o in QUAD])
    # a motor on the right (y > 0) gives less to roll right; at the front (x > 0) more to pitch up
    assert ref["rows"]["m1"]["roll"] < 0 and ref["rows"]["m1"]["pitch"] > 0
    rt = cm.round_trip(M, AX)
    assert rt["rank"] == 4 and not rt["lost"] and max(x["leak"] for x in rt["axes"]) < 1e-9


def test_two_outputs_alike_lose_an_axis():
    M = np.array([[1, 1, 0, 1], [1, 1, 0, 1], [-1, 1, 0, 1], [-1, 1, 0, 1.0]])     # yaw reaches nothing
    rt = cm.round_trip(M, AX)
    assert rt["rank"] < 4 and "yaw" in rt["lost"]


def test_match_finds_a_swap_and_a_reversed_axis():
    ref = {"left": {"roll": -1.0, "pitch": 1.0}, "right": {"roll": 1.0, "pitch": 1.0}, "rudder": {"yaw": 1.0}}
    ax = ("roll", "pitch", "yaw")
    good = {"act.left_cmd": {"roll": -2.0, "pitch": 3.0, "yaw": 0.0}, "act.right_cmd": {"roll": 2.0, "pitch": 3.0, "yaw": 0.0},
            "act.rudder_cmd": {"roll": 0.0, "pitch": 0.0, "yaw": 5.0}}
    r = cm.match(good, ref, ax)
    assert not r["swaps"] and all(x["sign"] == 1 for x in r["signs"])
    swapped = {"act.left_cmd": good["act.rudder_cmd"], "act.right_cmd": good["act.right_cmd"], "act.rudder_cmd": good["act.left_cmd"]}
    r = cm.match(swapped, ref, ax)
    assert {s["output"] for s in r["swaps"]} == {"act.left_cmd", "act.rudder_cmd"}
    rev = {k: {**v, "yaw": -v["yaw"]} for k, v in good.items()}
    r = cm.match(rev, ref, ax)
    assert [x["axis"] for x in r["signs"] if x["sign"] < 0] == ["yaw"]


def test_given_up_names_the_axis_lost_at_the_stops():
    rng = np.random.default_rng(1)
    M = np.array([[-1, 1, 1, 1], [1, -1, 1, 1], [1, 1, -1, 1], [-1, -1, -1, 1.0]])
    X = rng.normal(0, 0.2, (400, 4))
    X[:, 2] *= 3                                         # a yaw command too big for what is left
    Y = X @ M.T
    lim = 0.5
    Yc = np.clip(Y, -lim, lim)
    # a mixer that keeps roll / pitch / thrust and gives up yaw: re-solve without yaw where an output would clip
    sat = np.any(np.abs(Y) > lim, axis=1)
    Yg = Y.copy()
    Yg[sat] = X[sat][:, [0, 1, 3]] @ M[:, [0, 1, 3]].T
    r = cm.given_up(X, Yg, M, np.zeros(4), sat, AX)
    assert r["axis"] == "yaw" and r["achieved"] < 0.5
    assert cm.given_up(X, Yc, M, np.zeros(4), np.zeros(400, bool), AX) is None


def test_effect_sign_from_the_body_rates():
    t = np.arange(0, 60, 0.02)
    u = np.sin(0.7 * t) + 0.4 * np.sin(2.3 * t)
    w = np.zeros_like(t)
    for k in range(1, len(t)):                           # dw = 3 u - 2 w
        w[k] = w[k - 1] + 0.02 * (3 * u[k - 1] - 2 * w[k - 1])
    assert cm.effect_sign(t, {"roll": u}, {"roll": w})[0]["sign"] == 1
    assert cm.effect_sign(t, {"roll": u}, {"roll": -w})[0]["sign"] == -1


def _elevon(swap=False):
    t = np.arange(0, 100, 0.05)
    ins = {"roll": np.sin(0.5 * t), "pitch": 0.6 * np.cos(0.31 * t), "yaw": 0.3 * np.sin(0.9 * t)}
    outs = {"act.left_cmd": -ins["roll"] + ins["pitch"], "act.right_cmd": ins["roll"] + ins["pitch"], "act.rudder_cmd": ins["yaw"]}
    if swap:
        outs["act.left_cmd"], outs["act.rudder_cmd"] = outs["act.rudder_cmd"], outs["act.left_cmd"]
    sig = {f"r/mix.{a}": (t, v) for a, v in ins.items()}
    sig.update({f"r/{k}": (t, v) for k, v in outs.items()})
    m = {"inputs": {a: f"r/mix.{a}" for a in ins}, "outputs": [f"r/{k}" for k in outs]}
    return m, sig.__getitem__


def test_check_mixer_against_the_model():
    o = ch.options({})
    model = flat({"left": {"roll": -1.0, "pitch": 1.0}, "right": {"roll": 1.0, "pitch": 1.0}, "rudder": {"yaw": 1.0}})
    m, read = _elevon()
    els = {e["element"]: e for e in ch.check_mixer(m, read, o, model)}
    assert els["round trip"]["status"] == "ok" and els["against the model"]["status"] == "ok"
    m, read = _elevon(swap=True)
    e = {e["element"]: e for e in ch.check_mixer(m, read, o, model)}["against the model"]
    assert e["status"] == "error" and any(c == "mixSwap" for c, _ in e["why"])


def test_a_model_without_geometry_says_what_to_add():
    m, read = _elevon()
    e = {e["element"]: e for e in ch.check_mixer(m, read, ch.options({}), {"mass": 3.0})}["against the model"]
    assert e["status"] == "none" and e["why"][0][0] == "mixNoGeometry"
    e = {e["element"]: e for e in ch.check_mixer(m, read, ch.options({}), None)}["against the model"]
    assert e["why"][0][0] == "mixNoModel"
