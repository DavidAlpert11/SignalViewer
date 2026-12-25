"""K7: a run that came back in a round the user took out of the calculation (`not_counted`), chosen again for the next round. The
engines do not see what is not counted, so they go to the same places: with long runs a night is wasted. Such a run stays
possible - the round may have been taken out because its program was wrong - and is said and not sent (near the best goes on to the next places instead, next_sets.next_runs): in the table of the
round it is unticked (`edited_runs.on`: ticked by the user), and what is sent without the table leaves it out (study-next,
study-loop, *Run until a stop condition*), unless asked for (`again`, their --again).

A round *left out* (B7: its rows are other runs' than were sent) gave nothing: its runs are new ones, as before."""
from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
from typing import Any, Dict, Iterator, List, Optional, Sequence

from svcore import study as studies

MARK = "ran"                                     # Proposal.extra: the round, not counted, it came back in
_AGAIN: ContextVar[bool] = ContextVar("again", default=False)


@contextmanager
def again(on: bool = True) -> Iterator[None]:
    """What is proposed in here is sent whole."""
    token = _AGAIN.set(on)
    try:
        yield
    finally:
        _AGAIN.reset(token)


def again_on() -> bool:
    return _AGAIN.get()


def held(p: studies.Proposal) -> bool:
    return p.extra.get(MARK) is not None and not _AGAIN.get()


def sent(s: studies.Study) -> Dict[Any, int]:
    """Each run that came back in a round not counted, and in no counted one -> that round (the last)."""
    skip = studies.round_choice(s, "not_counted")
    if not skip:
        return {}
    out: Dict[Any, int] = {}
    counted = set()
    for r in s.history:
        for p in r.proposals:
            if p.state in ("done", "partly done"):
                if r.round in skip:
                    out[studies.same_run(p)] = r.round
                else:
                    counted.add(studies.same_run(p))
    return {k: r for k, r in out.items() if k not in counted}


def mark(s: studies.Study, runs: Sequence[studies.Proposal]) -> None:
    was = sent(s)
    for p in runs:
        p.extra.pop(MARK, None)
        if was and (k := was.get(studies.same_run(p))) is not None:
            p.extra[MARK] = k


def said(runs: Sequence[studies.Proposal], names: Sequence[str], own: Dict[str, Dict[str, str]]) -> Optional[Dict[str, Any]]:
    """{runs, sets, rounds} of these; None: none. sets: combinations (names) of which every one is told by its values."""
    if not runs:
        return None
    sets = {tuple(studies.same_cell(p.values.get(own.get(p.table, {}).get(n, n))) for n in names) for p in runs}
    return {"runs": len(runs), "sets": len(sets), "rounds": sorted({int(p.extra[MARK]) for p in runs})}


def text(h: Dict[str, Any]) -> str:
    rounds = ", ".join(map(str, h["rounds"]))
    return f"{h['runs']} runs came back in round {rounds}, which is not counted"


def take_out(r: studies.Round) -> List[studies.Proposal]:
    """The round without them; those that went."""
    gone = [p for p in r.proposals if held(p)]
    if gone:
        r.proposals = [p for p in r.proposals if not held(p)]
    return gone
