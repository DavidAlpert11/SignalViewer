"""AG4: the MCP server (`signalviewer-cli mcp`) - tools made from the command line's parser, answered with its JSON."""
import pytest
import base64
import io
import json
import os
import subprocess
import sys

from signalviewer import mcp
from signalviewer.cli import NOT_FOR_AGENTS, build_parser, describe_parser

EX = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "examples"))
RUN = os.path.join(EX, "run_012.csv")
BACKEND = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))


def test_the_tools_are_the_parsers_commands():
    cmds = describe_parser(build_parser())["commands"]
    want = {c["name"].replace("-", "_") for c in cmds if c["name"] not in NOT_FOR_AGENTS}
    tools = {t["name"]: t for t in mcp.tools()}
    assert set(tools) == want and "cache" not in tools and "mcp" not in tools
    st = tools["stats"]["inputSchema"]
    assert st["required"] == ["file"] and st["properties"]["t0"]["type"] == "number" and "json" not in st["properties"]
    pl = tools["plot"]["inputSchema"]["properties"]
    assert pl["mode"]["enum"] == ["time", "fft", "xy"] and pl["panels"]["type"] == "boolean"
    assert tools["check"]["inputSchema"]["properties"]["files"]["type"] == "array"
    assert tools["info"]["annotations"]["readOnlyHint"] is True


def test_argv_for_a_call():
    assert mcp.argv_for("stats", {"file": "a.csv", "signals": "A,B", "t0": 1}) == ["stats", "a.csv", "--signals", "A,B", "--t0", "1", "--json"]
    assert mcp.argv_for("check", {"files": ["a.csv", "b.csv"], "auto": True}) == ["check", "a.csv", "b.csv", "--auto", "--json"]


def _session(lines):
    out = io.StringIO()
    mcp.serve(io.StringIO("".join(json.dumps(m) + "\n" for m in lines)), out)
    return [json.loads(x) for x in out.getvalue().splitlines()]


def test_a_session_in_process(tmp_path):
    png = str(tmp_path / "p.png")
    got = _session([
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18", "capabilities": {}}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "when", "arguments": {"file": RUN, "condition": "RPM > 2900"}}},
        {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "plot", "arguments": {"file": RUN, "signals": "RPM", "out": png}}},
        {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "stats", "arguments": {"file": RUN, "signals": "Nope"}}},
        {"jsonrpc": "2.0", "id": 5, "method": "tools/call", "params": {"name": "cache", "arguments": {}}},
        {"jsonrpc": "2.0", "id": 6, "method": "tools/call", "params": {"name": "stats", "arguments": {"file": RUN, "bogus": 1}}},
        {"jsonrpc": "2.0", "id": 7, "method": "nope"},
        {"jsonrpc": "2.0", "id": 8, "method": "ping"},
    ])
    assert [g["id"] for g in got] == [1, 2, 3, 4, 5, 6, 7, 8]           # the notification is not answered
    assert got[0]["result"]["protocolVersion"] == "2025-06-18" and "tools" in got[0]["result"]["capabilities"]
    w = got[1]["result"]
    assert not w["isError"] and json.loads(w["content"][0]["text"])["count"] >= 1
    img = got[2]["result"]["content"][1]
    assert img["type"] == "image" and base64.b64decode(img["data"])[:4] == b"\x89PNG"
    assert got[3]["result"]["isError"] and "Nope" in got[3]["result"]["content"][0]["text"]
    assert got[4]["result"]["isError"] and got[5]["result"]["isError"] and "bogus" in got[5]["result"]["content"][0]["text"]
    assert got[6]["error"]["code"] == -32601 and got[7]["result"] == {}


def test_a_failed_check_is_an_answer_not_an_error():
    pump = os.path.join(EX, "bench", "pump_run_07.parquet")
    r = mcp.call("check", {"files": [pump], "checks": os.path.join(EX, "bench", "checks.json")})
    assert not r["isError"] and "exit code 1" in r["content"][0]["text"]


def test_the_server_as_a_process_keeps_stdout_for_the_protocol():
    p = subprocess.run([sys.executable, "-m", "signalviewer.cli", "mcp"], cwd=BACKEND, capture_output=True, text=True, timeout=120,
                       input="\n".join(json.dumps(m) for m in [
                           {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "1999-01-01"}},
                           {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
                           {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "info", "arguments": {"file": RUN}}}])
                       + "\nnot json\n")
    lines = [json.loads(x) for x in p.stdout.splitlines()]           # every line on stdout is a message
    assert p.returncode == 0 and len(lines) == 4
    assert lines[0]["result"]["protocolVersion"] == mcp.PROTOCOLS[0]
    assert any(t["name"] == "plot" for t in lines[1]["result"]["tools"])
    assert json.loads(lines[2]["result"]["content"][0]["text"])["name"] == "run_012.csv"
    assert lines[3]["error"]["code"] == -32700


def test_an_agent_finds_the_guides_as_a_tool_prompts_and_resources():
    """AG11: one that never loads skills reads them: the `guide` tool, prompts (slash commands), resources."""
    from signalviewer import mcp
    h = lambda m, p=None: mcp.handle({"jsonrpc": "2.0", "id": 1, "method": m, "params": p or {}})   # noqa: E731
    init = h("initialize", {"protocolVersion": "2025-06-18"})["result"]
    assert {"tools", "prompts", "resources"} <= set(init["capabilities"]) and "`guide`" in init["instructions"]
    topics = [p["name"] for p in h("prompts/list")["result"]["prompts"]]
    assert topics[0] == "start" and {"explore", "check", "compare", "map", "report", "sweeps", "messages", "show"} <= set(topics)
    msg = h("prompts/get", {"name": "map", "arguments": {"task": "lanes on a map"}})["result"]["messages"][0]["content"]["text"]
    assert "# Maps" in msg and msg.endswith("The task: lanes on a map") and "---" not in msg[:5]
    assert h("prompts/get", {"name": "nope"})["error"]["code"] == -32602
    uris = [r["uri"] for r in h("resources/list")["result"]["resources"]]
    assert "signalviewer://guide/report" in uris
    assert "# Reports" in h("resources/read", {"uri": "signalviewer://guide/report"})["result"]["contents"][0]["text"]
    assert "error" in h("resources/read", {"uri": "signalviewer://guide/nope"})
    got = mcp.call("guide", {"topic": "check"})
    assert not got["isError"] and got["content"][0]["text"].startswith("Topics") and "# Check" in got["content"][0]["text"]
    assert mcp.call("guide", {"topic": "nope"})["isError"]


def test_guide_on_the_command_line(capsys):
    from signalviewer.cli import main
    assert main(["guide"]) == 0
    out = capsys.readouterr().out
    assert "Which skill next" in out and "explore" in out
    assert main(["guide", "signalviewer-sweeps", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["topic"] == "sweeps"


def test_a_flags_own_name_is_taken():
    """The skill teaches `--in`, `--not`; the tools name them folder, without: both work, a wrong name is still said."""
    from signalviewer.mcp import argv_for
    assert argv_for("study-next", {"study": "a.json", "around": "best", "not": "gain"})[1:] == ["a.json", "--around", "best", "--not", "gain", "--json"]
    assert argv_for("study-next", {"study": "a.json", "around": "best", "without": "gain"}) == argv_for("study-next", {"study": "a.json", "around": "best", "--not": "gain"})
    assert "--in" in argv_for("study-new", {"study": "a.json", "in": "/x"})
    with pytest.raises(ValueError, match="has no argument nott"):
        argv_for("study-next", {"study": "a.json", "nott": "gain"})
