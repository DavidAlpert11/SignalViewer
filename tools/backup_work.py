"""Everything built here is on GitHub too: pushes each local branch agent/* that has commits GitHub does not have (never by force), and says what is
not committed in any worktree. A cloud machine is taken away without a word, and what was only on it is gone.

  python tools/backup_work.py            after each worker's report, before a handing over, and every hour while workers build
"""
import subprocess
import sys


def git(*a, cwd=None):
    r = subprocess.run(["git", *a], cwd=cwd, capture_output=True, text=True)
    return r.returncode, r.stdout.strip(), r.stderr.strip()


def main():
    bad = open_ = 0
    git("fetch", "-q", "origin")
    for b in git("for-each-ref", "--format=%(refname:short)", "refs/heads/agent")[1].split():
        n = int(git("rev-list", "--count", b, "--not", "--remotes=origin")[1] or 0)
        if n:
            code, _, err = git("push", "-q", "origin", f"{b}:{b}")
            bad |= code
            print(f"{b}: {n} commits {'pushed' if not code else 'NOT pushed: ' + (err.splitlines() or ['?'])[-1]}")
    at = None
    for line in git("worktree", "list", "--porcelain")[1].splitlines():
        if line.startswith("worktree "):
            at = line[9:]
        elif line.startswith("branch ") and at:
            n = len([x for x in git("status", "--short", cwd=at)[1].splitlines() if x])
            if n:
                open_ += n
                print(f"{line[18:]}: {n} files not committed in {at}")
    print("NOT all of it is on GitHub" if bad else f"what is committed is on GitHub; {open_} files are not committed yet" if open_ else "all of it is on GitHub")
    return bad


if __name__ == "__main__":
    sys.exit(main())
