"""Runs of a study with a design choice, whose choices have different inputs, or with an input that is a word (a fourth signer, 2026-12-25)."""
import json

import pytest
from study_clock import no_waiting  # noqa: F401
from fastapi.testclient import TestClient
from option_study import starts, study

from app.boss_file import words
from app.main import app
from svcore import launcher as L
from svcore import loop, study_edit, sweeps_common, whole
from svcore import study as S
from svcore.sweep.boss_page import Words, _tried
from svcore.sweep.from_study import conclusion_of_study

web = TestClient(app)


def _runs(path, k=-1):
    return sorted((next(p.values[c] for c in ("controller", "mode") if c in p.values), next(p.values[c] for c in ("gain", "q") if p.values.get(c) is not None), p.values["wind"])
                  for p in S.load(path).history[k].proposals)


def _text(path, **texts):
    d = json.loads(open(path).read())
    for c, t in texts.items():
        d["search"]["params"][c]["text"] = t
    with open(path, "w") as f:
        json.dump(d, f)


@pytest.mark.parametrize("sets, want", [([{"controller": "PID", "gain": 7, "q": None}, {"controller": "LQR", "q": 3}], {("PID", 7), ("LQR", 3)}),
                                        ([{"controller": "LQR", "gain": None, "q": 4}], {("LQR", 4)})])
def test_the_ticked_ones_run_and_no_other(tmp_path, sets, want):
    path = study(tmp_path)
    loop.run_round(S.load(path))
    n = len(starts(tmp_path))
    loop.run_round(S.load(path), manual={"sets": sets})
    assert {(a, b) for a, b, _w in _runs(path)} == want and len(_runs(path)) == len(starts(tmp_path)) - n == 2 * len(want), _runs(path)


def test_the_ticked_ones_run_with_a_word_for_an_input(tmp_path):
    path = study(tmp_path, "text", gain="1:1:9")
    loop.run_round(S.load(path))
    loop.run_round(S.load(path), manual={"sets": [{"mode": "soft", "gain": 2}, {"mode": "hard", "gain": 3}]})
    assert _runs(path) == [("hard", 3, 0), ("hard", 3, 10), ("soft", 2, 0), ("soft", 2, 10)]


def test_a_combination_that_does_not_say_its_choice_is_refused(tmp_path):
    path = study(tmp_path)
    loop.run_round(S.load(path))
    with pytest.raises(L.LauncherError, match="controller"):
        loop.run_round(S.load(path), manual={"sets": [{"gain": 7}]})


@pytest.mark.parametrize("kind", ["branches", "text"])
def test_those_that_failed_are_found_and_sent_again(tmp_path, kind):
    """2: "Every run of these rounds has its result" under "4 of 12 did not come back"."""
    path = study(tmp_path, kind)
    loop.run_round(S.load(path))
    s = S.load(path)
    w = next(w for w in sweeps_common.computed_on(sweeps_common.load_tables(s))["warnings"] if w["code"] == "runs_missing")
    assert w["again"] == len(whole.lost_runs(s, [1])) == whole.failures(s)["offer"] == 4
    (tmp_path / "mended").write_text("")
    r = loop.run_round(S.load(path), manual={"failed": {"rounds": [1]}})
    assert r["runs"] == 4 and {x for _k, x, _w in _runs(path)} == {5}


@pytest.mark.parametrize("kind, strategy", [(k, w) for k in ("branches", "text") for w in ("pool", "near", "genetic")])
def test_a_wider_range_has_something_left(tmp_path, kind, strategy):
    """5: "Nothing is left to run" with 60 left."""
    path = study(tmp_path, kind, gain="1, 2, 3", strategy=strategy)
    loop.run_round(S.load(path))
    _text(path, gain="1:1:8")
    up = web.post("/api/sweeps/round", json={"study_path": path, "view": "next"}).json()
    assert up["kind"] == "new" and up["counts"]["runs"] > 0, up
    loop.run_round(S.load(path))
    assert len(S.load(path).history[-1].proposals) == up["counts"]["runs"]


