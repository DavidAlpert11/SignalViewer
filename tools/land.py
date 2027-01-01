"""A branch comes to main, and main goes to GitHub only when it stands: merge, look, test, push. Each step stops the next.

  python tools/land.py agent/x "Merge agent/x: what a user gets" [-m "the run and who read it"] [--tests "tests/test_a.py tests/test_b.py"]
  python tools/land.py --push            only the looks, the quick tests and the push: what was solved by hand, a page of documents

On 2027-01-01 a merge stopped at a conflict, `git commit -a` finished it with the marks inside, and it was pushed: main did not start for some
minutes. So: nothing is committed for you after a conflict, and nothing is pushed with a mark in it, or red."""
import argparse
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def run(*a, **k):
    return subprocess.run(a, text=True, **k)


def out(*a):
    return run(*a, capture_output=True).stdout.strip()


def marks() -> str:
    """Files of the last commit, or of the disk, with the marks of a conflict in them."""
    return out("git", "grep", "-lE", r"^(<<<<<<< |>>>>>>> )", "--", ":!*.min.js")


def missing(tests: str, branch=None) -> list:
    """The test files that are neither here nor on the branch: said before anything is merged."""
    def there(f):
        path = os.path.normpath(os.path.join("backend", f)).replace(os.sep, "/")
        return os.path.exists(os.path.join(ROOT, path)) or bool(branch) and not run("git", "cat-file", "-e", f"{branch}:{path}", stderr=subprocess.DEVNULL).returncode
    return [t for t in tests.split() if not t.startswith("-") and not there(t.split("::")[0])]


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("branch", nargs="?")
    p.add_argument("message", nargs="?")
    p.add_argument("-m", "--more", default="")
    p.add_argument("--tests", default="")
    p.add_argument("--push", action="store_true")
    p.add_argument("--trailer", default="", help="the lines every commit ends with")
    a = p.parse_args()
    wrong = missing(a.tests, a.branch if not a.push else None)
    if wrong:
        return f"no such tests (they are read from backend/): {', '.join(wrong)}. Nothing was merged"
    if out("git", "branch", "--show-current") != "main":
        return "not on main"
    if out("git", "status", "--short", "--untracked-files=no"):
        return "not everything is committed (or a merge is half done): git status"
    run("git", "fetch", "-q", "origin")
    if run("git", "merge", "--ff-only", "-q", "origin/main").returncode:
        return "main here and on GitHub went different ways"
    was = out("git", "rev-parse", "HEAD")
    if not a.push:
        if not a.branch or not a.message:
            return "a branch and a message"
        text = "\n\n".join(x for x in (a.message, a.more, a.trailer) if x)
        if run("git", "merge", "--no-ff", "-q", "-m", text, a.branch).returncode:
            return "a conflict: solve it, `git commit`, then tools/land.py --push"
    steps = [("marks of a conflict", lambda: marks()),
             ("python compiles", lambda: run(sys.executable, "-m", "compileall", "-q", "backend/app", "backend/svcore", "backend/signalviewer", "tools").returncode),
             ("arch", lambda: run(sys.executable, "tools/arch.py", "check").returncode),
             ("tests", lambda: run(sys.executable, "-m", "pytest", "-q", "-n", "3", "tests/test_at_once.py", "tests/test_shared_state.py", "tests/test_layers.py", *a.tests.split(), cwd="backend").returncode)]
    for name, bad in steps:
        said = bad()
        if said:
            return f"{name}: {said}. Nothing was pushed" + ("" if a.push else f"; back to where it was: git reset --hard {was[:9]}")
    print(out(sys.executable, "tools/layers.py", "gone", was))
    if run("git", "push", "-q", "origin", "main").returncode:
        return "the push failed"
    print("on GitHub:", out("git", "log", "-1", "--format=%h %s"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
