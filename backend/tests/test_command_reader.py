"""SF-2: a pasted command line read into a study - the owner's own line, the other shapes, nothing guessed in silence."""
import json
import os

import pytest

from svcore import command_reader as cr
from svcore import launcher, loop
from svcore import study as studies
from svcore import study_edit as se

LINE = "Program.exe -o stat/round_1 -per 7 -perdata 3 azimuth 40 ../model/config.xml:distance 1500 wind 0"


def _by(r):
    return {u["typed"]: (u["meaning"], u["changes"]) for u in r["understood"]}


def _bin(tmp_path):
    (tmp_path / "bin").mkdir()
    (tmp_path / "bin" / "Program.exe").write_text("x")
    (tmp_path / "model").mkdir()
    (tmp_path / "model" / "config.xml").write_text("<a><distance>30</distance></a>")
    return str(tmp_path / "bin")


def test_the_owners_line(tmp_path):
    """h2: pasted unchanged - `-per 7` and `-o stat/round_1` do not stay, distance keeps its file, wind is asked for."""
    b = _bin(tmp_path)
    r = cr.read(LINE, folder=str(tmp_path))
    assert r["error"] is None and r["unsure"] == []
    assert r["program"]["found"] and os.path.samefile(r["program"]["folder"], b)
    assert r["command_text"] == "Program.exe -o {{results_dir}} -per {{run_index}} -perdata {{param_count}} {{param_pairs}}"
    assert [(c["name"], c["value"], c["file"], c["vary"]) for c in r["columns"]] == [
        ("azimuth", 40, None, "ask"), ("distance", 1500, "../model/config.xml", "ask"), ("wind", 0, None, "ask")]
    assert _by(r) == {"Program.exe": ("program", "never"), "-o stat/round_1": ("results_folder", "each_round"), "-per 7": ("run_number", "each_run"),
                      "-perdata 3": ("count", "by_itself"), "azimuth 40": ("input", "by_values"),
                      "../model/config.xml:distance 1500": ("input", "by_values"), "wind 0": ("input", "by_values")}
    assert (r["results"]["folder"], r["results"]["pattern"], r["results"]["relative"]) == ("{{program_dir}}/stat/round_{{round}}", "*.csv", True)
    assert [a["code"] for a in r["ask"]] == ["kinds"]

    d = cr.to_study(r, {"azimuth": {"role": "param", "values": "20,40,60,80"}, "distance": {"role": "param", "values": "1500 ו 2000"},
                        "wind": {"role": "hold", "values": "0, 5"}}, "mine")
    assert se.unanswered(d) == []
    s = studies.loads(json.dumps(d), str(tmp_path / "mine.svstudy.json"))
    assert launcher.program_dir(s) == os.path.normpath(b)
    p = loop.command_preview(s)
    args = p["runs"][0]["args"] if "args" in p["runs"][0] else cr.split(p["runs"][0]["command_text"])[0]
    assert args[1:] == ["-o", os.path.join("stat", "round_1"), "-per", "1", "-perdata", "3", "azimuth", "20", "../model/config.xml:distance", "1500", "wind", "0"]


def test_an_input_not_answered_keeps_its_value_and_is_asked_later(tmp_path):
    d = cr.to_study(cr.read(LINE))
    assert se.unanswered(d) == ["azimuth", "distance", "wind"]
    assert [(c["name"], c["role"], c["text"], c["count"]) for c in se.columns(d)] == [
        ("azimuth", "param", "40", 1), ("distance", "param", "1500", 1), ("wind", "param", "0", 1)]
    assert d["launcher"]["results"]["dir"] == "{{round_dir}}/results"               # the program's folder is not known yet: asked
    assert cr.read(LINE)["ask"][0]["code"] == "program_folder"


@pytest.mark.parametrize("line, command, names", [
    ("./Program --azimuth 40 --distance 1500", "./Program --azimuth {{azimuth}} --distance {{distance}}", ["azimuth", "distance"]),
    ("sim --max-speed=30 --wind=-5", "sim --max-speed={{max_speed}} --wind={{wind}}", ["max_speed", "wind"]),
    ("python prog.py kp=0.5 ki=-1", "python prog.py kp={{kp}} ki={{ki}}", ["kp", "ki"]),
    ("prog.exe -kp 0.5 -out r/result_7.csv -run 7", "prog.exe -kp {{kp}} -out {{results_file}} -run {{run_index}}", ["kp"]),
    ("prog.exe -params a 1 b 2", "prog.exe -params {{param_pairs}}", ["a", "b"]),
])
def test_the_other_shapes(line, command, names):
    r = cr.read(line)
    assert (r["command_text"], [c["name"] for c in r["columns"]]) == (command, names)


