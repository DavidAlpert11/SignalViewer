"""The page's types of the server's answers, made from the server's own (ARCH-2): frontend/src/api.gen.ts.

    python tools/make_api_types.py            write the file (after a change to a declared answer or request)
    python tools/make_api_types.py --check    exit 1 when the file is old

AREAS are the route files whose every JSON answer is declared (response_model); one that is not stops here. The next area: its name in
AREAS, its routes declared, its hand-written types out of api.ts. A model is an interface; `Answers["POST /api/x"]` is what a route
answers. A field with a default in Python is one an answer may not have, so it is `name?:` here."""
import argparse
import importlib
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "frontend", "src", "api.gen.ts")
AREAS = ("objects", "maps", "heights", "sweeps_far")
HEAD = "/* Made by tools/make_api_types.py from the server's declared types (backend/app/routes: {}). Do not edit by hand. */\n"


def ts(s: dict) -> str:
    """A JSON schema as a TypeScript type."""
    if "$ref" in s:
        return s["$ref"].rsplit("/", 1)[-1]
    if "anyOf" in s or len(s.get("allOf", [])) == 1:             # (allOf of one: how an older pydantic writes a reference with a description)
        return " | ".join(dict.fromkeys(ts(x) for x in s.get("anyOf") or s["allOf"]))
    if "const" in s or "enum" in s:
        return " | ".join(json.dumps(v, ensure_ascii=False) for v in s.get("enum") or [s["const"]])
    kind = s.get("type")
    if kind == "array":
        if "prefixItems" in s:
            return "[" + ", ".join(ts(x) for x in s["prefixItems"]) + "]"
        one = ts(s.get("items", {}))
        return f"({one})[]" if " | " in one else f"{one}[]"
    if kind == "object":
        more = s.get("additionalProperties")
        return f"Record<string, {ts(more) if isinstance(more, dict) else 'unknown'}>"
    return {"string": "string", "integer": "number", "number": "number", "boolean": "boolean", "null": "null"}.get(str(kind), "unknown")


def _said(text: str, pad: str = "") -> str:
    text = re.sub(r"\s+", " ", text or "").strip().replace("*/", "* /")
    return f"{pad}/** {text} */\n" if text else ""


def interface(name: str, s: dict) -> str:
    must = set(s.get("required", []))
    rows = [_said(f.get("description", ""), "  ") + f"  {k if re.fullmatch(r'[A-Za-z_$][A-Za-z0-9_$]*', k) else json.dumps(k)}{'' if k in must else '?'}: {ts(f)};\n"
            for k, f in s.get("properties", {}).items()]
    return _said(s.get("description", "")) + f"export interface {name} {{\n" + "".join(rows) + "}\n"


def text() -> str:
    from fastapi import FastAPI
    app = FastAPI()
    for a in AREAS:
        app.include_router(importlib.import_module(f"app.routes.{a}").router)
    doc = app.openapi()
    answers, undeclared = [], []
    for path, ways in doc["paths"].items():
        for way, r in ways.items():
            content = r["responses"]["200"].get("content", {}).get("application/json")
            if content is None:                                    # a tile, the ground's heights: not JSON (response_class=Response)
                continue
            if not content["schema"]:
                undeclared.append(f"{way.upper()} {path}")
                continue
            answers.append(f"  {json.dumps(way.upper() + ' ' + path)}: {ts(content['schema'])};\n")
    if undeclared:
        raise SystemExit("No declared answer (response_model): " + ", ".join(undeclared))
    models = {k: v for k, v in doc["components"]["schemas"].items() if k not in ("HTTPValidationError", "ValidationError")}
    return HEAD.format(", ".join(f"{a}.py" for a in AREAS)) + "\n" + "\n".join(interface(k, models[k]) for k in sorted(models)) \
        + "\n/** What each route answers. */\nexport interface Answers {\n" + "".join(sorted(answers)) + "}\n"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true", help="exit 1 when the file is old, write nothing")
    a = ap.parse_args()
    sys.path.insert(0, os.path.join(ROOT, "backend"))
    now = text()
    old = ""
    if os.path.isfile(OUT):
        with open(OUT, encoding="utf-8") as f:
            old = f.read()
    if a.check:
        if old != now:
            print("frontend/src/api.gen.ts is old: a declared answer of the server changed. Run: python tools/make_api_types.py")
        return int(old != now)
    if old != now:
        with open(OUT, "wb") as fb:
            fb.write(now.encode("utf-8"))
    print(f"frontend/src/api.gen.ts: {'written' if old != now else 'as it was'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
