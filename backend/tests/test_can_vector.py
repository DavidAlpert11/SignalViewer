"""REV B2: Vector BLF and ASAM MF4 CAN logs (the optional [can] extra: python-can, asammdf), CAN FD lines in a Vector
ASC log (our own reader) - the same signals as the candump log, damaged copies, and what the app says without the
extra."""
import builtins
import os
import shutil

import numpy as np
import pytest

import app.prefs as prefs
from app.store import LoadError, Store
from svcore.example_data import make_can_bus as mc

EX = os.path.join(os.path.dirname(__file__), "..", "..", "examples", "can_bus")


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    monkeypatch.setattr(prefs, "APP_DIR", str(tmp_path / "home"))
    return tmp_path


def _copy(tmp_path, name):
    shutil.copy(os.path.join(EX, "vehicle.dbc"), tmp_path / "vehicle.dbc")
    shutil.copy(os.path.join(EX, name), tmp_path / name)
    return tmp_path / name


@pytest.mark.parametrize("name", mc.VECTOR)
def test_blf_and_mf4_give_the_candump_logs_signals(tmp_path, name):
    pytest.importorskip("can")
    pytest.importorskip("asammdf")
    lr = Store().open_file(str(_copy(tmp_path, name)))
    ref = Store().open_file(os.path.join(EX, "vehicle.log")).run.signals
    s = lr.run.signals
    assert lr.load_report["format"] == name[-3:] and lr.load_report["dbc"] == ["vehicle.dbc"]
    assert set(s) == set(ref)
    for k in ("WheelSpeeds.fl [km/h]", "Motor.torque [Nm]", "Steering.angle [deg]"):
        if k not in s:
            continue
        n = len(s[k].data)
        assert n > 100 and np.allclose(s[k].data, ref[k].data[:n]) and np.allclose(s[k].time, ref[k].time[:n], atol=1e-5)
        assert s[k].time[-1] < mc.VECTOR_S
    assert s["Drive.gear"].labels == ref["Drive.gear"].labels
    assert lr.load_report["unknownIds"] == {"0x7df": 5, "0x7e8": 5}


@pytest.mark.parametrize("name", mc.VECTOR)
def test_a_damaged_copy_keeps_what_was_read_or_says_what_happened(tmp_path, name):
    pytest.importorskip("can")
    pytest.importorskip("asammdf")
    p = _copy(tmp_path, name)
    whole = p.read_bytes()
    p.write_bytes(whole[: len(whole) // 2])                            # cut half way (a copy that stopped)
    try:
        lr = Store().open_file(str(p))
        n = len(lr.run.signals["WheelSpeeds.fl [km/h]"].data)
        assert 0 < n < 30 / 0.02                                        # the frames before the cut, said so
        assert lr.load_report.get("cutOff") and name in lr.load_report["problem"]
    except LoadError as e:                                              # nothing readable: said, with what to do
        assert name in str(e) and "damaged" in str(e)
    p.write_bytes(b"\x00" * 64 + whole[64:200])                          # its header gone
    with pytest.raises(LoadError, match="damaged|not this format"):
        Store().open_file(str(p))


def test_an_mf4_measurement_file_opens_its_channels(tmp_path):
    pytest.importorskip("asammdf")
    from asammdf import MDF, Signal
    t = np.linspace(0, 1, 11)
    m = MDF(version="4.10")
    m.append([Signal(np.sin(t), t, name="Speed", unit="km/h"),
              Signal(np.arange(11) % 3, t, name="Gear", conversion={"val_0": 0, "text_0": "P", "val_1": 1, "text_1": "R",
                                                                     "val_2": 2, "text_2": "D"})])
    m.append([Signal(np.cos(t[::2]), t[::2], name="Speed", unit="m/s")])
    m.save(str(tmp_path / "meas.mf4"), overwrite=True)
    lr = Store().open_file(str(tmp_path / "meas.mf4"))                   # no .dbc needed
    s = lr.run.signals
    assert set(s) == {"Speed (0) [km/h]", "Speed (1) [m/s]", "Gear"}
    assert np.allclose(s["Speed (0) [km/h]"].data, np.sin(t)) and len(s["Speed (1) [m/s]"].time) == 6
    assert s["Gear"].labels == {0: "P", 1: "R", 2: "D"}


def test_without_the_extra_the_app_says_what_to_install(tmp_path, monkeypatch):
    real = builtins.__import__

    def no_can(name, *a, **kw):
        if name in ("can", "asammdf") or name.startswith(("can.", "asammdf.")):
            raise ImportError(name)
        return real(name, *a, **kw)
    monkeypatch.setattr(builtins, "__import__", no_can)
    p = tmp_path / "x.blf"
    p.write_bytes(b"LOGG" + b"\x00" * 200)
    with pytest.raises(LoadError) as e:
        Store().open_file(str(p))
    assert e.value.code == "needsCan" and e.value.params == {"name": "x.blf"}
    assert "[can]" in str(e.value) and "pip install" in str(e.value)


def test_can_fd_lines_in_a_vector_asc_log(tmp_path):
    from svcore.can_loader import _frames_text
    (tmp_path / "car.dbc").write_text('BO_ 2566848528 Fd: 12 N\n SG_ A : 0|16@1+ (0.5,0) [0|1000] "V" N\n'
                                      ' SG_ B : 80|16@1+ (1,0) [0|65535] "" N\n'
                                      'BO_ 291 Cls: 8 N\n SG_ C : 0|8@1+ (1,0) [0|255] "" N\n', encoding="utf-8")
    lines = ["date Thu Dec 10 23:18:11.488 2026", "base hex  timestamps absolute",
             "Begin Triggerblock Thu Jan 01 00:00:01.0 1970", " 0.000000 Start of measurement"]
    for k in range(4):
        data = (2 * k + 10).to_bytes(2, "little") + bytes(8) + (300 + k).to_bytes(2, "little")
        name = " FdMsg " if k % 2 else " "                              # a symbolic name is optional
        lines.append(f" {0.1 * k:.6f} CANFD   1 Rx   18FF0010x{name}  1 0 9 12 " + " ".join("%02X" % b for b in data)
                     + "        0    0     3000        0        0        0        0        0")
        lines.append(f" {0.1 * k + 0.05:.6f} 1  123             Rx   d 8 {k:02X} 00 00 00 00 00 00 00")
    lines.append(" 0.900000 CANFD   1 Rx   123  1 0 9 12 00 01")                # cut short: not a frame
    lines.append("End TriggerBlock")
    (tmp_path / "fd.asc").write_text("\n".join(lines) + "\n", encoding="utf-8")
    frames, fmt = _frames_text((tmp_path / "fd.asc").read_text())
    assert fmt == "asc" and len(frames) == 8
    s = Store().open_file(str(tmp_path / "fd.asc")).run.signals
    assert np.allclose(s["Fd.A [V]"].data, [5, 6, 7, 8]) and np.allclose(s["Fd.B"].data, [300, 301, 302, 303])
    assert np.allclose(s["Cls.C"].data, [0, 1, 2, 3])