def test_the_run_number_in_the_results_file():
    r = cr.read("prog.exe -kp 0.5 -out r/result_7.csv -run 7")
    assert (r["results"]["folder"], r["results"]["pattern"]) == ("{{program_dir}}/r/round_{{round}}", "result_*.csv")


def test_quotes_spaces_and_windows_paths():
    for line in (r'"C:\Program Files\My Sim\Program.exe" -o "C:\my results\round_1" -per 7 -perdata 1 "C:\my model\c.xml:distance" 1500',
                 r'C:\Program Files\My Sim\Program.exe -o "C:\my results\round_1" -per 7 -perdata 1 "C:\my model\c.xml:distance" 1500'):
        r = cr.read(line)
        assert r["program"]["folder"] == r"C:\Program Files\My Sim" and r["command"][0] == "Program.exe"
        assert r["columns"][0]["file"] == r"C:\my model\c.xml" and r["columns"][0]["name"] == "distance"
        assert r["results"]["folder"] == "C:/my results/round_{{round}}" and not r["results"]["relative"]
    r = cr.read(r"C:\work\bin>Program.exe -per 7 -x 3")
    assert (r["program"]["folder"], r["program"]["how"]) == (r"C:\work\bin", "said")
    assert cr.read(r"cd C:\work\bin && Program.exe -x 3")["program"]["folder"] == r"C:\work\bin"


def test_an_interpreter_by_its_full_path_runs_the_script_after_it(tmp_path):
    (tmp_path / "sim.py").write_text("")
    r = cr.read("/usr/bin/python3 sim.py -o stat/round_1 -per 7 a 4", "", [{"program_folder": str(tmp_path)}])
    assert r["program"]["words"] == ["/usr/bin/python3", "sim.py"] and r["program"]["found"]
    assert cr.read("/opt/my tools/prog.sh -per 7 a 4")["program"]["name"] == "prog.sh"           # a space in its path still needs no quotes


def test_an_assumption_with_its_value(tmp_path):
    r = cr.read("p.exe -per 7 -perdata 2 az 4 payload 80")
    d = cr.to_study(r, {"az": {}, "payload": {"role": "assume", "values": "80, 100, 120", "assumed": "80"}})
    assert se.columns(d)[1]["role"] == "assume" and d["assumed"] == {"payload": 80}
    assert "assumed" not in cr.to_study(r, {"az": {}, "payload": {"role": "assume", "values": "80, 100", "assumed": 90}})        # not one of them


def test_what_is_not_sure_is_said_and_can_be_corrected():
    line = "prog.exe 12 fast --mode slow --threads 4 --seed 3 --config a.ini -perdata 3 a 1 b 2 > log.txt"
    r = cr.read(line)
    assert [u["code"] for u in r["unsure"]] == ["positional", "positional", "text_value", "how_it_runs", "seed", "file", "count_mismatch", "shell", "no_results_folder"]
    assert r["command_text"] == "prog.exe 12 fast --mode slow --threads 4 --seed 3 --config a.ini -perdata {{param_count}} {{param_pairs}}"
    r = cr.read(line, corrections=[{"i": 1, "meaning": "input", "name": "gain"}, {"i": 3, "meaning": "input"}, {"i": 2, "meaning": "nonsense"}])
    assert r["command_text"].startswith("prog.exe {{gain}} fast --mode {{mode}} --threads 4")
    assert [c["name"] for c in r["columns"]] == ["gain", "mode", "a", "b"]
    r = cr.read(LINE, corrections=[{"i": 2, "meaning": "fixed"}])
    assert "-per 7" in r["command_text"]
    assert cr.read("prog.exe --round 3 --x 1 --x 2")["unsure"][0]["code"] == "app_name"


def test_errors():
    assert cr.read("  ")["error"]["code"] == "empty"
    assert cr.read("-o stat -per 7")["error"]["code"] == "no_program"
    assert cr.read('prog.exe -o "a b')["error"]["code"] == "open_quote"


