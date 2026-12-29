"""RES-1: what Results says at a glance - how sure the best is (one sentence), and, when nothing meets the limit, a picture of the limit."""
import pandas as pd

from app import boss_file
from svcore.sweep import boss_page
from svcore.sweep.conclude import TEXTS, sure, with_limits, worded
from svcore.sweep.conclusion import conclusion
from svcore.sweep.evaluate import answer, prepare


def asked(df, conditions):
    q = {"roles": {"kp": "param", "cost": "output", "over": "output"}, "goal": {"column": "cost", "direction": "min"}, "conditions": conditions}
    p = prepare(df, q)
    a = answer(p, q)
    return p, a, q, conclusion(p, a, q)


def test_nothing_meets_the_limit_the_picture_is_of_the_limit():
    df = pd.DataFrame({"kp": [1, 2, 3, 4], "cost": [5.0, 4.0, 6.0, 7.0], "over": [12.0, 30.0, 11.5, 20.0]})
    p, a, q, c = asked(df, [{"column": "over", "op": "<=", "value": 10}])
    assert c["state"] == "none_holds" and c["closest"]["draw"] == 0
    assert c["head"]["picture_title"][0]["code"] == "h_pic_limit" and c["head"]["picture_title"][0]["text"] == "over by kp: none meets the limit"
    svg = boss_page.page(p, a, q, c, boss_file.words("en"), title="t").svg()
    assert ">over<" in svg and 'data-legend="breaks"' in svg and 'data-legend="holds"' not in svg and svg.count('data-hollow="1"') == 4


def test_some_meet_it_those_that_do_not_are_hollow_and_the_legend_says_so():
    df = pd.DataFrame({"kp": [1, 2, 3, 4], "cost": [5.0, 4.0, 6.0, 7.0], "over": [2.0, 30.0, 3.0, 20.0]})
    p, a, q, c = asked(df, [{"column": "over", "op": "<=", "value": 10}])
    g = boss_page.page(p, a, q, c, boss_file.words("en"), title="t")
    svg = g.svg()
    assert 'data-legend="holds"' in svg and 'data-legend="breaks"' in svg and svg.count('data-hollow="1"') == 2


def test_how_sure_is_one_sentence_counted_one_way():
    def said(*a, **k):
        x = sure(*a, **k)
        with_limits(x, 1)
        return x["text"]
    assert said(0, 1, 4) == "4 neighbours: 1 ran and breaks the limit, 3 not run yet."
    assert said(4, 4, 4, worst=20.0) == "4 neighbours: all meet the limit, the worst of them gives 20."
    assert said(0, 2, 2) == "2 neighbours: all break the limit."
    assert said(1, 3, 4) == "4 neighbours: 1 meets the limit, 2 break the limit, 1 not run yet."
    assert said(0, 0, 3) == "3 neighbours: none run yet."
    assert said(0, 0, 1, blank=1) == "1 neighbour: 1 without a result."
    he = boss_file.words("he")
    x = sure(0, 1, 4)
    with_limits(x, 1)
    assert worded(x["code"], x["args"], he, "cc_").startswith("4 שכנים: ")
    assert "sure" in TEXTS


def test_a_list_is_only_its_values_until_between_is_said():
    """A1: `0.2, 1` shuts the search in; *search between them too* opens it, whole numbers staying whole."""
    from svcore import study as studies
    from svcore.next_sets import Space

    def space(text, between=False, refine=True):
        p = studies.SearchParam(extra={"text": text, **({"between": True} if between else {})})
        s = studies.Study(name="s", search=studies.Search(params={"kd": p}))
        return Space(s, ["kd"], __import__("numpy").zeros((0, 1)), refine=refine).params[0]

    assert list(space("0.2, 1")["values"]) == [0.2, 1.0]
    open_ = space("0.2, 1", between=True)
    assert open_["values"] is None and open_["lo"] == 0.2 and open_["hi"] == 1.0 and 0 < open_["step"] < 0.8 and not open_["int"]
    whole = space("1, 10", between=True)
    assert whole["values"] is None and whole["int"] and whole["step"] >= 1
    assert list(space("0.2, 1", between=True, refine=False)["values"]) == [0.2, 1.0]          # round 1 is what was typed
    assert space("soft, hard", between=True)["words"] == ["soft", "hard"]                      # nothing between words


def test_the_switch_is_one_key_of_the_study_and_the_command_line_sets_it():
    from svcore import study_edit as se
    d = {"version": 1, "name": "s", "shared": [{"name": "kd"}], "tables": [{"id": "t", "name": "t", "path": "", "roles": {"kd": "param"}}], "search": {"params": {"kd": {"text": "0.2, 1"}}}}
    on = se.apply(d, [{"do": "between", "names": ["kd"], "on": True}])
    assert on["search"]["params"]["kd"] == {"text": "0.2, 1", "between": True} and next(c for c in se.columns(on) if c["name"] == "kd")["between"]
    again = se.apply(on, [{"do": "values", "name": "kd", "values": "0.2, 0.5, 1"}])
    assert again["search"]["params"]["kd"]["between"]                                          # typed again, it stays said
    assert "between" not in se.apply(on, [{"do": "between", "names": ["kd"], "on": False}])["search"]["params"]["kd"]


def test_limits_and_no_goal_the_farthest_inside_is_first_in_both_engines():
    """C: nothing to optimise - among those that meet the limits, the one with most room to the nearest of them; said so."""
    import json

    from svcore import study as studies
    from svcore import sweeps_common
    df = pd.DataFrame({"kp": [1, 2, 3, 4], "over": [9.0, 1.0, 6.0, 40.0], "temp": [50.0, 70.0, 40.0, 40.0]})
    q = {"roles": {"kp": "param", "over": "output", "temp": "output"}, "conditions": [{"column": "over", "op": "<=", "value": 10}, {"column": "temp", "op": "<=", "value": 80}]}
    p = prepare(df, q)
    a = answer(p, q)
    order = [int(p.df["kp"].iloc[p.first_row][i]) for i in __import__("numpy").argsort(a["data"]["#rank"]) if a["data"]["#holds"][i] == 1]
    s = studies.loads(json.dumps({"version": 1, "name": "s", "shared": [{"name": "kp"}], "search": {"params": {"kp": {"text": "1:1:4"}}},
                                  "tables": [{"id": "t", "name": "t", "path": "", "roles": {"kp": "param", "over": "output", "temp": "output"}, "constraints": ["over <= 10", "temp <= 80"]}]}), "")
    r = sweeps_common.rank(s, {"t": df})
    assert r["by_inside"] and [x["values"]["kp"] for x in r["rows"] if x["feasible"]] == order
    assert order[0] in (2, 3) and order[-1] == 1                                # 9 of at most 10: the nearest to a limit, last
    c = conclusion(p, a, q)
    said = [y for line in c["head"]["lines"] for y in line["parts"]]
    assert c["state"] == "no_goal" and said[0]["code"] == "h_inside" and f"kp {order[0]}" in said[0]["text"]
