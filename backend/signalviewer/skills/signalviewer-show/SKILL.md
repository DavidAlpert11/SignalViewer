---
name: signalviewer-show
description: Show the user data in the Signal Viewer app, and know what they are looking at in it - open recordings or a saved session in the running app (or start it with them), or send arrays computed in Python straight into the open app as a run. Use when the user wants to see, zoom, or keep working on a file or a result interactively, after an analysis done from the command line, or asks about "this plot", "here", "the cursor" in the app.
license: MIT
---

# Show it in the app

Find the command as the `signalviewer` skill says.

## Open files

```bash
signalviewer-cli open FILE... [--json]          # into the running app, or the app started with them
signalviewer-cli open FILE... --no-start        # only if it is already running (exit 1 if not)
```

A saved session (`.svsession`) opens with its plots and notes. The app works offline and listens only on this
computer. Ask before starting the app on a machine where the user did not expect a window.

## What the user is looking at

When the user says "this plot", "here", "at the cursor", "the drop I marked" - read the app first:

```bash
signalviewer-cli view --json
```

It gives the files open, each tab and its plots (the signals with their file, the time `shown` - the zoom), the
`cursor` (t1, t2), the `notes` with their times, and whether the app runs now (`running`, `age`: seconds since the
app wrote it). `next` holds ready `stats` command lines for the plots of the tab on screen, in the time shown - run
them for the numbers. A note or the cursor is a time: `stats FILE --t0 T-5 --t1 T+5`, `plot ... --t0 ... --t1 ...`.

## Arrays from Python

```python
import signalviewer as sv
sv.show(t, {"speed error": err, "limit": lim}, name="my analysis")   # a run in the open app; same name replaces it
sv.show(df)                                                           # a pandas DataFrame: index = time
```

The app must be running (`open` starts it). Sending again with the same name updates the plots - a simulation can send
every few steps.

## Tell the user

What was opened and where to look: the signals to drag onto a plot, the time of the event you found
(`when` / `stats` gave it), and that *Investigate* and *Checks* in the app go further.