def test_build_it_with_me():
    b = cr.build("Program.exe", ["azimuth", {"name": "wind", "role": "scenario", "values": "0, 5"}])
    assert b["command_text"] == "Program.exe -o {{results_dir}} -per {{run_index}} -perdata {{param_count}} {{param_pairs}}"
    assert [(c["name"], c["role"], c["text"]) for c in se.columns(b["study"])] == [("azimuth", "param", ""), ("wind", "hold", "0, 5")]
    assert se.unanswered(b["study"]) == ["azimuth"]
    assert "--azimuth {{azimuth}} --wind {{wind}}" in cr.build("p.exe", ["azimuth", "wind"], style="flags")["command_text"]


@pytest.mark.parametrize("text,one", [
    ("../model/config.xml:record 1", ("record", "../model/config.xml", "1")),
    ("..\\model\\config.xml:record 1", ("record", "..\\model\\config.xml", "1")),
    ('"C:/my model/c.xml:record" on', ("record", "C:/my model/c.xml", "on")),
    ("../model/config.xml:record", ("record", "../model/config.xml", None)),
    ("config.xml:record=1", ("record", "config.xml", "1")), ("record 1", ("record", "", "1")), ("record=1", ("record", "", "1")),
    ("record", None), ("", None), ("-record", None), ("a b c", None), ("C:\\bin\\sim.exe", None)])
def test_one_value_pasted_into_a_names_field(text, one):
    """V2: a person pastes what the program's line has into *Name*."""
    got = cr.one_value(text)
    assert (got and (got["name"], got["file"], got["value"])) == one


@pytest.mark.parametrize("line,there,found", [
    ("Program -o results -per 7", False, False), ("Program -o results -per 7", True, True), ("Program.exe -per 7", True, True),
    ("python -m sim -per 7", True, True), (r"C:\work> matlab -batch 1", True, True), (r"C:\work> matlab -batch 1", False, False)])
def test_a_program_named_alone_is_found_only_where_the_system_finds_it(monkeypatch, line, there, found):
    """G16: a pasted `Program` that is nowhere was "runs from anywhere on this PC"."""
    monkeypatch.setattr(cr.shutil, "which", lambda p, *a, **k: "/usr/bin/" + p if there else None)
    r = cr.read(line)
    assert r["program"]["found"] is found and (r["program"]["how"] == "path") is found
    assert ("program_folder" in [a["code"] for a in r["ask"]]) is not found


@pytest.mark.parametrize("line, want", [
    ('python sim.py -o results "fin angle [deg]" 10 "peak load [kN]" 2 wind 5', {"fin angle [deg]": 10, "peak load [kN]": 2, "wind": 5}),
    ('python sim.py -o results -per 3 "fin angle [deg]" 10 "speed [m/s]" 2 wind 5', {"fin angle [deg]": 10, "speed [m/s]": 2, "wind": 5}),
    ("python sim.py azimuth 40 wind 5", {"azimuth": 40, "wind": 5}),
    ('python sim.py "fin angle [deg]=10" "mass (kg)=2"', {"fin angle [deg]": 10, "mass (kg)": 2}),
    ("sim.exe data.csv 3", {}), ("python sim.py 3 4", {})])
def test_names_in_quotes_are_names(line, want):
    """A second signer's own line: every quoted name "stands alone", and so did wind (13)."""
    got = cr.read(line)
    assert not got["error"] and {c["name"]: float(c["value"]) for c in got["columns"]} == want, got["columns"]
    if want:
        s = cr.to_study(got, {n: {"role": "param", "values": f"{v}, {v + 1}"} for n, v in want.items()})
        words = " ".join(s["launcher"]["submit"])
        assert "{{param_pairs}}" in words or all("{{%s}}" % n in words for n in want), words


@pytest.mark.parametrize("name", ["feed rate [kg/s]", "gate angle (deg)", "%flow", "זווית [°]", "loss, total", "2nd gain", "a=b"])
def test_an_input_of_any_name_reaches_the_program(tmp_path, name):
    """`"--feed rate [kg/s]" 2` was no input; named by hand: "The command does not send feed rate [kg/s]"."""
    from svcore import placeholders as ph
    hole = "{{" + name + "}}"
    assert ph.names(f"--x {hole}") == [name] and ph.render(hole, {name: 2.5}) == "2.5"


