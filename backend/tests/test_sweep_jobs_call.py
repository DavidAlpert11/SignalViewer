"""LF2 (c): a Sweeps question as a background job (`sweepCall`) answers as the call itself does; a bad question is
said as the job's error."""
import time

from fastapi.testclient import TestClient

from app.main import app

C = TestClient(app, base_url="http://127.0.0.1")


def _wait(jid):
    for _ in range(300):
        j = C.get(f"/api/jobs/{jid}").json()
        if j["state"] != "running":
            return j
        time.sleep(0.02)
    raise AssertionError("the job did not end")


def test_summary_and_evaluate_as_jobs(tmp_path):
    p = tmp_path / "t.csv"
    p.write_text("a,b,y\n" + "".join(f"{i % 3},{i % 2},{i * 0.5}\n" for i in range(30)))
    t = C.post("/api/sweep/open", json={"path": str(p)}).json()
    roles = {"a": "param", "b": "param", "y": "output"}
    direct = C.post("/api/sweep/summary", json={"id": t["id"], "roles": roles}).json()
    j = _wait(C.post("/api/jobs", json={"kind": "sweepCall", "body": {"call": "summary", "body": {"id": t["id"], "roles": roles}}}).json()["id"])
    assert j["state"] == "done" and j["result"] == direct
    j = _wait(C.post("/api/jobs", json={"kind": "sweepCall", "body": {"call": "summary", "body": {"id": t["id"], "roles": {"a": "nope"}}}}).json()["id"])
    assert j["state"] == "error" and "Unknown role" in j["error"]
    assert C.post("/api/jobs", json={"kind": "sweepCall", "body": {"call": "drop", "body": {}}}).status_code == 400
