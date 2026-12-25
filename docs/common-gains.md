---
description: "One set of values for several systems or payloads: what meets the limits in every table, why the others do not, and which runs to add. And Monte Carlo: judging each combination over random samples."
---

# One parameter set for many systems

You have results for each of several systems, three drones for example, and all of them must fly with **the same gains**. Each system has its own
table, scenarios (wind, mass), limits and goal. Signal Viewer finds the values that meet the limits in **every** table and ranks them.

To see one: *Help ▸ Examples ▸ a smart sweep on your PC*, its last step (`examples/drones/`): a light quad, a heavy hexa and a VTOL whose columns are called
`P_gain`, `I_gain`, `D_gain`. 14 of 150 values meet the limits in all three.

## Where it is

In a study with two systems or more: *Results ▸ More ▸ The systems together*. A system is one table of the study; the rounds of one system
are not systems.

| A column is… | Meaning | Example |
|---|---|---|
| **Shared** | in every table: one value is chosen for all | Kp, Ki, Kd |
| **Scenario** | in this table only: the choice must hold in every value of it | wind, mass |
| **Local** | in this table only: each table picks its own best value | a filter |
| **Output** | a result of the run | overshoot, settling time |

`P_gain` in one table and `Kp` in another are proposed as one name; you confirm. Tables are files or patterns beside the study, so a new results file in the folder is read the next
time the study opens.

## The answer

1. A value is **good in a table** when, with some local value, it meets the limits in every scenario. A run that is missing counts as *not run*, so the value is not good there.
2. Its **score** there is the worst result over the scenarios (or the mean, if you choose it).
3. It is **good for all** when it is good in every table.

With one goal in all the tables, the ranking goes by the **worst table**. With different goals it is the **Pareto front**: no other value is better in every table. A value that
is not good says which table, scenario and limit stopped it, and by how much. *Export CSV…* writes the whole ranking; *File ▾ ▸ Report…* writes the page.

Only values that were run can be the answer. The *Run* step runs more: each new value goes to every system's scenarios, near the best ones, between a good value and a neighbour that is
not, and where some tables miss a value that others ran. How to run: [Run your program round after round](launcher.md).

## Monte Carlo

When each run draws random values (noise, gusts, sensor errors), one run says little. A combination is then judged over **samples**: the same values run with several seeds.

*Columns and goal ▸ More ▸ All tools… ▸ Monte Carlo* turns it on:

- **Samples per combination** and **Seeds** (empty: 1 to the number of samples). Every combination gets the same seeds, so two of them are compared on the same draws and a small difference shows with
  few samples.
- **Who runs the samples:** *One run per seed* - the command gets `{{seed}}` - or *My program runs them* - it gets `{{mc_count}}` and writes one row per sample.
- **More samples for the leaders:** while the best and the runner-up cannot be told apart, only the leading ones get more seeds, up to the number you give. For *One run per seed*.

The seed's column is the app's own, a fixed row in the table. In a table you open, a column named `seed`, `mc`, `mc_index` or `iteration` is taken as the seed.

**How it is judged.** Over the samples of one scenario first (*mean*, *median*, *p90*, the value 90 % of them reach, or the *worst*), then across the scenarios as always. A limit is met when enough samples meet it: all of them
for the worst, 90 % for p90, half for the mean and the median. A sample with no result counts as failing.

**Is the best really better?** *Results* says it in one sentence, comparing the best with the runner-up on the seeds both ran: *better than the runner-up with 95 % confidence*, *cannot tell it apart from the runner-up*, or *too few samples* (under 10 in common; under 20 for
p90 and the worst). *More samples for the leaders* beside it runs only what can still decide it.

In the study file:

```json
"monte_carlo": {"count": 20, "seeds": "1:20", "mode": "per_run", "statistic": "p90",
                "adaptive": {"top": 5, "up_to": 100}}
```

`chance: 0.95` asks for another share of the samples; it is set only in the file. The placeholders are in [Monte Carlo on the command line](launcher.md#monte-carlo-on-the-command-line).

## The command line

```bash
signalviewer-cli study-rank drones.svstudy.json --csv ranking.csv
signalviewer-cli study-next drones.svstudy.json                     # writes the next round; exit 3: nothing left
signalviewer-cli study-set  tune.svstudy.json --mc 20 --mc-statistic p90 --mc-adaptive 5,100   # --mc 0 turns it off
signalviewer-cli sweep table.csv --mc-statistic worst               # a table with a seed column
```
