"""Optuna as the study loop's optimizer (ask / tell). Optuna is yours to install (`pip install optuna`); Signal Viewer
does not need it. Run per round:   python optuna_optimizer.py {{state}} {{out}}

Every run so far is told to a fresh study (a set that does not hold is told as failed), then `want` sets are asked.
The app snaps them to the envelope and drops the ones tried already."""
import csv
import json
import sys

try:
    import optuna
except ImportError:
    sys.exit("optuna_optimizer.py needs Optuna: pip install optuna (or use my_optimizer.py, plain Python).")


def main(state_path, out_path):
    with open(state_path, encoding="utf-8") as f:
        state = json.load(f)
    names, want = state["names"], int(state["want"])
    sense = state["goal"][0]["objective"]["sense"] if state["goal"] else "min"
    dist = {}
    for p in state["params"]:
        if "values" in p:
            dist[p["name"]] = optuna.distributions.CategoricalDistribution(p["values"])
        else:
            dist[p["name"]] = optuna.distributions.FloatDistribution(p["min"], p["max"], log=bool(p.get("log")))
    optuna.logging.set_verbosity(optuna.logging.WARNING)
    study = optuna.create_study(direction="maximize" if sense == "max" else "minimize",
                                sampler=optuna.samplers.TPESampler(seed=int(state["round"])))
    for r in state["runs"]:
        params = {n: r["values"][n] for n in names if n in r["values"]}
        if len(params) != len(names) or any(n in dist and isinstance(dist[n], optuna.distributions.CategoricalDistribution)
                                            and params[n] not in dist[n].choices for n in names):
            continue
        ok = r["holds"] and r["score"] is not None
        study.add_trial(optuna.trial.create_trial(params=params, distributions=dist, value=r["score"] if ok else None,
                                                  state=optuna.trial.TrialState.COMPLETE if ok else optuna.trial.TrialState.FAIL))
    sets = []
    for _ in range(want):
        t = study.ask(dist)
        sets.append({n: t.params[n] for n in names})
        study.tell(t, state=optuna.trial.TrialState.FAIL)          # asked, not run yet: not a result
    with open(out_path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=names)
        w.writeheader()
        w.writerows(sets)
    print(f"round {state['round']}: {len(sets)} sets asked of Optuna")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
