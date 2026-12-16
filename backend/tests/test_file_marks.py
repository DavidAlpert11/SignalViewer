"""T46: every open data file has a colour and a short tag; kept by id, patchable, restored."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from app.store import FILE_COLORS, store  # noqa: E402

client = TestClient(app)


def _csv(path, k=1.0):
    path.write_text("t,v\n" + "".join(f"{i},{i * k}\n" for i in range(5)))
    return str(path)


def _open(*paths):
    r = client.post("/api/files/open", json={"paths": list(paths)}).json()
    return [o["id"] for o in r["opened"]]


def _close_all():
    for rid in list(store.order):
        client.delete(f"/api/runs/{rid}")


def test_tags_and_colours_in_order_and_reused(tmp_path):
    _close_all()
    try:
        ids = _open(_csv(tmp_path / "a.csv"), _csv(tmp_path / "b.csv"), _csv(tmp_path / "c.csv"))
        runs = {r["id"]: r for r in client.get("/api/runs").json()}
        assert [runs[i]["tag"] for i in ids] == ["A", "B", "C"]
        assert [runs[i]["color"] for i in ids] == FILE_COLORS[:3]
        client.delete(f"/api/runs/{ids[0]}")                       # A closed: the next file gets A again
        new = _open(_csv(tmp_path / "d.csv"))[0]
        runs = {r["id"]: r for r in client.get("/api/runs").json()}
        assert runs[new]["tag"] == "A" and runs[new]["color"] == FILE_COLORS[0]
        assert runs[ids[1]]["tag"] == "B"                          # the others keep theirs
        client.post(f"/api/runs/{ids[1]}/reload")                  # a reload keeps the mark
        assert {r["id"]: r for r in client.get("/api/runs").json()}[ids[1]]["tag"] == "B"
    finally:
        _close_all()


def test_patch_and_restore(tmp_path):
    _close_all()
    try:
        p = _csv(tmp_path / "x.csv")
        rid = _open(p)[0]
        r = client.patch(f"/api/runs/{rid}", json={"tag": "  windy  run ", "color": "#123abc"}).json()
        assert r["tag"] == "wind" and r["color"] == "#123ABC"      # 4 characters at most
        r = client.patch(f"/api/runs/{rid}", json={"tag": "", "color": "red"}).json()
        assert r["tag"] == "wind" and r["color"] == "#123ABC"      # empty / invalid ignored
        client.delete(f"/api/runs/{rid}")
        out = client.post("/api/session/restore", json={"runs": [{"id": rid, "path": p, "name": "x.csv", "tag": "W", "color": "#00AA00"}]}).json()
        assert out["restored"][0]["tag"] == "W" and out["restored"][0]["color"] == "#00AA00"
        # MR1: a session opened while its file is still open gives it the saved colour and tag too
        out = client.post("/api/session/restore", json={"runs": [{"id": rid, "path": p, "name": "x.csv", "tag": "Q", "color": "#3D8BFD"}]}).json()
        assert out["restored"][0]["tag"] == "Q" and out["restored"][0]["color"] == "#3D8BFD"
    finally:
        _close_all()


def test_mr1_colours_go_in_a_fixed_order(tmp_path):
    """MR1: a recording's colour is its place's (A blue, B vermilion...), not the least used one; past the palette
    the colours repeat."""
    from app.store import Store
    st = Store()
    ids = [st.open_file(_csv(tmp_path / f"f{i}.csv")).id for i in range(12)]
    marks = [st.mark(i) for i in ids]
    assert [m["tag"] for m in marks[:3]] == ["A", "B", "C"]
    assert [m["color"] for m in marks] == [FILE_COLORS[i % len(FILE_COLORS)] for i in range(12)]
    st.set_mark(ids[0], color=FILE_COLORS[1])                      # A chose B's colour by hand
    st.remove(ids[1])
    new = st.open_file(_csv(tmp_path / "g.csv")).id
    assert st.mark(new) == {"tag": "B", "color": FILE_COLORS[1]}   # B's place - whatever colours are in use
    assert len(set(FILE_COLORS)) == len(FILE_COLORS) and all(c == c.upper() for c in FILE_COLORS)


def test_mr1_a_joined_recording_has_its_first_files_mark(tmp_path):
    """MR / RG: the joined recording takes its first file's tag and colour; its other files leave their place free."""
    from app.store import Store
    st = Store()
    a, b, c = (st.open_file(_csv(tmp_path / f"{n}.csv")).id for n in "abc")
    st.mark(a), st.mark(b)
    st.set_groups([{"id": "gj", "name": "joined", "members": [a, b]}])
    assert st.mark("gj") == st.mark(a) == {"tag": "A", "color": FILE_COLORS[0]}
    assert st.mark(c) == {"tag": "B", "color": FILE_COLORS[1]}     # b is inside the joined recording: B is free
    st.set_mark(a, color="#123456")
    assert st.mark("gj")["color"] == "#123456"                       # follows its first file
    st.set_mark("gj", tag="J", color="#654321")                      # set on the recording: kept by its first file (saved)
    assert st.mark("gj") == st.mark(a) == {"tag": "J", "color": "#654321"}


def test_ly4_a_new_order_of_the_recordings_gives_the_places_marks(tmp_path):
    """LY4: reordering the recordings moves who is A - the marks follow the places, a tag / colour chosen by hand
    stays; an unchanged order keeps every mark (a session opened again)."""
    from app.store import Store
    st = Store()
    a, b, c = (st.open_file(_csv(tmp_path / f"{n}.csv")).id for n in "abc")
    for i in (a, b, c):
        st.mark(i)
    assert st.set_order([a, b, c]) is False
    assert st.set_order([c, a, b]) is True
    assert st.order == [c, a, b]
    assert [st.mark(i) for i in (c, a, b)] == [{"tag": t, "color": FILE_COLORS[k]} for k, t in enumerate("ABC")]
    st.set_mark(a, color="#123456", by_hand=True)                   # a colour chosen by hand stays
    st.set_mark(b, tag="X", by_hand=True)                            # so does a tag
    st.set_order([a, b, c])
    assert st.mark(a) == {"tag": "A", "color": "#123456"}
    assert st.mark(b) == {"tag": "X", "color": FILE_COLORS[1]}
    assert st.mark(c) == {"tag": "B", "color": FILE_COLORS[2]}
    st.set_mark(b, tag="C", by_hand=False)                           # given back (Undo of a close): renewed by the next order
    st.set_order([c, a, b])
    assert st.mark(b)["tag"] == "C" and st.mark(c)["tag"] == "A"


def test_ly4_order_route(tmp_path):
    _close_all()
    try:
        ids = _open(_csv(tmp_path / "a.csv"), _csv(tmp_path / "b.csv"))
        r = client.put("/api/runs/order", json={"ids": [ids[1], ids[0]]}).json()
        assert r["changed"] is True
        data = [x for x in r["runs"] if x["format"] != "derived"]
        assert [x["id"] for x in data] == [ids[1], ids[0]] and [x["tag"] for x in data] == ["A", "B"]
    finally:
        _close_all()
