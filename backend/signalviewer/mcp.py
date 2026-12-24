"""AG4: Signal Viewer as an MCP server - `signalviewer-cli mcp` (stdio, local only, no new dependency).

An AI agent (Claude Code, Codex, Cursor...) gets one tool per command of the command line. The tools are made from
the command line's own parser (`cli.describe_parser`), so a flag added to a command is a tool argument at once and
the two can never disagree; a call runs the command in this process with `--json` and answers its JSON. `plot` and
`map` also answer the picture itself, so an agent that can see looks at the data.

The protocol is JSON-RPC 2.0, one message per line on stdin / stdout (the MCP stdio transport): initialize, ping,
tools/list, tools/call. stdout carries the protocol only: anything else a reader or a library prints goes to stderr.
Commands that change the user's machine beyond the output asked for (cache, history, readers) are not offered."""
import base64
import contextlib
import io
import json
import os
import sys
from typing import Any, Dict, List, Optional, TextIO, Tuple

PROTOCOLS = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")
READ_ONLY = {"guide", "view", "info", "stats", "when", "overview", "objects", "templates", "validate", "compare-similar", "why", "sweep",
             "changed", "study-show", "study-pool", "study-help"}
PICTURES = {"plot": "out", "map": "out", "snapshot": "out", "parted": "plot"}   # the tools that answer their picture too (the flag naming it)
MAX_PICTURE = 4 * 1024 * 1024

INSTRUCTIONS = (
    "Signal Viewer reads recordings (CSV, Parquet, MATLAB .mat, HDF5, ArduPilot .bin / .tlog, PX4 .ulg, MCAP, CAN with "
    "DBC...) and answers with numbers computed on every sample. START with the `guide` tool: with no topic it says "
    "which topic fits the task (explore, check, compare, map, report, sweeps, messages, show); `guide` with that topic "
    "gives the steps, the tools in order and what to tell the user. The same guides are this server's prompts and "
    "resources (signalviewer://guide/<topic>). In short: `info` or `overview` first (the signals: unit, rate, kind, "
    "min / max), then `stats`, `when` (when a condition holds) and `plot` (a picture to look at); `check`, `compare`, "
    "`map` and `report` make verdicts, maps and reports for people - with `check: true` on map / plot / report you get "
    "the page as its reader sees it. Two runs that differ: `parted` (which signals parted first, in what order) and "
    "`changed` (what moved first before a moment) - candidates, not causes. Paths: absolute, or relative to %s. Signal names may leave out their unit. "
    "Conditions: Speed > 20 and {Mode} == \"CRUISE\".")


def _tool_name(cmd: str) -> str:
    return cmd.replace("-", "_")


def _schema(arg: Dict[str, Any]) -> Dict[str, Any]:
    if arg["kind"] == "flag":
        s: Dict[str, Any] = {"type": "boolean"}
    elif arg["kind"] == "number":
        s = {"type": "integer" if arg.get("integer") else "number"}
    else:
        s = {"type": "string"}
    if arg.get("choices"):
        s["enum"] = arg["choices"]
    if arg.get("list"):
        s = {"type": "array", "items": s}
    s["description"] = arg["help"] + (f" (default: {arg['default']})" if "default" in arg else "")
    return s


def tools() -> List[Dict[str, Any]]:
    """The MCP tools: one per command an agent may use, its arguments the command's (without --json: always on)."""
    from .cli import build_parser, describe_parser
    out = []
    for c in describe_parser(build_parser())["commands"]:
        if not c["for_agents"]:
            continue
        props: Dict[str, Any] = {}
        req: List[str] = []
        for a in c["arguments"]:
            if a["name"] == "json":
                continue
            props[a["name"]] = _schema(a)
            if a["required"]:
                req.append(a["name"])
        desc = c["help"] + (f". {c['description']}" if c["description"] and c["description"] != c["help"] else "")
        t: Dict[str, Any] = {"name": _tool_name(c["name"]), "description": desc,
                             "inputSchema": {"type": "object", "properties": props, "required": req, "additionalProperties": False}}
        if c["name"] in READ_ONLY:
            t["annotations"] = {"readOnlyHint": True}
        out.append(t)
    return out


