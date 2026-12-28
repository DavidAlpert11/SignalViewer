"""An optimizer of your own for Signal Viewer's study loop (ask / tell) - plain Python, standard library only.

Signal Viewer runs it once per round:   python my_optimizer.py {{state}} {{out}}
  {{state}}  JSON: the envelope (each parameter's values, or min / max), every run so far (values, holds, score,
             `distance`: how far it is from all the limits together, `limits`: from each one), the limits, the conditions,
             the goal, `want` (how many sets the round wants) and the sets already tried.
  {{out}}    the sets to run next: a CSV with a column per parameter (JSON - a list of sets - works too).
The app snaps every set to the envelope (unless `snap: false`), drops sets already tried and expands each one to the
scenarios. Here: around the best sets that hold - while none does, around those nearest to the limits - a step or two along each
parameter for most of the round, then random sets to fill up.
Replace `propose` with your own method (a model, a Bayesian optimizer, an expert rule)."""
import csv
import json
import random
import sys


def propose(state):
    names, want = state["names"], int(state["want"])
    axes = {p["name"]: p for p in state["params"]}
    rng = random.Random(f"{state['study']}/{state['round']}")          # the same study gives the same rounds
    good = [r for r in state["runs"] if r["holds"] and r["score"] is not None]
    sense = (state["goal"][0]["objective"]["sense"] if state["goal"] else "min")
    good.sort(key=lambda r: r["score"], reverse=sense == "max")
    if not good:                                                      # none meets the limits: the nearest ones
        good = sorted((r for r in state["runs"] if r.get("distance") is not None), key=lambda r: r["distance"])
    tried = {tuple(t) for t in state["tried"]}
    out, seen = [], set()

    def value_near(name, v, steps):
        a = axes[name]
        if "values" in a:
            vals = a["values"]
            i = min(range(len(vals)), key=lambda j: abs(vals[j] - v) if not isinstance(v, str) else (vals[j] != v))
            if isinstance(v, str):                                    # a word: any other
                return rng.choice(vals)
            return vals[max(0, min(len(vals) - 1, i + steps))]
        span = (a["max"] - a["min"]) * 0.05 * steps
        return min(a["max"], max(a["min"], v + span))

    def add(s):
        key = tuple(s[n] for n in names)
        if key not in seen and key not in tried:
            seen.add(key)
            out.append(s)

    moves = [(best, n, steps) for best in good[:3] for n in names for steps in (-2, -1, 1, 2)]    # around the best three
    rng.shuffle(moves)
    for best, n, steps in moves:
        if len(out) >= max(1, want * 3 // 4):
            break
        s = {m: best["values"][m] for m in names}
        s[n] = value_near(n, s[n], steps)
        add(s)
    for _ in range(50 * want):                                        # then random sets of the envelope
        if len(out) >= want:
            break
        add({n: (rng.choice(axes[n]["values"]) if "values" in axes[n] else rng.uniform(axes[n]["min"], axes[n]["max"]))
             for n in names})
    return out[:want]


def main(state_path, out_path):
    with open(state_path, encoding="utf-8") as f:
        state = json.load(f)
    sets = propose(state)
    with open(out_path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=state["names"])
        w.writeheader()
        w.writerows(sets)
    print(f"round {state['round']}: {len(sets)} sets proposed")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
