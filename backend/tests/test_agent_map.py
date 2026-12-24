"""AG8: a map from the command line and Python - the names file's objects (as the app), objects by their signals,
places, a title, KML, and a plot as an interactive page."""
import json
import os

import numpy as np
import pytest

import signalviewer as sv
from signalviewer.cli import main

EX = os.path.join(os.path.dirname(__file__), "..", "..", "examples")


@pytest.fixture()
def drive(tmp_path):
    """A recording whose position the names do not tell (p_a / p_b)."""
    t = np.arange(0, 60, 0.1)
    np.savetxt(tmp_path / "drive.csv", np.c_[t, 32.0 + t * 1e-4, 34.8 + t * 2e-4, 10 + 0 * t], delimiter=",",
               header="Time,p_a,p_b,height", comments="", fmt="%.7f")
    return tmp_path / "drive.csv"


def test_no_object_until_named(drive, capsys):
    assert sv.load(str(drive)).objects(all=True) == []
    assert main(["map", str(drive), "--out", str(drive.with_suffix(".png")), "--json"]) == 1
    assert "--object" in json.loads(capsys.readouterr().out)["error"]


def test_the_names_file_beside_it_names_the_object(drive, capsys):
    (drive.parent / "drive.names.json").write_text(json.dumps({"objects": [{"name": "Truck", "lat": "p_a", "lon": "p_b"}]}))
    objs = sv.load(str(drive)).objects()
    assert [o["name"] for o in objs] == ["Truck"] and objs[0]["why"]["class"] == {"names": True}
    assert main(["objects", str(drive), "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["objects"][0]["name"] == "Truck"


def test_an_object_by_its_signals_on_the_map_with_places(drive, tmp_path, capsys):
    places = tmp_path / "places.csv"
    places.write_bytes(b"name,lat,lon\nGate,32.002,34.803\n")
    out = tmp_path / "map.html"
    assert main(["map", str(drive), "--object", "Truck=p_a,p_b,height", "--places", str(places), "--title", "Test drive",
                 "--out", str(out), "--json"]) == 0
    d = json.loads(capsys.readouterr().out)
    assert d["objects"] == ["Truck"] and d["places"] == 1
    page = out.read_text(encoding="utf-8")
    assert "Test drive" in page and "Gate" in page
    png = tmp_path / "map.png"
    assert main(["map", str(drive), "--object", "Truck=p_a,p_b", "--cursor", "30", "--out", str(png)]) == 0
    assert png.read_bytes()[:4] == b"\x89PNG"
    assert "three.js" in page                                 # the map is the 3D scene, asked for or not
    assert main(["map", str(drive), "--object", "Truck=p_a,p_b", "--3d", "--above", "--out", str(png)]) == 0      # an older script's flag; from above
    assert png.read_bytes()[:4] == b"\x89PNG"
    kml = tmp_path / "map.kml"
    assert main(["map", str(drive), "--object", "Truck=p_a,p_b,height", "--out", str(kml)]) == 0
    assert "<kml" in kml.read_text(encoding="utf-8") and "Truck" in kml.read_text(encoding="utf-8")
    assert main(["map", str(drive), "--object", "Truck=p_a", "--out", str(png)]) == 1          # NAME=LAT,LON at least


def test_add_object_from_python_and_compare(drive):
    rec = sv.load(str(drive))
    o = rec.add_object("Truck", lat="p_a", lon="p_b", alt="height")
    assert o["frame"] == "lla" and o["signals"]["alt"] == "height"
    nav = rec.object("Truck")
    assert nav["lat"][0] == pytest.approx(32.0)


def test_plot_as_an_interactive_page(tmp_path):
    out = tmp_path / "p.html"
    assert main(["plot", os.path.join(EX, "run_012.csv"), "--signals", "RPM, Speed", "--out", str(out)]) == 0
    page = out.read_text(encoding="utf-8")
    assert page.lstrip().lower().startswith("<!doctype html") and "RPM" in page
