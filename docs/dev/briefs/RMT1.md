# RMT-1: a study's rounds on another computer by SSH (the design, 2026-12-29; FIN-1 D)

Measured = tried on a private sshd on 127.0.0.1; the rest is read in the code. Built after agent/jobs1 is merged.

## 1. One hour? Half of it. Decision: two commits, the first alone is safe and honest
- Commit 1 (about 60-75 min, strong builder): engine + CLI + routes + tests on sshd. Start there, shown here, Stop / Stop now, the end and its error, a dead computer said and taken back by a press. Usable from the CLI (`study-loop --on`) and the API.
- Commit 2 (about 45-60 min more, or a second builder against the route contract of section 3): *Run on*, *Add a computer...*, the Runs page lines, i18n en/he, one e2e check. Without it nothing is on screen, so do not announce RMT-1 after commit 1.
- Cut from the first version, and said on screen:
  - Pause / Go on, priority, runs at once, cores per run for a remote row: read-only. They live in the OTHER computer's `~/.signalviewer/running/<id>.asked` (`jobs.change`, `jobs._asked`), and its id is the sha1 of the path there. Through the study folder = a `.<study>.asked` beside the study read in `jobs.read` / `study_says`: about 1-1.5 h, all inside jobs.py (jobs1's file). Do it after jobs1.
  - Changing the other computer's cores for runs: shown, not changed (about 30 min later, one ssh call of `study-running --computer-cores`).
  - Windows as the far computer: written, untried, said so. Full paths inside the study are not translated: the check lists them.
  - A test run and anything else that does not pass `loop._start_manager` still runs here: the builder greps and words it.

