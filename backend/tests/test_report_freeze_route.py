"""IV7b: an investigation case frozen into the report - /api/report/freeze builds its part once (the same `freeze` the
report parts module has) and answers its Markdown and its picture as an asset; a part that cannot be built is a 400
with the reader's reason."""
import os

from fastapi.testclient import TestClient

from app.main import app
from app.store import store

ROOT = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", ".."))
EX = os.path.join(ROOT, "examples", "param_change")


def test_freeze_answers_the_markdown_and_its_picture_in_both_languages():
    ra = store.open_file(os.path.join(EX, "pump_kt050.csv"), {}).id
    rb = store.open_file(os.path.join(EX, "pump_kt055.csv"), {}).id
    c = TestClient(app)
    try:
        r = c.post("/api/report/freeze", json={"ref": "parted pump_kt050 pump_kt055", "runs": [ra, rb]}).json()
        assert "motor.torque [N*m]" in r["markdown"] and "data:image" not in r["markdown"]
        (aid, pic), = r["assets"].items()
        assert f"(asset:{aid})" in r["markdown"] and pic["mime"] == "image/png" and pic["w"] > 100 and pic["data"]
        he = c.post("/api/report/freeze", json={"ref": "parted pump_kt050 pump_kt055", "runs": [ra, rb], "lang": "he"}).json()
        assert any("\u0590" <= ch <= "\u05ff" for ch in he["markdown"])
        ch = c.post("/api/report/freeze", json={"ref": "changed pump_kt055 | from 2, to 8", "runs": [ra, rb]}).json()
        assert "motor.torque" in ch["markdown"] and ch["assets"] == {}
        bad = c.post("/api/report/freeze", json={"ref": "changed pump_kt055", "runs": [ra, rb]})
        assert bad.status_code == 400 and bad.json()["detail"]
        assert c.post("/api/report/freeze", json={"ref": "tracking", "runs": [ra, rb]}).status_code == 400
    finally:
        store.remove(ra)
        store.remove(rb)
