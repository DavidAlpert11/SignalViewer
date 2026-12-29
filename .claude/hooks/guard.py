"""What no agent does in this repository: force a push, create a tag (the owner's; AGT-1).
The version may be changed since 2026-12-29 (owner) - when he asks for a release: that is a rule (CLAUDE.md), not a block.

Claude Code runs it before every Bash (`.claude/settings.json`). Exit 2 stops the call and says why.
It guards against a slip, not against someone who hides a command from it. Tests: `backend/tests/test_agent_guard.py`."""
import json
import os
import re
import shlex
import sys

GIT_VALUE = {"-C", "-c", "--git-dir", "--work-tree", "--namespace"}   # git's own options that take a value
TAG_READS = {"-l", "--list", "-n", "--contains", "--no-contains", "--points-to", "--merged", "--no-merged", "-v", "--verify",
             "-d", "--delete"}
OWNER = "That is the owner's to do (CLAUDE.md, The agents)."


class Stop(Exception):
    pass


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


def check_git(args):
    while args and args[0].startswith("-"):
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
    elif verb == "tag":
        names = [a for a in rest if not a.startswith("-")]
        reads = any(a.split("=")[0] in TAG_READS or re.fullmatch(r"-n\d+", a) for a in rest)
        if names and not reads:
            raise Stop(f"Creating a tag is a release. {OWNER}")
    elif verb == "update-ref" and any("refs/tags/" in a for a in rest):
        raise Stop(f"Creating a tag is a release. {OWNER}")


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


def check_line(line):
    for words in commands(line):
        while words and (re.match(r"\w+=", words[0]) or words[0] in ("sudo", "env", "command", "time", "nohup", "setsid", "exec", "then", "do", "else", "if", "!", "{", "$")):
            words = words[1:]
        if not words:
            continue
        tool = os.path.basename(words[0])
        if tool in ("bash", "sh") and "-c" in words[:-1]:
            check_line(words[words.index("-c") + 1])
        elif tool in ("git", "git.exe"):
            check_git(words[1:])
        elif tool == "gh":
            check_gh(words[1:])


def main():
    said = json.load(sys.stdin)
    tool, args = said.get("tool_name", ""), said.get("tool_input") or {}
    try:
        if tool == "Bash":
            check_line(args.get("command") or "")
    except Stop as why:
        print(why, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
