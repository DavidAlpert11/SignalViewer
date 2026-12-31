---
description: "Signal Viewer for AI agents: skills for Claude Code, Codex and Cursor, an MCP server made from the command line, and one JSON contract - every number computed on all the samples, offline."
---

# AI agents: skills, MCP and JSON

An AI coding agent - Claude Code, Codex, Cursor and others - can use Signal Viewer the way an engineer does: open a
recording, ask what is in it, compute the numbers, find when something happened, look at a picture, check it
against requirements, compare runs, write the report, and open the result in the app for you. Three things make
that work, all shipped with Signal Viewer, all offline:

| | What | Set it up |
|---|---|---|
| **Skills** | Nine instructions that teach the agent which command answers which question, and the rules (numbers from the tool, never from a picture) | `signalviewer-cli skills install` |
| **MCP server** | Every command as a tool the agent calls directly; `plot` and `map` answer the picture | `claude mcp add signalviewer -- signalviewer-cli mcp` |
| **JSON** | Every command answers one JSON document with `--json`; `describe --json` lists them all | nothing |

**How the agent finds its way.** Whatever it can load, the agent reaches the same nine guides: as skills
(Claude Code, Codex, Cursor), as the MCP server's `guide` tool, prompts and resources, or from the command line -
`signalviewer-cli guide` says which topic fits the task (explore, check, compare, map, report, sweeps, messages,
show) and `signalviewer-cli guide map` gives that topic's steps. The MCP server tells the agent to start there.

Signal Viewer must be installed: `pip install signalviewer` (the commands are `signalviewer-cli ...`), the source
folder (`python cli.py ...`) or the Windows Portable (`SignalViewer.exe cli ...`).

## The skills

```bash
signalviewer-cli skills                                # the nine skills and what each is for
signalviewer-cli skills install                        # into ~/.claude/skills (Claude Code)
signalviewer-cli skills install --for agents           # into ~/.agents/skills (Codex, Cursor and others)
signalviewer-cli skills install --for claude --project # into this project's .claude/skills, to commit for your team
signalviewer-cli skills install --dir PATH             # anywhere
```

In Claude Code the repository is also a plugin marketplace - the skills install and update as a plugin:

```text
/plugin marketplace add DavidAlpert11/SignalViewer
/plugin install signalviewer@signalviewer
```

| Skill | The agent uses it when you ask… |
|---|---|
| `signalviewer` | anything about a recording - it finds the command and picks the next skill |
| `signalviewer-explore` | what is in a file, a max / mean, when something happened, a plot, a part exported |
| `signalviewer-check` | whether a run passed, to turn requirements into checks, a gate in CI |
| `signalviewer-compare` | whether two runs agree, where two runs parted and in what order, what changed first before a moment, a model against a test, two navigation solutions |
| `signalviewer-map` | a map of the tracks and places - an offline HTML page, a picture, 3D, KML |
| `signalviewer-report` | a report or slides for people |
| `signalviewer-sweeps` | many runs: which settings meet the limits in every scenario, why some runs differ |
| `signalviewer-messages` | bytes, packets, a serial link, CAN, a format of your own |
| `signalviewer-show` | to see it in the app |

The skills are plain Markdown (`backend/signalviewer/skills/<name>/SKILL.md`) with only the portable fields (`name`,
`description`, `license`), so any agent that reads Agent Skills reads them. Tests read every skill: each command and
flag in it must exist, and its *Try it* lines must run on the bundled examples.

## The MCP server

```bash
claude mcp add signalviewer -- signalviewer-cli mcp                      # Claude Code
claude mcp add signalviewer -- python /path/to/SignalViewer/cli.py mcp   # from the source folder
```

Codex (`~/.codex/config.toml`):

```toml
[mcp_servers.signalviewer]
command = "signalviewer-cli"
args = ["mcp"]
```

