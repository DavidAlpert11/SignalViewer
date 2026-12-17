---
name: signalviewer
description: Analyse time-series recordings and test data with Signal Viewer - CSV, Parquet, Excel, MATLAB/Simulink .mat, HDF5, ArduPilot .bin/.tlog, PX4 .ulg, ROS 2 .mcap, CAN with DBC, raw bytes. Use when the user asks about a recording, a log, a test or simulation run, signals, limits, a comparison of runs, a report, or many runs of a parameter sweep. Start here; it says which Signal Viewer skill fits next.
license: MIT
---

# Signal Viewer - the entry

Signal Viewer is an offline workbench for time signals: it reads the recording, computes every number on **all**
the samples and draws pictures that never leave a point out. You drive it from the command line (or its MCP tools);
the user can look at the same file in the app.

## Find the command

Use the first that works, and keep using it:

```bash
signalviewer-cli --version                 # pip install signalviewer
python cli.py --version                    # in the Signal Viewer source folder
SignalViewer.exe cli --version             # the Windows Portable (its folder)
```

If the agent has the `signalviewer` MCP server, its tools are the same commands (`compare-objects` is
`compare_objects`); their arguments are the flags without `--`. Below, `signalviewer-cli` stands for whichever works.

`signalviewer-cli describe` lists every command; `signalviewer-cli describe <command>` its flags;
`signalviewer-cli <command> --help` the details. Add `--json` to any command for one JSON answer on stdout - read
that, not the text. With `--json` an error is `{"error": "...", "exit": N}`.

## A first look, in three commands

```bash
signalviewer-cli overview FILE --json            # what the recording is: length, phases, what stands out
signalviewer-cli info FILE --match "alt" --json  # the signals you need, their exact names and units
signalviewer-cli stats FILE --signals "Alt" --json   # the numbers, on every sample
```

No recording at hand (to try, to show the user what the tool does)? `signalviewer-cli examples` lists the
examples; `signalviewer-cli examples ardupilot --json` writes one's files and gives their paths.

Then the skill that fits the task, below. An agent that does not load skills reads the same text with
`signalviewer-cli guide TOPIC` (the MCP tool `guide`; `guide` alone prints this page): the skill
`signalviewer-map` is `guide map`, and so on.

## Which skill next

| The user wants | Skill |
|---|---|
| to know what is in a file, a number, when something happened, a picture, a part exported | `signalviewer-explore` |
| pass / fail against limits or requirements, CI | `signalviewer-check` |
| a run against a golden run, where two runs parted, what changed first, a simulation against a test, two navigation solutions | `signalviewer-compare` |
| a map: tracks, objects, places - an offline HTML page, a picture, 3D, KML | `signalviewer-map` |
| a report for people (HTML, PDF, Word, PowerPoint) | `signalviewer-report` |
| many runs: a table of results, which settings hold, why some runs differ | `signalviewer-sweeps` |
| bytes, a serial link, packets, CAN, a format of their own | `signalviewer-messages` |
| to see it in the app | `signalviewer-show` |

## Rules that keep the answers right

- **Numbers from the tool, never from a picture.** A maximum, a duration, a count: `stats`, `when`, `check`. A
  picture (`plot`) is for seeing the shape, and it draws every spike, but you do not read values off it.
- **Names as the file has them.** Run `info` (or `info --match`) first; a name may be written without its unit and in
  any case when that is one signal (`ATT.Roll` for `ATT.Roll [deg]`). A wrong name gets the closest names back.
- **Conditions** (`--where`, `when`, checks `during`): `Speed > 20 and Gear == 4`, `{Name with spaces [unit]} < 3`,
  a state's text in quotes: `{Mode} == "CRUISE"`.
- **Exit codes mean something:** 0 done / passed, 1 an error or a failed check, 2 a check could not be made (missing
  data - never a silent pass), 3 `when`: never / `parted`, `changed`: nothing parted / changed. A failed check is an answer to report, not a tool failure.
- **Time** is in seconds of the file's own clock; `info` gives each signal's start and end.
- **Look before you hand it over.** A page or a picture you made for the user (a map, a plot page, a report): add
  `--check` (or run `signalviewer-cli snapshot PAGE.html`) - a headless Chrome / Edge draws it as its reader will;
  open the `.check.png` it writes and look. Exit 1 means it looks blank or its script failed: fix it first.
- **Tell the user what you ran** (the command line), so they can run it again or put it in CI.
- **Offline and local.** Nothing is sent anywhere; the files stay on the user's machine.
