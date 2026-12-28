"""The guard of the agents (`.claude/hooks/guard.py`): it stops a force push, a tag and a change of the version, and
nothing else. The version is tried in a small repository of its own."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

GUARD = Path(__file__).resolve().parents[2] / ".claude" / "hooks" / "guard.py"
pytestmark = pytest.mark.skipif(not GUARD.exists(), reason="the source tree only")


def ask(cwd, tool="Bash", **said):
    r = subprocess.run([sys.executable, str(GUARD)], input=json.dumps({"tool_name": tool, "tool_input": said, "cwd": str(cwd)}),
                       capture_output=True, text=True, encoding="utf-8")
    assert r.returncode in (0, 2), r.stderr
    return r.returncode == 2, r.stderr


def git(cwd, *args):
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args], cwd=cwd, check=True, capture_output=True)


@pytest.fixture()
def repo(tmp_path):
    (tmp_path / "backend" / "app").mkdir(parents=True)
    (tmp_path / "backend/app/version.py").write_text('"""v"""\n__version__ = "1.0.0"\n', encoding="utf-8")
    (tmp_path / "a.txt").write_text("a", encoding="utf-8")
    git(tmp_path, "init", "-q", "-b", "main")
    git(tmp_path, "add", ".")
    git(tmp_path, "commit", "-qm", "one")
    git(tmp_path, "update-ref", "refs/remotes/origin/main", "HEAD")
    return tmp_path


@pytest.mark.parametrize("line", [
    "git push --force origin main", "git push -f", "git push -uf origin x", "git push --force-with-lease origin HEAD:main",
    "git push origin +main", "cd /tmp && git push origin main --force", "git -C /tmp push -f", "bash -c 'git push -f'",
    "git tag v1.65.0", "git tag -a v1 -m x", "git push --tags", "git push origin refs/tags/v1", "git update-ref refs/tags/v1 HEAD",
    "gh release create v1", "gh api repos/o/r/git/refs -f ref=refs/tags/v1 -f sha=abc", "gh api repos/o/r/releases -f tag_name=v1",
    "gh workflow run build --ref main -f preview=true", "echo a\ngit push -f"])
def test_what_it_stops(tmp_path, line):
    stopped, why = ask(tmp_path, command=line)
    assert stopped and why.strip(), line


@pytest.mark.parametrize("line", [
    "git push origin HEAD:main", "git push -u origin claude/x", "git tag", "git tag -l 'v1*'", "git tag --points-to HEAD",
    "git log --oneline -f", "rm -f x", "git commit -m 'never git push --force; no git tag v1'", "grep -rn 'git tag' docs",
    "cat > n.md <<'EOF'\ngit push --force\ngit tag v1\nEOF", "git commit -F - <<'EOF'\ngit tag v1\nEOF",
    "gh workflow run nightly --ref main", "gh api repos/o/r/releases", "python -m pytest -q", "git status && git diff --stat",
    "git fetch origin --tags", "echo \"it's\""])
def test_what_passes(repo, line):
    assert ask(repo, command=line) == (False, ""), line


def test_the_version(repo):
    f = repo / "backend/app/version.py"
    assert ask(repo, "Edit", file_path=str(f), old_string="1.0.0", new_string="1.1.0")[0]
    assert ask(repo, "Write", file_path=str(f), content='__version__ = "2.0.0"\n')[0]
    assert not ask(repo, "Edit", file_path=str(f), old_string='"""v"""', new_string='"""The version."""')[0]
    assert not ask(repo, "Edit", file_path=str(repo / "a.txt"), old_string="a", new_string='__version__ = "3"')[0]
    # changed by another way (sed): the commit stops, staged or with -a, and so does a push of such a commit
    f.write_text('"""v"""\n__version__ = "1.1.0"\n', encoding="utf-8")
    assert not ask(repo, command="git commit -m x")[0]          # nothing of it is staged
    assert ask(repo, command="git commit -am x")[0]
    git(repo, "add", ".")
    assert ask(repo, command="git commit -m x")[0]
    git(repo, "commit", "-qm", "two")
    assert ask(repo, command="git push origin HEAD:main")[0]
