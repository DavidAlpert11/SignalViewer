---
template: home.html
title: Offline analysis of time-series, test, simulation and flight-log data
hide:
  - navigation
  - toc
  - footer
---

<!-- RD5: the hero (title, buttons, first picture) is in overrides/home.html; this is the rest of the home page. -->

<div class="sv-section" markdown>

<p class="sv-kicker">See it work</p>

## From a question to an answer you can defend

**From one run to a whole sweep, in one place, offline:** **1. a run** - open it, look, find what went wrong;
**2. runs** - a folder of recordings or simulations becomes one table, a row each, a click back to the recording;
**3. a sweep** - which combination is best, whether it is solid, and what to run next.

<div class="sv-row" markdown>
<div class="sv-row__text" markdown>

### What changed?

Put two cursors around the moment and ask. Every signal that left its usual range comes back in time order,
the likeliest cause first, with who led whom. Then name the event and find every time it happened.

[:octicons-arrow-right-24: Tutorial: what went wrong, in ten minutes](investigate-tutorial.md)

</div>
<div class="sv-row__media" markdown>
![What changed? as it happens: two cursors pulled around the roll's first jump, the question asked, and the answer - five signals changed, the first is Wind, who leads whom as arrows](images/47_what_changed.gif){ loading=lazy }
</div>
</div>

<div class="sv-row" markdown>
<div class="sv-row__text" markdown>

### Guidance, control and navigation, end to end

Name your signals by a short guide, or keep yours, and one click checks the chain stage by stage: the 6-DOF on
its own, the model's data for physical sense, the sensors, the navigation, guidance loops and the path against its
waypoints, control, servos and the mixer - a tab per stage, and a report whose final table says which part has
errors or limitations. A loop not in control in a mode is not counted as an error.

[:octicons-arrow-right-24: Name your signals](naming.md)

</div>
<div class="sv-row__media" markdown>
![The end-to-end example: the Control tab with roll, altitude and speed against their commands, the stretches where a loop did not follow shaded, and the Events the app wrote by itself](images/61_gnc_end_to_end.png){ loading=lazy }
</div>
</div>

<div class="sv-row" markdown>
<div class="sv-row__text" markdown>

### One verdict per file

Your limits per phase or mode, a golden run with a tolerance per signal, the data's own quality (gaps, stuck
values, spikes) and a log's health check – each finding a click from its moment. The same checks run headless
in CI, with JUnit XML.

[:octicons-arrow-right-24: A simulation against its flight, start to finish](sim-vs-flight.md)