## 2. The mechanism
**Lock: the far manager takes it itself. No handover across hosts.** Ruled out: the app takes the lock and the manager takes it over, as locally (`manager.start` -> `study_lock.take_over`). Evidence: `take_over` is read-then-write and keeps the app's `host` and `boot` (`{**info, ...}`); `manager._watch` is safe only because `proc.poll()` tells it the child ended. Over a cut link nobody tells that: I killed the ssh client mid-command and the remote command went on (measured: 1 process left). The app's `release()` could then unlink a lock the manager had just taken.
1. App, `remote.start(path, ask, computer)` (new `backend/svcore/launch/remote.py`), called from `loop._start_manager` inside its `with _hear(s.path)` when `s.launcher.extra.get("run_on")` names a computer. Only there is `run_on` read: the far manager loads the same study and must ignore it.
2. Refuse early if `study_lock.runner(path)`. Token `T = "far-<time_ns>-<8 hex>"`. Write `.<study>.rounds` (`manager.state_file`) `{token: T, at, ask, ended: false, far: {from: host(), computer}}`.
3. One ssh call: `[*ssh, "-T", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10", "-o", "ServerAliveInterval=5", "-o", "ServerAliveCountMax=3", "--", dest, f"{command} _far"]`. Never `StrictHostKeyChecking`, never a password option. `dest` is refused if it starts with "-" or has a space.
4. **Quoting: none of ours.** Everything we send goes on stdin as one UTF-8 JSON line `{"do": "start", "study": "<path there>", "token": T}`; the answer is the stdout line that starts `SV1 ` (banners ignored). The command line holds only the user's own `command` text and a fixed ASCII word, so sh, cmd and PowerShell are alike. Measured: `/mnt/my lab's $x/מחקר.svstudy.json` arrived intact.
5. There, `study _far` (hidden, beside `_manage` in `signalviewer/study.py` `main`): waits up to 10 s for the state's token to be T (SMB caches), then starts `[*basics.study_cli(), "_manage", path, T, "far"]` detached, log to `.<study>.rounds.log`. It waits up to 20 s for the lock to carry T or the child to exit, then prints `SV1 {"started": true, "pid", "host"}` or `{"started": false, "why"}`.
6. `loop.manage`: with `far`, `study_lock.acquire(key, token=T, by=MANAGER)` instead of `take_over` (two optional arguments on `acquire`; retry 10 s while the holder is a momentary look such as `settle`; `""` back = "the folder cannot be written there", refuse). O_EXCL is the one atomic step. Its `manager.entry(key, ..., beside=manager.state_file(key, "job"))`: `entry` takes `**more`, so manager.py is untouched.
- **Detached.** Linux/macOS: `start_new_session=True`, stdin DEVNULL, stdout to the log. Measured: the launcher answered in 0.48 s and the child wrote its file 3 s after the link closed; without the redirects ssh waits for the child (4.4 s). Windows: `DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP | CREATE_BREAKAWAY_FROM_JOB`, untried. Linux with logind `KillUserProcesses=yes` kills it at logout. So check 5 below proves it on each computer.
- **Link drops while starting** (ssh exit 255, timeout 45 s, no `SV1` line): watch the lock 30 s. Lock carries T: started. Else delete the state if its token is still T and say "the link dropped; nothing holds the study; press Run again". If it starts late after all, the lock shows it as running there. Twice is impossible: one T, one command, an exclusive create; a second press writes T2 and the first manager returns 2 (`asked.get("token") != token`).
- **Seen from here.** Already works: `study_lock.manager()` is None for another host, so `loop._other` -> `runner()` -> the page's `lpRunner` ("... on labpc"). `loop.stop` -> `stop_elsewhere` -> `ask_stop` writes `.stop` with the lock's token. The end: `_hear_manager` -> `manager.ended` reads `.rounds` (error, slept, late, log tail). One fix: `loop.send`'s wait loop, `going = manager.alive(path) or study_lock.runner(path) is not None`.
- **Alive, when its computer died.** `_dead` stays False for another host: never an automatic takeover (a sleeping laptop wakes up). The manager writes `.<study>.job` every 10 s: its `jobs` entry + `beat` (a counter) + `now` + `computer: {cores, set, of, used}`. The app keeps `(beat, time.monotonic())` per study; unchanged for 120 s of the LOCAL clock = "no sign of life for N min". Content read, never mtime. *Take it back* = `study_lock._remove_dead(file, info)` then `loop.settle(path)`. In the same beat the manager reads the lock: token not its own -> it stops its runs and ends.
- **Clocks.** Nothing of two computers is compared. The app shifts `began`, `ends_at`, `ended_at` by `local now - entry["now"]` when the beat changes.
- **Network folders.** `atomic_write` and O_EXCL are fine on NFSv3+ and SMB. `_as_study_says` goes by mtime: up to a minute late on NFS. Stop is heard within seconds, not 0.5 s.
- **Paths.** `computers.json` holds `{here, there}` pairs, longest prefix wins; the separator is that of `there`. Relative paths in the study just work. Full ones (the program, tables, `history[].folder` after Save as > leave) are read there as written: `_far check` runs `study_files.missing(s)` there and names them.

## 3. Formats
- `~/.signalviewer/computers.json`: `{"computers": [{"name", "ssh": "me@10.0.0.7 or an alias of ~/.ssh/config", "command": "signalviewer-cli study", "folders": [{"here": "Z:\\lab", "there": "/mnt/lab"}], "checked": {"at", "version", "host", "platform", "cores"}}]}`.
- `~/.signalviewer/far_runs.json`: `{<study path here>: {"computer", "token", "at"}}`: which `.job` files the Runs page reads.
- Study: `launcher.run_on: "<name>"`, optional, absent = here (the schema's launcher has `additionalProperties: true`; lives in `launcher.extra`; add a line to `docs/dev/study.schema.json`). A name not in this computer's list: refused, "add it or choose This computer".
- Env: `SIGNALVIEWER_SSH` (ssh program and first arguments, for tests: OpenSSH ignores $HOME for its config) and `SV_HOST` in `study_lock.host()` (both "computers" here are called `vm`, measured).
- Routes in `backend/app/routes/sweeps_farm.py`, with `response_model`, then `tools/make_api_types.py`:
  - `GET/POST/DELETE /api/sweeps/computers`
  - `POST /api/sweeps/computers/check {ssh, command, here, there, study_path?}` -> `{steps: [{key, ok, code, values}]}`
  - `POST /api/sweeps/computers/take-back {study_path}`
  - `GET /api/sweeps/running` gains `computers: [{name, cores, set, of, used, silent_s, running, ended}]`, each row with `study` = the path HERE and `on`.
- CLI: `study-computers list | add NAME --ssh --command --here --there | check NAME [STUDY] | remove NAME`; `study-loop STUDY --on NAME` (starts, says where, returns; `study-stop` works as it is).
- Checks, in order, each stops the rest:
  1. `reached`: ssh exit 0. All ssh failures are exit 255 with one line (measured): "Could not resolve", "Connection refused/timed out", "Host key verification failed" -> "connect once yourself in a terminal and answer its question", "Permission denied" -> "it asks for a password: set up a key; Signal Viewer never asks for one".
  2. `there`: exit 127 = the command is not found (measured); version must equal ours, else refused.
  3. `folder`: a token file written here, read there by the mapped path.
  4. `program`: the missing files there, by name.
  5. `stays`: a detached child writes a second token 3 s after the link closed.
  6. `clock`, a warning: that computer against the folder's own clock by a probe file's mtime, over 2 s said. `places.py:445` and `results.py:789` compare a file's time with the runner's clock.

## 4. The screen
- `frontend/src/components/sweeps/RunSettings.tsx`, beside runs at once: *Run on:* [This computer | labpc | Add a computer...] through `editStudy`. Under it when not here: "New: try it on a small round first."
- New `components/sweeps/AddComputer.tsx`: name; address (name, IP or user@host); the command there; this folder as that computer sees it; *Check*; six lines with a tick or the words. *Add* only when 1-3 and 5 hold.
- New `components/RunsFar.tsx`, one line in `RunsPage.tsx` after `rq-computer`. Per computer: "labpc: 3 in use of 8 cores (7 for runs, set there)", its rows with Stop / Stop now / Show / Results; no line of ours: "nothing of yours runs there".
- Words in `i18n/study.ts` + `he/study.ts`, `rnw*` in `i18n/app.ts` + `he/app.ts`:

| English | Hebrew |
|---|---|
| Run on: / This computer / Add a computer... | להריץ על: / המחשב הזה / הוספת מחשב... |
| Reached | יש קשר |
| Signal Viewer is there (version {v}) | Signal Viewer נמצא שם (גרסה {v}) |
| The folder is seen there as {path} | התיקייה נראית שם בנתיב {path} |
| The study's program is found there | התוכנית של המחקר נמצאת שם |
| A program started there goes on after the link closes | תוכנית שהופעלה שם ממשיכה אחרי סגירת הקשר |
| It asks for a password. Signal Viewer never asks for or keeps one: set up an SSH key and connect once yourself. | המחשב מבקש סיסמה. Signal Viewer לא שואל ולא שומר סיסמאות: הגדירו מפתח SSH והתחברו פעם אחת בעצמכם. |
| New: try it on a small round first. | חדש: נסו קודם על סבב קטן. |
| No sign of life from {name} for {m} min. If that computer is off: Take it back. | אין סימן חיים מ-{name} כבר {m} דקות. אם המחשב כבוי: להחזיר לכאן. |
| Pause, priority and runs at once are changed on that computer for now. | השהיה, עדיפות וריצות במקביל משתנות בינתיים רק במחשב ההוא. |

## 5. Tests: `backend/tests/test_remote_runs.py`, skipped without `/usr/sbin/sshd` or on win32
sshd and ssh 9.6 are installed here (root), no apt needed. The fixture is the recipe I ran: `the architect's sketch sshd_config` (Port on 127.0.0.1, own HostKey and AuthorizedKeysFile, `UsePAM no`, `StrictModes no`, `SetEnv HOME=<tmp>/home`), `the architect's sketch ssh_config`, and the launcher sketch `the architect's sketch far.py`. `SIGNALVIEWER_SSH="ssh -F <cfg>"`; command = `env SV_HOST=labpc PYTHONPATH=<backend> <python> -m signalviewer.study`; `there` = a symlink to `here` (two paths, one folder). A CLI start over ssh costs 2.0 s (measured): keep to about 10 calls, use the demo measure as `test_rounds_manager.py` does.
Must be tried:
1. The six checks pass. Each failure gives its words: closed port, unknown host key (`UserKnownHostsFile` empty), no accepted key, command not found, wrong `there`, an absolute program path missing there.
2. Start: the lock has `host: labpc`, `by: rounds`, token T; the far HOME has the list entry and ours has none; progress here says runner on labpc; the round ends; `manager.ended` gives its last word.
3. A path with a space, a quote, `$` and Hebrew.
4. Stop and Stop now through the folder.
5. Two starts at once: one runs, one is refused in words, one manager process.
6. The link cut while starting (a wrapper as `SIGNALVIEWER_SSH` that sends, then kills itself): the outcome is read from the lock, never two managers.
7. `kill -9` the manager: silent after the limit (patched to 3 s), *Take it back*, Run here sends only what is missing.
8. SIGSTOP the manager, take back, SIGCONT: it stops itself.
9. An old study without `run_on` runs here as before; `run_on` of an unknown name is refused.
Plus one e2e check in the Runs story (computers answered by a stub route); `test_study_lock.py`, `test_rounds_manager.py`, `test_running_jobs.py` stay green.

