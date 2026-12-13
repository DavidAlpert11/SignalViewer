"""AG5: the skills for AI agents (backend/signalviewer/skills) - valid, true to the command line, and their examples
run. A skill never copies a flag that does not exist: these tests read every command line in them."""
import json
import os
import re
import shlex

import pytest

from signalviewer.cli import build_parser, describe_parser, main, skill_list, skills_dir

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
SKILLS = skills_dir()
PORTABLE_FIELDS = {"name", "description", "license", "compatibility", "metadata", "allowed-tools"}
COMMANDS = {c["name"]: {a["flag"] for a in c["arguments"] if a["flag"]} | {"--help", "-h"}
            for c in describe_parser(build_parser())["commands"]}


def _skills():
    return sorted(d for d in os.listdir(SKILLS) if os.path.isfile(os.path.join(SKILLS, d, "SKILL.md")))


def _text(name):
    with open(os.path.join(SKILLS, name, "SKILL.md"), encoding="utf-8") as f:
        return f.read()


def test_there_are_the_skills_of_the_spec():
    assert _skills() == ["signalviewer", "signalviewer-check", "signalviewer-compare", "signalviewer-explore",
                         "signalviewer-map", "signalviewer-messages", "signalviewer-report", "signalviewer-show",
                         "signalviewer-sweeps"]


@pytest.mark.parametrize("name", _skills())
def test_frontmatter(name):
    text = _text(name)
    assert text.startswith("---\n")
    head = text.split("---", 2)[1]
    meta = dict(ln.split(":", 1) for ln in head.strip().splitlines())
    assert set(meta) <= PORTABLE_FIELDS                       # what claude.ai, the API and other agents accept too
    assert meta["name"].strip() == name and re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", name) and len(name) <= 64
    desc = meta["description"].strip()
    assert 80 <= len(desc) <= 1024 and "Use when" in desc     # says when to use it
    assert len(text.splitlines()) < 500


@pytest.mark.parametrize("name", _skills())
def test_every_command_and_flag_exists(name):
    for ln in _text(name).splitlines():
        for m in re.finditer(r"signalviewer-cli\s+([a-z-]+)((?:(?!signalviewer-cli|\|).)*)", ln):
            cmd, rest = m.group(1), m.group(2)
            if cmd in ("--version",):
                continue
            assert cmd in COMMANDS, f"{name}: no command {cmd!r} in: {ln}"
            for flag in re.findall(r"(?<![\w-])(--[a-z][a-z0-9-]*)", rest):
                assert flag in COMMANDS[cmd], f"{name}: {cmd} has no {flag}: {ln}"


def _try_lines(name):
    m = re.search(r"## Try it\s*```bash\n(.*?)```", _text(name), re.S)
    return [ln.strip() for ln in m.group(1).splitlines() if ln.strip()] if m else []


@pytest.mark.parametrize("name", [n for n in _skills() if _try_lines(n)])
def test_the_try_it_lines_run(name, tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)                                # pictures and reports land here
    for ln in _try_lines(name):
        argv = shlex.split(ln)
        assert argv[0] == "signalviewer-cli"
        argv = [os.path.join(ROOT, a) if a.startswith("examples/") else a for a in argv[1:]]
        rc = main(argv)
        out, err = capsys.readouterr()
        assert rc in (0, 1, 3), f"{ln}: exit {rc}\n{err}"
        assert out.strip(), f"{ln}: no answer"
        assert "Traceback" not in err


def test_the_links_go_to_pages_of_the_docs():
    for name in _skills():
        for page in re.findall(r"https://davidalpert11\.github\.io/SignalViewer/([a-z0-9-]+)/", _text(name)):
            assert os.path.isfile(os.path.join(ROOT, "docs", page + ".md")), f"{name}: no docs/{page}.md"


def test_install_and_list(tmp_path, capsys):
    assert [s["name"] for s in skill_list()] == _skills()
    assert main(["skills", "install", "--dir", str(tmp_path), "--json"]) == 0
    d = json.loads(capsys.readouterr().out)
    assert all(x["new"] for x in d["installed"]) and len(d["installed"]) == len(_skills())
    assert os.path.isfile(tmp_path / "signalviewer-explore" / "SKILL.md")
    assert not os.path.exists(tmp_path / "signalviewer" / "__init__.py")
    assert main(["skills", "install", "--dir", str(tmp_path), "--json"]) == 0
    assert not any(x["new"] for x in json.loads(capsys.readouterr().out)["installed"])
    assert main(["skills", "install", "--for", "cursor"]) == 1           # cursor: project only


def test_the_plugin_and_marketplace_point_to_the_skills():
    with open(os.path.join(ROOT, ".claude-plugin", "plugin.json"), encoding="utf-8") as f:
        plugin = json.load(f)
    with open(os.path.join(ROOT, ".claude-plugin", "marketplace.json"), encoding="utf-8") as f:
        market = json.load(f)
    for p in plugin["skills"]:
        assert p.startswith("./") and os.path.normpath(os.path.join(ROOT, p)) == os.path.normpath(SKILLS)
    assert market["plugins"][0]["name"] == plugin["name"] and market["plugins"][0]["source"] == "./"
    assert market["owner"]["name"]