@pytest.mark.parametrize("kind, strategy", [(k, w) for k in ("branches", "text") for w in ("pool", "near", "genetic")])
def test_a_wider_range_of_a_renamed_input_has_something_left(tmp_path, kind, strategy):
    path = study(tmp_path, kind, gain="1:1:3", strategy=strategy)
    (tmp_path / "mended").write_text("")
    loop.run_round(S.load(path))
    d = study_edit.rename_column(json.loads(open(path).read()), "gain", "angle [deg]")
    d["search"]["params"]["angle [deg]"]["text"] = "1:1:8"
    with open(path, "w") as f:
        json.dump(d, f)
    up = web.post("/api/sweeps/round", json={"study_path": path, "view": "next"}).json()
    assert up["kind"] == "new" and up["counts"]["runs"] > 0, up
    loop.run_round(S.load(path))
    assert len(S.load(path).history[-1].proposals) == up["counts"]["runs"]


def test_the_counts_say_one_thing_and_what_is_beside_was_run(tmp_path):
    """4, 7: "6 of 11 meet the limits" beside "6 of 6 combinations tried"; "nothing right beside it was run", though both neighbours ran."""
    path = study(tmp_path, gain="1, 2, 3, 4, 6", q="1, 2, 3")
    loop.run_round(S.load(path))
    c = conclusion_of_study(S.load(path))
    assert (c["tried"]["n"], c["tried"]["of"]) == (8, 8), c["tried"]
    assert c["best"]["values"]["controller"] == "LQR" and c["places"][0]["beside"]["run"] == 2, c["places"][0]["beside"]
    d = json.loads(open(path).read())
    d["chosen"] = {"set": {"controller": "PID", "gain": 4, "q": None}, "why": "simple", "when": "2026-12-25T10:00:00+00:00"}
    c = conclusion_of_study(S.loads(json.dumps(d), path))
    assert c["chosen"]["now"]["beside"]["run"] == 2 and c["chosen"]["changes"]["said"][0]["code"] != "change_no_steps", c["chosen"]


def test_what_was_tried_beside_the_values_typed_is_counted_everywhere(tmp_path):
    path = study(tmp_path, gain="1, 3, 7", q="1, 2, 3")
    loop.run_round(S.load(path))
    loop.run_round(S.load(path), manual={"sets": [{"controller": "PID", "gain": 4}, {"controller": "PID", "gain": 6}]})
    c = conclusion_of_study(S.load(path))
    assert c["tried"]["said"]["text"] == "All 6 combinations typed were tried, and 2 at other values."
    assert "2 at other values" in _tried(Words(words("en"), "en"), c, False)


@pytest.mark.parametrize("kind", ["branches", "text"])
def test_the_parameters_file_is_good_json(tmp_path, kind):
    path = study(tmp_path, kind, file=True)
    loop.run_round(S.load(path))
    assert sum(p.state == "done" for p in S.load(path).history[0].proposals) == 8


def test_only_write_the_files_with_nothing_left(tmp_path):
    path = study(tmp_path, "text")
    loop.run_round(S.load(path))
    r = loop.write_next(S.load(path))
    assert r["exhausted"] or not r["runs"], r


def test_words_typed_for_a_parameter_are_searched_and_run(tmp_path):
    """SWP-1: words typed for a parameter stay a parameter (no design option made by itself), and every one is run."""
    d = json.loads(open(study(tmp_path, "text")).read())
    d.pop("options")
    d["search"]["params"]["mode"]["text"] = "1, 2"
    r = study_edit.apply(d, [{"do": "values", "name": "mode", "values": "soft, hard"}])
    assert next(x for x in study_edit.columns(r) if x["name"] == "mode")["role"] == "param" and r["search"]["params"]["mode"]["text"] == "soft, hard" and "options" not in r
    path = tmp_path / "opt.svstudy.json"
    path.write_text(json.dumps(r))
    loop.run_round(S.load(str(path)))
    assert len(S.load(str(path)).history[0].proposals) == 12
    for bad in ("2O, 30", "fast", "10 to abc"):                                         # a slip of the finger is not a list of words
        with pytest.raises(study_edit.EditError):
            study_edit.apply(d, [{"do": "values", "name": "gain", "values": bad}])


