"""RB-1: `study wrap` runs a script once. A plain script (no main(argv), no __main__ guard) was executed on import to
look for main, then again as __main__ - a simulation twice per run, the first time with the wrong sys.argv."""
import sys

from signalviewer.study import main as study_cli

COUNT = ("import os, sys\n"
         "with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'count.txt'), 'a') as f:\n"
         "    f.write(__name__ + ' ' + ' '.join(sys.argv[1:]) + '\\n')\n")


def _lines(tmp_path):
    return (tmp_path / "count.txt").read_text().splitlines()


def test_a_plain_script_runs_once_with_its_own_argv(tmp_path):
    p = tmp_path / "plain.py"
    p.write_text(COUNT)
    before = list(sys.argv)
    assert study_cli(["wrap", str(p), "--port", "7"]) == 0
    assert _lines(tmp_path) == ["__main__ --port 7"]
    assert sys.argv == before


def test_a_script_with_a_guard_runs_once(tmp_path):
    p = tmp_path / "guard.py"
    p.write_text("import sys\nif __name__ == '__main__':\n" + "".join("    " + ln + "\n" for ln in COUNT.splitlines())
                 + "    sys.exit(3)\n")
    assert study_cli(["wrap", str(p), "a"]) == 3
    assert _lines(tmp_path) == ["__main__ a"]


def test_main_argv_is_called_once_and_another_main_is_the_script_s(tmp_path):
    p = tmp_path / "withmain.py"
    p.write_text("import os\ndef main(argv):\n"
                 "    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'count.txt'), 'a') as f:\n"
                 "        f.write('main ' + ' '.join(argv) + '\\n')\n    return 2\n"
                 "if __name__ == '__main__':\n    import sys\n    sys.exit(main(sys.argv[1:]))\n")
    assert study_cli(["wrap", str(p), "x", "y"]) == 2
    assert _lines(tmp_path) == ["main x y"]
    q = tmp_path / "other.py"
    q.write_text("def main(state, out):\n    return 0\n" + COUNT)      # an optimizer's main(state, out): not ours to call
    (tmp_path / "count.txt").unlink()
    assert study_cli(["wrap", str(q), "z"]) == 0
    assert _lines(tmp_path) == ["__main__ z"]