</div>
<div class="sv-row__media" markdown>
![Checks: one verdict for the file, the data quality and the log's health findings as tinted cards, each a click from its moment](images/09_health_check.png){ loading=lazy }
</div>
</div>

<div class="sv-row" markdown>
<div class="sv-row__text" markdown>

### The best combination, and why

**Sweeps** runs your program from the command line that already works, round after round until the best stops
changing, or reads a table of results or a folder of recordings. It finds the combinations that meet the limits in every scenario;
filter on any axis and the count and the table follow.

[:octicons-arrow-right-24: The smart-sweep demo](smart-sweep-demo.md)

</div>
<div class="sv-row__media" markdown>
![Sweeps, Data: a filter on energy and then on roll error narrows the 45 combinations of 810 runs step by step; the count above the plot follows each step](images/45_sweeps_filter.gif){ loading=lazy }
</div>
</div>

<div class="sv-row" markdown>
<div class="sv-row__text" markdown>

### See it in space

Any recording with positions, on satellite photos or the offline map, in 3D over the real terrain. Play it: the
vehicle moves along its track while the cursor moves in every plot. Online maps are opt-in; offline is the default.

[:octicons-arrow-right-24: Map and 3D](maps-and-3d.md)

</div>
<div class="sv-row__media" markdown>
![A flight in 3D over satellite photos and the terrain, played through: the vehicle moves along its track while the cursor moves in the altitude and roll plots](images/46_satellite_replay.gif){ loading=lazy }
</div>
</div>

<div class="sv-row" markdown>
<div class="sv-row__text" markdown>

### Send the answer

One HTML file that opens with **the process in brief** – the data, what was checked, what it shows, the
conclusion – then the plots, map and 3D on one time bar. Any browser, no install; PDF and Word too.

[:octicons-arrow-right-24: Gallery](gallery.md)

</div>
<div class="sv-row__media" markdown>
![A report opening with 'The process in brief', then the plots with their statistics](images/42_report_process.png){ loading=lazy }
</div>
</div>

</div>

<div class="sv-section" markdown>

<p class="sv-kicker">And more</p>

## Everything in one place

<div class="grid cards sv-cards" markdown>

-   :material-compare-horizontal: **[Compare runs](features.md#compare)**

    Different clocks and rates aligned; every shared signal ranked by how much it differs.

-   :material-folder-multiple: **[A folder of recordings](GUIDE.md#folder)**

    The same numbers measured in each recording, one row each – the trend over weeks.

-   :material-function-variant: **[Formulas and analysis](features.md#math)**

    Derived signals, filters, spectra and statistics – formulas through a whitelist, never `eval`.

-   :material-access-point: **[Live data](features.md#files)**

    A file that is still being written, a live MAVLink link, or bytes from a serial port, UDP or TCP - drawn as they arrive.

-   :material-view-dashboard-outline: **[Templates and sessions](features.md#reports)**

    The same view on the next run; the whole workspace saved, every change undoable.

-   :material-console: **[Command line and Python](command-line.md)**

    `signalviewer-cli` for CI and `import signalviewer` for scripts and notebooks.

-   :material-puzzle-outline: **[Your own formats](command-line.md#your-own-formats)**

    A Python reader of a few lines, binary packet layouts (ICD), CAN with `.dbc`.

-   :material-translate: **[English and Hebrew](GUIDE.he.md)**

    The whole app and its guide in both, right to left where it should be; light and dark.

</div>

</div>

<div class="sv-section" markdown>

<p class="sv-kicker">Numbers you can trust</p>

## Checked against references that do not come from the app

<div class="sv-stats" markdown>
<div markdown><b>32</b><span>validation cases with expected and measured values – run them yourself: `signalviewer-cli validate`</span></div>
<div markdown><b>≈ 2 s</b><span>for a sweep of a million runs to open with its answer</span></div>
<div markdown><b>All the data</b><span>in every number; a picture is reduced only so that every spike is still drawn</span></div>
<div markdown><b>Offline</b><span>no account, no telemetry – the map and the 3D terrain too</span></div>
</div>

[:octicons-arrow-right-24: Validation](validation.md) ·
[:octicons-arrow-right-24: Performance](performance.md) ·
[:octicons-arrow-right-24: Known limitations, said plainly](limitations.md)

</div>

<div class="sv-section" markdown>

<p class="sv-kicker">Install</p>

## Running in a minute

=== "Windows"

    `SignalViewer-Setup-X.Y.Z.exe` from the [latest release](https://github.com/DavidAlpert11/SignalViewer/releases/latest) –
    for your user only, no administrator rights – or the portable `.7z`
    (Windows 11, updated since the end of 2023, opens it by itself; an older Windows needs [7-Zip](https://www.7-zip.org)).

=== "Linux / macOS"

    The portable `.7z` from the [latest release](https://github.com/DavidAlpert11/SignalViewer/releases/latest)
    (macOS: Apple silicon), or with Python.

=== "Python (any system)"

    ```bash
    pip install signalviewer        # everything; or signalviewer-lite for the core
    signalviewer                    # the app;  signalviewer-cli for the command line
    ```

=== "From source"

    ```bash
    git clone https://github.com/DavidAlpert11/SignalViewer.git
    cd SignalViewer && pip install -r requirements.txt && python run.py
    ```

Nothing needs the internet at run time; nothing is sent unless you choose an online map background
([what that sends](maps-and-3d.md#the-network)). [More about installing](install.md) · [Managing versions and updates for a lab](updates.md).

</div>

<div class="sv-end" markdown>

## Try it on a known answer

[The examples](examples/index.md), by area, in *Help → Examples* (six of them on the welcome screen): a flight log, a
pump on a test bench, a simulation judged by its requirements, a model against its flight, a fault to find, a CAN bus
with its DBC, a serial link, many runs in Sweeps… Each is a short finished story with its answer, a guide of two or
three steps and a written report.

[Download](https://github.com/DavidAlpert11/SignalViewer/releases/latest){ .md-button .md-button--primary }
[Read the guide](GUIDE.md){ .md-button }

<p class="sv-small">Source, releases and issues on <a href="https://github.com/DavidAlpert11/SignalViewer">GitHub</a> · MIT License · English and Hebrew.</p>

</div>
