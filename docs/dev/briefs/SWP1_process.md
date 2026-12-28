# SWP-1 brief P: the rounds run in a process of their own

**Goal and why.** The owner (2026-12-28): "is it not better that the app sends the runs to an outside process instead of taking everything on itself - a user may want to go on looking at results while runs go". The runs are processes already; what loads the app is the *manager* of the rounds (choosing, matching thousands of result files, merging, ranking),
a thread of the app's server that holds Python's one lock (measured: `svcore/launch/results.status` takes most of it). It moves to a process of its own; the app only looks.

**What is there.** The command line runs the same loop (`signalviewer/study.py cmd_loop`), a study has one runner (`svcore/study_lock.py`), and the app already shows and stops a study that *another* program runs (`loop.progress runner`, `stop_elsewhere`, `ask_stop`). Build on that; no second mechanism.

**Done when**
1. `loop.start_background` (every action and option it has: next / run, max_rounds, clean, strategy, manual, shown) starts a child process of the app's own Python / the Portable's own exe (`basics.study_cli()`, `_cli_env()`), below normal priority, that takes the study's lock and does exactly what the thread did. A refusal that is known before anything starts is still the answer of the call.
2. The page sees no difference: running, the round's counts, *starting*, the best so far, the pause after five failures and *Go on anyway*, Stop now / after the round, errors with their words, *slept*, the round that ended, convergence; no "another window runs it" for the app's own child. The progress stays cheap: what the child worked out (the table so far) is read, not worked out again.
3. The app closing: the question of today (`RoundsCloseDialog`, `rounds_running`, `stop_all`) offers *Go on in the background* too - the runs go on without the app, and an app opened again shows them running and can stop them. The default stays what it is today.
4. The child dies (killed, out of memory): said as an error with what to do, the lock is let go, the next press goes on with what is missing (`interrupted`, `_settle_rounds`). No process is left behind when the user chose to stop.
5. Windows, macOS, Linux, the frozen exe. No console window on Windows.
6. The studies of the tests run by a clock of their own (`tests/study_clock.py`) need the manager in the same process: an environment variable or an argument keeps the old way for them; the real way has tests of its own (start, stop now, stop after, a paused round, an error, a killed child, the app opened again), in `test_study_real_runs.py`'s manner.
7. Measured with `/tmp/perf/lat2.sh` (a round of 2,100 runs; it prints the median and the worst time of three requests; run it alone, `bash /tmp/perf/lat2.sh <checkout> <port> <folder>`): before, a small request takes 0.04 s (0.33 at worst), the progress 0.27 s (0.50). Give the new numbers.

**Start reading:** `backend/svcore/loop.py` (`runner`, `_hear_stop`, `_snapshot`, `start_background`, `stop`, `progress`, `running_here`, `stop_all`, `busy*`, `ERRORS`, `_STOP*`, `_RUN`, `_SENDING`), `study_lock.py`, `night.py`, `launch/{sending,processes,results,pace,basics}.py`, `app/routes/sweeps_farm.py`, `signalviewer/study.py cmd_loop`.