Any client that starts a stdio MCP server works the same way. The server answers on stdin / stdout only - no port,
nothing leaves the computer. Its tools are the command line's own commands (`compare-objects` is `compare_objects`)
and their arguments are the flags (a study's commands are `study_set`, `study_loop`, `study_show`...), made from the same parser, so the two never disagree. A call runs the command with
`--json` and answers its JSON; a failed check is an answer (*exit code 1: a check failed*), not a tool error. `plot`
and `map` (to a `.png`) also answer the picture, so the agent sees the data it talks about. `cache`, `history` and
`readers`, which change your machine beyond the file asked for, are not offered, nor `study_wrap` (it runs any script).

The guides come with it: the `guide` tool (start here; `topic` for one), one **prompt** per guide - in Claude Code
`/mcp__signalviewer__map` starts a task with the map guide - and one **resource** per guide
(`signalviewer://guide/report`).

**What you are looking at.** `view` (a tool too) reads what the app shows now - its files, tabs and plots, the time
each shows, the cursors and your notes - from the app's own record of its work. Ask the agent about *this plot* or
*the moment under the cursor*: it runs `view`, then `stats` on exactly that.

## Commands made for exploring

Besides `check`, `compare`, `report` and the rest ([Command line](command-line.md)), five commands answer the
questions an agent - or a script - asks first:

```bash
signalviewer-cli info run.csv --match "*temp*" --json      # unit, rate, kind (number / state / text / bytes), min / max
signalviewer-cli overview flight.bin                       # the phases; gaps, stuck or saturated signals, spikes
signalviewer-cli stats run.csv --signals "RPM, Speed" --where "Gear >= 3"   # min / max and when, mean, rms, std
signalviewer-cli when flight.bin '{MODE.Mode} == "AUTO"'   # each stretch, how many, how long (exit 3: never)
signalviewer-cli plot run.csv --signals "RPM, Gear" --panels --out rpm.png  # a picture: min / max per pixel
signalviewer-cli open run.csv                              # show it to the user in the app
```

**Why two runs differ.** Two runs of one system - a parameter changed, a new version of the model - and the
question *which signals parted first, and in what order?*: `parted A B` is the app's *Where they parted* (the inputs
that differ first, *where to look first* and *what happened, in order* - the partings and the events on the way,
read from the data alone: a signal leaving everything the reference did, two signals that stop tracking each other,
a jump, a limit, a level switching early, a runaway, the cascade (brief by default, `--full-story` for all) - then
the ranking with ties and which signal each follows); `changed FILE --from T0 --to T1` is
*What changed* (what left its usual level first before a moment; `--compare` another run beside it). Earlier is a
candidate, not a cause: the order shows how a change spread. The skill `signalviewer-compare` says which to use; the
same on the screen: [Two runs: why do they differ?](two-runs.md).

```bash
signalviewer-cli parted pump_kt050.csv pump_kt055.csv --json            # exit 0: something parted (3: nothing did)
signalviewer-cli parted pump_kt050.csv pump_kt055.csv --plot parted.png # the first ranked: A, B and A - B, to look at
signalviewer-cli parted ref.csv fault.csv --reference A --full-story     # A is the run that is fine; every line of the account
signalviewer-cli changed pump_kt055.csv --from 2.5 --to 4 --compare pump_kt050.csv
```

What the user can see in the app can be sent as a file: `plot --out plot.html` (an interactive page), `map --out
map.html` (the 3D map, opens offline; `--object` names a track by its signals, `--places` adds sites; `.png --above` a picture from
above; `.kml`), and
`report --auto` or `report --doc` (a whole report with plots, as HTML, PDF, Word or PowerPoint).

**Seen as its reader will see it.** `--check` on `map`, `plot` and `report` (or `snapshot PAGE.html` for any page)
opens the page with the Chrome, Edge or Chromium of the computer - headless, offline - and writes what it drew beside
it (`<name>.check.png`): the agent looks at the map's tiles and tracks before it says the file is ready, and exit
code 1 tells a page that looks blank or whose script failed. Over MCP the picture comes with the answer.
`SV_CHROMIUM` names the browser when it is not found by itself.

**A report the agent can read.** `report --auto FILES --out report.md` writes the automatic report as Markdown (its
plots as pictures beside it): the agent reads the verdict and the findings and tells you, and the same file goes into
a wiki page or a merge request.

**The report written in the app.** `render work.svsession --out report.pdf` makes a saved session's report (or,
with `--tab`, one tab as a page) without a window: the app's own page runs headless, so the agent gets the file the
Report button makes, and the user's last work and settings are left as they were.

From Python the same: `rec.info()`, `rec.stats()`, `rec.when()`, `rec.overview()`, `rec.plot()`.

## Many runs: the whole Sweeps loop

Everything the Sweeps panel does is a command, so a tool. Ask in your own words: *"Run this line with azimuth 20 to 140 step 20 and
tell me the best, whether it is solid, and what happens if the payload is 120."* The agent reads the line back to you, asks which inputs you choose
and which must hold in every value, says how many runs that is, and asks before it runs them.

