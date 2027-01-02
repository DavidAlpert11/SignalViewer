"""The second trial's recordings, their truth and its questions (docs/dev/reviews/2_0/spread_trial2.md). The same on
every run, from the seeds written in trial_existing.py and trial_new.py. No answer of the engine is asked.

    python tools/spread_trial2/make.py OUTDIR
"""
import os
import sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.normpath(os.path.join(HERE, "..", "..", "backend"))]

import numpy as np  # noqa: E402
import trial_core as core  # noqa: E402
import trial_existing  # noqa: E402
import trial_new  # noqa: E402


def one(out: str, rec: core.Recipe):
    groups, truth, twins = core.make(rec)
    d = core.folder(out, rec)
    core.write_csv(os.path.join(d, "recording.csv"), groups)
    core.dump(os.path.join(d, "truth.json"), truth)
    np.savez_compressed(os.path.join(d, "twins.npz"), **twins)
    return truth, core.ask(os.path.join(d, "recording.csv"), truth["recording"])


def main(out: str) -> None:
    questions, counts, digests = [], Counter(), {}
    for rec in trial_existing.recipes() + trial_new.recipes():
        truth, asked = one(out, rec)
        questions += asked
        counts.update(core.first_to_move(q, truth) for q in asked)
        for f in ("recording.csv", "truth.json"):
            digests[f"{rec.name}/{f}"] = core.sha(os.path.join(out, rec.name, f))
        print(f"{rec.name}: {len(truth['signals'])} signals, {len(rec.events)} events, {len(asked)} questions", flush=True)
    assert not {"svcore.jump_here", "svcore.jump_short"} & set(sys.modules), "the engine under trial was loaded"
    core.dump(os.path.join(out, "questions.json"), questions)
    core.dump(os.path.join(out, "digests.json"), digests)
    print(f"{len(digests) // 2} recordings, {len(questions)} questions; of them the signal moved later than another: {counts['later']}, "
          f"first: {counts['first']}, no event near: {counts['none']}")


if __name__ == "__main__":
    main(sys.argv[1])