## 6. Where it meets jobs1
- `jobs.py`: one touch, the end of `jobs.write`: `if entry.get("beside"): atomic_write(entry["beside"], ...)` with `beat`, `now`, `computer`. `view()` and `entries()` untouched: the route adds `computers: remote.view()`.
- `manager.py`: nothing if `_far` carries its own 12 lines of Popen. Better, after jobs1 merges: take the env/cwd/flags/log lines of `manager.start` out as `manager.spawn(path, token, *more)`, used by both, as its own small first commit.
- `RunsPage.tsx`: one line that renders `RunsFar`. jobs1's "start later / after another" must also start through `loop._start_manager`, or a remote study starts here. Rebase on jobs1 before starting.

## 7. The five faults most likely to be made
1. Releasing or deleting a lock from here after a failed ssh. From here only the state file is deleted (token still T), and the lock only by *Take it back*.
2. Returning from `remote.start` before the lock is seen, or outside `_hear(path)`: the next progress poll runs `manager.ended`, removes the state, the manager finds no ask and the page says ENDED_UNSAID. A third computer with the study open can still do this: known, not solved.
3. The Runs row carrying the path THERE (the entry's `study`): Stop then goes to a file that does not exist here. Also `handed()` and `manager()` compare pids without the host; harmless in this design, wrong the moment somebody reuses the handover.
4. Judging life or staleness by mtime or `time.time()` across computers. The existing `study_lock.writing` does: `.saving` older than 15 s by mtime is removed, so with a folder clock 15 s off, the app and the far manager both write the study file and a round's record can be lost. For a lock of another host, go by "the same token seen for the whole wait" instead. Not measured (one clock here).
5. Putting a path or the token on the ssh command line "just this once", or adding `StrictHostKeyChecking=accept-new` to make the test pass. The test accepts the host key in its own `known_hosts` file.

Still open: `loop._LOCK` is held over the ssh call (used only at loop.py:538 and :2961, so only other starts wait, up to 45 s); two hosts with the same pid and thread id share `atomic._tmp_for`'s temp name in one folder (add the host to it); nothing was tried on two real computers, a real NFS/SMB share or Windows.