def argv_for(cmd: str, args: Dict[str, Any]) -> List[str]:
    """A tool call's arguments as the command line the command reads."""
    from .cli import build_parser, describe_parser
    spec = describe_parser(build_parser(), cmd)["commands"][0]
    known = {a["name"]: a for a in spec["arguments"]}
    # a flag's own name is taken too (`in` for --in, `max-rounds`): the skills teach the command line
    flags = {str(a["flag"]).lstrip("-").replace("-", "_"): a["name"] for a in spec["arguments"] if a["flag"]}
    args = {(k if k in known else flags.get(k.lstrip("-").replace("-", "_"), k)): v for k, v in args.items()}
    bad = [k for k in args if k not in known or k == "json"]
    if bad:
        raise ValueError(f"{cmd} has no argument {', '.join(bad)} (it has: {', '.join(k for k in known if k != 'json')}).")
    argv = [cmd]
    for a in spec["arguments"]:                       # positionals in their order
        if a["flag"] is None and a["name"] in args:
            v = args[a["name"]]
            argv += [str(x) for x in v] if isinstance(v, list) else [str(v)]
    for a in spec["arguments"]:
        if a["flag"] is None or a["name"] not in args or a["name"] == "json":
            continue
        v = args[a["name"]]
        if a["kind"] == "flag":
            if v:
                argv.append(a["flag"])
        elif isinstance(v, list):
            for x in v:
                argv += [a["flag"], str(x)]
        elif v is not None:
            argv += [a["flag"], str(v)]
    if "json" in known:
        argv.append("--json")
    return argv


def run(cmd: str, args: Dict[str, Any]) -> Tuple[int, str, str]:
    """The command in this process: (exit code, stdout, stderr)."""
    from .cli import main
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            rc = main(argv_for(cmd, args))
        except SystemExit as e:                        # argparse: a wrong or missing argument (its words on stderr)
            rc = e.code if isinstance(e.code, int) else 1
        except Exception as e:                         # say it to the agent; the server goes on
            print(f"error: {e.__class__.__name__}: {e}", file=sys.stderr)
            rc = 1
    return rc, out.getvalue(), err.getvalue()


def call(name: str, args: Dict[str, Any]) -> Dict[str, Any]:
    """tools/call: the command's JSON as text (and its exit code), the picture for plot / map."""
    from .cli import EXIT_CODES, NOT_FOR_AGENTS, build_parser, describe_parser
    cmds = {_tool_name(c["name"]): c["name"] for c in describe_parser(build_parser())["commands"] if c["name"] not in NOT_FOR_AGENTS}
    if name not in cmds:
        return {"content": [{"type": "text", "text": f"No tool {name!r}. Tools: {', '.join(sorted(cmds))}."}], "isError": True}
    cmd = cmds[name]
    try:
        rc, out, err = run(cmd, dict(args or {}))
    except ValueError as e:
        return {"content": [{"type": "text", "text": str(e)}], "isError": True}
    said: Optional[dict] = None
    try:
        got = json.loads(out) if out.strip() else None
        said = got if isinstance(got, dict) else None
    except ValueError:
        pass
    failed = rc != 0 and (not out.strip() or (said is not None and "error" in said))
    text = out.strip() or ""
    if failed:
        words = [ln for ln in err.splitlines() if ln.strip()][-6:]
        text = (said or {}).get("error") or "\n".join(words) or f"{cmd} failed (exit code {rc})."
    elif rc:
        text += f"\n(exit code {rc}: {EXIT_CODES.get(str(rc), '')})"
    if cmd == "guide" and not failed and said and "text" in said:      # a guide is read: its Markdown, not JSON
        text = (f"Topics (guide with topic=...): {', '.join(t['topic'] for t in said.get('topics', []))}"
                + (f". Example recordings: {said['examples']}" if said.get("examples") else "") + "\n\n" + said["text"])
    content: List[Dict[str, Any]] = [{"type": "text", "text": text}]
    flag = PICTURES.get(cmd)
    pics = [(args or {}).get(flag) if flag else None, (said or {}).get("out") if cmd == "snapshot" else None,
            ((said or {}).get("check") or {}).get("out")]           # AG9: the page as its reader sees it
    seen = set()
    for pic in pics:
        if failed or not isinstance(pic, str) or not pic.lower().endswith(".png") or not os.path.isfile(pic) \
                or os.path.abspath(pic) in seen or os.path.getsize(pic) > MAX_PICTURE:
            continue
        seen.add(os.path.abspath(pic))
        with open(pic, "rb") as f:
            content.append({"type": "image", "data": base64.b64encode(f.read()).decode("ascii"), "mimeType": "image/png"})
    return {"content": content, "isError": bool(failed)}


