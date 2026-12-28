"""What every operation on signals answers, written down before it was described by a card (ARCH-3): the name of the result,
its params, unit, report, values, or the words of the refusal. test_operations_same.py holds the code to it.

    cd backend && python tests/operations_recorder.py tests/data/operations_1_64.json     # only to ADD an operation"""
import json
import math
import os
import sys
import tempfile

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
UPD = [{}, {"update": {"hz": 2}}, {"update": {"hz": 12.5}}, {"update": {"hz": 0}}]
ONE = [("derivative", UPD), ("integral", [*UPD, {"nan": "skip"}, {"nan": "bridge"}, {"nan": "legacy"}, {"nan": "nonsense"}, {"per": "h"}]),
       ("abs", [{}]), ("negate", [{}]), ("normalize", [{}]),
       ("affine", [{}, {"gain": 2.5, "bias": -3}, {"gain": -1, "bias": 0}, {"gain": 1, "bias": 4}]),
       ("smooth", [{}, {"seconds": 0.5}, {"seconds": 0}, {"window": 7}, {"seconds": 0.5, "sampling": "samples"}]),
       ("rms", [{}, {"seconds": 0.5}, {"seconds": -1}, {"window": 7}]),
       ("lowpass", [{}, {"cutoff": 2}, {"cutoff": 2, "sampling": "samples"}, {"cutoff": 900}]),
       ("highpass", [{"cutoff": 2}, {"cutoff": 0}])]
TWO = [("sub", [{}, {"wrap": 360}, {"wrap": "2pi"}, {"wrap": 90}]), *[(o, [{}, {"alignment": "nearest"}, {"hold": False}]) for o in ("add", "mul", "div", "absdiff")]]
MANY = [(o, [{}, {"nan": "skip"}, {"nan": "legacy"}, {"nan": "bridge"}, {"alignment": "nearest"}]) for o in ("mean", "sum", "min", "max", "norm", "rmsof")]
MANY += [("vecsmooth", [{}, {"window": 1}, {"window": 1, "axis": 1}, {"window": 0.6, "axis": 1, "kind": "lla"}, {"window": 1, "axis": 2, "alignment": "nearest"}, {"window": 0}]),
         *[(o, [{"hold": False}, {"holes": False}, {"angle": [360, None]}]) for o in ("mean", "min", "norm")]]
SINGLE = [["even [m/s]"], ["uneven"], ["holes [deg]"], ["heading [deg]"], ["rate [lb/h]"], ["const"], ["mode"]]
PAIRS = [["even [m/s]", "uneven"], ["heading [deg]", "holes [deg]"], ["even [m/s]", "const"], ["even [m/s]", "mode"], ["mode", "even [m/s]"], ["heading [deg]", "heading2 [deg]"]]
SETS = [["even [m/s]", "uneven", "const"], ["holes [deg]", "heading [deg]", "even [m/s]"], ["even [m/s]", "mode"], ["even [m/s]"]]


def files(folder: str):
    """Four small recordings with what makes an operation hard: uneven steps and a pause, missing values, an angle through its
    wrap, zeros, a state. Fixed numbers, no random."""
    t = np.arange(60) * 0.1
    u = np.r_[np.cumsum(0.05 + 0.04 * (np.arange(30) % 3)), 4 + np.arange(20) * 0.07]
    even = 3 * np.sin(1.7 * t) + 0.4 * t
    holes = even * 2
    holes[[0, 11, 12, 13, 40]] = np.nan
    cols = {"a": {"even [m/s]": even, "holes [deg]": holes, "heading [deg]": (340 + 9 * t * t) % 360, "heading2 [deg]": (350 + 5 * t) % 360,
                  "rate [lb/h]": 100 + 10 * np.cos(t), "const": np.where(t < 3, 0.0, 2.0), "mode": np.where(t < 2, 0, np.where(t < 4, 3, 5))},
            "b": {"uneven": np.cos(2 * u) + 0.1 * u}}
    out = {}
    for name, c in cols.items():
        x = t if name == "a" else u
        p = os.path.join(folder, f"{name}.csv")
        with open(p, "wb") as f:
            f.write((",".join(["Time", *c]) + "\n").encode())
            for i in range(len(x)):
                f.write((",".join([repr(float(x[i]))] + ["" if math.isnan(v[i]) else repr(float(v[i])) for v in c.values()]) + "\n").encode())
        out[name] = p
    return out


def _plain(v):
    if isinstance(v, dict):
        return {str(k): _plain(x) for k, x in sorted(v.items())}
    if isinstance(v, (list, tuple, np.ndarray)):
        return [_plain(x) for x in v]
    if isinstance(v, (bool, np.bool_)):
        return bool(v)
    if isinstance(v, (float, np.floating)):
        return None if not math.isfinite(v) else float(f"{float(v):.10g}")
    return int(v) if isinstance(v, np.integer) else v


def record() -> dict:
    from app.store import Store
    from svcore.analysis import OpError
    out = {}
    with tempfile.TemporaryDirectory() as d:
        st = Store()
        at = {}
        for p in files(d).values():
            r = st.open_file(p)
            rid = r.id
            at.update({n: f"{rid}/{n}" for n in st.runs[rid].run.signals})
        ask = [(o, s, p) for ops, sets in ((ONE, SINGLE), (TWO, PAIRS), (MANY, SETS)) for o, ps in ops for s in sets for p in ps]
        ask += [(o, [s, "const"], {"update": {"flag": True}}) for o in ("derivative", "integral") for s in ("even [m/s]", "heading [deg]")]
        ask += [("abs", PAIRS[0], {}), ("nothing", ["const"], {})]
        for op, names, params in ask:
            for how in ("new", "legacy", "auto"):
                key = f"{op}|{'+'.join(names)}|{json.dumps(params, sort_keys=True)}|{how}"
                try:
                    x = st.add_derived(op, [at[n] for n in names], dict(params), None, how == "legacy", "auto" if how == "auto" else None)
                except (OpError, KeyError) as e:
                    out[key] = {"error": str(e)}
                    continue
                t, y = st.signal(f"derived/{x.name}")
                out[key] = {"name": x.name, "formula": x.formula(st.short_name), "params": _plain(x.params), "unit": st._made_unit(x.name),
                            "report": _plain(x.report), "t": _plain(np.asarray(t, float)[[0, -1]]) if len(t) else [], "n": len(t), "y": _plain(np.asarray(y, float))}
                st.remove_derived(x.name)
    return out


if __name__ == "__main__":
    sys.path.insert(0, os.environ.get("SV_BACKEND") or os.path.dirname(HERE))
    got = record()
    with open(sys.argv[1], "wb") as f:
        f.write((json.dumps(got, ensure_ascii=False, separators=(",", ":")).replace('},"', '},\n"') + "\n").encode())
    print(len(got), "answers,", sum("error" in v for v in got.values()), "refusals")
