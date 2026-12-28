"""What no agent does in this repository: force a push, create a tag, change the version (the owner's; AGT-1).

Claude Code runs it before every Bash / Edit / Write (`.claude/settings.json`). Exit 2 stops the call and says why.
It guards against a slip, not against someone who hides a command from it. Tests: `backend/tests/test_agent_guard.py`."""
import json
import os
import re
import shlex
import subprocess
import sys

# the version, wherever it is written (skill sv-release, step 2)
VERSION = {
    "build.bat": r"(?im)^\s*set\s+VERSION=.*$",
    "backend/app/version.py": r"(?m)^__version__\s*=.*$",
    "CITATION.cff": r"(?m)^version:.*$",
    "installer/SignalViewer.iss": r"(?m)^.*#define\s+AppVersion.*$",
    "server.json": r'"version"\s*:\s*"[^"]*"',
    "installer/version_info.txt": r"(?m)^.*(?:filevers|prodvers|FileVersion|ProductVersion).*$",
}
GIT_VALUE = {"-C", "-c", "--git-dir", "--work-tree", "--namespace"}   # git's own options that take a value
TAG_READS = {"-l", "--list", "-n", "--contains", "--no-contains", "--points-to", "--merged", "--no-merged", "-v", "--verify",
             "-d", "--delete"}
OWNER = "That is the owner's to do (CLAUDE.md, The agents)."


class Stop(Exception):
    pass


def versions(name, text):
    return re.findall(VERSION[name], text.replace("\r\n", "\n")) if text else []


def git(cwd, *args):
    return subprocess.run(["git", "-C", cwd, *args], capture_output=True, text=True, encoding="utf-8", errors="replace").stdout


def commands(line):
    """The simple commands of a shell line, as word lists; what a here-document holds is text, not commands."""
    line = re.sub(r"<<-?\s*(['\"]?)(\w+)\1(.*?)\n.*?^\s*\2\s*$", r"\3", line, flags=re.S | re.M)
    line = line.replace("\\\n", " ")
    try:
        lex = shlex.shlex(line.replace("\n", " ; "), posix=True, punctuation_chars=";&|()`")
        lex.whitespace_split, lex.commenters = True, ""
        words = list(lex)
    except ValueError:                     # an open quote: read it word by word
        words = re.sub(r"([;&|()`])", r" \1 ", line).split()
    out = [[]]
    for w in words:
        if w and not w.strip(";&|()`"):
            out.append([])
        else:
            out[-1].append(w)
    return [c for c in out if c]


def check_git(args, cwd):
    while args and args[0].startswith("-"):
        if args[0] == "-C" and len(args) > 1:
            cwd = os.path.join(cwd, args[1])
        args = args[2:] if args[0] in GIT_VALUE else args[1:]
    if not args:
        return
    verb, rest = args[0], args[1:]
    if verb == "push":
        for a in rest:
            if a.startswith("--force") or a == "--mirror" or a.startswith("+") or re.fullmatch(r"-[a-zA-Z]*f[a-zA-Z]*", a):
                raise Stop(f"A force push is not allowed here ({a}). Merge the remote's commits and push again.")
            if a in ("--tags", "--follow-tags") or "refs/tags/" in a:
                raise Stop(f"Pushing a tag is a release. {OWNER}")
        same_version(cwd, git(cwd, "merge-base", "HEAD", "origin/main").strip() or "origin/main", "HEAD")
    elif verb == "tag":
        names = [a for a in rest if not a.startswith("-")]
        reads = any(a.split("=")[0] in TAG_READS or re.fullmatch(r"-n\d+", a) for a in rest)
        if names and not reads:
            raise Stop(f"Creating a tag is a release. {OWNER}")
    elif verb == "update-ref" and any("refs/tags/" in a for a in rest):
        raise Stop(f"Creating a tag is a release. {OWNER}")
    elif verb == "commit":
        same_version(cwd, "HEAD", "")                                     # what is staged
        if any(a == "--all" or a in VERSION or re.fullmatch(r"-[a-zA-Z]*a[a-zA-Z]*", a) for a in rest):
            same_version(cwd, "HEAD", None)                               # and what -a would take


def same_version(cwd, old, new):
    top = git(cwd, "rev-parse", "--show-toplevel").strip()
    for name in VERSION if top else ():
        before = versions(name, git(cwd, "show", f"{old}:{name}"))
        if new is None:
            path = os.path.join(top, name)
            after = versions(name, open(path, encoding="utf-8", errors="replace").read()) if os.path.exists(path) else []
        else:
            after = versions(name, git(cwd, "show", f"{new}:{name}"))
        if before and before != after:
            raise Stop(f"This changes the version in {name}. {OWNER}")


def check_gh(args):
    text = " ".join(args)
    if args[:2] == ["release", "create"]:
        raise Stop(f"Creating a release makes a tag. {OWNER}")
    if args[:1] == ["api"]:
        writes = any(re.match(r"(-[fF]|--field|--raw-field|--input)", a) for a in args) or re.search(r"(-X|--method)[ =]?(POST|PUT|PATCH)", text)
        if writes and re.search(r"/git/tags|/releases(\s|$)|refs/tags/", text):
            raise Stop(f"Creating a tag is a release. {OWNER}")
        if writes and re.search(r"/git/refs", text) and re.search(r"force=true", text):
            raise Stop("A force push is not allowed here (force=true).")
    if "preview=true" in text and ("workflow" in args or "dispatches" in text):
        raise Stop(f"A preview makes a tag of its own and is public. {OWNER}")


def check_line(line, cwd):
    for words in commands(line):
        while words and (re.match(r"\w+=", words[0]) or words[0] in ("sudo", "env", "command", "time", "nohup", "setsid", "exec", "then", "do", "else", "if", "!", "{", "$")):
            words = words[1:]
        if not words:
            continue
        tool = os.path.basename(words[0])
        if tool == "cd" and len(words) > 1:
            cwd = os.path.join(cwd, os.path.expanduser(words[1]))
        elif tool in ("bash", "sh") and "-c" in words[:-1]:
            check_line(words[words.index("-c") + 1], cwd)
        elif tool in ("git", "git.exe"):
            check_git(words[1:], cwd)
        elif tool == "gh":
            check_gh(words[1:])


def check_edit(tool, said):
    path = os.path.realpath(said.get("file_path") or "").replace("\\", "/")
    name = next((n for n in VERSION if path.endswith("/" + n)), None)
    if not name or not os.path.exists(path):
        return
    with open(path, encoding="utf-8", errors="replace") as f:
        now = f.read()
    then = said.get("content", "") if tool == "Write" else now
    for e in said.get("edits") or ([said] if "old_string" in said else []):
        then = then.replace(e["old_string"], e["new_string"], -1 if e.get("replace_all") else 1)
    if versions(name, now) and versions(name, now) != versions(name, then):
        raise Stop(f"This changes the version in {name}. {OWNER}")


def main():
    said = json.load(sys.stdin)
    tool, args = said.get("tool_name", ""), said.get("tool_input") or {}
    try:
        if tool == "Bash":
            check_line(args.get("command") or "", said.get("cwd") or os.getcwd())
        else:
            check_edit(tool, args)
    except Stop as why:
        print(why, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
