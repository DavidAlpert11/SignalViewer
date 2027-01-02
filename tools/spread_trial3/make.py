"""The third trial's recordings, their truth and its questions (docs/dev/reviews/2_0/spread_trial3.md). The same on every
run, from the seeds written in trial3.py. No answer of the engine is asked.

    python tools/spread_trial3/make.py OUTDIR
"""
import os
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import trial3  # noqa: E402  (puts spread_trial2 and the backend on the path)
import numpy as np  # noqa: E402
import trial_core as core  # noqa: E402

# the second set's rule with more of each recording's signals, in the same order of dice: 51 recordings, 200 questions
SIGNALS = 5


def one(out: str, rec: core.Recipe):
    groups, truth, twins = core.make(rec)
    d = core.folder(out, rec)
    core.write_csv(os.path.join(d, "recording.csv"), groups)
    core.dump(os.path.join(d, "truth.json"), truth)
    np.savez_compressed(os.path.join(d, "twins.npz"), **twins)
    with core.patched(core, SIGNALS=SIGNALS):
        return truth, core.ask(os.path.join(d, "recording.csv"), truth["recording"])


def main(out: str) -> None:
    questions, counts, digests = [], Counter(), {}
    for rec in trial3.recipes():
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
