---
description: "The smart-sweep demo: the next runs chosen by the app reach the full grid's optimum with far fewer simulation runs."
---

# The smart-sweep demo – see it converge on your PC

In under a minute on an ordinary laptop, the app finds the gains three drones can share, and shows what that saves compared with running every combination.

Open it: *Help ▸ Examples ▸ Many runs (Sweeps) ▸ a smart sweep on your PC* ([the example](examples/sweeps.md#a-smart-sweep-on-your-pc)), or in Sweeps *Examples: programs that run ▾ ▸ Watch it converge (demo)*. It opens on *Run*.

## What to press

1. **Run round 1**: a coarse grid, 4 × 4 × 4 gain values in every drone's scenarios, 768 runs.
2. **Run until converged**: each round adds 20 gain values where they help most - around the best, at the edge of the limits, where a drone has not run - and it stops when the best has not changed for two rounds.
3. *Reset* starts again.

The simulation is a real program (`examples/smart_sweep_demo/sim.py`, plain Python): it reads one JSON parameters file and writes one CSV row. It runs on your PC, in `~/.signalviewer/smart_sweep_demo`, never in the installed examples.

## How to read it

- **The convergence chart**: the runs executed across, the best settling time of the worst drone up. The dashed line is the full grid's optimum; the mark at the right is where the full grid would finish.
- **The gain space**: two of the three gains on the axes, the third on the slider. The values tried, filled when they meet the limits for every drone; the best found; the true optimum as a ring.
- **The sentence** is made from the numbers: *"Found the full-grid optimum within 0.5 % after 1,968 runs – the full grid needs 9,261 × 12 = 111,132 runs (≈ 56× fewer)."* The full grid is computed once in memory, only to measure, never to
  propose.

Without the app: `signalviewer-cli study-demo examples/smart_sweep_demo/demo.svstudy.json` prints a line per round and the same sentence.

## Make it yours

*Data ▸ About this study ▸ Copy the demo to a folder…* copies the study and `sim.py` to a new folder and opens it, with nothing run. In its *Run* step change the program and the command, then press the run button.

Or start from your own program, with no demo at all: *Sweeps ▸ Run my program ▸ Paste a line that works* ([how](launcher.md)). It is the same loop: propose, run, read the results, propose again, until the best stops changing.