def test_the_parameters_file_is_json_whatever_the_values_are():
    """`"controller": PID` stood in it, with no quotes."""
    from svcore import placeholders, study_edit
    values = {"controller": "PID", 'gain "A" \\ [m/s]': 'a "b" \\ c', "הגבר": "רך", "on": True, "n": 4, "limits: {a}": 2, "x": 0.1, "none": None}
    d = {"tables": [{"id": "T1", "roles": {}, "paths": []}], "shared": [{"name": c} for c in values],
         "launcher": {"submit": ["p", "{{params_file}}"], "results": {"dir": "{{round_dir}}/results"}}}
    text = study_edit._template(d)["launcher"]["params_template"]
    got = json.loads(placeholders.render(text, {**{c: "1" for c in placeholders.names(text)}, **values, "results_dir": "C:\\out"}, "json"))
    assert {c: got[c] for c in values} == values and got["out_dir"] == "C:\\out"


@pytest.mark.parametrize("value, quoted, bare", [("calm", '"calm"', '"calm"'), (5, '"5"', "5"), (0.1, '"0.1"', "0.1"), (True, '"true"', "true"),
                                                 ('a "b" \\ ג', '"a \\"b\\" \\\\ ג"', '"a \\"b\\" \\\\ ג"'), (None, '"null"', "null")])
def test_a_template_saved_with_quotes_writes_what_it_always_wrote(value, quoted, bare):
    """The app writes `"wind": {{wind}}`; a study saved before has `"wind": "{{wind}}"` for a column of words: both are JSON, and the old one gives the same file."""
    from svcore import placeholders
    for template, want in (('{"wind": "{{wind}}"}', quoted), ('{"wind": {{wind}}}', bare)):
        text = placeholders.render(template, {"wind": value}, "json")
        assert text == '{"wind": %s}' % want
        json.loads(text)


def test_the_old_quoted_template_runs(tmp_path):
    """The whole way: a study saved in the quoted form, a word and a number in it, reaches the program."""
    from option_study import starts, study
    path = study(tmp_path, "text", file=True)
    d = json.loads(open(path).read())
    d["launcher"]["params_template"] = '{"run_id": "{{run_id}}", "mode": "{{mode}}", "gain": "{{gain}}", "wind": "{{wind}}", "out_dir": "{{results_dir}}"}\n'
    d["launcher"].pop("template_auto", None)
    with open(path, "w") as f:
        json.dump(d, f)
    loop.run_round(S.load(path), manual={"sets": [{"mode": "soft", "gain": 3}]})
    assert sorted(starts(tmp_path)) == ["soft 3.0 0.0", "soft 3.0 10.0"] and S.load(path).launcher.params_template == d["launcher"]["params_template"]


def test_the_missing_of_a_choice_are_sent_through_a_parameters_file(tmp_path):
    """The walk (seed 510): "Run the 6 that are missing" started none - a run of PID has no q, and the file's {{q}} was "unknown"."""
    path = study(tmp_path, file=True)
    for sets in ([{"controller": "PID", "gain": 5}], [{"controller": "LQR", "q": 5}]):
        with pytest.raises(L.LauncherError):
            loop.run_round(S.load(path), manual={"sets": sets}, clean=False)
    (tmp_path / "mended").write_text("")
    w = next(x for x in sweeps_common.computed_on(sweeps_common.load_tables(S.load(path)))["warnings"] if x["code"] == "runs_missing")
    n = len(starts(tmp_path))
    loop.run_round(S.load(path), manual={"failed": {"rounds": w["rounds"]}})
    assert len(starts(tmp_path)) - n == w["again"] == 4 and {p.state for p in S.load(path).history[-1].proposals} == {"done"}