To see it work on a built-in example:

```bash
signalviewer-cli study-example one_at_a_time --out try --json           # a guided example, fresh (its study in "path")
signalviewer-cli study-set try/one_at_a_time.svstudy.json --strategy genetic --stop-rounds 3 --workers 4
signalviewer-cli study-loop try/one_at_a_time.svstudy.json --yes --local # round after round, to the study's stop
signalviewer-cli study-show try/one_at_a_time.svstudy.json --json        # the space, the round, the run, the best (per branch)
signalviewer-cli sweep results.csv --goal err:min --judge mean --options auto --json   # a table: judged, per design choice
```

The agent can also start from the user's own command line: `study-new --from-command` reads it and says what to ask,
`study-set --column / --goal / --condition` fills the study, `study-preview` shows what would run, `study-try` runs one, and
`study-rounds`, `study-choose`, `study-record`, `study-why`, `study-add-table`, `study-setup` and `study-report` do what the screens do (the skill has the whole path):
`study-report` writes the one-page summary, the same page the app shows (`--full`: the whole report). Runs that a round you do not count has already are said and not sent again; the agent asks you before it adds `again`.
The answers have a `conclusion`: the same sentences the page shows - what the best was judged on, whether it is solid, what an assumption does to it. The
decision is yours: the agent writes it down with your reason (`study-choose`). `study-loop`, `study-submit`
and `study-try` run the user's programs and need `yes`: the user's, not the agent's. A loop started as a tool holds the MCP server until
it ends; ask for `max_rounds` 1 at a time, or stop it with `study-stop` from a terminal. `open` takes a study (`.svstudy.json`) or a
saved sweep to the Sweeps area, and `view` says which study is open there, its step, its rounds and whether it has changes not saved.

`study-set` covers the space and round 1, every way of choosing the next round (all that are left, the next of the values typed, near or around the best, genetic,
my optimizer, values typed for one round), how the runs start (one at a time, in parallel, a wrapper for the round), the
merge, the stop conditions, how a set is judged and the design choices (stop a branch by hand or by a rule). `sweep`
takes new columns from formulas (`--derive`), the judge, conditions held in a share of the scenarios, groups and an
export. The skill `signalviewer-sweeps` has the steps; [Command line](command-line.md) every flag.

## The JSON contract

- `--json` on every command: one JSON document on stdout; the readers' progress goes to stderr.
- With `--json` an error is `{"error": "what happened and what to do", "exit": 1}` on stdout too.
- Exit codes: 0 done / passed; 1 an error, or a check failed; 2 a check could not be made (missing data - never a
  silent pass); 3 `when`: the condition never holds, `parted` / `changed`: nothing parted / changed.
- `signalviewer-cli describe --json` - every command, its arguments (flag, kind, required, choices, default), the
  exit codes, the condition language and the version. `--version` alone.

- Every report writes `<report>.results.json` beside it - the verdicts, the events, the command that makes it
  again; its layout is published as a JSON Schema: [results.schema.json](results.schema.json) (a live one:
  [the example flight's](live/flight_report.results.json), from [its report](live/flight_report.html)).
- `parted` and `changed` answer `--json` in the same layout: one row per signal compared (an observation: *outside*
  = parted / changed, `at` = when), and the analysis itself under `investigation` (described in the same schema).

## Find it, try it

- `signalviewer-cli examples` lists the example recordings; `signalviewer-cli examples ardupilot --json` writes one
  and gives its paths - something to try every command on, from a plain install.
- Nothing installed: `uvx --from signalviewer signalviewer-cli ...` runs any command once (`uvx signalviewer cli mcp`
  starts the MCP server the same way).
- [`llms.txt`](llms.txt) on this site says in one page what Signal Viewer is and where each guide is, for the
  tools that read it; `server.json` in the repository describes the MCP server for the
  [MCP Registry](https://registry.modelcontextprotocol.io/).

## Why the numbers can be trusted

What the app promises holds for an agent too: every number is computed on all the samples (time-weighted on uneven
sampling), a picture is drawn with the minimum and maximum of each pixel so a one-sample spike is in it, and
[32 validation cases](validation.md) check the computations against independent references. The skills tell the
agent to take values from the tools, not from a picture, and to tell you the command it ran so you can run it again.