def test_an_option_named_as_a_table_names_it():
    r = cr.read('python hopper.py --run 3 --out results "--feed rate [kg/s]" 2 "--gate angle [deg]" 30 "--wind [m/s]=5"')
    assert [(c["name"], c["value"]) for c in r["columns"]] == [("feed rate [kg/s]", 2), ("gate angle [deg]", 30), ("wind [m/s]", 5)]
    assert r["command"][2:] == ["--run", "{{run_index}}", "--out", "{{results_dir}}", "--feed rate [kg/s]", "{{feed rate [kg/s]}}",
                                "--gate angle [deg]", "{{gate angle [deg]}}", "--wind [m/s]={{wind [m/s]}}"]


@pytest.mark.parametrize("text", ['{"a": {{x}}, "b": {"c": 1}}', "f'{{0}} {{x}}'", "{{a: 1}} {{x}}"])
def test_what_is_not_a_name_is_left(text):
    from svcore import placeholders as ph
    assert ph.names(text) == ["x"]


def test_a_run_number_before_the_inputs_is_not_their_count():
    r = cr.read("python p.py -n 7 gain 1 cross 0")
    assert r["command"] == ["python", "p.py", "-n", "{{run_index}}", "{{param_pairs}}"] and [c["name"] for c in r["columns"]] == ["gain", "cross"]
    r = cr.read("python p.py -n 2 gain 1 cross 0")                                    # as many as they are: their count
    assert r["command"][3] == "{{param_count}}"


@pytest.mark.parametrize("python", ["C:\\Python311\\python.exe", "python.exe", "python", "/usr/bin/python3"])
def test_the_program_is_the_script_never_the_interpreter(tmp_path, python):
    """On Windows the interpreter's own path ends in .exe: it was taken for the program, and sim.py looked for in Python's folder."""
    (tmp_path / "bin").mkdir()
    (tmp_path / "bin" / "sim.py").write_text("")
    r = cr.read(f'"{python}" sim.py -o stat/round_1 -per 7 azimuth 40', str(tmp_path / "bin"))
    p = r["program"]
    assert (p["name"], p["folder"], p["found"]) == ("sim.py", str(tmp_path / "bin"), True), p
    assert p["words"] == [python, "sim.py"]


def test_words_are_values_of_a_parameter_and_one_word_stays():
    """`material steel` in the line: the parameter's values are words, also one alone; left as written it runs as it is."""
    r = cr.read("coolsim -o results -per 1 -perdata 2 flow 5 material steel")
    for said, values, n in (({"role": "param", "values": "steel, copper, aluminium"}, "steel, copper, aluminium", 3), ({"role": "param", "values": "copper"}, "copper", 1), ({}, "steel", 1)):
        c = se.column(cr.to_study(r, {"material": said}), "material")
        assert (c["role"], c["text"], c["count"]) == ("param", values, n)
        again = se.column(cr.to_study(r, {"material": said}, base=cr.to_study(r)), "material")
        assert (again["text"], again["count"]) == (values, n)


def test_an_input_with_its_own_argument_is_not_among_the_pairs():
    """`-per` corrected to an input: it was sent twice, `-per 1 -perdata 4 per 1 flow 2 ...`, and the program refused the name."""
    r = cr.read("coolsim -o results -per 1 -perdata 2 flow 5 fan 1000", corrections=[{"i": 2, "meaning": "input"}])
    said = {"per": {"role": "hold", "values": "1, 2"}, "flow": {"role": "param", "values": "2, 4"}}
    d = cr.to_study(r, said)
    s = studies.loads(json.dumps(d))
    p = studies.Proposal("r1", "T1", {"per": 2, "flow": 4, "fan": 1000})
    vals, lists = launcher.run_placeholders(s, studies.Round(1), p, "/tmp")
    assert lists["param_pairs"] == ["flow", "4", "fan", "1000"] and vals["param_count"] == 2
    assert launcher.unsent_inputs(s) == []
    # pasted again with `per` among the pairs: it is sent there
    d = cr.to_study(cr.read("coolsim -o results -run 1 -perdata 2 per 5 flow 5"), base=d)
    assert "pairs_exclude" not in d["launcher"]


def test_the_monte_carlo_options_are_no_inputs():
    """2026-12-30, the owner's line: `-mc 1` was taken for an input, and varied nothing."""
    r = cr.read("Program.exe -o stat -mc 1 -seed 123 -per 1 -perdata 2 azimuth 30 distance 1000")
    assert [c["name"] for c in r["columns"]] == ["azimuth", "distance"]
    assert r["command"] == ["Program.exe", "-o", "{{results_dir}}", "-mc", "1", "-seed", "123", "-per", "{{run_index}}", "-perdata", "{{param_count}}", "{{param_pairs}}"]
