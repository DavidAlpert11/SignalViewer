"""The engine is asked the committed questions, once, as the page asks (the route of /api/jumphere), and its answers are kept for the judges.

    python tools/spread_trial3/ask.py RECORDINGS OUT.json OUT.txt      (RECORDINGS: what make.py wrote)

The questions are the ones committed before any answer (questions.json here), never those that make.py would choose with today's finder."""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ["HOME"] = os.environ["USERPROFILE"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(HERE, "..", "..", "backend"))
GROUPS = ("before", "with", "cannotTell", "after")


def main(made, out, text):
    from app.routes.analysis import JumpHereRequest, jump_here_route
    from app.store import store
    asked, lines = [], []
    with open(os.path.join(HERE, "questions.json"), encoding="utf-8") as fh:
        questions = json.load(fh)
    here = rid = None
    for i, q in enumerate(questions, 1):
        if q["recording"] != here:
            if rid:
                store.remove(rid)
            here, rid = q["recording"], store.open_file(os.path.join(made, q["recording"])).id
        a = jump_here_route(JumpHereRequest(signal=f"{rid}/{q['signal']}", a=q["a"], b=q["b"], at=q["at"], runs=[rid]))
        asked.append({"n": i, **q, "answer": a})
        j, short = a.get("jump"), a.get("short") or {}
        lines.append(f"## {i}  {q['recording'].split('/')[0]}  {q['signal']}  pointed at {q['at']:.5g}")
        if not j:
            lines.append(f"   NO JUMP: {a.get('none')}  nearest {a.get('nearest')}")
            continue
        lines.append(f"   jump {j['kind']} {j['before']:.4g} -> {j['after']:.4g}  t {j['t']:.6g}  band {j['lo']:.6g} .. {j['hi']:.6g}")
        lines.append("   headline: " + json.dumps({k: v for k, v in short.items() if v is not None}, ensure_ascii=False))
        for g in GROUPS:
            for x in sorted((x for x in a[g] if x.get("line")), key=lambda x: x["line"]):
                c = x["change"]
                lines.append(f"   line {x['line']}{'' if x.get('lead') else ' (joined)'}  [{g}] {x['name']}  rel {x['rel']:.4g} ({x['relLo']:.4g} .. {x['relHi']:.4g})  t {c['t']:.6g}  band {c['lo']:.6g} .. {c['hi']:.6g}  count {x['count'].get('said')}")
        lines.append("   folded: " + "; ".join(f"{g}: " + ", ".join(x["name"] for x in a[g] if not x.get("line")) for g in GROUPS if any(not x.get("line") for x in a[g])))
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(asked, fh, ensure_ascii=False, indent=1)
    with open(text, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    print(len(asked), "asked")


if __name__ == "__main__":
    main(*sys.argv[1:])
