"""The optimisation loop: Signal Viewer as the manager of the runs (owner, 2026-11-13).

    propose the next runs (W15)  ->  hand them to the program / launcher (W17)  ->  wait for the results to
    appear in their folder  ->  read them (collected per round)  ->  rank (W14)  ->  propose again ...

until nothing is left to propose, the best has not changed for two rounds (converged), or a round limit. The
same loop for every study that has a `launcher` block: the smart-sweep demo (its simulator on local workers),
your own program on this PC (`local_workers`), or your farm's launcher (the loop then waits for the farm's
results in the folder - Signal Viewer is still the one that decides what runs next).

Each finished round adds a point to `loop_progress.json` next to the study (runs done, the best found): the
panel draws the convergence from it, and a loop can be stopped and started again later from where it was.

One program runs a study at a time (E2, svcore/study_lock.py): the app and the command line refuse each other (`Busy`).
The app's Next round / Run runs the loop in a process of its own (`manage`, svcore/launch/manager.py): the app only looks.

This file is the door: the code is in ``svcore/rounds/``, in parts that lean only on the ones before them -

* ``loop_state``    what runs: the stop that was asked, the line in the list of what runs; the state of the module is here only
* ``loop_start``    round 1, and a round of given sets
* ``loop_goal``     the goal, the best, each round's point, and whether a round still runs (``busy``, ``settle``)
* ``loop_propose``  what runs next, and why
* ``loop_watch``    the rounds from outside the loop: a round handed to a manager process, what runs here, the refusals
* ``loop_run``      one round: what the next press sends, sent, waited for, sent again
* ``loop_points``   the points read: has the best changed
* ``loop_shown``    what the panel shows
* ``loop_until``    rounds until something ends them: when to stop, the thread, the manager's own run, the start over
* ``loop_table``    the round about to be sent as a table; runs tried and sent again

``loop.X`` is the X of the part that has it (svcore/door.py). In a part, another part's name is reached through its module
(``loop_state._STOP``), never by a copied name: what a test puts there reaches every user.
"""
from __future__ import annotations

from typing import TYPE_CHECKING

from svcore.door import set_up
from svcore.rounds import loop_goal, loop_points, loop_propose, loop_run, loop_shown, loop_start, loop_state, loop_table, loop_until, loop_watch

if TYPE_CHECKING:
    # what the app, the command line and the engine's other files use of it (mypy says when a name is missing here)
    from svcore.launch import told  # noqa: F401
    from svcore.rounds.loop_goal import append_point, busy, goal_parts, goal_same, goal_since, interrupted, keep_target, measure  # noqa: F401
    from svcore.rounds.loop_goal import next_settings, no_goal, points, read_round, settle, stop, stop_elsewhere, target_of  # noqa: F401
    from svcore.rounds.loop_points import mark, progress_follows  # noqa: F401
    from svcore.rounds.loop_propose import NotAsked, check_due, checked, propose  # noqa: F401
    from svcore.rounds.loop_run import before_round, choose_unmatched, clean_preview, counted_points, keep_scales  # noqa: F401
    from svcore.rounds.loop_run import propose_next, resend_stopped, to_send, try_once_more  # noqa: F401
    from svcore.rounds.loop_shown import changes, late_of, progress  # noqa: F401
    from svcore.rounds.loop_start import at_most, combos_left, round_plan, start_names  # noqa: F401
    from svcore.rounds.loop_state import _STOP, _key, go_on_anyway, runner  # noqa: F401
    from svcore.rounds.loop_table import command_preview, round_file, round_results, round_table, run_again  # noqa: F401
    from svcore.rounds.loop_table import try_command, try_run, with_results, write_next  # noqa: F401
    from svcore.rounds.loop_until import manage, reset, round_limit, run_until, start_background, start_over, stop_reason  # noqa: F401
    from svcore.rounds.loop_watch import let_go, refuse_other, rounds_running, running_here, send, stop_all, take_back  # noqa: F401

set_up(__name__, (loop_state, loop_start, loop_goal, loop_propose, loop_watch, loop_run, loop_points, loop_shown, loop_until, loop_table))