def guides() -> List[Dict[str, Any]]:
    """AG11: the skills as MCP prompts and resources - an agent that never loads skills still finds them."""
    from .cli import skill_list, short_name
    return [{"topic": short_name(i["name"]), "skill": i["name"], "description": i["description"]} for i in skill_list()]


def guide_text(topic: str) -> str:
    from .cli import skill_text
    return skill_text("" if topic == "start" else topic)["text"]


GUIDE_URI = "signalviewer://guide/"


def handle(msg: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """One JSON-RPC message -> its answer (None for a notification)."""
    from app.version import __version__
    mid, method, params = msg.get("id"), msg.get("method"), msg.get("params") or {}
    if mid is None:                                    # notifications/initialized, cancelled...: nothing to answer
        return None

    def ok(result: Dict[str, Any]) -> Dict[str, Any]:
        return {"jsonrpc": "2.0", "id": mid, "result": result}

    if method == "initialize":
        want = params.get("protocolVersion")
        return ok({"protocolVersion": want if want in PROTOCOLS else PROTOCOLS[0],
                   "capabilities": {"tools": {"listChanged": False}, "prompts": {"listChanged": False},
                                    "resources": {"listChanged": False}},
                   "serverInfo": {"name": "signalviewer", "title": "Signal Viewer", "version": __version__},
                   "instructions": INSTRUCTIONS % os.getcwd()})
    if method == "ping":
        return ok({})
    if method == "tools/list":
        return ok({"tools": tools()})
    if method == "prompts/list":
        return ok({"prompts": [{"name": g["topic"], "title": f"Signal Viewer: {g['topic']}", "description": g["description"],
                                "arguments": [{"name": "task", "description": "what the user asked (optional)", "required": False}]}
                               for g in guides()]})
    if method == "prompts/get":
        name = str(params.get("name", ""))
        try:
            text = guide_text(name)
        except KeyError as e:
            return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32602, "message": e.args[0]}}
        task = str((params.get("arguments") or {}).get("task") or "").strip()
        text = ("Use the signalviewer MCP tools as this guide says (a command `signalviewer-cli X --flag` is the tool X "
                "with the argument flag).\n\n" + text + (f"\n\nThe task: {task}" if task else ""))
        return ok({"description": f"Signal Viewer: {name}", "messages": [{"role": "user", "content": {"type": "text", "text": text}}]})
    if method == "resources/list":
        return ok({"resources": [{"uri": GUIDE_URI + g["topic"], "name": g["topic"], "title": f"Signal Viewer guide: {g['topic']}",
                                  "description": g["description"], "mimeType": "text/markdown"} for g in guides()]})
    if method == "resources/templates/list":
        return ok({"resourceTemplates": []})
    if method == "resources/read":
        uri = str(params.get("uri", ""))
        try:
            text = guide_text(uri[len(GUIDE_URI):]) if uri.startswith(GUIDE_URI) else ""
        except KeyError:
            text = ""
        if not text:
            return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32002, "message": f"No resource {uri}. Guides: "
                    + ", ".join(GUIDE_URI + g["topic"] for g in guides())}}
        return ok({"contents": [{"uri": uri, "mimeType": "text/markdown", "text": text}]})
    if method == "tools/call":
        return ok(call(str(params.get("name", "")), params.get("arguments") or {}))
    return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"Method not found: {method}"}}


def serve(inp: Optional[TextIO] = None, out: Optional[TextIO] = None) -> int:
    """Read messages until stdin closes. The real stdout is kept for the protocol and fd 1 pointed at stderr, so a
    reader, a library or a worker process that prints cannot break a message."""
    if out is None:
        out = os.fdopen(os.dup(sys.stdout.fileno()), "w", encoding="utf-8", newline="\n")
        sys.stdout.flush()
        os.dup2(sys.stderr.fileno(), sys.stdout.fileno())
        sys.stdout = sys.stderr
    inp = inp or io.TextIOWrapper(sys.stdin.buffer, encoding="utf-8")
    for line in inp:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except ValueError:
            reply: Optional[Dict[str, Any]] = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}}
        else:
            try:
                reply = handle(msg) if isinstance(msg, dict) else \
                    {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "Invalid request (batches are not taken)"}}
            except Exception as e:                     # never die on one message
                reply = {"jsonrpc": "2.0", "id": msg.get("id"), "error": {"code": -32603, "message": f"{e.__class__.__name__}: {e}"}}
        if reply is not None:
            out.write(json.dumps(reply, ensure_ascii=False) + "\n")
            out.flush()
    return 0
