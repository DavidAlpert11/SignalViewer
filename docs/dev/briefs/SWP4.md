# SWP-4: seen on the owner's own screen (2026-12-28, after SWP-3 A and C)

His words: "I would be glad of an example of the whole command: `-o ... -per ... -perdata ...` etc." / "you left only one
thing in *All tools…* - better to put everything out. Would it not be better that they are already laid out, in order?" /
"where columns are added and deleted - is that the place to save the columns?" / "for the results folder one sees only what
is typed and no example of what it will really be. The same for the program's arguments."

## For all
What fits is in sight; short plain words, English and Hebrew; one way to do a thing; one Undo for one press; light and dark,
RTL; no new package. Every example shown is made from the study's own values, never invented text beside them.

## 1. A whole command as an example, always at hand
- Under the command a line *Example of a whole command*, there also when arguments are typed already (small, one line):
  `-o {{results_dir}} -per {{run_index}} -perdata {{param_count}} {{param_pairs}}`, and in a Monte Carlo study
  `-mc 1 -seed {{seed}}` before `-perdata`. Beside it what it looks like with this study's values
  (`-o …\stat\study\round_1 -per 1 -perdata 3 azimuth 40 …`) and *Use it* (replaces what follows the program; one Undo).
- With no argument the whole lines stay as they are (*Start from*), this one the first of them.
- Ready arguments get what is missing: `-per` and the run's number, `-perdata` with the count and the pairs, and in a Monte
  Carlo study `-mc 1 -seed {{seed}}`.
- *The command does not send seed*: a press that adds it (today only the words are there). See `fixCheck.ts`.

## 2. What it will really be, seen and not only in a tooltip
- Each ready argument shows, small, under its name, what it becomes in run 1 (`-o …\round_1`, `Kp 1 Ki 0.5`); long ones are
  cut in the middle, the whole in the tooltip.
- *Results go to*: under the field always *Round 1 writes:* and the **whole** path with a file's name as an example
  (`D:\work\stat\study\round_1\*.csv`). A study not saved yet: the same path under the folder the app would use, with
  *once the study is saved: beside it*. Never only the typed `{{...}}`. The three ready folders show theirs the same way
  (tooltip and small text).
- *Run 1 becomes* is scrambled when a column has a Hebrew name (`Program.exe -o D:\...\round_1 2 ]עצכעג 1 גדשגנ`): each word
  of the line stands on its own (`<bdi>` / `unicode-bidi: isolate`), the line left to right, words in their order; copy gives
  the plain text. The same in *What each one became*, the table of runs and wherever a command is shown (grep `command_text`).

## 3. Columns and goal: the parts laid out, no *All tools…*
- Under the table the parts are cards in a tidy grid (3 across at 1920, 2 at 1280, 1 when narrow), all in sight, in the
  order: more on the goal, linked parameters, conditions on the inputs, design choices, Monte Carlo, the rest. A card in use
  shows its content open. One not in use: its name, one line on what it is for, and its one button (*Link two parameters*,
  *Add a condition* …) that opens it in its place. No row of buttons, no *All tools…*, no single-item menu anywhere.
- Column *Reset to guessed roles* stands with the table's own buttons (*Copy the header* …).
- The first card starts within the screen at 1280x760 with six columns, so one sees there is more below.

## 4. Save the columns where they are made
- Beside *Paste a header* / *Copy the header* / *Delete all columns*: **Save these columns…** and **Load columns…**.
  It is the templates there are (`setups.ts`, TemplatesDialog / SetupDialog: a set-up has parts - columns, goal, run), opened
  with only the columns (kind, values, limits) ticked; no second kind of file. Loading into a study that has columns asks:
  replace, or add those that are missing; one Undo.
- An empty study's *How do you want to begin?* has *Load columns* if any are saved.

## Done when
Vitest for each pure function, e2e for: use the whole example in a study with and without Monte Carlo; add the seed by the
warning's press; the path shown for a saved and an unsaved study equals the one the run really wrote to; a Hebrew column name
reads in order (compare the boxes of the words on the screen); every part reachable with one press and no menu; save the
columns, new study, load them, Undo. Screenshots looked at: en / he, light / dark, 1280 / 1920.
