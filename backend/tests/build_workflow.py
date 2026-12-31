"""build.yml as GitHub runs it: the file, the workflows of this repository it calls, and each of its jobs with what the caller gave it."""
import os
import re

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
WORKFLOWS = os.path.join(ROOT, ".github", "workflows")


def text(name="build.yml"):
    with open(os.path.join(WORKFLOWS, name), encoding="utf-8") as f:
        return f.read()


def called(name="build.yml"):
    """the files of the workflows `name` calls, theirs too"""
    out = []
    for f in re.findall(r"uses: \./\.github/workflows/(\S+)", text(name)):
        out += [x for x in [f, *called(f)] if x not in out]
    return out


def all_text():
    """build.yml and what it calls, one after the other"""
    return "\n".join(text(f) for f in ["build.yml", *called()])


def load(yaml, name="build.yml"):
    return yaml.safe_load(text(name))


def jobs(yaml, version="1.65.0"):
    """{job of build.yml: [(its values of `inputs` / `matrix`, a job of it as GitHub starts it)]}: one for a job written here, those of the workflow it calls"""
    out = {}
    for key, job in load(yaml)["jobs"].items():
        if "uses" not in job:
            out[key] = [({}, job)]
            continue
        doc = load(yaml, os.path.basename(job["uses"]))
        on = doc[True]["workflow_call"] or {}                            # yaml 1.1 reads the key `on` as true
        given = {k: v.get("default") for k, v in (on.get("inputs") or {}).items()}
        given.update({k: str(v).replace("${{ needs.plan.outputs.version }}", version) for k, v in job.get("with", {}).items()})
        out[key] = [(given, {"permissions": doc["permissions"], **j}) for j in doc["jobs"].values()]
    return out


def filled(value, given):
    """an expression with the caller's inputs in it"""
    return re.sub(r"\$\{\{ inputs\.(\w+) \}\}", lambda m: str(given[m[1]]), value)
