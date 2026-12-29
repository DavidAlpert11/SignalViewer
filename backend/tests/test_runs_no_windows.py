"""The owner, 2026-12-28: "each run opens a window and it opens and closes all the time" - runs work in the background, unless
the study asks for their windows (`launcher.windows: shown`)."""
import json
import os
import subprocess
import sys
import types

import pytest

from svcore import launcher as L
from svcore import loop
from svcore import study as studies
from svcore.launch import outside


def test_how_windows_is_asked(monkeypatch):
    class Info:
        dwFlags = 0
        wShowWindow = 1
    monkeypatch.setattr(outside, "os", types.SimpleNamespace(name="nt"))
    for k, v in {"STARTUPINFO": Info, "STARTF_USESHOWWINDOW": 1, "SW_HIDE": 0, "CREATE_NO_WINDOW": 0x08000000}.items():
        monkeypatch.setattr(subprocess, k, v, raising=False)
    how = outside.quiet()
    assert how["creationflags"] == 0x08000000 and how["startupinfo"].dwFlags == 1 and how["startupinfo"].wShowWindow == 0
    assert how["stdin"] == subprocess.DEVNULL
    assert outside.quiet(shown=True) == {}


@pytest.mark.skipif(os.name != "nt", reason="a console's window is Windows' own")
@pytest.mark.parametrize("shown", [False, True])
def test_a_console_program_has_no_window(tmp_path, shown):
    ask = "import ctypes; k = ctypes.windll.kernel32; k.GetConsoleWindow.restype = ctypes.c_void_p; print(bool(k.GetConsoleWindow()))"
    out = outside.Outside().start([sys.executable, "-c", ask], str(tmp_path), shown=shown).communicate(timeout=60)[0]
    assert out.decode().strip() == str(shown)


def test_a_program_that_waits_for_a_key_at_its_end_goes_on(tmp_path):
    p = outside.Outside().start([sys.executable, "-c", "import sys; print('done'); print(repr(sys.stdin.readline()))"], str(tmp_path))
    assert p.communicate(timeout=60)[0].decode().split() == ["done", "''"]


@pytest.mark.parametrize("said, shown", [(None, False), ("hidden", False), ("shown", True)])
def test_the_study_says_it(tmp_path, monkeypatch, said, shown):
    (tmp_path / "p.py").write_text("import sys; open(sys.argv[1], 'w').write('gain,miss\\n1,2\\n')", encoding="utf-8")
    d = {"version": 1, "name": "w", "shared": [{"name": "gain"}],
         "tables": [{"id": "t", "name": "t", "paths": ["next/round_*/collected_t.csv"], "roles": {"gain": "param", "miss": "output"}}],
         "start": {"pick": {"how": "all"}}, "search": {"params": {"gain": {"text": "1", "values": [1]}}},
         "launcher": {"submit": [sys.executable, str(tmp_path / "p.py"), "{{results_dir}}/a.csv", "{{gain}}"], "submit_mode": "run", "local_workers": 1,
                      "results": {"dir": "out", "pattern": "*.csv"}, **({"windows": said} if said else {})}}
    f = tmp_path / "w.svstudy.json"
    f.write_text(json.dumps(d), encoding="utf-8")
    assert L.run_settings(studies.load(str(f)))["shown"] is shown
    asked = []
    real = outside.Outside.start
    monkeypatch.setattr(outside.Outside, "start", lambda self, a, cwd, env=None, tree=False, shown=False: asked.append(shown) or real(self, a, cwd, env, tree, shown))
    with outside.use(outside.Outside()):
        loop.run_round(studies.load(str(f)))                              # (`shown` failed every run: the setting was read and never tried)
    assert asked == [shown] and [p.state for p in studies.load(str(f)).history[0].proposals] == ["done"]
