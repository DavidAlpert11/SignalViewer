"""RB-1: a failed save answers with which file, why and what to do (409), not "Unexpected error: [Errno 28] ...
/.out.7340-1401.tmp.csv ... report it" (500): one handler for OSError (app/main.py, app.common.write_error_text)."""
import errno
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from fastapi.testclient import TestClient  # noqa: E402

from app.common import write_error_text  # noqa: E402
from app.main import app  # noqa: E402
from study_clock import no_waiting  # noqa: F401

client = TestClient(app, raise_server_exceptions=False)


def test_the_words_name_the_file_asked_for_not_the_temporary_one():
    tmp = os.path.join("/data", "out", ".report.7340-140174369482432.tmp.csv")
    full = write_error_text(OSError(errno.ENOSPC, "No space left on device", tmp))
    assert full and os.path.join("/data", "out", "report.csv") in full and ".tmp" not in full and "disk is full" in full and "Free space" in full
    ro = write_error_text(PermissionError(errno.EACCES, "Permission denied", tmp))
    assert ro and "cannot be written to" in ro and "Choose another folder" in ro
    long = write_error_text(OSError(errno.ENAMETOOLONG, "File name too long", "/x/." + "n" * 250 + ".1-2.tmp.svsession"))
    assert long and "too long" in long and "shorter name" in long and "260 characters" in long
    assert write_error_text(FileNotFoundError(errno.ENOENT, "No such file", "/x/y")) is None


def test_a_session_saved_under_a_name_too_long_says_so(tmp_path):
    r = client.post("/api/session/save", json={"path": str(tmp_path / ("n" * 300 + ".svsession")), "state": {}})
    assert r.status_code == 409
    assert "too long" in r.json()["detail"] and "Unexpected error" not in r.json()["detail"] and ".tmp" not in r.json()["detail"]
