# Changelog

## Next – unreleased

- **The first minute with the keyboard.** In *Open files*, a path you type (a drive, `/`, `\` or `~`) goes to the path box and Enter opens it. After a file or a view opens, the keyboard is on the next step: the button over the empty plot, then the plot.
- **A report opens to be read.** From an example's *Show the result*, a ready report or a session, it opens as the page, in the whole width. *Write* or *Both* is one press away, and the editor stays as you left it.
- **Fewer notices.** No *N tabs, N plots opened* when a view opens by itself, and no tip after selecting two lines, two cursors, a new signal or a second file. Notices with *Undo* and errors stay.
- **The answer is drawn on the signal.** A requirement kept with a recording (a limit, overshoot, settling, following a command) is drawn on its signal: the limit, the part beyond it, how far and for how long, or by how much it was met. *It overshoots by 20.2 %, and settles 0.23 s too late.*
  Press a requirement in *Checks*; a file that opens with one that failed says it over the empty plot, one press from the picture. The report shows the same picture, on the page, in PDF and in Word.
- **A file opens empty and light, with suggestions.** No plots are drawn by themselves any more: the signals are in the list, and the empty plot offers one row - for a run its *Map and full check*, the views that fit, a quick look, the automatic report. Several files opened together are offered *Compare* first.
  Nothing heavy is worked out before you ask for it: the check of the navigation and control, what stands out, the timeline of a big file. To open files with a view as before: *Always open files with a view* under the row, or *Settings ▸ Work ▸ When a file opens*, which has a third choice, *Only a view that fits*. A choice you saved stays.
  Your own checks file and limits are still judged at once; a file too big for that is marked *Not checked yet*. After opening, the app is busy for about 0.2 s of work in place of 3 - 5 s for the example flights, and about 1 s in place of 17 s for 2 million rows of 6 signals.
- **A run's map comes at once.** It no longer waits for the check of the navigation, guidance and control: it is drawn in about a second, the screen says that the run is being checked, and the answer is put on the same map when it comes.
  What you changed on the map meanwhile stays, and the map stays in front while the check adds its tabs. The check itself is worked out once instead of three or four times. A check that could not be made is said.
- **On the map, height is seen at once.** A vehicle that left the ground has a curtain from its track down to the ground from the first look, not only from the side, and its highest point says how high above the ground it was.
  From above, where the tracks of two vehicles cross, the height of each is written, the higher first. A car or a boat has none of it. *Tools ▸ Curtain to the ground* takes it off, and what you choose is kept with the map. The report's 3D view shows the same.
- **The map says the largest gap between the navigation and the truth from the first look:** how far and when, and a press goes there, to the place and the time. It is the same number in the line over the map, in Story and in the report. A place that is off in one or two samples is said beside it, and one that comes again and again is said first. A first or last sample that is far off alone does not hide the lasting gap: both are said.
  Where a solution went on without GNSS its track has a wide band (*no GNSS, 4 s*), also in the report. A recording of two vehicles measures each from its own truth, and Story no longer takes a distance from inside a hole. The line follows a live recording.
- **The first view of the 3D map keeps the track clear of the panels** (on a small map: large, and as little covered as can be). Labels keep off each other, off the track and off the edge; where there is no room the less important one waits.
- **A track no longer disappears on the map.** What a hill hides is drawn faint. Where the track does not fit the ground we know it is dashed, and one line says how much and how deep; a press goes to the deepest place. The same in the report.
- **A new session's map opens on the drawn map,** calm and much lighter to draw, its roads thin and pale so that the tracks stand out; *Landscape*, the illustrated ground, is one press away in *Map*. A session or a map you chose a ground for keeps it.
- **The *Landscape* has houses, trees and bridges,** anywhere in the world and with no internet: towns higher to their middle, woods, rows of trees at the fields, a bridge where a road crosses a river.
  They are drawn by rule and are not real; the map says so, also in a saved picture. Nothing stands within 30 m of a track or of a place you put on the map, nothing near a track is higher than half the flight's height, and no number in the app reads them. The drawn map, which a new session opens on, is as it was.
- **Fixed: on the *Landscape*, beside a low live flight,** half a bridge could be left standing; now a bridge is whole or not there. A tree or a house could stand up to 2 m inside the 30 m kept clear of the track; now none does.
- **The *Landscape* comes faster** where a long river passes: a piece of it that took 1.2 s takes 0.4.
- **The error between two tracks goes from blue to orange,** in place of green to red: everybody can tell the two ends apart. The map, its keys and the report use the same colours.
- **Fixed: *Alt* on the map is the number on the plot,** and says what it is above: the sea, the start or the ground. A recording whose heights are above its start showed another number on the map (-174.5 m, where the plot had 41 m).
  A flight whose heights begin at 0, beside the Kinneret or the Dead Sea, was drawn 210 m or more above the ground when its file was opened by itself; now it begins on the ground, and the map says that this is a guess and where to change it.
  Each object of a recording has its own zero, and an altitude in feet is read as feet.
- **Fixed: a key pressed while the map's camera is moving counts.** *0* (Fit everything) and at once an arrow or *+*: the map stood still, as if nothing was pressed; the same with *F* and then an arrow. Now the camera is at its end at once, and the step is from there.
- **Fixed:** when *what stands out* could not be worked out, the line over the plots was simply missing, as if nothing stood out. Now it says so, with the reason and *Try again*.
- **Fixed:** after *Disconnect*, a live link could go on being shown as recording.
- **Fixed:** *Choose this folder*, pressed while the folder was still being listed, took the one before it.
- **Fixed:** the app could stop while starting when another program took its port at that very moment. It now holds the port from the start.
- **Fixed:** the first 3D map of the day stayed in the computer's memory after it was closed.
- **Fixed:** changing the language while a map with waypoints was on the screen took the map away, with an error in its place.
- **Where else does it look like this?** Mark a stretch between the two cursors, and the app finds every place with that shape in the open files. Step through them (`]` and `[`), make the search looser or stricter, and keep it as a check that also runs on the next file and in `signalviewer-cli check`.
  What it could not look at is said as *not evaluated*, never as passed. When the shape is so plain that chance finds it too, the app says so. It replaces *Find similar*.
- **Why did this signal jump here?** Right-click a line at its jump (or between two cursors round it): *Why did Roll jump here?*. *What changed?* had to guess which signal you meant, and beside a louder jump it guessed wrong. Now it is about the line you asked about, and no other.
  You see the jump (how much, when, or that there is none here), and the other signals that moved before it, with it and after it. When a slow sample rate, noise, a slow rise, a gap or another file's clock hides which came first, it says so instead of guessing.
  It also says before how many of the signal's jumps each one moved, and how often it moved with no jump after. *More often than chance* is said only from three jumps on, and only when it is so. For a signal you made: how much of the jump comes from each signal it is made of.
  In the command line: `changed FILE --from T0 --to T1 --about NAME`.
  The answer starts with one sentence (*Most likely worth a look: MODE.Mode changed in the same moment*, or *Nothing that can be told from chance moved before it*), shows at most three signals, each with its reason, and folds the rest with their counts: one press opens them all.
  It does not make up an order: *before* and *after* are said only when more than two samples of the slower signal lie between the two (one, where both step at once), else that they are too near to order, and what has no clear beginning says so. A stretch that only shakes more is told as one, from when to when. You can point anywhere along a long rise.
  Where it cannot be told what came first, the three nearest signals are shown with the times they are known between, commands and modes first. A clearly larger move in the jump's own moment is told before a small earlier one.
- **A time that starts again, or a column that rises only in places, is no longer an error.** The app finds the stretches that rise steadily and shows them on a small picture: compare them on one plot, each from its own start, use only one, or put them all one after the other.
  You can also mark a stretch yourself, by dragging on the picture or by its first and last sample, also in a column where nothing was found. A counter that wraps, or a clock that passes midnight, is read as one rising clock. It is in *Time axis…* (right-click a file), and a notice offers it when such a file opens; it replaces *Open as N files*.
  In the command line and in Python: `--time-column NAME`, `--time-part N` or `row`; `compare --golden-part N` compares two parts of one file.
- **Sweeps, why are two runs different?** Tick two combinations in *Results*, and Signal Viewer runs mixtures of the two and says which input made the difference, how much of it, and which two runs show it. Before it starts it says how many runs that takes. In the command line: `study-why`.
  With a random program every effect is measured on as many seeds as it takes. When that is not enough it says *cannot tell* and names nothing. "Only together" and "either one is enough" are said only when that is known; with a wide scatter it says that inputs matter and that how much they depend on each other is not known. An input that could not be tried, or from one side only, is named as such. What the seed itself did is shown beside the inputs. It says which input works the other way and how well that is known, and how large an effect could still be hidden in inputs that ran once. No round begins while it searches, and *Stop* is always heard.
- **Fixed, Sweeps:** a study set to begin later, stopped or moved the moment it starts waiting, says that nothing ran.
- **The one line over a recording finds almost every planted fault** (98 % in our measure, 31 % before; 83 % of faults it had never seen, 30 % before), also one that comes again and again, beside a command, or on a signal whose level changes.
  It says how often it came, and *at least* when the count is not certain. An ordinary answer to a step, a start-up that rings or a press stroke is no longer taken for a fault. A swing is said where it swings.
  When a level changed and stayed, also over minutes, the line opens with it instead of *Nothing stands out*. What it does not look for is said.
- **More exact numbers,** found by measuring the app against known answers (`python tools/accuracy.py`):
  *Align time* finds the shift to the sample on fast signals (it could be far off), and says when there is no clear match. A check, a comparison or a report with `align auto` shifts to the sample too: a result that stood right at its limit can change.
  *Spectrum*: the strongest tone's frequency and amplitude are read between the bins (the amplitude could read up to 15 % low). *Step response* with no command signal: times are counted from where the response begins to move.
- **Zooming in a large CSV is much faster:** 1 GB, 0.49 s before and 0.01 s now for most zooms.
- **Sweeps, runs at once:** the number you type while a round runs is what really runs (it never passed the computer's cores before). When other studies, the cores for runs or the most a round can run hold it back, the screen says which.
- **Fixed, Sweeps:** studies started together, or beside one that runs Signal Viewer's own commands, no longer take more cores than the computer gives; a farm's or a wrapper's study no longer holds the others back; hundreds of runs at once no longer fail with *Too many open files*;
  a study taken back from a sleeping computer no longer leaves a save lock behind.
- **Fixed, Sweeps:** after *Re-run failed*, the round's runs and what came back stay on screen; the page no longer jumps to the next round. The examples' menu, pressed right after the start, is whole.
- **Fixed, on a slow or busy computer:** a notice with a button no longer leaves while your pointer is on it or while the page is held; the runs you are working on stay in front when a round ends; *Insert* keeps your caret.
- **Fixed, Sweeps:** when a round's results land after its program has ended, *Results* opens by itself every time. Now and then it stayed closed although all of them were back.
- **Fixed, Sweeps:** when a table joins the study while you look at *Charts and maps*, the page is no longer empty until its answer comes: *Back to the picture* and the choice of a point per combination or per run stay, your choice stands, and `PgUp` / `PgDn` work.
- **Fixed:** a template chip that was pressed shows at once that it is working.
- **Fixed, a requirement judged in several stretches (`during`):** the worst stretch decides the number that is said; it was the first that failed.
- **Fixed, two things asked at once:** Messages, reports, maps and tables no longer answer with an error, or from another's answer, when two screens ask together; closing a file while it is being worked on ends quietly.
- **Fixed, a verdict kept too long:** a comparison in the report said *pass* by a signal as it was before you changed it (a scale, an offset); a signal you read as a state is no longer measured against the good runs.
- **Fixed, saving a file:** it goes to the folder that stands in the path box. When *Save* was pressed before the folder just typed had been read (a slow network drive), or without Enter after it, the file landed in the folder before it.
- **Fixed, export to CSV:** every number is written in full. Only ten digits were written: a recording whose clock is the date in seconds (1767139200.005) came out with the same time on many rows, and large counters lost their last digits. Export such recordings again; Parquet, HDF5 and `.mat` were always right.
- **Fixed:** a menu opens where it stays. It was drawn in a corner for a moment and then jumped to its place, so a quick click could miss.
- **Fixed:** a file's path pasted into *Open files* opens at Enter, also with the quotes Windows' *Copy as path* puts around it; it used to say *Folder not found*. *Show it*, on a plain file opened beside a run, did nothing.
- **Windows downloads: the Setup and one portable `.7z`.** The portable `.zip` is not made any more (it was the same package, bigger). Windows 11 opens a `.7z` by itself; Windows 10 needs 7-Zip, or take the Setup.
  A portable copy you already have (1.58.0 and later) updates itself from the `.7z`, with or without 7-Zip; a `.zip` in an updates folder is still read.
- **Fixed, Sweeps:** a study that begins later no longer gives up, and no longer begins too early, when its network drive is away as its time comes. A computer that wakes after its study was taken back starts no further run, and *Stop now* also ends a run that is just being started there.
- **Sweeps, a program that could not be started** is said so: which one, why (there is no such program, it may not be run, its first line asks for something that is not there) and what to check - in place of an exit code.
- **Fixed, Sweeps:** with a combination chosen, Results' headline no longer shows another one for a moment while the answer is worked out. *Escape* closes Settings also when an example's guide line appears while it is open.

## 1.65.1 – 2026-12-30

**Highlights:** In Sweeps each thing is set in one place: a pasted line shows only the command and how one run will look, and the variables' values and roles are given in *Columns and goal*.

- **Sweeps, *Paste a line that works*:** the app shows the command the line becomes and, under it, how run 1 will look. It no longer asks for the values and the role of every variable: each one is in *Columns and goal* with the value and the file it had in the line, and you change there what should vary. Something read wrong is corrected in the line itself, with `{{name}}` in place of a value that changes. *Build it with me* asks for the names only.
- **Sweeps, Run:** under the command there is one example, the real line of a run. The row of ready arguments and the second example are gone; what they put in is in *Insert ▾*.
- **Scenarios added after some rounds:** a new scenario column works as a new value of an existing one did. The next rounds run every combination in all the scenarios of now, and the best is judged by those runs. The app asks which value the earlier runs were made with: say it, and they count and only what is missing is run; leave it empty, and those combinations can be run again. Until now such a study could send an empty value to the program, and stood still when every combination had already run.
- **`-mc 1` in a pasted line** stays as it is; it was taken for a variable.
- **Monte Carlo with a fixed seed in the command:** the button beside the warning turns `-seed 123` into each run's own seed. It used to add a second `-seed`, and the program chose which one counted.

## 1.65.0 – 2026-12-29

**Highlights:** Sweeps searches by the limits and the goal together, and finds a solution where it used to stop; one best by weights or the whole Pareto front; the rounds run in a process of their own - close the app, start later, be told when they end, or run them on another computer; what moves the result and what a limit costs; two studies compared; Compare says *cannot tell* where it cannot; the whole app from the keyboard (Ctrl+J).

- **The whole app from the keyboard: Ctrl+J puts a letter on every button in sight**, and typing it presses the button - in every area, in an open dialog or menu, from inside a field, and on a Hebrew keyboard. A button keeps its letter where it can (*Run*: R), rows of a list have two.
  **F6 / Shift+F6** go from part to part of the window. Ctrl+J can be changed in *Settings ▸ Keyboard*. In Sweeps, Ctrl+K has what one runs most (the round, until it converges, try one, stop, is it steady, check elsewhere), and the steps and the main button say their keys (Alt+1-4, Ctrl+Enter).
- **Sweeps, before you choose the best:** *Is it steady?* moves each parameter a little to both sides and says what breaks first, at about what change, and which combination should bear it; *Check elsewhere* looks whether another place is better. *Until it converges* ends only when no better goal is expected.
- **Sweeps, one line says what the next round does:** how many combinations, how they are chosen, one round or until it converges - and one button does what the line says. Under it: how many combinations meet every limit, or how far the nearest is from each; and in the table why each run was chosen.
- **Sweeps while a big round runs:** the app answers at once again - the runs give way to it, and it looks at thousands of results less often.
- **Fixed:** in the open dialog, a list of paths that came late opened over the folder and took the Esc meant for the dialog. A long recording's check no longer brings you back to a tab you had already left.
- **Sweeps, the next runs are chosen by the limits too, not only by the goal** (*near the best* and *genetic*). Until now a search that began with no combination inside the limits had nowhere to go, and stopped
  with nothing to propose. Now every run says how far it is from each limit, the app learns which parameter moves which limit, and the next runs come nearer to all of them together; once some combinations meet
  them, the goal improves inside, along the edge too. Some runs always look elsewhere. On 19 problems with a known answer it reached combinations that meet the limits in all that have one, where the old one stopped in most
  (`tools/steer_bench.py`). *My optimizer* is told the same distances.
- **Sweeps says how near you are:** after every round, how many combinations meet every limit, how far the nearest is from each, and whether it came nearer. No solution is said as that, never as *converged*.
- **Sweeps, a parameter can be words** (`soft, hard`): round 1's grid, *near the best* and *genetic* search over them like any other value. Words typed for a parameter stay a parameter; it becomes a design option only when you say so.
- **Sweeps, what is there is in sight, not behind *More*:** a new study begins with *How do you want to begin?* - paste or type the names, take them from a results file, a template, or a small example; the conditions, linked parameters and design choices are buttons under the columns; the next runs, the last round's, the rounds so far
  and the map are tabs; *Advanced* is a button, its fields in named groups.
- **Sweeps, Columns and goal:** *Paste a header line* and *Copy the header* above the table; a header line pasted or typed in the empty row adds a column per name; *at least*, *at most* and *Better* are in each result's row.
  What a column is, is marked by a circle under the kind's name, all kinds in sight; an × deletes a column, *Delete all columns* all of them (Undo gives them back).
  The kinds have clearer names: parameter to tune, scenario (must hold in all), design option (each at its own best), result, not used.
- **Sweeps, saving:** a template carries nothing of the old study's rounds, an option stopped there runs again, and it says what is not in it. *Save as* into another folder asks what of the rounds goes along: take them, leave them there, or start without. The files beside a study are written relative to it, so a folder moved to another disk or computer opens; a missing file is named with its full path and can be located or left out; a typed mistake in a study file (`constrains`) is asked about, not ignored. *All my studies* with a search; *Pack the study to send* makes one zip (also `study-pack`).
- **Sweeps, Results at a glance:** why the rounds stopped; that a better one than your choice was found (*Take it* / *Keep mine*); one next step, the same as on Run; when nothing meets the limits the picture is of the limit that is broken, and points that break one are hollow; how many of the best's neighbours ran and hold, said in one way everywhere.
- **Sweeps, what the search knows is said:** that the best lies outside the ranges typed now; that results beside each other jump, so the best may be a lucky run (*Run the best again*, *Use Monte Carlo*); which parameters move each limit, how well the estimates foretell it, and what one more round may bring. With limits and no goal the best is the one farthest inside them. Values stay as you typed them, with what they were read as beside. *Page for the boss* is now *One-page summary*.
- **Sweeps, Results says what moves the result:** a bar for each parameter, for the goal or for any limit; which two parameters matter only together; how many combinations cannot be told from the best (*Show them*); and
  what a limit costs - *loosening overshoot from 14 to 15 is expected to give settle 1 instead of 1.2* - with *Check it*, which runs a few combinations and leaves your limit as it is. Said only when the estimates foretell runs they have not seen.
- **Sweeps, several results to optimise - one best, or the whole front:** with two or more results to make smaller or larger, *One best, by the weights* (as before) or *The whole front: several good trade-offs*. The runs then spread along the
  Pareto front, the search ends when the front stops growing, and Results says how many combinations none of which is better than another in everything; the weights then only choose which of them gets the ★ (`study-set --best front`).
  Two studies are compared by a score only when both are on one scale, and *What moves* shows, with the whole front, each goal by itself.
- **Sweeps, a list of values says it is a list:** under `0.2, 1` stands *only these 2 values* and *search between them too*; Results says when a parameter was tried only at its listed values.
- **Sweeps, one clear place to run from:** a bar always in sight at the bottom of Run with a large ▶ in its middle; beside it, in words, what the press does, or the one thing that is missing and the way to it. While rounds run: how far, *Finish this round* and *Stop now*. The whole plan stands there: how big a round is, in combinations or in runs (500 runs = 167 combinations × 3 scenarios), how many at once, and *this round / 5 rounds / 2,000 runs in all / until it converges*, with the total and about how long; *Pause* and *Go on*; over 60 combinations it offers several smaller rounds, which find more. The same from the command line: `study-loop --rounds N`, `--total-runs N`.
- **Sweeps, Columns and goal: every part is a card under the table** - more on the goal, linked parameters, conditions on the inputs, design choices, Monte Carlo - with what it is for; no *All tools*. *Save these columns…* and *Load columns…* stand beside the table (replace yours, or add the missing ones).
- **Sweeps, what to write and what it becomes:** on the Run screen and in every *?* an example is always in the form one writes (`-o {{results_dir}} -per {{run_index}} -perdata {{param_count}} {{param_pairs}}`), and under it, read only, the line run 1 becomes - also before the parameters have values (10 is shown). The same for each argument and for the results folder. A command that does not send a value offers to add it, and a column with a Hebrew name reads in its order.
- **Sweeps, going back to your study while another one's results were being read** no longer opens that one's table in yours.
- **Sweeps, rounds run in a process of their own:** close the app and let them go on (*Go on in the background*), open it again and see them or stop them. Studies that run at once share the computer's cores. A press with no limit of its own ends after 30 rounds, and a round that paused on failures with nobody there to answer is ended after an hour.
- **Sweeps, the Runs page:** a place of its own at the side (also the status bar's line, Ctrl+K and `study-running`): the computer's cores drawn with the study that uses each, a line for every study with its progress, round, when it ends, runs at once, cores per run and priority (first / normal / only free cores), pause, go on and stop; a line opens to what runs now and what failed.
- **Sweeps, told when a study ends:** the operating system says it when the app is closed or not in sight - in sight, the app does, once (one switch on the Runs page) - and a command of your own then, for a mail or a message.
- **Sweeps, start later:** beside the ▶, *now*, *at a time* or *when another study ends*; it stands on the Runs page as waiting, with *Start now* and *Cancel*, does not hold up closing the app, begins without it, and says so if it never began.
- **Sweeps, run on another computer (new - try it on a small round first):** *Run on* beside the command; *Add a computer…* checks one by one that it is reached, that Signal Viewer is there, that it sees the same folder and the study's program. The rounds
  are started there by your own SSH (no password is ever asked for, no port is opened), go on with this computer off, and are seen and stopped from the Runs page.
- **Sweeps, *What ran*:** the last 30 days on the Runs page - when, how long, how many runs and failures, how it ended and the best - searchable (`study-running --history`).
- **Sweeps, compare studies:** tick two or three in *All my studies*, or File ▾ *Compare with another study…*: which gave the better answer (or why that cannot be said), what differs in them, the best of each with every result and limit,
  and all their combinations on one picture; a press puts it in the report. On the command line: `study-compare`.
- **Sweeps, *Try one* can be counted:** after a good try, *Count it in round 1* - its result is in the round and the run is not run again; run again, and said, when the command, the values, the program or a file beside it changed since. The page says what waits to be counted, also after a restart.
- **Sweeps, a note to a round and a star on a run:** why a round was made, typed in *Rounds so far* and seen in the report; starred runs are found again with *Starred only*.
- **Fixed: Sweeps, Results could stand on *Finding the best…* for minutes after a limit was changed,** and choosing the next round was slow: the many small calculations waited for one another. The same six estimates take 0.7 s in place of 46.
- **Fixed: Sweeps, *Run* pressed right after a round ended could say *the rounds stopped unexpectedly* and run nothing.** The process of the round before, still closing, or the page's own look at the study, let go of the study the new one was about to take.
- **Fixed: Sweeps, going back to Run right after a round's results were shown no longer throws you to Results again.**
- **Sweeps, from a new user's first day:** words are values in a pasted line too; an input with an argument of its own is not sent twice; when every run writes the same file it is said, with one press for a folder a run; the end of a study is told in every
  area; the file of the best sets says which number is *at worst* and which is an average; with the whole front, the list and the numbers on the picture are the front; a counted try keeps its real time. In Hebrew a scenario has one word everywhere, and lines and ranges read in their order.
- **Sweeps, rough edges gone:** a merge that was made already is said, not made twice; *Load columns, add the missing ones* brings links, conditions and design choices and names what could not come; a results table has *Save / Load columns* too;
  how many runs at once stands in one place, the run bar; full paths typed in the command follow the study to another folder; a long *Run 1 becomes* opens whole with a press; *Try one* says when it saves the study first; with 3 goals and more the runs that break a limit are hollow.
- **Sweeps, *converged*, *steady* and *no solution* are said only when they are true:** another range, limit or condition starts the comparison again; *steady* needs every run back and says what the goal becomes; *no solution* needs enough runs, not only rounds. With Monte Carlo the search goes by the statistic you chose, a big round no longer crowds in one spot, and with several systems one bad run no longer decides which is the best.
- **Sweeps, *Stop now* ends a farm's round too**, and runs the study's cancel command.
- **Sweeps, the steps stand in a rail at the side:** as Recordings' tools, each with a word on where it stands; it folds to icons. *Save* stands beside the study's name and says when it was saved (Ctrl+S); templates and exports are in *File ▾*. With two tables open Data offers to merge them; opening several asks together or each by itself.
- **Sweeps, no windows jump up while runs go (Windows):** each run of a console program opened and closed a window of its own; runs now work in the background and what they print is in each run's log. *Advanced ▸ Each run ▸ The program's window ▸ shown* brings the windows back, for a program that asks something on the screen.
- **Sweeps, the command and the results folder are always open to edit:** ready arguments (`-o` and the results folder, each value by name, name-value pairs, a parameters file, the run's number) go in and out at a press, and under the line is what run 1 becomes; under the folder, where the round's results go and what is there now.
- **Sweeps, folders in sight on the Run screen:** where each run starts (the round's folder, the program's own, or one you choose) and where the results go, with *Browse* and *Open*. *Save as…* for a study, and a template of one saved in the folder you choose.
- **A signal you made says which file it is of, everywhere the same way:** the file's badge, ƒ and its short name - *[B] ƒ derivative(Speed)*, not *derivative(Speed (like_a.c…*. In the legend, the lists, the
  Inspector and the messages; a saved picture and the report write the file after the name, as for a signal of the file itself. Made from two files: *Speed A − Speed B*, a badge for each. The tooltip says the
  file, the sources and the operation. Stored names do not change: sessions and formulas stay as they are.
- **Many similar files - an operation on one, then for the rest at a press:** when other open files have the signal too, the message that says what was made offers *For the other 3 files too*. The same after a
  **change on the signal itself** (×2, a unit, a filter), which had no way to the other files; *Make also for* does it later, for a file, some or all.
- **Deleting a made signal says where else it is:** the question offers *In the other 3 files too* - never ticked by itself - and names what more would go there. *Undo* of the message that made it takes away this
  file's alone, at once, says that the others were not deleted, and offers to delete them.
- **In the menu itself, beside *Derivative*:** *Degrees → radians* (or back) for an angle, and *× a number…* - as new signals. *Magnitude ‖·‖ of the 3* is no longer pushed into *More with these*.
- **A signal you made stands in its file's list**, first under the file, marked ƒ - with the same menu, *Del*, rename, drag and selection as before. *Derived* keeps only what was made from several files. Closing
  the file takes its made signals with it (Undo brings both back), as it did; in a joined recording they stand under the recording.
- **Sweeps' parallel plot as a page is a tool of its own** (*Export the plot*, *HTML with parallel plot*): the values of the line under the pointer, a table of the lines kept
  (sorted by a press on a column), *Keep* / *Exclude* / *Step back* / *Restore all*, an axis moved by a drag of its name, reversed, on a log scale, the lines kept as a CSV, and a link that opens the page
  as it is now. It opens as the plot was on the screen: colour, ranges, scales and directions - also a range on a hidden axis or on a text column, which were lost. A page that holds a sample of a big table says so.
- **Compare answers three ways: within, outside, cannot tell** - in the panel, in the report and in `signalviewer-cli compare`. *What changes in the answers you get:*
  - **missing data never passes.** A signal with no data for a part of the time (a hole, empty cells, a recording of it that stopped early) is *cannot tell: 20 % missing*, where it passed with 100 % and was
    called the same; a straight line drawn across the hole is no longer compared as if it were measured. `cli compare` ends with exit code 2 for it. *Allowed outside (%)* covers missing data too;
  - **no tolerance is narrower than the noise** (4 × the noise of the difference, 1.5 × the last written digit): smaller ones are judged by the noise, and it is said;
  - **a tolerance is never wider than what the signals shake by from one sample to the next:** a difference that swings is judged as a difference, however regular;
  - **a run that stops early does not pass:** when it lacks more than 5 % of the golden run's time the command line's answer is *cannot tell* (exit code 2) - not when the two are lined up with `--align` - and any shorter time is said;
  - **a time tolerance** no longer fails the first samples of a run that is a little late - an error at the start or the end is still found - and against a signal of all zeros the difference is given without a percent (it depended on the unit);
  - a tolerances file you saved keeps its meaning.
- **Two answers side by side, always:** *the same?* - against the signal's own noise or its written digits, from when and by how much - and *within the tolerance?* A tolerance never hides a difference.
- **A tolerance in percent of the range** (*Tolerance (% of range)*, `--tol-range`, `"pct_range"`): of how much the reference moves around each moment - narrow where it is quiet, wide where it swings, never widened by
  the error itself.
- **A press on a signal in Compare shows the difference at once**, under the two lines and on their time axis: the allowed band shaded, what leaves it in red; it follows the zoom.
- **A delay is said by itself:** *0.5 s later, otherwise the same* - not *300 × its noise*. Also said: a single spike.
- **Tolerances learned from good runs:** *Compare ▸ Settings ▸ Propose tolerances from these files* - for each signal the largest difference between any two of them; nothing is set until you accept.
- **Fixed - a shift in time between two files** is said with two signals too (it took four), and its ± now holds the true shift.
- **What changed compares behaviour, not only the level.** *What changes in the answers you get* (also in the report and `signalviewer-cli changed`):
  - a regular motion that only goes on - a slow swing, a cycle, a square wave - is no change; it could be ranked first;
  - found now, and said in words: a climb that got faster or slower, a signal that shakes more or less, one that froze, one that left its regular motion;
  - a slow signal is judged on enough samples of its past; with too few it is *cannot tell*;
  - no "times its noise" for a signal that had none.
- **Where they parted orders the signals pair by pair.** One signal known only roughly no longer makes all the others *their order cannot be told*; it is said by itself (*known only to between 12 and 28 s: it may
  have been earlier*). Two whose windows overlap are a tie, always. Each one's window is drawn as a bar on one time axis. No *3e16 % of A's range* and no *1e15 times its noise* against a signal of zeros.
- **Fixed - small numbers in that page:** they were rounded to six decimals, so 1e-9 was 0. The page now has every digit (and is larger for it).
- **Where it would come down, at every moment of a flight** (the map's *Tools*; it replaces *Where it would land if it fell now*): for every object with a height, from how it moved until the moment shown - the
  point if it goes on as now, with a band around it; how far it can glide without a motor; and ✕, if nothing carries it from now. It moves as you play. One line says how it was worked out, and in a
  recording that landed, how far the point is from the real landing. It is an estimate and says so: a turn or a descent still to come is not in it, and no motor is assumed. Nothing is asked any more
  and no signals are made; the report's 3D page shows it too. The points of saved sessions stay. (API: `/api/objects/estimate`.)
- **A simulation with only x and y can be put on the map:** pairs such as `car1.x` / `car1.y` (also `_x_m`, `pos_n` / `pos_e`, `north` / `east`) are offered in *+ Add an object*, and in the file's *Found in this file* line where nothing else in it has a place - never added by themselves, as an x and a y may be
  something else. No height: they are on the ground. No origin is asked, for these and for a local NED or ENU: they stand on a plain ground squared in metres, seen from above and close; x to the right and y up, or
  north and east where the names say so, and one press swaps them. *Where is it?* on the map puts all of them on the real map at once: one origin, and which way is up.
- **The map moves more smoothly:** between two samples a vehicle - and the camera on it - goes on a smooth curve through every sample, not on straight pieces with a jerk at each one (a 5 Hz receiver with 0.3 m of noise: the
  direction jumped by up to 26°, now by 6°). Never over a hole in the recording, and every number stays as recorded. On a computer that draws the map slowly, shadows and edge smoothing rest while something moves and are back as it stops.
- **Fixed - the camera on an object crept upwards while playing** (from 35° to 70° above it in half a minute): it keeps the angle you gave it.
- **A car or a boat is drawn as one when its name says it** (car1, Boat, a Hebrew name too): on the map, in *+ Add an object* and in the report; the kind you choose yourself stays. Such an object has no point where it would come down.
- **A template keeps *Where it would come down*** of its maps.
- **Where it would come down:** a body near its terminal speed is still said to fall (it was taken for a glider seconds before the ground), a noisy height no longer moves the landing it is measured against, missing heading samples are
  not read as north, and an object it cannot answer for says why.
- **What changed:** a slow swing under more noise is no change; a step that was there before the event was looked for is not "the first change"; when the event's own signal alone changed, that is said.
- **Where they parted:** the first sample of a parting is no longer also listed as *a single sample, too short to count*.
- **Sweeps:** the plot's page (HTML) has the combinations Keep / Exclude left, with the ranges on them; with no goal yet the table shows the results too.
- **Compare:** *Set a tolerance…* brings its fields into view; *Undo* of proposed tolerances leaves what was typed since.
- **Fixed - *End to end* threw you back to its map:** going to another tab while its tabs were still being made now leaves you there.
- **Fixed - Sweeps, *Why?*:** in the moment after a round ended it could list a run that had come back, with no reason beside it.
- **The plain ground is drawn sharp**, and the box over it says the place in metres.
- **A fall is worked out to the ground below, not to the height the track started from** - in the points of saved sessions, in the predicted fall of a recording that ends in the air, in the report and
  from the command line: over a valley the point is further ahead, over a hill nearer (at 75 m/s and 700 m, from a hill of 480 m over a valley at 10 m: 890 m ahead, it said 502). Where the
  computer has no heights, or nothing says how the track's altitudes stand against them, it is the starting height as before.
- **Command line - new signals into a file:** `signalviewer-cli operations` lists the operations of *Create signals* (a derivative, filters, a difference, a mean...) and
  makes one of a recording's signals: `operations flight.bin --op lowpass --signals RATE.R --set cutoff=20 --out filtered.csv`. For AI agents it is a tool by itself.
- **Fixed - Sweeps, a limit on a result named like `a__b`:** it is read again as a limit.
- **Fixed - Sweeps, a study with rounds that was just opened:** its table opens by itself a moment later, and what you were typing in *Columns* or *Run* then disappeared; an answer that came in the middle of the typing did the same.
- **Fixed - a page loaded again:** what you did in its first moments, before the last work was back, was replaced by it. It stays now, and the last work is offered in *File*.
- **Fixed - Windows, several runs at a time:** a line of the round's log could be lost when two runs wrote theirs at one moment.
- **Fixed - Sweeps' plot saved as a page:** the button that resets the zoom read *#resetZoom* when the page was made from the plot itself.
- **Fixed - a menu stayed open over the map:** a right-click menu, the map's *Tools* and the *Map* layers close when you press anywhere else - on the map too: a click, a drag or the wheel - and with Esc.
  The other lists and small boxes of the app close the same way, and the button of a plot layout closes its own list.
- **One message for one operation:** with files linked, a new signal said three things in three boxes over the plot; now one says what was made, for how many other files, and that the lines are coloured by recording when that is new.
- **Fixed - where it would land stood in the air:** the ✕ was drawn at the vehicle's height; it stands on the ground now, in saved sessions too. In the report's 3D page
  it also stopped after its first sixty places; it moves with the time to the end.
- **Fixed - Hebrew names on the map:** the dot between two parts of a name (*A · …*) was drawn at the wrong end.
- **Fixed - the distance on the map lay on the ✕:** *497 m straight to…* stands beside the point it leads to, at every zoom.

## 1.64.0 – 2026-12-27

**Highlights:** two objects side by side on the map, with the difference between them; the map says what became of each waypoint and target, and how the recording ended; the flight's numbers - angle of attack, sideslip, Mach, load factor - at the cursor, each a press from its plot.

- **The map says what became of each point:** a waypoint reached has a ✓, one that was missed the distance it was passed at, the last one a
  flag, a target its miss - each from the moment it happened. How the recording ended is marked too: it hit the ground (only where the log says so, or it came
  down as no landing does), or it was cut in the air, and how high. The report's 3D page shows the same.
- **Two objects side by side:** a map shows one object until a second is chosen (*Compared with*, or a click on it with Shift); then the relation box is a table of
  the two with the difference between them, over it range, closure and the time to the closest moment. A press on a row's name plots it for both; *As a list* has what was there before. A
  truth and its navigation solution are still a pair by themselves.
- **The flight's numbers on the map:** *Flight numbers*, under the data box: angle of attack, sideslip, Mach, load factor, turn rate and radius, path angle, dynamic
  pressure and energy height at the cursor. What was recorded is shown as it is; what is worked out from the position and the angles has a ≈, and says from what.
  A press on a name plots it, as a signal like any other. A track too noisy for one has no number. A recorded one is known by its usual names
  (alpha, AoA, alfa, Angle of Attack…) in any case; where its unit is not written it is found by what fits the track, and a unit that is only a guess has a "?". Where the track itself says something else than the recorded one, it has a ≠.
- **The attitude view shows the map's own vehicles:** the same 3D models, of the same kind and in the same colours (a drone the map knew by itself was an aircraft there), the reference solid and
  the others see-through over it. A colour, a kind or a name changed in one changes in the other. A fall that was worked out is not there: it has no angles.
- **Where each would land belongs to its own object:** with several objects on a map, *Continue to the ground* and *Where it would land if it fell now* are drawn in the
  object's own colour, dashed, with the line from it; they were all red, their lines from the reference.
- **Fixed - the app stood still for up to a minute after opening a flight log:** several parts of the page asked the same question at one moment, and answering them
  together took 90 times as long as one by one. A press on *File* did nothing meanwhile; the menu now opens at once even when the app is busy.
- **Fixed - Sweeps on Windows:** a command that names Python by its full path (`C:\Python311\python.exe sim.py`) was read as if `python.exe` were the program, and
  the script was looked for in Python's own folder.

## 1.63.0 – 2026-12-26

**Highlights:** **A recording opens on its answer.** A file opens drawn, on the map or on a tab for each stage it has, with one line that says what stands out, when, and by how much - for a bench or a vehicle, also when parts are missing. **Every map is 3D**, with *From above*, *From the side* and a landscape drawn without internet, new vehicle models whose parts move by the recording's own signals, and your own 3D file. **Sweeps is made anew** around what you do: paste the command that works, run it, read one answer, decide, and hand over a page for the boss. **The automatic report is short:** the first page, the scene and the findings' plots; the rest is under *Details*. **Nothing is drawn or read where nothing was measured.** Fewer controls on the first screens; nothing was removed. **The keyboard shortcuts can be changed.**

**Good to know when you update:** a flat map saved before opens as the 3D map seen from above. On the command line `map` now writes the 3D map (`--above` for one from straight above). *Refresh*, *Clear* and *Live* are in *File ▾*.

### Added

- **A map at rest is not drawn again and again:** it was, without end, and took the computer's time (all of it where there is no graphics card) and a laptop's battery. *Compare objects* and other comparisons of many signals are made at once: two seconds where it took up to a minute.
- A folder of recordings says how it was read in recordings (*10 recordings = 2 kinds × 5 of each*), not in combinations.
- **Hebrew, once more where it was still read wrong:** the report's draft and its file (HTML, Word) hold a file's name, a number with its unit and *from – to* in their own order (*טיסה_7.csv, 230 ש'* was read 230.7), its headings all stand on the right, and the cursor's list no longer puts the file's letter over the signal's name. *Objects of all files* says so only when they are of all. Text copied off a Hebrew page and pasted into a note or a report brings no hidden characters with it.
- **What came when, in one sentence:** where findings are linked in time the headline is followed by them in order - *"at 12.4 s Fins.fin2 against its command, Guidance.acc_z against its command; at 12.8 s the command of Guidance.acc_z at its limit, -200; at 13.7 s Target missed, 81.8 m too high"* -, and a missed target says how much of it was too high or too low.
- **A response that went the other way than its command is found and said so:** *"Fins.fin2 ran to 4.01 deg against its command at 12.4 s, and stayed there to the end"*, *"Guidance.acc_z went the other way than its command at 12.4 s, from 27.5 to 163 m/s^2, while its command went to -200"*.
- **What you chose in *Import options* holds for the next recording of the same columns** in that folder - the time column you picked among two, too. It was used only when a file could not be read without it, so the next file silently took the other time.
- **A recording of any vehicle or machine opens with its real problem in front - also when parts of it are missing.** Control and actuators alone, a navigation and its GNSS, only the physics model: every stage a recording has opens and is judged by itself, and what it has not is said in one sentence. Each step's line, the line over the map and the report read the same list.
- **What broke is named:** a servo or a shaft that *stopped moving* while its command went on, a thrust that *gave nothing* while the throttle was asked for, an actuator that *moves no faster* than a rate it easily passed before, a motor that *left the others of its kind*, a receiver whose clock is *late* (by how many seconds, and what is left once that is taken out), a way to a waypoint that went far off its line, a height that left the truth's, a target that was missed. What left its command while that happened is said with it.
- **With several files open, everything on the screen is of one of them and says which.** A file that is opened brings its own answer (beside plots you are building it only says it, with *Show it*); the line, the strip, the check's tabs, *Next* and *Checks* follow the recording of the tab in front, and its name is on them; choosing a file in the strip's list goes to its answer. Files with nothing in common are no longer asked to be joined.
- **What else was not as usual in the same seconds** stands under the headline: *"At the same time Motor_Current_A stood at 13 (0.4 in the rest of the recording) and Winding_Temperature_C rose by 14.8 °C."* Two at most, facts of time, never a cause.
- **A slow drift is found.** A navigation solution, or a response to its command, that left its place slowly and never came back is said as a fact, in front: *"The height of est went from 0.16 m to 9.49 m off true, between 62.2 and 76.0 s, and stayed there"* - also where the recording has nothing to judge it by. The step that shows it opens on that very error.
- **Every ready report opens with the same finding as the screen.** *Flight end to end*, *Automatic report* and *Debrief* all begin with the first thing that stands out; none says that nothing was found when something was.
- **A recording in local metres says where it was put, and who said so** - *"Placed by the note in the file: 47.39 N 9.65 E. Where is this place?"*, changed in one press. Its track stands above the ground there. With no place written it is drawn on a plain ground squared in metres, not on the Earth.
- **What the recording does not have is said under the answer** (*"Not in this recording: navigation, guidance"*), not behind *More*.
- **A healthy flight has nothing to explain away:** no predicted fall drawn by itself (the map's *Tools ▸ Where it would land if it fell now* is there to ask), a stage's mark follows its sentence, and what *Checks* found worth knowing is no warning.
- **A step shows the signal it accuses first,** also one that no check of that step draws.
- **One list of what stands out, one number everywhere.** The line over the plots, the marks and the count on the strip, the badge on *Checks*, the *Checks* panel and the report all read it. What else was seen has its own name and is not red: *12 short events, none unusual* (folded in *Checks*), *notes on the data itself*, the log's own check.
- **Each stage of a run opens with its one answer,** in the largest text, and the small table that proves it: guidance - how near each waypoint or target, when, reached or not; control - a row per loop with its delay, overshoot, steady error and time at its limit beside what is usual in this recording, the worst first; actuators - a row each; sensors - which one failed and when. Under it the one or two plots that show it; the others are one press away. The report's part of each stage opens with the same words and table, every check of the stage after them.
- **More of what goes wrong is found:** a course command that stood still while the way to the waypoint went on turning, a loop that stands off its command for most of the recording, a motor that left the others just before the recording ends.
- **A healthy run says "Nothing stands out."** A loop is judged by how it usually answers in this very recording: being late after a step, overshooting it, a moment at the end of a servo's range, a leg the recording ended on, wind between an airspeed and the ground speed are no findings any more. Your own limits in Settings are still judged as they are written.
- **Names written another way are read:** `truthLat`, `guidanceHeadingCmdDeg`, `motor1_cmd` / `motor1_out`, `Position_Command` / `Position_Response`, `Rollwinkel_Soll` / `Rollwinkel_Ist`, French, Spanish and Hebrew words, a CAN source sent in several frames. On the screen they stay as you wrote them; the whole list is in *Help ▸ Name your signals*.
- **A CSV with lines above its header opens** - a comment, a title, who recorded it: they are skipped, and said when the file opens.
- **Local metres that start nowhere known are worked out all the same** - distances, the navigation's error, a miss - and the line says why there is no map: type where it started, and the map is there, also at the next opening. An origin written above the table (`# origin 47.3921 N 9.6512 E 412 m`) is found by itself.
- **A track is never drawn under the ground:** heights that would put it there as heights above the sea are read as above the place where it began (a car is drawn on the ground), on the map and in the report; it is said, and an object's window changes it.
- **The navigation's tab opens with how far it was from its reference,** a course that passes north is drawn as it turns and not from 0 to 360 and back.
- **The same recording says the same in every kind of file** - CSV, Parquet, MAT, HDF5, MCAP, ULog, DataFlash, CAN with its DBC: empty cells of a slower signal are not lost samples, and a source that fell silent is found in all of them.
- **A quaternion is recognised, and asked about once:** four signals whose squares add up to 1 (*att_q1 … att_q4*) are found in a file you open. One line says which is the scalar and which way it turns, and what shows it - *read so, it turns exactly as the gyros measured; the velocity in body axes is 38, 0, 0*. *Use it so*, and the map, the forms and the conversions all know it.
- **Between frames without a formula:** body rates (p, q, r) to the rates of roll, pitch and yaw and back, the body rates of an attitude, a velocity to ground speed, course and flight-path angle, an accelerometer without gravity, an angle wrapped to 0 … 360° or ±180°, radians to degrees. In *Create signals*, or Ctrl+K: *euler rate*, *ground speed*, *course*.
- **One pick fills the form:** choose one signal of a vector, a quaternion or three angles and the others come with it, in both *Vectors and attitudes* and *Frames*; what you filled stays while you look at another panel.
- **A conversion says what it assumed:** the sense, the scalar's place, the order and the unit are under each made signal, and in its name where two would read alike. A made signal has its unit on the axis; a position says the origin it was measured from, a height from ECEF that it is above the ellipsoid, and the map's box when a heading comes from the motion.
- **Two quaternions are compared by the angle between them:** where q1 is held against q1 - two chosen lines, a plot with both, Compare's card, the error of two lines - *Show the angle between them*, since q and −q are the same attitude.
- **A cursor between 179° and −179° reads ±180°,** not 0: an angle that wraps goes the short way, in the cursor's values and in a report's `at()`.
- **A rate of a heading has no jump of a turn,** the values you hover are all of one instant (two files at different rates read 2.3° apart where they were 2.0°), and *Delete all derived signals* asks, by name and count.
- **Files that do not start together are said, and lined up in a click.** Three loggers of one run, one of them started 2.4 s later: on opening them, one line says which file is off and by how much - found by a quantity two of them measured, whatever each calls it and in whatever unit (rpm and rad/s) - with *Line them up* (and Undo), and which file has no automatic match. *Align time* opens on picking one signal from each file when nothing is found by itself, and two **different** quantities that fit are *a good match in shape, valid only if both move together*, no longer *reliable*.
- **The units of a test rig.** Convert units knows rpm, mass and volume flow, torque, power, pressure, energy, force and more, and offers the units of the signal's own kind. A unit in a name's ending (`Torque_Nm`, `fuel_flow_lb_per_h`, `exhaust_temp_F`) is read from every kind of file, not only CSV.
- **Formulas:** a name can be written without its unit (`{Speed setpoint}`), or as it is shown after a conversion; under the formula stands each input with the unit it is taken in. The integral of a rate per hour comes in its own unit (lb/h gives lb), and `integ()` offers the division.
- **Your building is one press from *+ Add an object*:** the window first asks *something that moves* (from signals) or *something that stands still* (a place, or a 3D model from a file - OBJ, STL, glTF), side by side; a place's window has the 3D file as one of its kinds; and a number typed where a signal is asked is taken as a number.
- **What stands still is drawn at its true size,** at every distance: a model of your own on a point that does not move is never enlarged and never hidden from near (a 20 m hangar was drawn 450 m long, and gone when close) - on the map and in the report. A building has flat walls and a roof, not the shading of a pillow.
- **Nothing covers the vehicle on the map:** a thin ring only around the object you pressed or the camera is on, never at rest; objects at one place have one label (*sixdof · ekf · wp*). Both can be turned off in *Tools*.
- **From the side,** beside *From above*: the whole track nearly level, its heights and the ground under it.
- **Clean picture** (*Tools* on the map, or Ctrl+K): the tracks, the vehicle and what it aims at, nothing else; one press brings the rest back.
- **The first map is calm:** the changes of mode are dots with their names on a hover, a target and a waypoint have shapes of their own, a ring is only what you chose, the reference has a flag. From far a vehicle is all in its object's colour, near only its accents. The curtain to the ground is on by itself in *From the side* and stands on the ground; outlines of the attitude come when asked, only where it was recorded. The rest is in *Tools* and in Ctrl+K by name.
- **Every stage of a run's check has its mark,** navigation too (*?* when it was not judged), with what the mark means when you point at it; the titles of its plots say what the check is and what was found. The step to the next stage stands at one place on every tab, without *More*.
- **A clock's time is a clock's time everywhere:** a recording with dates (a column from Excel, a Unix time) says *09:31:29.5* in Checks, *What changed?*, the menus, the notes, the tips and the cursors' boxes - not only on the plots. T1 and T2 take what they show (*09:15*, a whole date, seconds from the start) and say so when they cannot read it. No time zone is claimed when the file names none.
- **A sensor that froze is found:** a signal that moved like a measurement and then holds one exact value - or repeats the same few values - far longer than it ever did, also to the recording's very end while the other signals go on. It is in the line over the plots, in Checks and in *Data quality*, with the moment it began. A held command, a state, a ramp that arrived and a value at its limit are not taken for one.
- **The findings are said, not counted:** what happens in several signals at one moment is one sentence (*Pressure went from 6.19 to 4.26 bar for 6 s and came back, and Flow with it*), the others follow in words, and beside the number stands what was looked for and what was not. Told apart, as no fault: a level that changed and stayed, and one quantity in two units (*Temp in (C)* and *Temp out (F)*).
- **The average before and after a moment, in one press:** right-click the moment on a plot, *before / after* on a finding, or Ctrl+K (*average*, *before after*). With two cursors: before, between and after them.
- **The automatic report answers in thirty seconds.** Its first screen is three sentences at most - what departed, by how much, when, for how long, in which mode, against what - then how near the target the run came, what was not checked, and one picture. The order is one rule for any recording, a pump as much as a flight: an aim that was missed, the navigation, what did not follow its command, then limits reached and samples missing - and inside each, how far over its own usual it was. Quiet minutes added to a recording do not change it. An actuator at its limit while something else was off is said with it, *at the same time*; *the end of its range* is said only where a range was declared (the checks file, or a limit in the recording), else *its largest recorded value*. The line over the map and over your plots IS the first of these sentences, and says when the navigation was not checked. Two runs and many open the same way: what is off in several is said once, in how many of them and in which it is worst; a failed criterion too.
- **The report's 3D scene shows what the run was judged by:** the waypoints and the target, a missed one in red with how far; it opens on the whole run with the first departure numbered on the track, and one press zooms to it and back; one row of controls, the rest (*Error surface*, *Relation*, the trail ...) behind *More*; the vehicle is small enough to see the track. When you have your own map of that recording, the report draws that one - its layer, its camera, its objects.
- **The first of what stands out has its mark on the map,** with its number, as in the report: a waypoint that was missed is a red 1 at its place, not a square like the others. One press on the number in the line over the map goes there.
- **The report's scene is as calm as the app's map:** no outlines along the track and no curtain, but in *From the side* (now a button there too); modes are dots, their names when pointed at.
- **A link in a report goes to its place in it,** opening the section it is in; an outside address opens in your browser, a tab of its own. In the preview, *details* could put the program's own *Starting…* in the report's place. A path or a script written as a link is only its words.
- **A report of several recordings says whose each sentence is.** Recordings that hold different things (under half of their signals have the same names) are each reported by themselves: a line per recording on the first screen - good or bad, against what, where - then a section each, exactly the report it has alone; nothing is compared between them. Runs of one kind are compared as before, and tracks in places too far apart for one map have a map each.
- **One event, one size, one length** in the whole report: the table of the chain and the automatic checks say it with the list's own numbers and have no count of their own; a loop that left its command, answered a step on the way and stayed off is one departure, not two; what was still so when the recording ended is *to the end of the recording*, never *over*. A loop is judged only while the vehicle works, in the list as in the chain.
- **A good navigation is a result too:** the first screen says how near it stayed to the truth (or to its receiver).
- **A report of one of the open files:** *About* in the report's top row chooses all of them or one. The automatic report takes the place of the one that was there (Undo brings it back), its page covers the old one while it is written, and a report nobody has written in follows when one of its files is closed.
- **Shorter by two things:** the automatic report no longer predicts the fall of a recording that ends in the air, nor lists the mean of every signal in each mode. Both are still there to add - *End to end* (`[[chain table]]`) and *States* (`[[states]]`) - and a report you saved with them builds as before.
- **What is looked up is behind the answer:** *Reference*, closed at the end of the page (at the end in PDF and Word), has the chain's table, the automatic checks, the navigation in numbers, the scenario, the statistics and how it was checked.
- **The modes are drawn over the report's plots,** a value axis says the unit the file gives, and a note on a plot is written whole.
- **Every map is 3D, and every map can be seen from above:** *From above* on the map's bar (or T) shows the whole track from straight above, north up, with a scale and a north arrow; *Fit* stays there. In the report's live page too. **Your files open as they were:** a session, template or report of an older version with a flat map opens as the 3D map seen from above, nothing in the file is changed; the setting *Always flat* is gone and ignored in an old settings file. On the 3D map now, where only the flat map had them: a map of a longitude and a latitude signal with no object, *Lines* of the relation box (the reference to all, or off), the numbers of the waypoints and the distance to the one aimed at, and - without a graphics card - the compared track coloured by its error.
- **Your own 3D file flies on the map:** in an object's window, under the kinds, *My own model…* takes an OBJ, STL or glTF file with its scale, its up axis and its forward axis - with a picture that shows the front, and the size in metres. It is drawn at its size, turned as the vehicle was, on the map and in the report (the page, PDF and Word). In a glTF, rotors, surfaces and wheels named as the window says turn with the recording. The session and a template keep it; when the file is gone, the app says so and draws its own model.
- **The automatic report draws the vehicle you chose:** a kind or a 3D file set on the map is what its 3D scene shows, instead of the one the names suggest.
- **A template keeps what you set between a map's objects:** the two that are compared, the one the camera follows, what a target is aimed from, a velocity, the arrows, an attitude taken from another object, a hidden object - and finds them on the next recording by the signals' names.
- **What you set in the window becomes a file beside the recording:** *Checks ▸ Files kept beside the recording* saves the limits of its signals as a checks file and the map's places as a site file, makes a model's data file to fill in, and puts a file of yours there. What the file already said stays, and nothing is replaced without asking.
- **Two things that had no "off":** *Checks ▸ Mark these on the timeline* takes the marks of the health check off the timeline, and a plot's ⋯ ▸ *Leave out of the tab in the report* shows the whole tab in a report without that plot.
- **More choices on every map:** in *Tools*, small outlines of the vehicle's attitude along the track and a curtain down to the ground - they were drawn only on a run the app opened itself, large and black; now they are calm, in the track's colour, on any map, and each can be turned off. *Track up* turns the map with the heading; a drag with Shift moves off the object the camera is on, and *Back to following* returns; pointing at an object says what its ring means; the second cursor is marked.
- **One short line over the map:** only the largest finding; *More* opens the rest, × takes the line off the tab (the plot's ⋯ menu brings it back), and nothing is said when nothing was found (a run whose stages were checked says *Nothing stands out*). *Settings*, beside *When a file opens*: one line, in full, or none. Your own map can have the line too.
- **The automatic report starts sooner:** its first screen says nothing twice, and in its 3D scene no name lies on another.
- **A map arrives calmly:** until its ground is there it is a quiet neutral colour - no names of countries on white, no earth from far, no lilac or orange, also on a slow computer.
- **A closed map gives its memory back at once** - its scene stayed in memory for up to 20 seconds more.
- **What the app shows by itself, you can make and turn off on any map of yours:** *Tools ▸ Events* also marks where the mode changed in a recording that is no flight log; *Tools ▸ Moving parts* keeps rotors, surfaces and wheels still. In an object's dialog: *Aircraft* chosen by hand stays an aircraft (its names may suggest a drone or a car - now shown as the kind it is drawn as), the object a target is aimed from, and the velocity its names do not tell. *What stands out, over the plots* (a plot's ⋯) works over any plots, not only a map. *Places ▸ Import* takes a site file (`site.json`).
- **Two runs are compared against the signal's own noise:** a difference is said only when it is beyond what two samples of the same signal differ by, read from your recordings - *12 × its noise*, *within its noise*, or *cannot tell* with the reason (too few samples, no common course, a slow noise that looks like a slow difference). Two recordings of pure noise are no longer *Different*, and a real fault is no longer *Close*. With five runs or more, also whether a run is any further than the others are from each other. Compare, Investigate and the report agree; your own tolerances and limits work as before.
- **One answer to "which came first?":** the earliest signal that left its own noise, when, by how many times its noise, and what followed it in time; signals too close in time to be ordered are said together. The same sentence on the screen, in the report and in `signalviewer-cli parted`.
- **No fixed limit decides a navigation gap, and only what is worth opening is marked:** a solution is in doubt when its error lasts beyond 3 × the usual error of the vehicle's own GNSS, beyond the uncertainty the filter logged of itself, or when it did not come back after a lost GNSS did. What it does while the GNSS is lost is told as a fact (*The GNSS was lost for 40 s; the error reached 8 m and came back*), a steady offset is a note, and with nothing to judge by the number is said alone. Several runs of one mission: what they share is one line, and only a run unlike the others is marked. A number of your own in Settings beats all of it.
- **A template of your own brings the map back as you drew it** (curtain, attitude, events, relation lines, height profile, the data box…), with the lines' styles and the line over the tab.
- **A computer that cannot draw 3D** (a remote desktop, a blocked graphics driver) shows the map as a still picture of the same scene, at an angle or from above, at the cursor's time, and says why and what to do.
- **The map as a picture (PDF, Word, the command line) can be read:** the track fills it; a receiver is points under the tracks and no longer hides them, a navigation solution is dashed over its truth; names at one spot are one line, none over another; the credits no longer run into the scale; a north arrow.
- **Command line: `map` is the 3D map.** Until 1.62 it wrote a flat map unless `--3d` was given; the flag is still accepted and changes nothing. `--above` gives a picture from straight above, north up, with a scale. In Python `sv.map_image` and `sv.map_html` are the 3D map (`scene_image`, `scene_html` still work); `compare-objects --map` too, and a report made from a template on the command line now draws its maps.
- **What the navigation is compared with, always said:** the truth when the recording has one, else the more precise receiver that rode along (by its name, the accuracy it recorded or its own noise), else the vehicle's GNSS - and then only a gap beyond what is usual between the two is said, with the receiver's delay taken out; its noise is no longer called the navigation's error. With nothing to compare with, the line over the map and the report say so: *its error was not checked*. Another reference is chosen in the list beside the line and kept with the recording.
- **Several navigation solutions on one vehicle** (`ekf1`, `ekf2`, `ins`; `nav_a`, `nav_b`; `ekf[0]`, `ekf[1]`): each is judged, the one that drifts is named - also with no truth, when it left the others - and a recording of a truth and its solutions opens on the map.
- **A 3D model you place on the map can count:** tick *A structure to keep away from* in its dialog, with the distance to keep, and every recording's nearest distance to it is judged as with a model in a site file - over the map and in the report, with no site file needed.
- **An inspection in local metres:** a recording whose position is east / north / up (or north / east / down) in metres is placed by the `"origin"` of the site file beside it and judged like one in latitude / longitude - the path, the distance from each body, the points. Plain columns work too - `truth_x, truth_y, truth_z`, `nav.x`, `target_x` - in any file beside such a site file, whatever its other columns; elsewhere a plain x / y / z is still never taken for a position by itself, and *+ Add an object* offers it to be placed by hand. `"frame": "ned"` says z is down, `"vehicle": "drone"` what to draw. Without a recorded attitude the coverage is said as an upper bound, never as measured. A small synthetic example, a bridge and a multirotor: `examples/inspection_local`.
- **A small site looks like one on the 3D map, and in the report:** a vehicle is drawn at the size its site file gives, else never larger than a twentieth of the scene; the poles of the points are a tenth of it; and there is ground under the camera from a few metres away, where it was a hole.
- **Your own 3D file on the map, easier to place:** the dialog says how large the model comes out at the scale you gave, and that a file cannot be read before it is saved; in a map of local metres it starts at the recording's origin and takes metres east, north and up of it; the map then flies to it. Also from the search (Ctrl+K, *A 3D model on the map*).
- **More names for the truth:** `ground_truth`, `gt` and `reference` are a truth like `6dof`, `physics` or `true`; `rtk` is a receiver.
- **Settings, calm and in order:** the sections are at the side and one is shown at a time; the search looks in all of them. The limits of the automatic checks are in closed groups that say how many you changed. *Save to a file…* and *Load from a file…* take your settings and keys to another computer; named `settings.json` in a lab's folder, the same file is every user's start.
- **The keyboard is yours to change:** *Settings ▸ Keyboard* gives each command another key - press the new one; a key that is taken is swapped, never doubled. Three ready sets (Signal Viewer, like MATLAB's SDI, left hand), and one press back to the default. Space is one of them now: *Space does* is gone, and who had it for the cursor still has. The menus, the tips and the shortcuts sheet say the key there is now. It is kept with your settings, on a Hebrew layout too.
- **The ground below the sea level is always drawn:** near the Sea of Galilee or the Dead Sea, a low camera could look at an empty map.
- **A vehicle on the map can be looked at from near:** the camera comes to its body before it sits in it, and a drag turns around it from there too - a drone vanished at 4 m, before a detail of it was seen. It is lit by the sky as well as the sun, and seen as it is, with its edge and accents in the object's colour, where from most distances all of it was one colour.
- **The kinds of a vehicle are chosen by their picture:** each is its own 3D model, in the object's colour, where a flat shape stood; the small sign of a drone has its arms and rotors, a target its rings. The list of objects found shows each by its kind - all were aeroplanes.
- **Vehicles that look real:** new 3D models of the airliner, the UAV, the quadrotor, the missile, the ship and the car, at their real size, on the 3D map and in the report. An object's colour is on parts made for it - the tail and the engines, a drone's lid and arms, the hull, a car's paint - and the rest keeps its own. Ailerons, elevators and rudders turn about their own slanted hinges. The small icons are the same vehicles seen from above.
- **The vehicle moves as it did:** new models of the aircraft, UAV, multirotor, missile and car, whose ailerons, elevator, rudder, rotors, propeller, steering and wheels are turned by the recording's own signals, found by their names - on the 3D map and in the report. A wheel that locks is seen to stop. A car or a multirotor is drawn as one without being told. Angles are drawn as recorded (positive: the trailing edge down); rotors turn slower than they really do.
- **Report: Debrief** - a ready report of its own (and a section of the automatic one, `[[gaps]]`): every command left behind and every navigation gap on one clock, how far off, what came and went with each, and the largest drawn. *Flight end to end* now follows the order of the work: the trajectory, the navigation and its sensors, guidance, control, and the 6-DOF model last.
- **A gap that happened once:** the line over a recording and the report's first page say what came and went with it - "nav left the truth 5.2 s after gps lost its samples and closed 7.6 s after they returned". Both ends must match, and nothing is said when a gap put anywhere else in the recording would find a match as easily. When the rest of the recording shows how two signals move together, it says how much of the gap that foretells.
- **What followed what:** when one gap of a recording keeps coming after another - a motor at its limit and, 0.13 s later, the roll away from its command, 3 of 3 times - the line over the recording and the automatic report's first page say so, with how many times it happened without it. Only when it is well beyond chance and at least three times; it is said as what followed, never as a proven cause.
- **One choice for the map, *Landscape* or *Map*** (every other background is under them, as before). *Landscape* is a real photo where this computer has one, and elsewhere a landscape drawn with no internet, anywhere on earth - woods, fields, towns, deserts with their dunes, rock and snow, a sea by its depth - sharp from 300 km to a metre above the ground; as you come near, the made-up fields and houses fade out and the ground, its relief and the real roads stay. It needs 17 MB of data, not a map of pictures: the heights, shores, main roads, towns and what covers the land are real; each field and house is made up by rules, and the map and the report say it is drawn, not a photo.
- **A miss is seen on the map as a miss.** A run that ends at a target opens on the moment it was nearest, the vehicle and the target in the picture with the gap between them; *Fit* shows the whole track. A vehicle drawn large to be seen shrinks where something else is near it, and the map (and the report's 3D page) says *Vehicles not to scale*. An object named *target* is drawn as a target, not as a second missile.
- **A recording whose place is not known** has its first finding marked on the plain grid too, no sea or terrain in the report, and the *Map* button says that there is no ground to choose.
- **Waypoints with no height of their own stand at the height they were passed,** with a thin line to the ground - not on the ground far under the track.
- **Where is this?** A map with no town in the picture names the nearest one and how far it is.
- **The story starts with the first finding;** its arrows answer at once also on a computer with no graphics card.
- **A recording whose place is not known, exported to Tacview or Google Earth, says so** - in the file's title and notes (Tacview CSV: in each file's name) and in the app: its shape and times are real, its place on the globe is not.
- **Objects in metres with a known start open on the map** (a file with several vehicles in local frames opened on plots of plain numbers).
- **A report's maps stay on the drawing**, whatever the app shows; `[[… | landscape]]` puts one on the illustrated ground, and its caption says so.
- **Tracks and vehicles have a light edge**, so they read on a road, a dark sea or a pale town.
- **Heights set as above the ground or the take-off point** say in the object's window, and in an ACMI / KML export, how well the ground under them is known.
- **A sky, distance haze and a shadow on the ground** on computers with no graphics card too, where the map had a white pane; it also turns faster there. The ground is lit from the side the sun is on.
- **A real photo you already have is used by itself:** your own orthophoto (an MBTiles file in *My maps*) or satellite pictures seen before lie over the drawn ground, with soft edges, in the report too. Nothing is ever fetched for it; where there is none, the app offers one once and says that a tile server will know where this is.
- **The report's still picture of a map is as sharp as the map:** it was a mosaic of a hundred cells across.
- **The map says what its ground is worth:** where the known ground heights are kilometres apart (outside Israel with no elevation files of your own: 3.7 km), every height above the ground says so - *above coarse terrain (3.7 km), approximate* - in the map, the height profile and the report; the flight display leaves it out, a takeoff or landing is found from where the vehicle stood and not from that ground, and a new place is not given such a height. A page says how far apart the source's heights are, not the grid it is drawn with.
- **"Illustrated ground: houses, streets, fields, trees are not real"** stands on every picture of that landscape: the map, a clean picture, a saved image and the report.
- Fixed: far out, the ground height under the mouse could read kilometres below the sea.
- **No cracks in the 3D ground from near:** two of its tiles could end two metres apart, and the sky was seen between them.
- **The report shows the run in 3D, at its top:** the automatic report of one or two recordings opens with the live scene, not folded - a recording alone with every solution, the curtain to the ground, the attitude along the way, the modes on the track and the truth beside the navigation; a car is drawn as a car. PDF and Word get the same view as a picture that fills the page. No ready part draws a flat map any more.
- **What stands out, over any recording:** a bench, a vehicle, a flight log - the strongest finding in one line with its time and the mode it was in, how many others there are, what was looked at and what was not, and *Show it*. A level that is lost for a while and comes back (a pressure, a wheel's speed) is found now, longer than a spike.
- **A run's map is read in space:** seen from its side, the modes where they changed, and a curtain from the track to the ground *From the side* - for a simulation too, not only a flight log.
- **The bottom line of a run, over its map:** how it ended, how far the navigation went from the trajectory and when - in metres, in seconds of flight and against the usual error of the GNSS (its delay taken out), with no fixed threshold - and a waypoint guidance took for reached while the vehicle was far from it. Every step of the check has its own line, and one button goes to the next step by what was found.
- **A file opens drawn.** A run with its navigation and control opens on the map, on its own and whole: the model's trajectory, the navigation solutions measured against it, the waypoints and the target; then a tab for each step in the order a run is checked - navigation, sensors, guidance, control, actuators, and the model's own soundness last. A view of yours that fits comes first; any other file opens as a quick look. *Settings ▸ When a file opens ▸ Empty plot* brings the empty plot back.
- **Files as Excel and loggers write them open:** a date and a clock in one cell in any usual order (21/12/2026 09:14:03, 12/21/2026 9:14:03 AM, 21.12.2026, 21-Dec-2026), also in live files; when nothing tells the day from the month the app reads day first and says so. A row of units under the names (rpm; bar; degC) gives the signals their units. Where the time is a clock's, the pointer, the cursors and the timeline show the time of day.
- **`sixdof`** (also `six_dof`, `SixDOF`) is known as the 6-DOF model, as `6dof` is.
- **Sweeps, *Results*, opens with the answer:** the best combination, what it was judged on, whether it is solid or stands on one value, what would change it, one picture and one list. *Choose one…* keeps your decision and its reason with the study; *Look closer around ★* plans the next round. The rest is in *More*.
- **Sweeps, *Data*, says what separates the combinations that meet the limits**, or a value at which none or all do; one plot and a lean table. An empty table says why and offers *Show all*.
- **A page for the boss, and the study's part of the Report, open with the decision and its reason;** how it was done is below.
- **Sweeps: chosen combinations run again with a recording from the screen**; it opens in Recordings under the combination's name, with *Back to the study*.
- **Sweeps, *Run*, much leaner:** which round, how many runs and the best so far on top, one button, and the table with what is new in each run; everything else is behind *More* or opens by itself when something is wrong. While a round runs one line says how many are done, how many run now and when it ends. After a stop, a closed app or a full disk *Go on with the missing N* runs exactly those. When runs of a round fail, one line gives the program's own reason and offers to run them again, go on without them, or leave out the value they share. A scenario value added later: the next round completes the best combinations with it, by a ticked line above the table.
- **Sweeps, *Columns and goal*, much leaner:** how many runs and why, and what counts as good, in words on top; one cell says when a result is good; everything rarer is under *More* or the row's menu, and what is in use is said in one line. Say which value of an assumption you count on ("assumed 100, may turn out otherwise") and which value of an input you would rather take ("you choose it, rather 1"). Design choices the app recognises in a table are offered in a line on the page. A condition on a result is shown beside that result, however it was written; opening a study with rounds no longer offers to start over.
- **Sweeps says what the results mean** (command line and agents now: `sweep`, `study-rank`, `study-show`; the page follows): the good places and whether each is solid or stands on one value, what happens if an assumption turns out otherwise, what a preferred value costs, and when the best may be luck. `study-choose` keeps the decision and its reason, and says when new results beat it.
- **Sweeps, *Data* and *Results*: one strip on top says and decides what is computed** - a chip per round or table, a field from seven rounds (`1-5, 9`), and a sentence that names every run left out. *Show* beside the plot only looks and changes no number. A table from outside joins a study or is only compared with it, without opening everything again; double rows are said and chosen.
- **Sweeps, *Results*: *Export the best*** (the best, the best 10, all that hold; CSV or Excel, each with the command that runs it), how sure the best is, and ***Page for the boss***. The report's table no longer follows filters made in Data's plot.
- **Sweeps, the steps: Columns and goal · Run · Data · Results.** A ready table has no Run until you ask for it (*Run more from the app…*) and opens on its data. Every round opens Results when it ends, and its button plans the next one.
- **Sweeps: one parallel plot, in *Data***, a line per combination or per run, with the table of the same lines under it; the best is thick, with a star. *Results* starts with the best and all its values, then the ranking and why the others do not hold. What you filter in Data no longer changes the ranking.
- **Sweeps, *Next runs*: the program, the real command of the selected run and the results folder in three rows**; the runs about to be sent always in sight, one tick per set; everything else in *Advanced*. What would make a round fail is said at its field with a button that fixes it, and the run button waits. Values changed since the last round are what the next round runs, and it says so. *Try one run* offers to add the outputs it wrote. *Export the runs* has the full command of each.
- **Sweeps: a "?" beside the main fields** - what to write, an example made of your own columns and program, the common mistake, *Put it in*.
- **Sweeps: runs that did not come back are said**, with their number, values and reason; there is no best until all came back or you choose *Go on without them*.
- **Sweeps, *Columns and goal*: one screen in every round of a study.** Add a column, its file, its values, limits and goal after round 3 exactly as before round 1. Values are read as you say them (`20 to 80 step 5`, `20-80`); what was understood is shown while you type, and a missing step is asked, never taken as one value. An input with several values asks whether you choose it or the answer must hold in all of them; one added between rounds asks what it was before. The screen says how many runs the values make and what a change does to the table of all rounds.
- **Sweeps: a table of older results in a study with rounds** (`study-add-table`): counted with the rounds or only compared; its columns, units and the runs both have are checked first.
- **Sweeps' start screen: *Run my program*.** Paste a line that works and see what was understood and what changes in every run; correct any row, type the values as you say them (`20 to 80 step 10`), and go on - or *Build it with me*, field by field. Several tables picked in one dialog open as one study, ready to merge.
- **Sweeps: *Save ▾* and *From a template…*.** The study, a template (columns, goal and run in one), or files for others, each saying what is in it. Loading takes the columns, the goal or how it runs - from a template, another study, a columns file or a saved command - and says first what goes, comes and changes. One Undo.
- **Sweeps, Next runs laid out anew.** Three cards say what runs: *1 The program* (one field with Browse; each run starts in its folder, and the card says whether it was found), *2 The command*, *3 The results*. Everything else is in one fold, *Advanced options*, which says what differs from the usual. Under the round's bar is a table of **the runs about to be sent**: change a value, untick, copy or add a run, export it to CSV and read it back, or go back to the proposal. The changes are for this round only; the envelope stays. The real command of the selected run is always under the table. While the round runs, the same table shows each run's state, time and log. *Only write the files* now writes exactly the runs shown.
- **Columns, typed as in a spreadsheet.** The Columns table ends with an empty row: type a name, Enter, its values, Enter, the next name - no mouse. A row stays where you made it whatever role you give it; Alt+↑ / Alt+↓ (or the arrows at the row's end) move it, and `{{param_pairs}}` sends the inputs in the order you see. Paste lines from Excel into the empty row to add or update many columns at once (name, values, role), with one Undo. A scenario or parameter with no values says so in its row, and Next runs names it.
- **Sweeps, the command:** type `{` and the field shows what can be put there (by name and by meaning; arrows, Enter, the mouse). With no command yet, the ready ones are in sight with their whole text. *My commands ▾ ▸ Take how another study runs…* takes the command, the program folder and the results folder from another `.svstudy.json`.
- **Sweeps: *Start over…* is in sight in Next runs** once there are rounds, and a study opened with rounds from before says so with the same button. The columns, the goal and how it runs stay.
**Sweeps: run my program**

- **Paste a line that works.** Each word is shown with what was understood and what changes from run to run; correct any row. Type the values as you say them (`20 to 80 step 10`), and say of each input whether you choose it, the answer must hold in all its values, or it is assumed, with the value you count on. No line at hand: *Build it with me*.
- **Try one** runs once, shows what your program wrote and adds it as results.
- **Columns and goal is one screen in every round:** how many runs and what counts as good on top, a row per column, typed or pasted as in Excel. Columns, values, limits and the goal can change after any round; one added later asks what it was before.
- **An example stands beside each field** while you type, made of your own columns, to put in or copy; a "?" says what goes there and the common mistake.
- **Run says it on top:** how many of all the combinations this round is, how long it takes, and one button. *Run all* or *Run all that are left* is one press. The table shows what is new in each run: change a value, untick, export with the whole command, import back.
- **What would make a round fail is said before it**, at its field, with a button that fixes it: a number or a folder that is the same in every run, a column the command does not send, a program that is not there.
- **A long night is safe.** One line says how many are done and when it ends; the PC does not go to sleep. After *Stop*, a closed app, a power cut or a full disk, *Go on with the missing* runs exactly the rest. A round whose first five runs fail alike waits for you.
- **A program that ends before its result is written** (a cluster submit, a child process): the round waits a few seconds, and what lands later is read by itself - Run says "still looking" meanwhile, and only after a minute that they did not come back.
- **The app was started again under an open page:** the page goes on, with its table and the runs that ended meanwhile; while the app is away it says so.
- **Words typed for an input you choose** (`soft, hard`) make it a design choice by themselves.
- **Runs that failed are said in your program's own words.** Run them again, continue with the best of those that came back, or leave out the value they share. There is no best until then.
- **A scenario value added later** is completed by the next round, the best combinations first.

**Sweeps: read the answer and decide**

- **Results opens with the answer:** the best combination ★, what it was judged on, whether it is solid or stands on one value, and what breaks it; under it one picture and one list. When the lowest is sensitive and another is solid, both are told. Each output with a limit stands beside the goal. A combination whose run crashed is "not known", never "fails".
- **A card for each question:** what if an assumption turns out otherwise, what does a value you prefer cost, *What if…?* for any other column.
- **Look closer around ★** plans a small round half way to what was run beside it.
- **Choose one…** keeps your decision and its reason with the study, and says when a later round beats it, or when its round is not counted.
- **Page for the boss:** what you chose and why, what would change it, one picture; HTML, PDF or Word. The study's part of the Report opens the same way. It is the same page on the screen, in every file and from the command line (`study-report`, `sweep --page`). *My conclusion* is kept with the study. The report says which rounds and tables it was computed on.
- **Run it again with a recording,** one combination or several. Say once what makes your program record, pasted as in your line; the recording opens under the combination's name, with *Back to the study*.
- **Export the best,** the best 10 or all that meet the limits, as CSV or Excel, each with its command and what it was computed on.
- **The report says what the screen says.** Of several tables each combination is named with the one it is from; a list ranked by several goals shows each goal's number; a list that is cut says of how many; a chart speaks of limits only where there are any.
- **A combination with a missing result is "not known" everywhere,** never ✗, and every screen gives the same counts. Rows with no result are counted once, and a cell that is not a number is told until you answer.
- **A result that is no number is never the best,** also where a column is a design choice (tables joined are one by themselves): a cell with "n/a" was taken as a limit that does not apply.
- **A supplier's table is read as it is meant:** a title above the names, a line of units under them, a total or a mean at the bottom are no runs; blank cells that mean "as above" are filled; `54.6%`, a decimal comma, `n/a`, `FAIL` and `<0.5` are understood. Each thing that was read so is said with its row, on Columns, in Results and in the report, and *How the file is read* lets you change every one of those readings, and Undo takes such a change back.
- **"The closest" is one order everywhere:** when nothing meets the limits, the list, the design choices and the report begin with the combination the headline names - the one whose limits would have to move the least.
- **A table that is only compared** shows its own best and the study's, each a combination of all its own inputs: an input only one of them has no longer turns several combinations into one.
- **One value is written one way:** the screen, the page for the boss and the report round alike. A column of remarks beside a few runs is not used, instead of being a condition to hold in; tables with other inputs put together no longer show an empty input or the app's own column name.
- **The ✓ in the picture is always on the chosen combination,** also when nothing meets the limit and another is the closest - on Results and on the page for the boss.
- **`<1` beside ★ was run, and may be better:** it is said so (never "not run"); `>100` breaks "at most 100"; a bound is shown as it is written in every list.
- **`1,000` in a file with decimal commas is asked about too.** Opening two files when one is already open opens both. A run's name taken as an input, and a column that is not used, are said with the reason.
- **Choosing a combination that does not meet the limit** works also when none does, and nothing on the screen or the boss page calls it good, solid or sensitive.
- **`<0.07` where that column is the goal too:** it meets "at most 0.1" and is counted so. How small it is nobody knows, so it has no rank: the headline, the list and the picture say `<0.07`, and ★ is the best of the ranked.
- **"What do the numbers mean, 1,000?" names every column it is about,** and the answer changes those columns and no other; where they are not all alike each is asked by itself, and *Read as* says what was answered.
- **Closing a table loses nothing:** its goal, limits, roles, reading, choice and reason belong to the file - open it again, also after a restart, and it is as you left it, and the notice says so. Undo (Ctrl+Z) brings a closed table back, *Clear everything* too. Rows that came from no file are asked about before they are closed.
- **A decision does not depend on how many tables are open.** With more than 12, the one opened first showed another combination and lost its ✓ until it was read again; opening a file that is open already goes to its tab, with its goal and your choice.
- **What a file leaves open is asked, not guessed in silence:** `1.357` beside `978`, `-999` among the results, blanks that may repeat the value above, blocks of rows under headings, `P-10` and `P10`. One question with a button for each reading, on Columns and on Results; the report says what is not answered yet. One line, *Read as: 18 runs = 6 combinations × 3 values of wind · row 20 left out (a sum)*, is always there.
- **More of what people write in tables is understood:** a sum, a mean or a limit without a word, `11.62 ± 0.2`, `(0.4)` for a minus, `3.2 bar`, `PID` and `pid ` as one, two lines of names, two columns of one name (`force (column 4)`). A letter, a web page or a PDF with a table's name is refused in plain words. `<0.05` meets "at most 0.3" whatever it is, and is judged so; another sheet of an Excel file, and yes / no as 1 and 0 for a limit, are chosen in *How the file is read*.
- **What an assumption breaks is named:** "NPSH_m 3.373 (at most 3) if Inlet_temp_C is 60", never the goal's number beside another result's limit. *Decide* says "in every case" only where every case can be solved.
- **Which of several repeats counts is said** wherever its number is: "the worst of its 3 runs there".
- **Names in Hebrew stay beside their own numbers** in every line, list, page and report, and a number like 4.22e-6 is never broken in two.
- **More, by need:** Monte Carlo in front when the study runs a program, Table tools when the file had a row that is no run or a word among the numbers; the template's file is where *Save* is; *Why N do not meet the limits* stands beside the best.
- **A column that numbers the runs** (`run #`, `Test No.`, 1 to n) is an identifier by itself, not an input to choose.
- **A result that was read stays read.** Reading a round again keeps the results whose files have moved aside since (the folder emptied before a later round), and says where the files are.
- **Start over and the demo's *Reset* ask first and say where everything went,** the result files too when they are in a folder of their own.
- **A tick, an open combination and what was kept or left out of the picture stay with their combination** when a round comes back.
- **A renamed column is renamed everywhere at once,** in Data and Results too, and Undo brings the old name back everywhere, also after a round.
- **One word for what became of a run,** the same on Run, in the rounds, in Data and in Results: failed, stopped, not started. Columns counts the runs that did not run yet, those of a stopped round too.
- **A round that was only written has its button on Run,** and an earlier round whose failed runs are sent again is the one said to run.
- **Start over leaves nothing of the forgotten rounds on any screen,** and a round stopped at once asks for no missing column.
- **Names in quotes are read in a pasted command** (`"fin angle [deg]" 10 "peak load [kN]" 2`), with or without an option before them.
- **A run sent again keeps the result of before,** also when your program names its files itself: with a recording the earlier file stays in its place, in a round it is kept in `old_…`.
- **A written round that your own launcher ran is read, never run again:** its results stay where they are, and only the runs without one are sent.
- **A program that chooses where to write is found there:** a folder you type is read as typed, *Try one* and a round say where they looked and where the files are, and *Read them there* reads them.
- **An input may have any name,** also `"--feed rate [kg/s]" 2` in the command; a count typed before the inputs follows when a recording is added.
- **A button sends the runs its label counts:** *Run the 4 again* those 4, *Run the 6 that are missing* each combination once; values left out after they failed are not sent again.
- **A text among the results** (`jam` where other runs say a number) no longer stops the next round, and **one results folder for every round** never gives a round another round's file.
- **After going on without failed runs** the counts say what came back, "all tried" says what did not run in every scenario, the ★ on a round is the ★'s number, and a rename undone is not another goal. A written round says *written*, not *sent*.
- **A round is never added to the table twice** when two readers look at once.
- **Results always stands on every run that came back:** an answer worked out while a round's last rows were read could be kept as the new one (45 of 48 runs).
- **The screen never moves after you did:** a round opens Results once, at its end; go to another step meanwhile and it stays there.
- **A run that ends after the app was closed** in the middle of a round is read when the app is open again.
- **The runs on the button are the runs sent,** also after a round that brought nothing back and other values typed.
- **A renamed column keeps what was chosen,** the recordings and the changes to the next round.
- **Data says what separates the combinations that meet the limits**, with one plot and its table. Looking there does not change the answer.
- **One headline says what state the answer is in,** the same on the page, its picture, the page for the boss, the report and the command line: runs missing, a wind nobody has yet, one wind each, may be luck, chosen. No ★ until the best is final.
- **Neighbours within the limit** is a column of the ranking, to sort by (*Every column*). It replaces *neighbours hold (%)* and *tolerance (steps)*, which could disagree.
- **Behind *More*, Design choices and *Decide, in full* say what the headline says:** each combination where it was measured, and no recommendation of their own.
- **A column set to *not used* is said everywhere:** the whole decision, the design choices and the report say it was not taken into account and at what each was measured, and speak of no worst case over it.
- **With *Only this* on a table, the picture draws only its rows,** as the headline counts.
- **Your own conclusion heads the page for the boss and the report** also when no combination was chosen: nothing beside it says that there is none. The limits are always on the page, and which rounds or tables are not counted.
- **The decision across a column says *not known* where combinations were not run in every case,** and offers no compromise over what nobody measured. A number (2, 3) is the same combination as in Results, values have the same digits, and *Compromise* is one choice on the whole page.
- ***What if…?* tells no price between two winds** when wind is not used: it says where each was measured. A table can be asked as an input is: the best of that one.
- **Choices are set beside each other only where they were measured alike.** *Decide* by a table or by any input, the design choices, the trade-off and the report give the best at each wind when no combination ran at all of them,
  never one best of a calm wind over a strong one; the front of two goals is drawn for each wind. With several goals, all of them rank the choices by all the goals together, as the headline does.
- **Ranked by several goals, every place shows each goal's number** and stars the same combination: each table at each wind, *Details*, the design choices, *Decide*, the trade-off, the page for the boss, the report and *What if…?*. *Balanced* (◆) is
  marked only where the weights favour one goal, by its name. What a choice costs is not told between two winds nobody took into account, on any screen.
- **A combination with a run that did not come back is not known** - not one that breaks a limit: in *Broken conditions*, the map (a "?"), *Decide*, the design choices and the report.
- **Results plans the next round from the study as you have it,** saved or not: the runs it names are those Run sends. With design choices, how many were tried is said of all there are to run.
- **A study with design choices of different inputs** (PID: a gain, LQR: a q) runs what you tick, completes what is missing and says how many are left, by the same rule everywhere; the page for the boss and the report know the neighbours that ran.
- **Going on after a stop sends what the button says:** runs that never started, not again those that had failed.
- **The parameters file is proper JSON** for any value and any column name, words, quotes and Hebrew included.
- **"N of M runs" means one thing everywhere:** a run is one combination in one scenario, and sent again it is the same run - in Results, Run, Columns, the page for the boss, the report and the command line. A combination whose program failed or wrote nothing was tried; *not run yet* is only what never ran.
- **Each reason stands with how many runs it is true of:** "3 exited with an error (e.g. "..."; the numbers differ), 1 wrote a file that could not be read, 1 ended and wrote no result file" - on Run, in Results and on the page for the boss.
- **A study of several tables:** a screen of one table counts, lists and re-runs that table alone and says which; the page for the boss names the others with their best.
- **Nothing is left to run** is said only when Columns says so too; when near the best has nothing new, the values typed that never ran are offered. An error of a round is gone when some of it came back, and *Go on with the missing* asks for no goal.
- **Five first failures alike pause the round** also when their messages differ in their numbers, and the notice says so.
- **A notice of a round that ended says how many of its runs came back,** and nothing when none did.
- **A combination of a design choice can be chosen, and asked about at another wind,** with an input that choice has not.
- **A column may have any name** - `miss distance [m]`, `miss #2`, a name in Hebrew: a limit, the goal, *What if…?*, *Decide* and the report read it as it is, also after a rename in Columns. Written by hand in a formula it is `col("miss distance [m]")`.
- **The full report is about its own study,** also when another was reported before and nobody wrote in it.
- **With no limit set, nothing "meets the limits".** *Decide*, the design choices and the report leave those counts out. A column with too many values to compare is said in your language, with what to do.
- **Titles say what the picture shows:** "fuel by Kp", not "when only Kp changes", and a table is called *table* and by its name on every screen. Several tables together are named by their names. The journal names roles in your language, and a list ranked by several goals shows the score it is ranked by.
- **A report whose conclusion you wrote no longer ends by asking for one.** Run says a round is written and not sent, instead of *nothing is left to run*.
- **A round that was only written (`study-next`) is called that,** not *still running*, and the best keeps its star.
- **Design choices count what meets the limits as Results do,** name only the inputs a choice has, and the picture goes along one of them.
- **Leaving a value out stays when you go to another study and back.** Two limits on one output are said once, the tighter; the report says which column is an assumption.

**Sweeps: tables, rounds and tomorrow**

- **+ Table adds older results in the middle of a study:** joined to your rounds or only compared. Columns, units and the runs both have are checked first.
- **Several tables or a folder of them open together,** each with its own best; a combination measured at one condition only is judged there.
- **Each round and table has a tick** that says whether it counts; from seven rounds one field (`1-5, 9`). *Details* names everything left out. Runs of a round that is not counted are not offered as new: they are listed unticked, with *Count it* beside them (`study-next` / `study-loop`: `--again` sends them).
- **Save ▾** has the study, a template, and files for others. *From a template…* takes the columns, the goal or how it runs, and says first what changes. Columns and goal can go to Excel and back.
- **The first screen lists the studies opened lately.** Opening an example or another study puts yours aside whole: *Back to my study*, also after the app was closed.
- **A study with rounds opens with its table,** also after a restart. Tables opened beside it have a tab of their own, with nothing of the study in it.

**Sweeps: from the command line and by an AI agent**

- **Everything the screens do is a command:** `study-new` from a line that works, `study-set`, `study-preview`, `study-try`, `study-rounds`, `study-add-table`, `study-choose`, `study-record`, `study-setup`, `study-report`, `study-stop`, `study-help`. `study-next --left` runs what is left, `--around best` looks closer.
- **Every answer says what it was computed on and what it means** (`conclusion`): the sentences the page shows. `open` takes a study to Sweeps, and `view` says which one is open.

**Elsewhere**

- **Saving asks before it replaces a file** (sessions, reports, exports, studies): *Replace*, or type another name. A new study is offered a name no file there has, and a study with rounds that is replaced all the same is kept beside it as `name (before)`, with its results.
- **The file dialog has a tick box for each file** where several can be opened together.
- **In Hebrew, the numbers of a colour scale stand beside the right colours** (Sweeps, the tracks' key, the 3D error scale, heat maps in reports).

### Changed

- **Fewer controls on the first screens.** A control stands there when it works on the data you have open, or is needed in the first minute; what is on stays in sight; nothing was removed. **Refresh**, **Clear** and **Live** are in *File ▾* (Refresh comes back to the top row, with the file's name, when a file changes on the disk; Live while it runs). At the side, the tools that need a file come with one, and *Messages* with a file that has messages (also on the start page). *Runs matrix* and *Cases* come with a second recording, *Step response* and *State lane* for a signal that calls for them, *Instruments* for a file with an attitude or a speed. *Find similar* is in *Analyse the span* ▸; 1/ΔT and Δ/ΔT are under *Frequency and slope between the cursors*. Every one of them is found in Ctrl+K by its name.

### Fixed

- **A recording with an empty position cell opens.** One empty latitude or longitude in a recording with waypoints was enough for the app to stop answering and fill the computer's memory; the path is judged where the position is known.
- **Another program's `site.json` beside a recording** no longer keeps the recordings near it from opening.
- **A first line of names stays the names:** also when a name or a text in quotes holds a comma, and when the first rows are nearly empty.
- **What stands out is said anew** when a site, model or checks file is set beside the recording, when you choose another kind of vehicle, and when a limit changes.
- **A signal made in an older version from several signals keeps its numbers** where one of them has a time without samples. One made now has no value there.
- **Ctrl+Z after *Align*** takes the file back together with its lines; closing a file and Undo brings back the unit conversions of the signals made from it.
- **A report takes in every part of a recording that was split into parts;** with two parts of one file it read only the first.
- **The map keeps its borders over a satellite picture**, keeps its ground during a long flight, and the still map of a computer with no 3D follows every choice. A session opens with its own map switches, and a template keeps *Clean picture*, the names and the rings.
- **Several plots in a small window** keep room for their lines: the names move beside them, where they took the whole height.
- **A folder of ten flights of two vehicles says what it counts:** *2 kinds of recordings*; "2 recordings" stood over ten.
- **The app closed in the moment a round ended:** its last results are read when the study is opened again. They stood on the disk and in no table.
- **A study with many rounds goes on faster:** the tables of its earlier rounds are not read again at every step.
- The origin written above a table (`# origin 47.3921 N 9.6512 E 412`) is read with its height also without the *m*.
- **Nothing is drawn, or read, where nothing was measured.** A receiver without a fix for 32 s was drawn as a straight line across the gap on the report's page, and on the screen beside a faster signal, and a click there read a value nobody measured. A gap is now a gap in every plot, on the map and in the 3D view (no track, no vehicle and no error surface there) and between two signals set against each other; the cursor says *—*. The check says it once, *"gnss.alt: no samples for 32.2 s"*, not also *"1 sample is not a number"*. A sample alone inside a gap is a dot, in every view. What is slow, irregular, sent in bursts or only when it changes has no gaps for it. A script that reads `check --auto` still finds it as `auto: nonFinite` (`--json` adds `"code": "noSamples"`), and the height profile stops there too.
- **The automatic report is short:** the first page, the map and the plot of each finding. The time line, the loops, the statistics and the tables of every stage are under *Details* - closed in the page (one press opens them), an appendix in PDF and Word. Nothing is left out, and a report you saved reads as it did.
- **The wheel over a plot of a report goes on down the page** also in a report with a map and a time bar; Ctrl + wheel zooms - also the plot of a finding, which stayed at its own stretch.
- *Next* goes through every step once - the largest finding's first, then the others in order - and ends at the report.
- A dashed command keeps its dashes where it is steep (it looked like missing samples); the zero of a right axis stands at the zero of the left one; while a cursor is on, a plot under the pointer says which time the values beside the names are of; a command and its response have the same colours in every plot of a report.
- Two runs, each whole by itself or told apart by a number alone, are not offered as parts of one recording. On a new tab, *Found in* speaks of the recording the strip over it is of.
- **What stands out is said in one voice.** A signal the headline accuses is described by the same sentence in the report's tables, under its plots, in Checks and on its step's tab (✖) - no longer "limited, behind its command's steps for a moment, delay 0.33 s"; it is not listed again as "no fault", and the app's other checks of it are details of that finding, not more findings.
- A report of several recordings names every departure of each in time order, and its title follows when all the open recordings are taken in.
- A report no longer says "the landing" of a recording that ends in the air, draws a usual-level line nothing crosses, or shows a late receiver alone: it is drawn beside what it is late against.
- **Adding a signal on the right axis while the cursor is on** no longer replaces the plot by *"This plot could not be drawn"*.
- **How far a navigation was off is said with its sense and its moment:** *"stayed within 0.36 m of Physics horizontally, the farthest at 7.56 s"* - the same number and the same time on the screen and in the report, and the table's 3D error is called 3D. A navigation that is not in doubt *stayed within*; only one that left its reference *was off by up to*. Measured from a GNSS receiver, the part that is the receiver's own is said: *"up to 41 m from GNSS horizontally (about ±3 m of it is GNSS itself)"*.
- **How fast an actuator moved is of its own samples** (*Fastest, sample to sample*), as its line shows it; it read a small part of the true rate for an actuator that mostly rests.
- **How far a response was from its command is what the cursor reads there:** the largest difference of all the samples of that stretch, at its own moment. A response that keeps a distance says the distance: *"stood about 5.76 above its command, from 110.0 s to the end"*.
- **The height of the ground under the mouse is the elevation data's.** While the map was still loading, or from far, it could say *-2.65 km* by a coast.
- **Several navigation solutions with no true path: one number, and against what.** *"INS2 left the other solutions, up to 41.4 m from the middle of them, over 2.05 m for 28 s; the others stayed within 1.46 m of each other throughout"* - the line, the film, the report and the navigation's screen say the same, and the screen's first plot is that solution's distance (it drew the first solution's own check).
- **A Hebrew report is all in Hebrew,** and in Hebrew text a file's name, a name in Latin letters and a number with its unit each read in their own direction, with Hebrew units (*41.4 מ׳*). The files' list, the film's arrows and the report map's time follow the page's direction as they should: lists from the right, time always from left to right.
- **The predicted fall of a recording that ends in the air is drawn only when you ask** (the map's *Tools*, or Ctrl+K). A session saved with it still shows it.
- **A Hebrew report in PDF and Word reads as on the screen:** a file's name ends with its extension, a minus stands before its number, Word's paragraphs start at the right and its tables' first column is the right one.
- With several navigation solutions each is checked against its own velocity and IMU, not only the first.
- A button's menu opens under the button, not over it. With two cursors a short plot's legend moves beside the curve instead of covering it, and a predicted fall is no longer ticked by itself in *Compare objects*. With several files open the signal list stands on the file on the screen.
- **One loop, one set of numbers.** A step's count, overshoot and settling time are worked out in one place: Checks, the stage's page, the report and the command line say the same (they said 3 steps and 30, 2.6 % and 9.11 %).
- **Checks no longer says "follows" of the seconds the headline accuses** - *"follows its command, except from 64.0 to 67.5 s"* - nor calls a loop that was told to swing an oscillation.
- **Events lists a command's step where the plot shows it**, not up to half a second before.
- **Lines of two files on one plot are drawn whole.** They came out in dashes and dots that looked like lost samples.
- **The report says only what the recording has:** nothing of aims, modes or jumps where there were none; the command's own step is not "the largest error".
- **Closing a file takes with it what was made of it** - its derived signals and the tabs the app opened for it; Undo brings all of it back. The menu says *Close this file*.
- The map shows the receiver when it is the one that is wrong. The *Found in* box speaks of the recording on the screen. In a report's page the wheel scrolls; Ctrl+wheel zooms a plot.
- **Going to a finding shows it whole:** the time axis no longer runs past the recording, and a height zoomed for another place does not stay.
- The numbered mark on the map stands on the track where the heights are above the starting place; it stood far from it.
- A flight whose tick was taken off in the report's list stays off.
- **A name does not keep the unit it had.** `fuel_flow_lb_per_h` shown in kg/h reads `fuel_flow [kg/h]` in the list, the legend and the report (its name in the file, and in your formulas, stays). When a signal is converted, the signals made from it are named: they are computed from the new unit from then on.
- The cursor shows nothing for a signal after its file has ended (it held the last value).
- Different signals of several files in one plot keep their own colours, solid. They used to turn into the files' colours, some of them dotted, which looked like missing data; colours by recording come by themselves for one signal compared between recordings, and by hand in any plot of several (its ⋯ menu ▸ View ▸ *Colour by recording*). A new signal does not take a colour that looks like one already in the plot.
- A message over the plots does not take a click meant for the plot under it, and *Made ...* says in which plot the new signal is. A message that waits for an answer is not folded.
- Opening several files that share no signal no longer says *Nothing to open*. The time beside a file says what it is: *saved 06:17*.
- **The map's hint says what a drag does now:** on the object from above, a drag moves the map; Ctrl+drag tilts it - there was no way down from there.
- **The distance to a waypoint or a target says what it is:** *90 m straight to wp* - guidance's own distance may be along its path.
- **A servo whose command sits at its limit is never marked sound**, also when its measured position is noisy; *once* and *2 times*, not *1×*.
- **A plot named *achieved* always shows the achieved acceleration** beside its command (the accelerometer), or is not made.
- ***Truth vs navigation: errors* leaves the tab you are in as it is;** what else was found in a file is said as *6 more*, not a bare number.
- **ƒ beside a signal's field says it changes the signal itself, everywhere,** and warns when the change would make it one fixed value.
- **Undo brings back a made signal you deleted** - in the list, on its plots and with what was made from it - and Redo deletes it again; a rename is undone too. It gave back only the name over an empty plot. An edited signal keeps its place in the list.
- **A template brings back the same numbers.** It kept the formulas of the signals you made, not the unit conversions and time shifts they were made from: opened again, a power in kW was computed from rad/s, ten times too small, and nothing said so. It keeps them now and makes the same changes when it opens (the shifts for the same recordings); where it cannot - the signal is in another unit here, the next run's files are not lined up - it says which signals, and why, and does not make a number that would be wrong. A template of an older version says what it does not know. Before saving it says how many of your tabs it takes, with *Add the others*; an empty cell of the grid is no longer listed as *Left out*. On the command line, limits saved on a converted signal are judged in its unit.
- *Add a note at the cursor* put the note on the whole time between two cursors and could leave its words off the picture. It is at one moment now; a note on the time between the cursors is *Note on this span* (Shift+N). A note's words are always drawn, on two or three lines.
- After a unit conversion the axis said the old unit; the list of conversions starts from the unit the file gives in a row of its own (*F*); *Apply* stays where it was.
- *What changed?* used two old cursors without a word and called a slow drift the likeliest to matter. The question says its stretch, offers the finding on the screen when there are no two cursors, and a drift that only goes on is not a change.
- The first-run tour no longer opens by itself, over a file's first answer or the Open dialog; the empty start and Help offer it.
- A line's name in the plot's label keeps its room beside values and statistics; a drag that is clearly slanted zooms a box, not the values alone.
- **A mode with no command is no error and no lost data.** What the vehicle did in MANUAL was measured against a command nobody gave ("overshoot 188 %", an RMS error twice too large), and a guidance command that is off in MANUAL was reported as samples that are not numbers. A lost GPS is still said.
- **One number for one thing in a report:** the navigation's error, a loop's error, its overshoot and the distances are the same wherever they are said.
- **A recording with a clock's time shows the time of day in reports** - on the axes, in the text, in every table - instead of 1793698289.5.
- **A slow swing's own peak is not called a limit,** noise above a small step is not an overshoot, and a vibration's own peaks are not jumps.
- **Reports:** an unfilled prompt or an author's hint is not printed, in the preview neither; *Open* or *Show in folder* after saving a PDF or Word file; the product's line at the end can be left out (Settings ▸ Reports).
- **A small angle in degrees is drawn as it is:** a pitch or roll that stays within ±6° but passes 3.1° was turned as if it were in radians on the 3D map, in the report and in the exports for Tacview and Google Earth.
- **A small flight high over the ground is whole in the report's picture** - its track was cut at the edge of the page.
- **A vehicle on the 3D map is lit the same at any hour:** on a computer without graphics acceleration it was lit by the sun of the computer's own clock, and every model was black in the evening. A recording made at night is lit by a morning sun too.
- **A truth named `model` or `reference`** is judged as any other: `model.*` was read as the model's data, and `reference.p` as a command to `ctrl.p`.
- *The vehicle flew on ...* is said only of a log that publishes its own position (ArduPilot's POS), never of one solution among several; a recording that ends in the air is said to once.
- The mission over several recordings said "A collision in 0 of 24 recordings" when none of them could be checked. Only recordings whose distance was measured are counted, those that were not are said with the reason, and no share is written when there is none.
- **A report stays about the recordings it was written about.** Opening more files no longer changes what it says; the screen names the other open recordings and takes them in at a press.
- **Compare, *Align*:** plots that already drew the two runs lined up (*Where they parted*) are no longer shifted a second time; one Undo takes back both.
- **Automatic check:** two signals paired by their names that have nothing in common are asked about ("an open loop, or not a pair?") instead of being called a loop with an error; a command nobody gives in a mode (MANUAL) is no longer reported as lost samples.
- **Sweeps: a sentence under ★ could be about another combination** ("over the limit if payload is 120" when ★ holds there). What is said of a combination is its own, by the server.
- **Sweeps: a recording and a round asked at the same moment** no longer say that another program runs the study, and the study stays held until the last of them has ended.
- **Sweeps: a column keeps its file, values and limits when what it is changes.** Changing an input from *must hold in all* to an assumption dropped the file its value is written in, and the command sent the bare name.
- **Sweeps: after choosing, Results speak of the chosen combination by its own numbers**, what would change the decision included; "holds" means the same on every screen: where it was measured. One small table shows who holds at which value of an assumption, or how each ready table does at each scenario; tables with different numbers of combinations are said. ★ is always the best and ✓ the chosen one, on every screen and on the page for the boss, which prints as one page. `study-loop` says why a round was refused before it began (it crashed).
- **Sweeps: *Look closer around ★* runs only around the best** (when every typed value beside it had run, it went on to others in silence): each input half way to what was run beside it, also at values you did not type; untick an input that cannot take them. After going on without runs that failed, the best says how many runs it stands on; a run whose file is awaited is not shown as "no results"; *Try one* says when it ran. *Near the best* says which combinations it goes around, and goes on around a value you agreed to in *Look closer*.
- **No result file is ever deleted or written over.** *Run the written files* runs the round that was written, never another. Emptying a results folder, running a run again and *Start over* move the files that were there into `old_<date>`, beside the folder.
- **An example opened again keeps the rounds you ran in it:** it opens in a copy beside them, with the way back to them.
- **Naming an input after typing its values keeps the values.**
- **A table as you keep it in Excel is read as you mean it.** "71,959", "1 234" and "6,40" are numbers; a date is a date, not a recording; the column that numbers the rows stays that when one row was copied twice; a load or a temperature that every combination was tested at is a condition, not a choice. A result that is words says why it can have no limit.
- **What was noticed in the table stays said**, on Results and in the report: a cell that is no number and a row that is there twice, by the row you see in Excel.
- **A combination is named with its table everywhere** several tables are looked at: in *Choose*, *What if*, the journal, the report and the page for the boss.
- **What you export is what you ticked,** found by its values: when the table changed meanwhile the file still has those combinations, or nothing is written and it says which is gone. A value fixed by hand (*Table tools*) and a run left out follow their run too; in a study of before, which knows only their row numbers, Results and the report say so.
- **A value keeps its whole part:** 28583, never 28580 or 2.858e+04, the same on screen and in the report.
- **The page for the boss never loses a column in print**, and the report has no part about a column that is not used any more. A round that was unticked is told among the steps.
- **A combination that lacks one of its cases is not known there**, in *Decide* and in the report too: never "the best at 60°" for want of the load it was not run at - and Results names it, with the case it lacks. A cell that is no number breaks no limit in *Why … are not within the limits*.
- **A calmer *More*.** In Results, Run and Columns, *More* has only what people used; the rest is one press further, under *All tools…*, its last line: the journal, principal components, the self-organising map, the map with suggested combinations, Monte Carlo while it is not used, the table tools. Nothing was removed, Ctrl+K finds each by its name, and what cannot apply (the rounds before there are any, the goals compared with one goal) is not shown.
- **A round that was only written is said to be that**, whatever ran after it: in Rounds so far, the Journal, Results and the count of runs not run yet.
- **A stopped round says which runs never started.** They are not failures: no red mark, no "failed", and *Run the 27 that are missing* sends them.
- **Run says "Starting the runs…"** until the new round is there, not the round before it; the message that a round came back names the right round, and only when results came.
- **Rounds so far** names the round of the very combination it stars when several give the same, and its column says *best up to then*.
- **Goals on names with a space or a unit** ("miss [m]") in studies of before are read, and shown by their name.
- **A combination that came back in some scenarios only** is listed after the ranked ones in Results, with which came back and why it has no rank.
- A weighted score is called a score on the rounds; small changes are written without powers of ten.
- **Design choices: *Look closer around ★* runs.** An input that the other choice has is empty in the round, never NaN; a study stopped by it opens and goes on. A round that could not be started says why, not "the app was closed".
- **The first preview of a report with a map comes sooner** where the detailed offline map covers it (the ballistics lecture's map tiles take a bit over half the computing they took); the map is the same, pixel for pixel.

**Sweeps: the runs**

- Results are read from the folder your command really writes to, also when it adds to `{{results_dir}}`; the app says that the round is in it already.
- Every run that was sent is in the table, the failed ones with their reason. A result with slightly different inputs (90 as 90.3) is counted under its run's number; when most rows do not match, none is counted and an example is shown. Files of an earlier round are not read as the new one's.
- Two studies of one program no longer mix. A study copied with its program runs its own copy, and one made from a template finds its program.
- Undo while Results is open no longer breaks the screen: the picture stays the one of the answer it was made from until the new answer is there.
- With two goals or more there is one best at each scenario value: the side card, *Each {column} by itself* and the headline after pressing a value give the same combination, with the value of each goal. The trade-off chart marks it ★; the balanced choice is a diamond with its name.
- *The goals, compared* and *All together* no longer name one best where each combination was measured at one scenario value: they give the best of each.
- The journal lists the rounds that ran. A chart in the order of the runs speaks of a line only where it draws one, and *Broken conditions* draws 18 of 45 as 18 of 45.
- A second goal that is taken back is gone from Results too. The best of one goal is again the best of that goal.
- A round started with *Run the written files*, and one gone on with after *Stop*, is followed to its end like any other: its best is in *Rounds so far*, and Results shows its runs without *Read the table again*. *Stop* pressed right after *Run* stops the new round.
- Run says when a round was written and not sent, and values that were only written no longer count as run. "Found in round" is of the combination in the headline.
- The first few beside the picture are only those that meet the limits. Counts are whole numbers everywhere (12,832, not 12830).
- The journal tells limits and goals changed in *Columns and goal*, and the choice with its reason. *Details* says what changed in the goal: "limit added: settling_time <= 0.4".
- Columns shows no product of values that is not the number of runs. The contour chart says why it is empty. The report's words are listed by their text.
- An open combination no longer covers *Choose one*, *Export* and *More*, and Esc closes it. *Tick it* says where the ticked ones wait.
- *The systems together* has one ★, says limits, smallest and largest as every other screen, and a study of one table opens on its own Results.
- Charts, tables and comparisons name columns and tables as the Data screen does, in Hebrew too. With several goals saved, *The trade-off between the goals* stays under *More*.
- An input with no values, or with words, is said; it was sent as 0. Values typed as a list no longer leave round 1 with nothing to run.
- *Near the best* stays in the range you typed, goes to finer steps between its values, and never fills in a typed list. No round has the same run twice.
- A round in which every run fails no longer breaks the study, and new columns are sent after it. A round is not sent while the study has an error.
- *Start over* keeps what was typed since the last save.
- With a program folder set, "Unexpected error: list index out of range" under the command (new in 1.62.0) is gone.
- The Sweeps report gives one verdict, the same as Results. *The best N* said "mean" over the worst case; its columns say what they hold ("miss at worst").
- A Python script run by the app keeps the reason given to `sys.exit("…")`, and `sys.exit()` counts as success.

**Sweeps: the answer**

- **One best everywhere:** Run, Data, Results, the report and the command line. The newest result of a combination counts, a crash never replaces a result, and a combination with a missing or empty result does not meet the limits. **The best shown for an older study may change.**
- The table of all rounds follows your columns: their order and names of now, each once, with the value you gave for the rounds before.
- Changing what a column is keeps its file, values and limits.
- Tables whose combinations ran in only some scenarios no longer say that none is good; they are judged where they were measured.
- What each column is, is guessed from its name and its data together, with the reason.
- *Remove duplicate rows* did nothing while the source column was added.
- When the program changed between rounds the app says so, and offers not to count the earlier ones.
- The report sent to others no longer names folders of your PC.

**Sweeps: the study**

- A study changed by the command line or an agent while it is open in the app keeps both sides' changes, and one program runs it at a time.
- Undo never takes a round away, and what you type while a round runs stays. A new study no longer shows the progress of the one before.

**The automatic report**

- It says when it could not judge a table, and what to do; it said all was well.
- It no longer says that inputs act together, or to try beyond the range, when it is only noise.

### Changed

- **"Meets the limit"** takes the place of "holds" in Sweeps, on the screens and in the reports.
- **The steps are Columns and goal, Run, Data and Results** (Alt+1 to Alt+4). Tables have no Run until *File ▾ ▸ Run more from the app…*. What is rarely needed is under *More*.
- **The guides for Sweeps are rewritten**, in English and Hebrew, as *How do I…?* questions; *Help ▸ How do I…?* and Ctrl+K answer the same ones, also from inside Sweeps.
- **Command line:** `study-next` proposes the round as the study says, not always near the best. `study-loop` asks before it runs your programs: scripts need `--yes`. `study-loop --json` and `study-submit --json` print JSON only. `study-set --set` refuses unknown fields and wrong values and leaves the file as it was. `sweep` compares several tables, an unknown `--role` is an error, and it exits 0 when combinations meet the limits where they were measured.

## 1.62.0 – 2026-12-23

**Highlights:** Sweeps in **four steps** - the goal is set where the columns are, with **weights** that drive the next runs; *Next runs* opens on **Run settings** with a *Folders* block, ready commands and one main button; **changing the goal or the columns in the middle of a study** is supported and said. **The keyboard**: Space fits the view (as in MATLAB's SDI), the cursor is C, and every shortcut works on a Hebrew layout. **Reports** open with the findings, and the ready reports are four. A first file reads plainly - what the app notices is *findings*, one count, one click to the place. **Large files** take about their own size in memory. A calmer look, messages in one place, and the app says what happened and what to do when a file, a run or a save goes wrong.

### Added

- **Sweeps: the goal is set where the columns are - one step, *Columns and goal*.** Each column is a row: its role (one list), its values, *At least*, *At most*, *Optimize* and its *Weight*. The same table before any run and with results open. The steps are now four: Data · Columns and goal · Results · Next runs. A study saved on the old Goal step opens on Columns and goal.
- **Sweeps: the weights drive the next runs.** Several outputs to optimize, each with a weight, are one score per run - each output counted from its best to its worst value. *Near the best*, the genetic search, the stop conditions and the best set all go by it, and Results ranks a study's table by the same score. The scales are measured once and kept, so rounds stay comparable; *Measure the scales again* re-measures them.
- **Sweeps, Columns and goal ▸ *Load / save*: the file and the template keep the goal too** - `at_least`, `at_most`, `optimize`, `weight` beside each column (and lines for other conditions, an expression, how a set is judged). A file without them leaves the goal as it is. Example: `examples/run_envelope/columns.csv`.
- **Reports of recordings read more plainly.** With no pass/fail criteria, the opening says so in one line with the observation count, and the empty Results, Coverage and "What changed between the runs" sections are gone. Tracking counts the pairs it lists and explains "not settled (n)". A limit that was left gives its times like the rest of the report and the worst value with its unit. With two files, each judged window names its file. Repeated spikes of one signal are one moment. Hebrew: the suggested profile's observations are counted as such, Hebrew units, singular counts.
- **Sweeps: a *Report* button on the best set** (Results and Next runs) puts the study into the report document. With its table open, the study's report has the table's verdict, margins and figures too.
- **Sweeps: one score everywhere.** A weighted goal shows the same number - *score (1 = best)* - in Results, on the best-set card, in the Rounds table and in the report (it showed 0.83 in one place and 0.17 in another).
- **The front door is calmer and generic.** Examples come first (a test bench before the flight log), with Sweeps as one line under them and "Name your signals" under one name everywhere. Help has ten rows with one Updates entry. Ctrl+K switches to Recordings or Sweeps by name, hides file commands until a file is open, and stops listing near-miss rows. Settings has a Sweeps group, and a section chip lands on its section. The in-app guide no longer shows a picture as text. Hebrew says "מעטפות ריצה" throughout.
- **Messages: one place for the frame, one count, one click.** The message's frame (header, length, type, checksum, footer) is set in one place, step 2; step 3 is the fields. *Make the recording* makes every direction in one click and keeps the stream open at step 4. One stream has one count everywhere - *1,830 found: 1,827 good, 2 bad checksum, 1 broken*. A structure that finds nothing says what to do. Step 1 is one line when the answer is certain. *Add a stream* no longer offers decoded fields. Hebrew: hex and names read left-to-right, singular forms. `[[messages]]` writes the names you gave the types, the packet table once per framing, real plurals; the first-40 list is gone.
- **Sweeps ▸ Next runs: *Run settings* is first, and one main button.** Closed, *Run settings* shows the real command of run 1, where it starts and where the round writes; it no longer closes when you leave the command field. A *Folders* block shows the study file, the program folder (Browse…), where results go (next to the study / in the program folder / other) with the resolved path, and *Empty before a round* with exactly what would be deleted. Above the command: *Start from* (ready commands built from your columns), *Insert* (placeholders in plain words, at the caret), *My commands* (save and reuse). One main button, *Run round N*, with *Run until a stop condition*; the rest is under *Which runs* and *Other ways to run*.
- **Live and maps.** The offline map now really sends nothing - finer ground heights are downloaded only while an online background is chosen, and the picker says so. *File ▾ → Live links and settings…* is one form for every link (bytes, NMEA, MAVLink, a structure file); a running link shows as a pill beside Live with its recording's file, *Show in folder* and *Copy the path*. Live mode no longer stops by itself while a link is connected, and a recording is checked for data quality when the link stops. A link listens on this PC by default (type 0.0.0.0 for other computers). The map background picker shows every background in a small plot; the height profile is a strip under the map; Instruments reads properly in the light theme and its empty state says what to do.
- **Reports: findings first, and fewer ready reports.** The automatic report reads findings first: the verdict, what stands out (now also the chain's elements that are off, and for two files what changed), then only sections with something to say; the method, hashes, Reproduce and Reviewed by are at the end. Three files or more give one several-runs report with nothing per file. Fixed: an empty Navigation heading for two files, a tx/rx byte file reported "in doubt". Ready reports are four (Automatic, Comparison for two files, Flight end to end, Sweeps; Lab sheet with a checks file). On the Report screen an unwritten report offers "Make the automatic report of <file>"; the library lists one entry per part and names absent categories in one line; your tabs, plots and values come first; one Save control adds Markdown; the report's language sits beside it; template actions are in ⚙. Every older part and report still opens.
- **Recordings, calmer.** A cursor's time reads the same everywhere; the Compare and Create panels fit their width; the view that fits your files is offered once, in the empty plot; *Found in this file* folds to one line; Export recording always lists *Between the cursors*; *Replace the input files…* is in File ▾; the Templates button left the top bar (saving a template stays in a tab's right-click, the Data panel and Ctrl+K).
- **Sweeps, polish from a first-user walk.** A message such as *Round 3 came back* no longer covers a step's Back / Next buttons and goes away by itself. An example's checklist folds to one line when its steps are done, and its commands and paths read correctly in Hebrew. The columns' table fits a laptop screen: *Weight* and *File* are no longer cut. The steps at the top no longer shift between steps. *Decide*, for a goal of several outputs with weights, says what the goal is and leads to its ranking instead of a dead end. One word per thing: *set*, *envelope*, *Run* (no more *Send runs*, *Next round*, *the space*, *points*). The question before a round empties a folder uses the words of *Run settings ▸ Folders*. A study's report is titled by the study, and its tables' headers no longer break inside a word.
- **Sweeps Results gives the plot the room on a small screen.** What a line means is a "?" in the toolbar, the zoom buttons and one *Export ▾* are in the same row, and on a short window the example's checklist starts folded there. Undo / Redo are the top bar's only (Ctrl+Z / Ctrl+Y). Text in Sweeps follows the app's sizes, with nothing under 11 px. Run settings shows the folders from the study's folder on, the whole path on hover.
- **Sweeps: changing the goal or the columns in the middle of a study is supported, and said.** Above the round's button *Next runs* tells what the change does to the earlier rounds: the goal changed after round N (earlier rounds are kept and ranked again), a stop target typed for another goal, an input added (*Earlier runs were made with Kf =*), an input removed (keep the runs of one value), an input your command does not send, an output some rounds have no value for. A table's empty columns are said once when it opens, with *Hide them*.
- **A first file is easier to read.** What the app notices in your data by itself is now called *findings* everywhere - the note when a file opens, the "!" marks, the pill above the plots, the Checks button's count and the Checks panel all say the same number and open the same place. One hole in the rows is one finding (not one per column), a frozen-sensor flag is no longer raised by the hole itself, and a short spike on a signal that moves is found. A click on a finding - or on a signal's "!" - goes to it: the plots zoom there and the signal is plotted if it was not; two cursors you placed stay where they are. A new empty plot is where the next signal goes. The × of a line in a plot that is not the active one removes it at once. *Save as template… (the same view on other files)* is in File ▾, and saving a session says what a session is and offers the template. A template now keeps the signals you made (a difference, a filter) and makes them again from the other file's signals - or names the ones it could not. In Create, the list is *Made from* with an example in every option; a filter of a right-axis line goes on the right axis. In Compare: *Reference run* instead of *Golden run*, and *Start them together* for files that share no time. In the report, the evidence plot's axis carries the signal's own unit and "How to reproduce" lists only the parameters an operation uses.
- **A calmer, more even look.** Buttons, fields and lists now come in two heights, and every drop-down list looks like the signal picker. Menus and folding parts use one arrow that points the right way in Hebrew too. Messages appear in one place - the corner above the timeline - never over the middle of a plot; an error is always shown whole, and a new offer about the plots replaces the previous one. Plots side by side start their curves at the same height, the value axis no longer shows a number beside the state band, and the Inspector's statistics carry their names. The tab strip fades where a tab is cut. Settings reads as a name, its explanation and its control, with its search ready when it opens. Dialogs end with their main action at the end, one main button each. In Hebrew, a value with its unit ("85 °C") stays whole inside a sentence.
- **Large files are lighter and faster.** Opening a big Parquet file now takes about the file's own size in memory instead of several times it (a 5-million-row, 20-signal file: about 0.9 GB instead of 2-4 GB), and the automatic checks, the automatic report and the small pictures in the file list no longer copy the data - the same file used to push the app past 5 GB and could get it closed by the system. The small pictures and the report's look at the open files are worked out once per file. One zoom on linked plots asks the server once instead of once per plot. After reloading the window, the app shows "Restoring your last workspace…" until the work is back, and never replaces what you did meanwhile. The screens you are not on (Sweeps, Report, Investigate, Messages) load a few seconds after start instead of all at once.
- **The words match the screen.** Help, *How do I…?* and the guides name controls as they are now: *Help ▸ What can it do? · How do I…? · What's new*, *Help ▸ Updates*, *Link time* / *Link values*, *Columns and goal*, *Run round 1*, the Report's *Save as HTML* and *PDF, Word… ▾*. Hebrew uses one word per thing: ריצה, הריצות הבאות, חלונית הפרטים, סשן, למטב, מטרה, הכרעה, סקריפט עוטף, and מעטפות ריצה for the Sweeps area, including the report's title. Hebrew buttons read as the rest of the app does (הוספת שדה, שמירה בשם…, הצגה בתיקייה). Menu paths use ▸ and lists end in "…". A file that cannot be opened says what to do next. The `[[messages]]` report part writes counts as the Messages panel does (1,830 messages).
- **The keyboard.** Space now fits the view, as in MATLAB's Simulation Data Inspector (time plots, the map, 3D, a Sweeps chart); R still does, and the cursor is **C**. The first Space says so once, and *Settings ▸ Space does* gives Space back to the cursor. Every shortcut works on a Hebrew (or any non-Latin) keyboard layout. New keys: Y / T fit the values or the time axis only, + / − zoom the time axis around the cursor, Ctrl+← → move it, PgDn / PgUp the next plot, L links the time axes, Ctrl+B the Data panel, I the Inspector; in Sweeps 1-4 are the steps, PgDn / PgUp the step's views, Ctrl+Enter its main button. Space presses a button reached with Tab, no key acts on the plots behind a dialog or a menu, and the focus returns to what opened it. The text size (Ctrl+Plus) reaches 200 %. Ctrl+K finds *Automatic report*.
- **Sweeps reports say more to a reader who was not there**: the answer first; several weighted outputs are named with each one's value, share and scale; the space as it was typed, with the scenarios; the command of a run; how many fail a limit and which; failed runs per round. One table is no longer called "the shared answer".
- **Sweeps, Run settings: what is really sent** - under the command, the full command of a real run, and a table of what each `{{...}}` became in it and what it means. It says which inputs the command does not send, and when the program is not there.
- **Sweeps, Run settings: *Try this one run*** - starts one run now and shows how it ended, what the program printed, the files it wrote and the rows read from them; no round and no result changes.
- **Sweeps, Run settings: *Start in the program's own folder*** - for a program in a `bin` folder that reads files beside itself (`launcher.workdir.in_program`).
- **Sweeps, Columns: *Variables from a file*** - for a program that takes `cfg/scen.xml:distance 30`: the file beside each input is sent before its name, and the variable stays `distance` everywhere. The app says when the file is not there or an XML has no such field, and shows the value in it now.
- **Sweeps, Run settings: *Program folder*** - one place for the program's `bin` folder: every run starts there, and relative paths count from there. *Results folder in the command* is sent as a full path or a relative one.
- **Sweeps: results are matched by the run's number.** With `-per {{run_index}}` in the command, a result row that has a `per` column and none of its inputs goes to the right run, whatever the files are called and in whatever order the runs end. The number goes on from round to round, so it never repeats in the whole table.
- **Sweeps: the round's list of runs is saved beside its results** - `stat/round_1/round_1_runs.json`: every run's number, values and full command.
- **Sweeps, Columns: *Same file for all variables*** - one press gives a variable's file to all of them.
- **Sweeps, Columns: *Load / save*** - the definition of the columns alone (roles, values, files, links, conditions, design choices, Monte Carlo) from a CSV you can write in Excel, from another study, or from a template you kept; and saved the same ways. A wrong line is said by its number.
- **Sweeps, Run settings: *Start each run by its number*** - for a program started as `Program.exe -sweep 7`: before each round the app writes every run's command to `permutations/permutations.json` in the program's folder, and the program reads its own from there.
- **Two examples: *A program in a bin folder, some values in an XML* and *A program started by its number*** (Sweeps ▸ *Try it with an example*); the same program in C, to build as a real `.exe`: `tools/own_exe/program.c`.

### Changed

- **Sweeps, Run settings ▸ Where the runs write:** a plain folder name gets a sub-folder per round - `stat` becomes `stat/round_{{round}}` - made by the app; the program only writes there. One folder for every round: `{{study_dir}}/stat`. Studies already saved are unchanged.
- **Sweeps, Run settings are shorter:** the command, the program folder, what is really sent and where the results go come first; parallel runs, the time limit, retries and the rest are under *More options*, whose title says what is set.

### Fixed

- **Sweeps, *Try this one run* with runs started by their number, on Windows:** the numbers file is put back exactly as it was (its line ends were doubled).

- **Sweeps: the buttons of a message (*Undo*, *Show in Results*, *Open Next runs*) could not be clicked** after the messages were moved to one place; they work again.

- **When things go wrong.** A sample with no neighbour (a one-row file, one value inside a dropout, values beside infinite ones) is now drawn as a marker, and the plot says how many infinite values it leaves out. CSV rows with more or fewer values than the header are counted and named in the file's note. In Sweeps, one result file that is not a result (junk, cut off, no output value) fails only its own run, with the reason shown in the runs' table; the other runs are collected. A run's time limit now also ends runs started with `{{study_cli}} wrap`, and `study wrap` runs a plain script once instead of twice. A few text cells ("ERR") in a column of numbers no longer turn it into a Scenario: they are read as empty and the table says so. A save that fails says which file, why and what to do; an autosave that fails is said once. Sessions, templates and `.svsweep` files made by a newer version open with one notice; damaged ones say the file and the line. If the app is started again while its page stays open, the page offers to reload the open files.

- **Sweeps, wrong numbers:** a run with an empty value no longer meets a limit, and a set with no value for the goal is no longer ranked above real ones. A CSV whose rows end with a comma is no longer read with every column shifted (values past the last column name are refused, with the line).
- **Sweeps, a study with rounds:** renaming a column keeps the earlier rounds (no "P = null" sets, nothing run again). The round box and the convergence chart no longer mix the bests of different goals. *The goal reaches* no longer stops the loop on another goal's number. `study loop` from the command line keeps a weighted goal's scales as the app does. *Not run yet* counts only the envelope of now. Columns with no header get the same name (*column 5*) in CSV, Excel and Parquet; empty rows are skipped in Excel and Parquet too.

- **Sweeps: a guided example opened while another table is open** now shows its own results (it showed the earlier table's).

- **Sweeps, *Run until a stop condition* with one results folder for every round:** "empty it" now holds for every round. It was applied to the first round only, so a program whose files do not say which run they are had the round before come back as the next round's rows - and the best set disappeared.

- Sweeps: renaming a column in the definition lost its limits, its file and its place in the goal; it is renamed everywhere now (the command's `{{name}}` too). Deleting a column takes its own limits with it.
- Sweeps report: with several outputs to optimize, the first sentence called the best set "the lowest" of the first output when it was not; it names the weighted score and each value. It also said "in its worst combination" whatever the goal's judge was.
- **Sweeps: a results folder outside the study's folder (inside the program's `bin`) no longer stops every round.** An empty one is no question; one this study made, a folder per round, can be emptied; files of someone else are never deleted - you choose to keep them and run, or cancel. `{{program_dir}}` in the results folder is the *Program folder*.
- **Sweeps, *Start over* left the results in `stat/round_1`,** and they could be read as the new round's. They are moved aside with the rounds, to `stat/old_<date>`; nothing is deleted.
- **Sweeps, *Until converged* could read old files of a later round as its own:** it stops before such a round and says so. With one folder for every round, "Empty it" empties once, not before each round.
- **Sweeps: a result file that could not be deleted (open in Excel) was passed over;** the round now says so and does not start.
- **Sweeps, *near the best* had nothing to propose for a program that writes its run's number** (`-per {{run_index}}` and a result column `per`): the number was read as a scenario, so every set seemed to miss runs. It is an identifier now, also in Columns.
- **Sweeps: a results folder that cannot be made is said before the runs start** (it was passed over and every run failed). A missing one is made, as before; the question before a round now names it.

## 1.61.0 – 2026-12-21

**Highlights:** Sweeps runs **Monte Carlo** - every set judged over the same random seeds, with a 95 % interval and an honest "better than the runner-up" or "more samples needed", and more samples only for the leaders; **your own program's command line** - each run's values as `{{azimuth}}`, `{{param_pairs}}`, `{{run_index}}`, no parameters file needed; **Contours (X-Y-Z)** as a chart of its own; **Merge now** on what has come back, a farm's round merged once when it has really ended, and collecting 10 000 result files about 3x faster on a local disk, up to 11x on a slow share; *Stop now* really stops a round of the study's own command line; runs on this PC go **in parallel by default**; results files with empty lines open.

### Fixed

- **Sweeps, *Stop now* really stops a round whose runs are the study's own command line on this PC** (`{{study_cli}} wrap …` run in parallel - since 1.52): the running ones are ended, the rest never start, and the round is *partial* with the runs without a result listed (before, every run already queued ran to its end). After a stopped round, *Run until a stop condition* and `study-loop` first send again the runs that did not run, then go on (before, a Monte Carlo study could end with "Nothing left to propose").
- **Sweeps, a farm that only queues is merged once, when the round has ended** - every result in and fully written, the time limit, the queue check or *Stop now* - not when the submit command returns (before, the merge ran before any result existed). A merge program's queued round also ends when the results named by the run's number (`statistics_{{run_index}}.csv`) or as many result files as runs are in - counting only this round's files, so a results folder every round shares no longer ends a round at once. *Merge now* and the round's own end never run your merge program twice at once: they take turns, and the last one written is the round's final merge. The round's report says why it ended: its runs ended, the results are in, the time limit, the runs left the farm's queue, or *Stop now*.
- **Sweeps, a run that writes several rows keeps every row** (one per Monte Carlo sample, say) - all but one were lost when the rows were matched to runs by a `run_id` column or by the inputs. Two files for one run: the newest wins. A file named by the run's number (`statistics_<run_index>.csv`) places the rows that carry neither a `run_id` nor the run's inputs (the round's report counts them: `rows_by_number`).
- **Results files with empty lines open** - lines of spaces, empty cells, rows of empty cells and a header-only file too, in a round's collection and when a table is opened in Sweeps. An empty cell is a missing value; the screen and the round's report say how many lines were skipped and where.
- **Sweeps, a folder of whole sweep tables opens as runs** (Columns, Next runs), not as recordings (Measures): a long table counts as a recording only when it reads as a time series.
- **Merge by my program:** the hint names the script as `{{study_dir}}/merge.py` (the command runs in the round's folder, where a bare `merge.py` is not found).

### Added

- **Monte Carlo in a study.** Columns ▸ *Monte Carlo*: *Samples per set*, *Seeds*, *Who runs the samples* (*One run per seed* - the command gets `{{seed}}`, `{{mc_index}}`, `{{mc_count}}` - or *My program runs them*, one run per set and scenario writing a row per sample) and *More samples for the leaders*. Every set gets the same seeds (common random numbers), so two sets are compared on the same draws; the seed column is the app's, added by itself. Judging has two levels: Goal ▸ *Over the samples* (the mean, the median, p90 or the worst sample) in each scenario, then across the scenarios as before; a limit must hold in a share of the samples (all for the worst, 90 % for p90, half for the mean or median; `chance` overrides). Results, `study-rank` and the study's report show a 95 % interval for the leading sets and compare the best with the runner-up on the same seeds: "better with 95 % confidence", "cannot tell apart - more samples needed" or "too few samples". A set with fewer samples back than the study asks for in a scenario is incomplete, like a scenario not run - *Run the missing scenarios* proposes exactly the missing seeds; the study's `monte_carlo.chance` reaches Results; round 1 in Next runs says "sets × scenarios × samples = runs". The study file's new optional `monte_carlo` block.
- **More samples for the leaders** (a button in Results; adaptive in *Run until* and `study-loop`; `study-next --samples`): the next seeds go only to the top sets until they are told apart or *Up to samples per set* is reached; a leader that comes up late first gets the seeds the other leaders ran; those rounds do not count towards "converged", and the stop rules count their runs; the ranking says "5 samples per set (the leaders up to 10)". An *Up to* too low for a verdict (10 samples; 20 for p90 and the worst) and more samples with *My program runs them* are said as warnings (`study-set`, `study-show`).
- **Column role *Monte Carlo seed*** in both Columns screens; a column named `seed`, `mc`, `mc_index` or `iteration` is guessed as it when a table is opened.
- **Your own program's command line.** A program that takes its values on the command line needs no parameters file: in Run settings' command, `{{azimuth}}` (any column by its name), `{{run_index}}` (the run's number in the whole study, kept for good - for `-per`), `{{param_pairs}}` (`name value name value …` in the study's column order) and `{{param_count}}`; `launcher.pairs_exclude` leaves columns out, and the Monte Carlo seed is left out by itself. Each value stays one argument (no shell); numbers keep their full precision, a whole number is written `30`, not `30.0`. The command shown before a round and in the logs quotes arguments with spaces, and the confirm dialog says what it noticed in the command (a column named like a built-in placeholder).
- **Example: *Your own program: -o -mc -seed -per -perdata*** (Sweeps ▸ *Try it with an example*; `examples/run_envelope/own_program.py`, `own_format.svstudy.json`) - a stand-in with exactly that command line, run with Monte Carlo: 5 seeds per set, more samples for the two leaders until they are told apart, then the envelope's next part.
- **Contours (X-Y-Z) in Sweeps** - a chart of its own beside Points, added straight from *Add chart ▾*, with the same drawing and *Bands* as Recordings: any three columns (by default the first two parameters and the goal); the other parameters held at the best set (*Others ▾*: another value, or every set) and said above the chart; the best set starred and the conditions' boundary dashed; it goes into the report like other charts.
- **Merge now** - merge what has come back while a round still runs or after *Stop now* (the same button as *Merge again*; `study-merge`): a snapshot that lists the runs without a result and marks the round partial; the round's own merge still runs at its end.
- **Columns of a study run from the app: *Design choice* and *Working assumption*,** as in an opened table (one list of roles for both screens; the study file's new optional `tables[].assume`).
- **Command line:** `study-set --mc / --mc-seeds / --mc-mode / --mc-statistic / --mc-adaptive`, `study-next --samples`, `sweep --mc-statistic`; `study-show` says when a study runs on this PC's default pool. New optional keys `launcher.status.settle_s` (default 1 s) and `launcher.status.done_glob`.

### Changed

- **A study run on this PC goes in parallel by default.** One that does not say how many at once runs every core but one (Run settings ▸ *In parallel* shows the number as its default); `local_workers: 1` still runs one at a time, and a farm is unaffected. A farm is now said in the study file (`submit_returns: "done"`, written by the app and by `study-set --run-on farm`); choosing *This PC* takes the farm's settings out and says so (Undo brings them back); `study-set --run-on pc` does the same and writes `--workers` only when given.
- **Collecting a round is faster** - 10 000 result files with 100 000 rows: 3.90 s -> 1.39 s on a local disk (files named by run id), 3.35 s -> 0.87 s matched by a `run_id` column, and 23.1 s -> 2.0 s with 2 ms latency per file opened (a network share). The files are read in parallel and matched to their runs at once; the study's whole table adds the new round instead of reading every round again.
- **A column named `seed` in a table opened in Sweeps is a Monte Carlo seed, not a scenario** - it is judged over its samples (averaged, by default) instead of by its worst seed. A study saved before (no `monte_carlo` block, no column given the role *Monte Carlo seed*) keeps its old judging: its seed column stays a scenario (the worst seed). One column is guessed as the seed (`seed`, else `mc_index`, `mc`, `iteration`); another of those names is the sample's number, not used.
- **An older saved contour pane holds the other parameters at the best set** (before: averaged over every set); *Others ▾* ▸ *every set* brings the old view back.
- **While a round runs, its status no longer writes the round's table at every check** - only at the round's end or on *Merge now*.

## 1.60.0 – 2026-12-20

**Highlights:** updates that install by themselves are no longer reported as failed, say that the app reopens by itself, and cannot be started twice; *Where two runs parted* gains a search, six orders, a "× threshold" column and quick filters; a Sweeps round run from the app always ends - by its wrapper, a farm's queue, a time limit, *Stop now* or a failed merge.

### Fixed

- **Updates (Windows installer): an update that installed and checked the new version is no longer reported as failed** when the previous version's backup copy was missing ("Could not find a part of the path '…Signal Viewer.old\.sv-installed.tmp' … could not be put back"). Every message names the version actually installed now.
- **Updates: a start while an update is being installed says so and ends** ("An update of Signal Viewer is being installed. Signal Viewer will open by itself when it is done") - files you tried to open open once the update ends. A second update can no longer start over a running one, the previous version's backup is never removed while an update runs, and a long install is no longer taken for an abandoned one after ten minutes.
- **Sweeps, a wrapper's round always ends.** Once the wrapper has stopped, a run with no result counts as failed (the wrapper's exit code was not 0) or *no results*; the round no longer waits forever. *Stop now* ends a wrapper together with the runs it started, `{{study_cli}} wrap` included, and the round time limit applies to it.
- **Sweeps, a farm's round:** *Stop now* ends it (it kept waiting), the round time limit now ends it too (its runs stayed "submitted"), and a submit that fails in round mode fails its runs instead of leaving them waiting.
- **Sweeps, a merge program that fails ends the round:** *This round's runs* and `round_report.json` (`merge_error`) say what happened, the loop stops with that message, and *Merge again* runs it once fixed.
- **HPC Pack example:** `tools/hpc/run_one.ps1` reads the round's `envelope.json` or `params_files_<table>.txt` (it expected a `runs.csv` that nothing wrote); new `tools/hpc/submit_round.ps1` submits a round and cancels it.

### Added

- **Updates say what happens:** *Update now* says Signal Viewer closes and opens again by itself in a minute or two; on Windows, a small "Signal Viewer - updating" window stays on screen until the new version opens.
- **Where two runs parted: search.** A box over the signal names filters the heat map, the ranking and the lists below together - several words must all match, any case, `*` for any characters, Esc clears - and says "N of M signals".
- **Where two runs parted: order and filters.** Order the heat map and the ranking by when each signal parted (as before, with its ties), the largest deviation from its threshold, the deviation at the end, how long it stays apart, the largest difference |A − B|, or the name; the heading says which order is shown. A new **× threshold** column shows how far each signal went beyond its threshold (hover: when, and the threshold there; click the header to order by it). Quick filters: still apart at the end, hide the rows with a note, the rule a signal parted by, the kind of signal (noise-free / measured). The heat map rows always follow the table. The search, order and filters are kept with a saved case and come back when it is opened; changing them never computes the answer again.
- **Sweeps, a farm that queues:** *Run settings ▸ When the round ends* - *the launcher's command returns: at once (the runs queued)* for `sbatch` / `job submit` (runs no longer turn *no results* 2 seconds after they are queued), an optional queue check (`squeue`, `job list`: a run that left the queue with no result is *no results*), an optional cancel command for *Stop now* (`scancel`, `job cancel`), and the time limit per round - with a warning when a wrapper or a farm has none (`launcher.submit_returns`, `launcher.poll`, `launcher.cancel`; [Run from the app](docs/launcher.md)).


## 1.59.0 – 2026-12-19

**Highlights:** two runs of one system - *Where they parted* finds which signals came apart first, in what order, and tells the story of the divergence (Investigate panel, `signalviewer-cli parted`, `[[parted]]` in reports); *What changed?* before a moment; investigation cases kept with the session and checked again on new runs; a shift in time between two runs found and said. Checked by three passes of a tester trying to make it answer wrongly on every example in the package.

### Fixed

- **Where they parted, after the tester's third pass.** A calibration bias there from the first sample - the commonest difference between two sensors - is found again from about the noise of A − B and said "apart from the first sample" (an offset that decays through the run too: run_012 against run_013's engine temperature); a sensor that turns noisier in one run parts where it does, by its scatter; noise that comes and goes alike in both runs (a motor switched on and off) no longer parts where it stops; "copies of each other until t" is said only of runs that never differed before t; a signal both runs hold identically no longer changes whether the rest parting at once is called the cascade; a lasting offset between two runs recorded at different rates is found (100 written steps at 100 against 30 Hz were "the same"); a noisy signal against its own export at another rate (`export --rate R --no-antialias`) no longer parts by its scatter.
- **Export at a lower rate never writes a value the recording did not hold.** The smoothing before a lower rate (anti-alias) is now an average that cannot overshoot (a 20 -> 150 command came out as 15.95 ... 157.82); a ramp stays exact to its ends; a missing value is an empty CSV cell, not "nan". `--no-antialias` is as before.
- **Where they parted / What changed, after the tester's second pass.** A report no longer fails on a very long signal name (the heat map's label is shortened in the middle, the table keeps the whole name); a hole both runs have is no event, a hole one run has is said once and is never "where to look first"; rows of another signal in between are no hole; when signals share no common variation the headline says they cannot be judged, not "Nothing parted"; the account and the table give one moment for a state's switch, exact to the sample; a state logged only when it changes (a flight mode, messages) is no longer left out as a "counter"; a table numbered by run id is refused; degrees against radians under one bare name are kept apart; moments on an epoch clock are whole in the case card and the report's heat map; in Hebrew "a → b" reads from the old value to the new.
- **A change made on a joined recording's signal is no longer lost** when a session or the autosave opens (scale, offset, a quick operation on a signal of a recording joined from several files - old, since joined recordings exist).
- **Sweeps: *In parallel* on a 2-core PC** runs two at a time (it set one at a time, so the button changed nothing).
- **Where they parted, after a tester tried to make it answer wrongly on every example in the package.** A joined recording is compared in all its files (only the first was); a file against its own export in another format says "Nothing parted" (at a lower rate too with `--no-antialias`; a smoothed lower-rate export really differs where a signal turns sharply, and that is said) (a state with texts on one side and codes on the other parted at the first sample; `export` now keeps wrapped angles, exact names and state texts in CSV, Parquet, HDF5 and MATLAB - **a text state goes into a CSV as its texts, not its codes**); names that differ only by a unit or a separator are paired, names whose units differ are not compared, and each is said; byte streams that differ completely are no longer "the same"; one signal recorded at two rates no longer "parts"; a hole in one run's samples is no data, never a straight line across it; a shift as long as a cropped file's start is found; two starts within one sample are one start; on an epoch clock the run that switched is told rightly and moments are printed to the second; "not a number in B" is said only while A still has numbers; a signal recorded twice counts once in a cascade, and the cascade is the same whichever run is A; a held value is no limit and its update no jump; two running sums of independent noise that drift apart are said so, quietly, not as the first parting; dates and the GPS week are listed apart from the inputs; a table of results is refused with where to open it (Sweeps); numbers said together get the digits that tell them apart; the screen's "A moved by" had the wrong sign. A lasting change of level is found even far below the noise once enough samples say so (two coarsely quantised sensors three written steps apart were "the same"; an offset of about 0.7 of the noise is now found, where it took 4 times the noise), and a moment is told closer to where the change began; holes in a run's samples are said ("no samples in B from 29.99 to 35.01 s - not compared there"), and signals whose two runs share no common variation are named under the same list; several messages logged at one time stamp count as the last of them. *What changed*: a change after a perfectly flat stretch has a real strength (in written steps), not 10^14.
- **Where they parted, after a sceptical user's pass over the whole round.** A span over which every signal was already apart is no longer headed "The runs are the same" ("Nothing parted anew … 5 were already different"); `parted --event` outside the data, `--ignore-below` of 1 or more, and `changed` with a span outside the file are refused with what time the data covers (they answered as if nothing had happened); an arrow key taken by What changed's cluster list no longer also moves cursor 1 (it re-asked the question and closed the clusters); *Open as a tab* asks nothing again and writes no second journal line; an uncertain parting is written one way everywhere - "between 2.92 and 4.4 s"; a number with few levels "steps to 1.1 in B, where A steps to 1" (a named state still switches); after Swap each file keeps one letter; Hebrew verbs agree with one signal and with several; the card after opening two files asks "where did they part?" beside Compare; two files opened together give one "since last" message; Ctrl+K finds it by "why differ" and by its Hebrew words. The account names the runs by the recordings' own letters, also after Swap; two recordings that share few signal names are told so first ("are they runs of one system?"); `report --doc` of a Hebrew text builds its parts in Hebrew without `--lang`; two parts of one joined recording are not offered as two runs; a line of the account plots each pair in one plot and only as many plots as the window shows; a tie's window holds its rows' windows.
- **Reports, after an orderly review of the whole area.** A Hebrew PDF's table cells are laid out right to left as a whole (a cell like "A מתחת ל-B" printed backwards) and a signed number keeps its sign; "a → b" reads the right way in Hebrew (`param.kt 0.05 → 0.055`, state changes, the rise time's "10 → 90%"); the Markdown export saves a part's own picture as a file (the heat map went into the text as base64); `[[sweep auto]]` says "0 = failed" for a success column; a wrong `[[parted]]` option or `[[differences | base X]]` naming no file is explained in the report's language; the editor's `?` help names all 29 ready-made parts (it listed 17); the LaTeX (.zip) export shows its hint; the Hebrew reports page gained the chain parts and the lab sheet. A delivered report holds no editing hint (`[[chain]]` / `[[profile]]` said "write [[profile uav]]…"); `[[fidelity]]` given one recording twice, and the refusals of `[[parted]]` / `[[changed]]`, say what happened and what to do in the report's language.

### Added

- **A shift in time between two runs is found and said.** *Where they parted* looks, from several signals that agree, whether one shift explains what parted: "B is A, 0.37 s later: lined up that way nothing parts" (or which signals still part, or which only are later, or a shift that grows through the run - clocks at different rates?) with *Line up by 0.37 s* and one click back - never applied by itself. Compare's list (with *Align*), `[[differences]]`, `[[parted]]` and `signalviewer-cli parted` / `compare` say the same (`--align shift --shift-by`, `align shift S`).
- **Reports: which part to use.** The *Comparison* ready report adds *Where the two runs parted* when its two files look like runs of one set-up; the docs and the library's hints say which part opens a report (`[[bottomline]]` for a verification, `[[answer]]` for a quick look, your own answer then `[[summary]]` for an investigation) and which part compares files for which question; the library gains `[[comparison]]`, `[[fidelity]]`, `[[campaign]]` and `[[regression]]`; `[[overview | no quality]]` leaves the data-quality sentence out.
- **Docs: "Two runs: why do they differ?"** (English and Hebrew) - opening two runs, *Where to look first* and the account line by line, the heat map and the ranking, how it decides and what it cannot do, cases, and work that repeats on your other files.
- **Cases in the report.** A case's ⋯ ▸ *Add to the report*: as it is now (frozen, with when and from which files, its picture kept in the session) or computed again each time the report is built - by recording tags (A, B) so the same report runs on any new pair, or by file name. Its name is the heading, with its status and your conclusion (and the notes, if ticked); What changed's *Add to report* does the same.
- **Check every case again** (the cases list, Ctrl+K): when new runs arrive, every case is run on the data as it is now and marked the same / differs (with what differs: the first signal, the order, a time, the first event of the account) / files not open - nothing is changed. The list filters by status; *My investigations* goes to a file and comes back from one; a What changed case of the tab's signals keeps the signals it named.
- **Investigation cases.** Every *What changed?* and *Where they parted* is kept as a case in the Investigate panel and saved with the session - its settings, its answer, your notes, a conclusion and a status (open / explained / unknown). Open one days later: it runs again on the data as it is now and says exactly what differs from the answer kept (another first signal, the order, a time beyond its uncertainty); *Keep this answer* replaces it. *Show in the plots* brings back its span or moment; a case whose files are not open says which and runs on the recordings open now (*Which recordings?*). *Save as a template* keeps the question without the data - *My investigations* asks it of new runs.
- **The story of a divergence.** Where two runs parted now also tells what happened on the way, in time order, with one run as the reference: a signal left everything the reference ever did, came to rest on a limit, a state or a scheduled value switched at another time or to another value (with what it switches on, when the data shows it), two signals that tracked each other in the reference stopped tracking, a signal jumped, an angle triple reached its singular attitude (the pitch near 90 degrees - from there the other two angles' differences are marked as an artefact, and the angle between the two runs' attitudes is ranked when both have a quaternion), a difference ran away, most signals parted at once (the cascade - what parts after it is a consequence), a run ended early. The account is brief by default - where to look first, then the events that matter, each after what preceded it - with the full list on demand. On the screen it opens the answer (*Where to look first*, *What happened, in order*, *Show all lines*), a click on a line puts the cursor there and plots its signals, the reference (the fine run) is a choice beside A and B, an uncertain parting reads as the range it lies in, and a file like one opened before now offers *Where they parted* beside Compare; `signalviewer-cli parted` prints it above the ranking (`--reference`, `--full-story`). An order of events, never a cause. A new example pair: one vehicle flown twice with a fault in the navigation model of the second (`examples/nav_fault`; Help ▸ Examples ▸ *two runs, one went wrong*).
- **Where did the runs part.** Open two runs of one system (one parameter changed) and *What changed?* ranks the signals by when they came apart (B's clock, with how sure the time is), lists the constants that differ between the runs, groups ties, says which signal each one follows, and draws a heat map of the difference over time (every sample counted). A row puts A, B and A − B on the plots at the moment they part; *Plot the first 5*. Range: the whole run, between the cursors or up to a marked moment; an optional *ignore differences smaller than … %*. No cursors needed. Asking again after a resize or another sensitivity answers from what was already read, and a question you gave up stops computing. Resizing the window by a few pixels, or dragging the cursors with the range set to the span between them, no longer re-runs the analysis at every step; long chains of made signals no longer slow down drawing the plots, the legend and the signal list. On large recordings the first answer is about 1.5 - 2x quicker, a new sensitivity or range 3 - 4x, switching the reference 8 - 10x, every answer unchanged; when comparing every signal would take half a minute or more, it says how long before it starts and offers the plots' signals first. Earlier is a candidate, not a cause. Try it: Help ▸ Examples ▸ *two runs, one parameter changed*.
- **Reports: `[[parted A B]]` and `[[changed FILE | from, to]]`.** Two ready-made parts computed again each time the report is built: where two runs parted (what differs in the inputs, the ranked table with the uncertainty, the heat map as a picture) and what changed first between two moments (optionally beside another run). Write them once and build the report on every new run, in the app or with `signalviewer-cli report --doc report.md REF NEW`; `[[parted]]` also tells where to look first and what happened in order (the brief account; `story full` / `story off`, `reference B`), marks artefacts and consequences in the ranking and numbers the account's lines on the heat map - in the same words as `signalviewer-cli parted`. In English and Hebrew, HTML, Word and PDF; examples `examples/param_change/param_change_report.md` and `examples/nav_fault/nav_fault_report.md`.
- **Operations repeat on your other files.** Quick operations (A − B, mean, …) and every vector / attitude operation (quaternion to Euler angles…) are made for the other files too when Link operations is on. Any made signal has *Make also for ▸* (one file, *Chosen files…*, *Every file*) in its menus, the Inspector and Ctrl+K. With two or more recordings open, a made signal's name ends with its recording's letter (`q → Euler 3-2-1 · roll · A`, its copy `… · B`), a copy shares the original's line style, and hiding a recording also hides the lines made from it.
- **Choose which files are linked.** *Files: every file ▾* under the link buttons (or Ctrl+K *Linked files…*) ticks the files Link plots and Link operations act on. A file opened after the plots were built offers *Add its N signals to the plots* (one Undo; *Always* in Settings); a file outside the linked ones is told so, with *Link it and add its N signals*.
- **The Join offer asks.** Files that look like they go together are no longer only offered to be joined: *One recording, in parts* opens the Join dialog (its files ticked, to untick), *Runs of one system* joins nothing, is remembered with the session, and points to comparing the runs. A joined recording can take another file in or let one go.
- **Command line and AI agents: `parted` and `changed`.** `signalviewer-cli parted A B` - where two runs of one system parted: what differs in their inputs, then which signals came apart first and in what order (ties, which one each follows; `--from` / `--to`, `--event`, `--align`, `--ignore-below`); `signalviewer-cli changed FILE --from T0 --to T1` - what changed first before a moment (`--compare` another run beside it). The same numbers as the app's Where they parted and What changed; `--json` in the results layout; exit 3 when nothing parted / changed; `parted --plot out.png` draws A, B and A − B of the first signals around their parting times; what differs in the inputs is shown whatever signals are asked for; two runs with no common signal name are told what each has and how the names differ; both are MCP tools; the `signalviewer-compare` skill says when to use compare, parted or changed. Earlier is a candidate, not a cause.
- **What changed? is always there.** One button in the Investigate panel's head; when it cannot run it is greyed and says why (place two cursors, show a time plot, the span is already shown). While the answer fills the screen, **Back to the plots** shows the plots beside it so the cursors can be moved.
- **What changed? on one file of a joined recording.** The recording list shows a joined recording with *whole recording* and each of its files under it (by default the file the event is in); *Compare with* can name the other file of the same recording, and a line above the list says which files are analysed. The choice never changes the links or the joined recordings. *Compare with* is kept for the next span only when you chose it yourself.
- **Signals you made can be changed in place.** Formulas, Euler angles from a quaternion, differences and every other made signal can now be scaled, filtered or offset with *Change this signal*, like a file's signal: each change is a step on top of how the signal is made (the legend's ƒ lists them; Undo and *Remove the last step* take one off), the signal keeps its name, colour and place, and it still updates when its sources change. A step may use another made signal; one that would make a signal depend on itself is refused with the reason, and deleting a made signal that another signal's step uses asks first, takes that with it, and one Undo brings everything back. With two or more recordings in a plot, signals made from one recording take that recording's colour and line style.
- **Where did the runs part** (the analysis; its screen follows): two runs of one system - an input parameter changed between them - are lined up (from the start, as shown, from a state's start, or by the best match of one signal) and every signal both have is ranked by when A − B first stayed above its own threshold - for a simulation the precision its numbers are written with (a parameter changed by a fraction of a percent is found from the first sample that differs), for a measured signal the noise read from the difference itself, with how sure the time is (two runs that carry the same noise - a simulation with a seeded noise model - are compared as exactly as their difference allows) - ties grouped, signals following one another chained with their lag; over the whole run, the span between the cursors (with the signals already apart at its start) or up to a marked moment. Earlier is a candidate, not a cause. A new example pair: one pump simulation run twice with the motor's torque constant changed (`examples/param_change`).

## 1.58.1 – 2026-12-17

**Highlights:** the installed app (Windows Setup) and the Linux and macOS packages open recordings and the
welcome screen's examples again; every package is now started and made to open every example before a release.

### Fixed

- **The examples of the welcome screen open again in an installed copy** - and so does any recording. The Windows
  Setup and the Linux and macOS packages left out two small tables of the app, so opening a file or an example stopped
  with *No such file or directory: ...\_internal\svcore\chain_names.json* (the GNC examples and Help ▸ *Name your
  signals* with *chain_model_template.json*). The Windows portable package and `pip install` were not affected. Every
  package is now checked before release by starting it and opening every example of the welcome screen and Help ▸
  *Examples*, the guided cases of Sweeps and a report.
- **Examples from an installation whose files are read-only** (installed by an administrator for all users on Linux or
  macOS, or files marked read-only): the files copied into your own folder are now writable, so the examples that write
  beside them (the servo step, the model against its flight, the folder of flights) and the Sweeps cases open.
- **An example that cannot be prepared says why and what to do**: a file missing from the installation names the file
  and says to reinstall, instead of asking you to check that your own folder can be written.
- `signalviewer-cli examples` and `guide` from `pip install` find the examples that come with the package (they
  listed only part of them).

## 1.58.0 – 2026-12-17

**Highlights:** Signal Viewer finds a newer version by itself - in the lab's folder or online - and updates itself on
every kind of install, putting the old version back if anything fails; with several recordings open each recording
keeps its colour and each signal its line style, files of one flight are joined where you look, and every automation
asks on which recordings; menus have headings, Ctrl+K finds what you want to do in English or Hebrew, and Help ▸ *How
do I…?* answers about thirty tasks; new tools for working by hand - *Find ▸*, the span's spectrum and X-Y, vectors and
attitudes, delay and frequency response; and a plot can be removed, resized or added beside another without
rebuilding the layout.

### The app updates itself

- **The app finds a newer version by itself.** In a folder you choose (e.g. the lab's network share, where you only
  copy the release's file) and, if you allow it, online on GitHub. Nothing is downloaded or installed until you choose
  *Update now*.
- **The first start asks how to look for new versions**: in a folder (the default), in a folder and online, or not at
  all. You can change it in Settings ▸ Updates, which also shows your version, the kind of installation and when the
  app last checked, and has *Check now*. *Check for updates* is also in Help and Ctrl+K.
- **One page on managing versions and updates, for whoever looks after a lab's computers** - which file goes on
  which computer and where it is installed, the updates folder and who may write to it, the steps at every release,
  online or offline, turning updates off and on, what to do when something goes wrong, the questions a training brings
  up - in English and Hebrew, on the site ([Managing versions and updates](docs/updates.md)) and inside the app,
  offline: Help ▸ *Updates and versions - how it works…*, also linked from Settings ▸ Updates. **Help ▸ About Signal
  Viewer** is now a small window: the version, the kind of installation and where it is, where each user's settings
  are, how it looks for new versions and when it last looked, with *Check now*.
- **The version number is always on screen** from the first moment, beside the app's name in the top row (a click
  opens Settings ▸ Updates), and in the window's title.
- **The check never slows the app.** It runs in the background at most once a day, a few seconds after the start, and
  backs off quietly (once a week) when the updates folder is missing or a network share does not answer; *Check now*
  still looks at once. A changed or moved updates folder does not inherit the old folder's result.
- **A newer version is offered in a small notice**: *Update now*, *Later* or *Skip this version*, with the copy's
  progress. Unsaved work is asked about first. *Update now* with the share offline says what to do.
- **An update is checked before it runs.** It is copied to your computer first; the file must be complete, and a
  download from GitHub must match its checksum - otherwise it is deleted and nothing runs. A package the app cannot
  unpack is not offered - Settings says why; the release's `.7z` packages are made without the filters the app cannot
  read, and the build checks each one.
- **A file in the updates folder can be checked against the release.** Copy the release's `latest.json` into the
  folder beside the files: a file it describes must match its size and checksum, or it is not offered (Settings says
  so) and never run. Looking online too, a folder file of the same version must be GitHub's own. Settings ▸ Updates
  and the docs say plainly whom the folder trusts: whoever can write to it.
- **Releases can be signed.** A copy that carries Signal Viewer's release key installs an update - online or from the
  folder - only when the release's `latest.json` is signed with it (`latest.json.sig`, beside it on the release page)
  and the file is the one it lists; a folder without both files offers nothing, and Settings ▸ Updates says what to
  copy. Settings ▸ Updates shows *verified by signature* or *not signed*. This is not Windows or macOS code signing.
- **An interrupted update puts itself right.** If the computer goes off half-way through an update, the next login or
  start finishes it, or puts the version you had back, and says which. On Linux and macOS the two folders swap in one
  step; on Windows a one-time entry at the next login covers the moment between the two folder renames.
- **An update package cannot write outside its own folder**: a path with `..`, an absolute path, a link out of the
  package or an absurd unpacked size is refused before anything is written, and a full disk is said before unpacking.
- **Updates install themselves on every kind of install**: the Windows installer, the Windows portable package (from
  its `.zip` or its `.7z`; copies made with `build.bat portable` / `onefile` too), Linux and macOS. *Updated to X* is
  shown at the start that opened the new version.
- **An install for all users (Program Files) updates itself** after Windows asks for an administrator's approval - the
  notice says so beforehand. A folder the app cannot write at all: *Update now* copies the new version and shows where
  it is, to install by hand.
- **If an update fails, the old version is put back and started** - also when Setup fails half-way - with a message
  that says what happened, *Try again*, and *Open folder* beside every path it gives.
- **A portable folder in use by someone else** installs the update the next time Signal Viewer starts and the folder is
  free; Settings ▸ Updates shows it, with *Try again* and *Cancel*.
- **Old update files are removed** from `~/.signalviewer/updates` after the new version starts well; *Update now*
  again reuses a file already copied.
- **The Windows installer remembers the folder it was run from**, and the app offers that folder for updates. Every
  release carries `latest.json`, which the app's optional online check reads.
- **A required update works from the lab's folder too**: when the release's `latest.json` in the folder says so (and
  is trusted - signed, or listing the file), the notice offers *Update now* without *Later* or *Skip*. The owner marks
  a release required with a "Required update" line in its CHANGELOG section.
- **Check now says what it found**: *You have the latest version* when the folder or GitHub had nothing newer, and,
  when the folder holds something it cannot offer, that Settings ▸ Updates says why. A newer file that is still being
  copied or is damaged is named there too (*not complete - copy it again*); *Browse…* opens in the folder already filled
  in.
- **The guide pages inside the app** (Help ▸ *Updates and versions*, the user guide): a link to another part of the
  page scrolls there, and the site's heading anchors no longer show as text; the line pointing to the
  other language is left out in the app.
- **Settings ▸ Updates says when the next check is** - and, after three failed checks in a row, that it is weekly
  until the folder answers. **A pip install** shows only what applies to it: online or not at all, and the command.

### Several recordings

- **Two or more recordings in a plot: colour by recording, style by signal.** Each recording keeps its colour (A, B,
  C… in a fixed order - the first recording is always the same colour) and each signal gets a line style (solid,
  dotted, dash-dot, long dash; dashed stays the setpoint's). The legend's swatch shows the style, and a notice with
  Undo says when a plot switches. This replaces the shades of one colour.
- **A signal has one colour everywhere.** With one recording in a plot, a signal has the same colour in every plot and
  tab, whichever recording it comes from: run A's `Roll` and run B's `Roll` in two plots look the same. A session
  opened without one of its files colours each plot by what is left.
- **A new palette**, checked for the light and dark themes and for colour blindness - and one palette everywhere:
  reports, pictures, the ready-made report parts, the command line and the Python API use it; a plot of several flights
  drawn by a report uses each recording's colour and a line style per signal, as the app does. Old sessions open with
  their colours; a plot of several recordings takes the new rule the first time you add or remove one of its lines
  (with Undo). A colour set by hand always stays, and the Inspector's colour has *Automatic* to hand it back to the
  rule.
- **New lines are 2 wide by default**, and there is a new *Long dash* line style; HTML reports draw line styles. Dense
  lines are drawn at their width - thicker when highlighted - at the speed of the old 1-pixel drawing; dotted and
  dash-dot styles stay recognisable on dense data, and a spike is never hidden by a gap of the pattern.
- **Highlight one recording** in the plot menu and in the right-click of a line in the legend (the rest thin and
  grey), and *Envelope of the recordings* for three or more.
- **A template applied "together" on several recordings** colours each recording in its own colour, also when the
  template was saved with automatic colours. Opening a session whose files are still open restores their saved colours
  and tags.
- **Joining files of one flight is where you look for it.** Select files with Ctrl+click, then right-click *These are
  one recording (join)* (also in Ctrl+K). A *Join?* chip stays on files that look like one recording after the offer
  went; *On which recordings?* and *What changed?* offer to join them too. A joined recording lists its files under it,
  folded, with *Split into its files*.
- **Joined recordings are tagged A, B, C in their order, each its own colour** (three joined recordings were A, F, K,
  two of them blue); a file inside a joined recording shows the recording's tag and colour everywhere, and changing it
  there changes the recording's. A tag or colour you chose stays, also in a saved session. Lines already in the plots
  take their recording's new colour right after files are joined or split; one Undo brings back files, tags and
  colours. Closing the last tab no longer splits joined recordings or resets the signals' colours.
- **Several state rows at once in the strips.** Tick several states in the + picker, drag a selection from the signal
  list, or use Ctrl+K - a row for each, one Undo. Numeric phases (a few whole numbers) are accepted in both strips and
  offered with the text states. A signal that cannot be a row says why. Stage bar ⋯ ▸ *Add states to the tab's
  strip…* reaches the tab's states strip also when it is not on screen; adding a state row from Ctrl+K while the
  overview strip is hidden keeps its flight-phase row and shows the strip.
- ***What changed?* looks at one recording at a time.** Choose which one (the one the event is in is marked); other
  open files no longer add rows or change the ranking. The header says what was looked at (*240 signals of A*). On a
  joined recording it marks the event's own signal.
- ***What changed?* ▸ Compare with.** The same analysis on another recording against its own usual level, as a column
  beside each signal, lined up from the start, as aligned, or from a state's start (e.g. AUTO).
- ***On which recordings?* - one question for every automation.** With two or more recordings open, templates, Quick
  look, Position on the map, the effort and spectrum tabs and the commanded / measured pairs ask on which recordings
  and how: a tab for each (*Attitude · A*, *Attitude · B*) or together in one tab. Started from a file's menu, that
  recording is preselected; the last answer is offered again. One recording open: nothing is asked, as before.
- **Quick operations on selected signals.** Two selected (Ctrl+click chips or rows): right-click offers A − B, B − A,
  A + B, A × B, A ÷ B and |A − B| in one click, the result in the same plot. Three or more: Sum, Mean, Magnitude, RMS
  across, and the difference of each from a chosen baseline. The same signals from several recordings: *Differences
  in pairs* and *Difference from A*. The result's tooltip says which time samples it is on.
- **A changed signal shows ƒ on its legend chip.** Hover shows the steps; right-click edits the change, removes the
  last step or goes back to the original - for every selected chip, one Undo each. The same actions are in the file
  list's right-click and in a new ƒ section of the Inspector.
- **A made signal is edited where it is.** *Edit how it is made…* (its chip, its row, the Inspector) opens *Create
  signals* filled in and keeps the signal in every plot; *Delete this signal* asks about signals made from it.

### Plots and recordings every day

- **Show B instead of A on one plot, and the state lanes:** a lane drawn inside a plot shows the recording of that
  plot's lines (a plot swapped to B draws B's flight mode itself), the tab's band keeps the tab's own lanes, and a
  lane's name carries its recording's tag whenever the lines beside it come from more than one recording - no more two
  "Mode" rows without saying whose. Still one Undo.
- ***Remove this plot*** in a plot's ⋯ menu (also in Ctrl+K). The other plots keep their places, the layout shrinks to
  fit (2×2 minus one becomes 3×1, 3×1 minus one becomes 2×1, or the neighbour takes the row), and Undo brings the plot
  back with its lines and axes.
- **Changing the layout keeps every plot in its row and column** (3×1 → 3×2 keeps the first column). Plots with signals
  that would lose their cell move to a free one, and the layout chooser says beforehand if any would be removed.
- **A plot can take a whole row or column** (*Size in the grid*). Kept in sessions, templates and reports.
- **A plot's ⋯ menu has *Add an empty plot ▸ Beside it / Below it***, and, when the plot shows two or more recordings,
  *Remove the lines of ▸ <recording>*.
- **Several plots at once.** Ctrl / Shift+click plot headers; the plot menu then removes, clears, moves, styles or
  resets all of them in one Undo.
- **Everyday actions on plots and recordings.** A legend line to *+ New plot (beside this one)*; *Show all* for one
  plot; a double-click on a plot's header maximises it and back; *Clear this file ▸ Its signals out of this tab's
  plots only*; closing a file says "N lines in M plots were removed" and Undo opens it again; *Show ▸ B instead of
  A* for a tab or a plot; an eye on a recording's row hides it everywhere; drag a recording's row (or *Move up /
  Move down*) to choose who is A.
- **A chip's menu: *Add the same signal from ▸ <recording>*** puts that recording's line beside it, coloured by
  recording, in one Undo.
- ***Link X ▾ → …and every tab***: a tab you switch to opens on the same time window.

### Measure, find and analyse by hand

- **Measure and find by hand.** The Inspector's statistics fixed and extended (RMS with an offset, 1/dT, *Copy the
  cursor values*, cursor to the minimum / maximum); *Find ▸* on a line - above / below a value, its rises, falls,
  every change, missing values, the largest / smallest in view - with `]` / `[` to step; *Go to time…*; a typed
  T1 / T2 comes into view and jumps enter the zoom history (Backspace goes back). New formula functions `rises`,
  `falls`, `changes`, `missing`.
- **The span between the cursors does more.** Its menu offers the spectrum and histogram of the plot's lines, X-Y of
  two picked lines, step-response numbers, *Zoom to the span* and *Compare the recordings here*; the signal list has
  *Spectrum of this signal*.
- **Compare runs ▸ Compare over: *Between the cursors*** - the same seconds of every recording, each in its own time
  and alignment.

### Vectors, attitudes, delay and frequency response

- **Readable names for vector and attitude results:** "q → Euler 3-2-1 · roll", "A × B · x", "q → matrix · R12"
  (in Hebrew too) instead of `q_euler321.roll` - in the signal list, chips, legend, Inspector, reports and Ctrl+K
  (found by both). Formulas keep the name, shown beside the label in the formula editor; a name you gave stays.
- **Vectors and attitudes.** Select 3 / 4 / 9 signals (a vector, a quaternion, a rotation matrix - recognised from
  their names, or defined once) and right-click for dot and cross products, the angle between, the error vector,
  along / across, a unit vector, and conversions between Euler angles (any order), quaternion, rotation matrix and
  rotation vector. Everything is also in Create signals ▸ *Vectors and attitudes*.
- **Compare attitudes** through the quaternion error: an error angle, a rotation vector, the Euler differences and
  both Euler sets, in a new tab. Gimbal lock is marked as a condition; a quaternion or matrix that is not a proper
  rotation is said and corrected.
- **Two signals: *Delay and correlation*** ("B follows A by 0.18 s (r = 0.93)", *Shift B by it*, *Copy*) and
  ***Frequency response A → B*** (gain, phase and coherence on log frequency, in a new tab and in reports).
- **New formula functions**: `shift`, `unwrap`, `demean`, `detrend`, `bandpass`, `movmin` / `movmax` / `movstd`,
  `deadband`, `ratelimit`, `hyst`, `zcr`, `envelope`, `hypot`, `norm3`, `dot`, `angle3`, `cross_x` / `_y` / `_z`,
  `quat_norm`, `quat_angle`; the most used ones are also One-signal operations.

### Finding what the app can do

- **Ctrl+K finds what you want to do, in English or Hebrew** ("difference", "remove line", "rename file"). Commands
  come before signals, and a command that is not ready yet is shown greyed with what it needs. Every menu row is also
  a command in Ctrl+K - the round's abilities, the new formula functions included ("unwrap", "band-pass" open the
  formula editor with it).
- **Menus you can read.** Every right-click menu is a few groups with headings and at most a dozen rows, the rest
  one hover away; a greyed row says what it needs; with several lines selected *Remove the N selected* is one Undo;
  rows ticked together in the signal list have *Operations ▾*.
- **With two or more lines selected, the plot bar shows** "N lines selected · A − B · Operations ▾".
- **A line's chip shows a faint ▾ on the active plot**, so every chip shows it has a menu; Tab and Enter open it.
- **Help ▸ *How do I…?*** has about thirty tasks, each with *Do it*. **Help ▸ *What's new*** opens once after an
  update, also without the internet.
- **A short tip appears once after a first step** (Settings ▸ *Show the tips again*). The keyboard shortcuts have a
  filter and the user guide has a search.
- **The top row fits at narrow windows** with the version shown: below 1366 px the logo stays and the name beside it
  hides.
- **Hebrew: a tab is "לשונית" everywhere**; a plot's notices follow the language when it changes.

### Sweeps

- **Scenarios for each proposed point.** Beside the number of runs in *Next runs*, one choice for every way of
  proposing runs (round 1, the envelope's next part, near the best, genetic, your optimizer, by hand, sets sent from
  a table): *every scenario* for each point (the default, as before), *one per point* (the scenarios taken in turn,
  so each is run about as often) or *chosen ▸* values. The cost is said before the round goes: *8 points × 6
  scenarios = 48 runs*, and a budget of runs is also said as points. Ctrl+K → *every scenario*.
- **A continuous scenario** (`range 0:15` in Columns, or a scenario column with many values) gets a few common
  draws per point - the same values for every point and every round, so the points can be compared.
- **A set that misses some scenarios is flagged** in the ranking, the Results and its details (*3 of 6 scenarios*,
  the missing combinations listed), and *Run the missing scenarios* sends one round of just those runs. Its goal
  value in a table's Results says *(3/6)* - it was computed on the runs it has.
- On the command line: `study-set --scenarios all|sample|chosen`, `--scenario-values`, `--draws`, `--scenario-range`,
  and `study-next --missing`; the agents' Sweeps skill knows them. Old study files run every scenario, as before.
- Fixed: a study made from a results table (no start plan) proposed its next rounds with no scenario values at all;
  they now run in the table's scenarios.

### Reports

- **A report's plot shows what the screen shows.** With two or more recordings open each line is named with its
  recording's tag and name (*Speed · B run_b.csv*; a joined recording's own name), in the ready-made parts' plots and
  tables too (*Max · A*, with a key under the table) - it said *a*, *b*, *c* for run_a, run_b, run_c. A recording hidden
  with the eye is said under the plot (*Not drawn: C …*) instead of silently missing; *Highlight one recording* is
  drawn as on the screen (the others thin and grey) and said; the conditions shown on the plot (*Find ▸* results,
  Investigate's, a gimbal lock) are shaded in their colour on the page, in PDF and in Word, and named.
- **The Inspector's numbers go into the report.** Its report button (and Ctrl+K ▸ *Add these numbers to the report*)
  adds a table: each line's values at T1 and T2, Δ, min, max, mean and RMS between the cursors, ΔT and 1/ΔT in its
  heading - with one cursor the values there, with none the window shown. Written as values computed on every sample
  (the Inspector's own numbers), so they stay right on another recording. New report value `at(Roll, 12.5)`: the
  value at a time, as the cursor reads it.
- ***Delay and correlation* → *Add to report*** writes its sentence ("B follows A by 0.18 s (r = 0.93) - between 5 and
  20 s") in the report's language.
- ***What changed?* → *Add to report*** writes its answer: the span and recording, the verdict's sentence and the
  signals shown with their first change.
- **`[[states]]` names the signals it could show** (a few whole-number levels, e.g. *Gear*: write `[[states Gear]]`)
  instead of saying there are none beside an overview that lists them.
- **A frequency response in a report** carries the app's note (trust gain and phase where the coherence is high) and
  no longer a table of the signal's time statistics under its gain, phase and coherence.
- **Ctrl+K saves the report** as PDF, Word or HTML from anywhere; Help ▸ *How do I…?* answers "Send what I see as a
  PDF", "Add the numbers between the cursors to the report", "Make a report for three recordings" and "Put a delay in
  the report".
- **The report shows both cursors as the screen does** - a dual pair's second cursor and the span between them shaded -
  in HTML, PDF and Word; a frequency response that cannot be computed says why under its plot, in the report's language.
- **Add to report** (a plot, a tab, the Inspector's numbers, a delay, *What changed*) puts its part above the report's
  closing *Summary* / *Conclusions* heading when it ends with one, else at the end.
- Fixed: the plot *Where the files differ* of `[[differences]]` titled its value axis with internal names
  (*0/Speed, 1/RPM*) - now *difference [% of its span]*; `/api/report` (the API) made an empty page from a written
  report.

### Fixed

- A Sweeps decision page could take the whole app down on a busy machine (its theme was set before the page was ready).
- Pressing *?* sometimes opened the keyboard shortcuts with "?" already typed in their filter, so only one row showed.
- In a session saved by an earlier version, a colour set by hand on one line no longer spreads to the same signal in
  other plots when a line is added there, and adding a line to a plot of two recordings that was already coloured by
  recording no longer says *Coloured by recording*.
- The command palette (Ctrl+K) with thousands of signals open answers each key at once (it rebuilt every entry on each
  key: about 150 ms a key with 5000 signals, now about 15 ms).
- The frequency response's note is readable in the dark theme; the Inspector's *Palette* button no longer covers the
  colours when several signals are selected.
- Updates: a version found online earlier was still offered (and downloaded at *Update now*) after *Never use the
  network* or `SV_OFFLINE` was turned on; `SV_NO_UPDATES` now also stops *Update now* and *Try again*;
  *Try again* never installs an older version; a `latest.json` cannot offer an older file under a newer number; a
  download cannot grow past its size; `SV_UPDATES_URL` accepts only https (or this computer); the update keys are no
  longer written through the general settings, a lab's `settings.json` cannot plant an offer, and a waiting update
  only runs the files the app itself prepared.
- **Ctrl+Z after closing a file** opens it again with its lines, as the toast's *Undo* does (it left the plots with
  lines of a file no longer open).
- **Ctrl+K understands sentences**: "how do I see the spectrum of a signal", "angle between two vectors", "join
  logs", "מדידת זמן בין סמנים" - small words are let go and the job's own words were added; *Inspector* is a command.
- The **near gimbal lock** lane is drawn on the plots of the Euler angles made from a quaternion, and one Undo takes
  back the angles together with their condition.
- The **frequency response** shows the value under the mouse ("1.59 Hz: −3.48 dB").
- **Legends**: a short or narrow plot puts its legend beside the curve instead of leaving no room for it; with two
  cursors the difference goes under the name, so "Motor3" and "Motor1" stay readable; the count is said once.
- The **Inspector's** cursor table leaves out the part the names share ("…roll", "…pitch"); an empty statistics
  cell after loading is gone.
- **Layout**: the tab bar no longer wraps to two rows at 1440 px with the Inspector open, the active tab stays in
  view when a new one narrows the strip, the plot bar fits at 1024 px, and the start page lays out by the room it
  has (with the file list and the Inspector open its cards were one word wide).
- **Messages**: one tip at a time; folded toasts keep their buttons apart; files opened together with data to check
  get one note instead of one per file; a joined recording's chips say its name ("gusty", not "gusty_6dof") and the
  envelope counts it once.
- After joining files the status bar says "3 recordings · 15 files" (it counted 18 files and their samples twice); a
  spectrum shows its values under the mouse in hertz, and the Inspector says a spectrum is read there instead of
  showing time values and statistics for it; cursor times read to the files' sample step (230.11, not 230.1081111).
- *Clear everything* also closes the Inspector and no longer asks the server about conditions with no file open (a
  "400" in the console); a message's close button stays in its corner; *Compare attitudes* shows it is working; an
  example opened beside open files says so and how to see it alone; a matrix's made signals are named after it
  (q_dcm_quat, not q_dcm_R_quat).
- *Clear everything* forgets the session file (Ctrl+S no longer saves the empty start over it); the example guide
  names the tags the example's recordings really got; "1 file of another type is not shown".
- A submenu opened after one that had flipped to the other side no longer opens off the window (a plot's ⋯ ▸ *This
  plot* at the window's edge, in Hebrew at the left); in Hebrew the menu paths in the texts point left (עזרה ◂ דוגמאות),
  as the submenus open, and so do the conversions (זוויות אוילר ← קווטרניון) and the tab a plot moves to.
- With two cursors the difference on a legend chip no longer runs over the unit beside it; in Hebrew a recording's tag
  keeps its gap from the name in the Inspector; Ctrl+K names the error between two lines with their recordings' tags
  (*Roll·B − Roll·A*, as the plot's menu), not *Roll − Roll*; the sim-vs-flight example's pitch tab says עלרוד.
- In a narrow plot with two cursors a legend chip keeps its name readable (the difference gives way first); the
  selection bar's × stays inside the plot area at 1024 px; in Hebrew a frequency response (and a state's change, a
  unit's conversion) between two Latin names reads in the right direction, and names each recording's line
  (*ATT.Roll·A ← ATT.Roll·B*); the Inspector no longer shows "undefined" for lines selected in another tab.
- The Inspector left a recording hidden with the eye in its cursor values and statistics, while the plots and the
  report left it out; now it does too, with one line saying how many recordings are hidden.
- Faster: zooming a very dense line is as fast as in 1.57.0 again (each pixel column filled directly - a redraw 5-70x
  faster than this version's first way of drawing lines at their width), and the app loads less at start (Ctrl+K,
  Help's How do I… / What's new words, the updates code and a few tools load right after the first paint).

## 1.57.0 – 2026-12-16

**Highlights:** a simulation written in several files is offered as one recording and read as one; the ready
report *Flight end to end* opens on the trajectory in 3D, draws the sensors and the navigation as vectors and compares
several flights; the messages report counts every message and shows its times as histograms; the Sweeps report says
its answer plainly first - and a report being made never holds up the plots.

- **Several files that are one recording, joined.** A simulation that writes one file per part - the 6-DOF, the
  sensors, the navigation, the control - is offered as one recording when its files are opened (*N files look like one
  recording... Join*), or joined by hand (the file's menu ▸ *Join into one recording…*). The joined recording reads the
  files' own values (nothing is copied; a file read again is followed), each file keeps its own rate, a name found in
  two files gets its part in front (`nav.lat`, `gps.lat`), and the end-to-end report, the checks and the chain read it as
  one recording. Undo takes it back, *Split into its files* takes it apart, a session keeps it.
- **A new example: one simulation in five files, three scenarios** (Help ▸ Examples ▸ *one simulation in five files*):
  the 6-DOF, the sensors, the navigation, the guidance and the control each in its own file at its own rate, for a
  nominal, a gusty and a faulty flight - opened together, each scenario is offered as one recording.
- **The command line joins them too:** `signalviewer-cli report --auto sim_6dof.csv sim_nav.csv ... --out report.html`
  joins files that are one recording by itself (says so on stderr); with a folder as `--out`, such files get one report
  together. `--group none` keeps each file alone.
- **The ready report *Flight end to end*** (was *End to end*): under its title, what the recording is - the files it
  was joined from and its span; then in the order an engineer reads a flight: the trajectory (the track, the states
  along it), the 6-DOF, the sensors, the navigation, the guidance, the control and what follows them, the final table,
  and how each stage was checked last. Every section and sub-section folds (*Open all* / *Close all*); a folded
  section shows its own first sentence - no longer the same line about the platform's limits in every one (said once
  now), nor a plot's title.
- **The trajectory in 3D in the report** (`[[trajectory | 3d]]`, first in *Flight end to end*): the 6-DOF, each
  navigation solution and the GPS (as points) in one scene, each at its own position and attitude, with a dot where
  the mode changed; a scene to turn, zoom and replay in the HTML page, a picture in PDF and Word.
- **The sensors and the navigation drawn as vectors** (`[[chain sensors]]`, `[[chain navigation]]`, so *Flight end to
  end*): each vector sensor three plots in a row against what the navigation says it should read - the accelerometers
  against its specific force, the gyros against its body rates (in the gyro's own unit), the GPS north / east /
  height against its position; a barometer, a heading and an airspeed together in one row. Each navigation solution
  against the 6-DOF: position, velocity and attitude, each a grid of 3 × 2 - the value with the 6-DOF's beside it |
  the error with the bound that judges it.
- **Several flights in one report, then their comparison.** With several recordings of one kind open (three scenarios
  of a simulation, a series of test flights), *Flight end to end* checks each in its own folding section and ends with
  *Comparison of the scenarios*: what differs in their conditions (the parameters files' values that differ), each
  stage's verdict side by side, the measures that changed most, the tracks together on one map and the signals that
  differ most. The Report screen's library chooses which flights (*Flights in Flight end to end*). Any part takes
  `| of NAME` to read one recording of the open ones.
- **The messages report opens with the totals and shows its times as histograms** (`[[messages]]`): how many
  messages in all, of how many types, the bytes in no message, the checksum errors, the gaps - per stream and
  together; then how long between two messages of each type, how long a request waited for its answer and how long a
  message took on the line, each a histogram of every one of them.
- **The Sweeps report is simpler** (`[[sweep]]`): after the answer in words, plainly the best few sets (`| top N`,
  5 by default), each with how far it is from every limit - in the column's own numbers and as a share of the limit;
  then, as the question asks, the Pareto front (several objectives, the balanced set starred), the best of each design
  option, or what another working assumption gives. The question, the process, the figures, the long table and where it
  comes from follow, folded under *The details*.
- **A report being made never holds up the plots.** The report's preview, the library's scan and the other report
  work run one at a time in a lane of their own, so a plot's spectrum, statistics or histogram never waits for them
  (measured: the plots answer in 20 ms while a three-flight report is made).
- **Fixed:** the ready reports now follow the kind of vehicle chosen on the map (its profile) - the library computed it
  but did not send it. Joining several sets of files from the offer is one Undo. A histogram of values that are one
  value within rounding (a perfect 20 ms clock) is drawn - it said its signals were not open.

## 1.56.1 – 2026-12-15

**Highlights:** Sweeps on big tables answer a new limit at once - 0.07 s instead of about 3 s on 2 million runs with
34 outputs (0.15 s instead of 10 s with 100 000 parameter sets) - and a newer question stops the one before.

- **Sweeps: a new limit answers at once on big tables.** What does not depend on the goal - each output per parameter
  set, the worst cases, the grid of neighbours - is worked out once per table, not again for every limit, and the map,
  the charts and the goals side by side reuse the answer already found. On 2 million runs with 34 outputs a changed limit
  takes 0.07 s instead of about 3 s (with 100 000 parameter sets: 0.15 s instead of 10 s). Every number is still
  counted on every run.
- **Sweeps: a newer question stops the one before.** On a big table (answered in the background, with the jobs bar) a
  new limit, or a new brush in *All runs*, stops the answer still being worked out for the one before, instead of
  letting it run on beside the new one; what it had already worked out is kept for the next answer.

## 1.56.0 – 2026-12-15

**Highlights:** each navigation solution against its IMU integrated alone - no GPS - from its own start (how fast dead
reckoning drifts, and a drift too large for any accelerometer caught as a wrong attitude or axes; `[[chain imu]]`); *End
to end* judges by the platform chosen on the map; Word reports with the title and page number on every page; a ready
End-to-end report opens in seconds instead of about 40; numbers with their units and limits as written.

- **Numbers with their units, limits as written.** A tracking line says its unit ("RMS error 39.1 rpm", "RMS 0.67 deg"; a
  signal named RPM is in rpm); "|pitch| at most 45 deg" shows the limit 45 and the size of the value, not "-45";
  results.json writes measured values, limits and margins to six significant digits (a reviewer's note: 17.087825775146484).

- **The IMU alone against the navigation.** Each navigation solution is compared with its IMU integrated alone - no GPS -
  from the solution's own start: how far it is after 10, 30, 60 and 120 s, how long it stays within the navigation bound,
  and the accelerometer bias that drift is worth; a drift worth more than any accelerometer's bias says the attitude or
  the axes are off (the example's second solution, its roll logged in radians, is caught so). In *End to end*'s
  navigation and as the report part `[[chain imu]]`.

- **Word reports carry the title and the page number on every page**, as the PDF does: the logo and organisation (when the
  reports are signed), the report's title, *Page N* - in Hebrew right to left.

- **End to end judges by the icon on the map.** Set the map's objects to a drone, a ship or a missile and *End to end*
  checks the chain against that platform's limits and mixer - as a report's `[[profile X]]` does (before, only the report
  and the command line did).

- **A report with many chain parts opens fast.** The ready *End to end* report (a section per stage, the strip, the method,
  the final table) found the whole chain again for every part - its first preview took about 40 s on the example; the
  chain is now found once per report (about 4 s).

## 1.55.0 – 2026-12-15

**Highlights:** every stage of the end-to-end chain checked in full - the path against every waypoint, every
navigation solution (also two or three lanes) with its sensors axis by axis, guidance and control per mode with their
command chain, the mixer's round trip through the model file, units / frames / wrapping between the stages, frequency
sweeps (`[[chain response]]`: bandwidth, delay, margins), the chain judged by the platform's profile (the map's icons),
and an example with something for every check. Studies: suggested runs inside the envelope, the best run in one place.

- **The end-to-end report fits the platform.** With `[[profile drone]]` (or aircraft, UAV, missile, ship, ground vehicle -
  the map's icons) the chain is judged by that platform's limits: its roll, pitch, load factor, angle of attack and speed;
  what is not asked of it is not judged (no angle of attack for a drone), a ship or a car is not checked against the ground
  or continued as a fall, and a mixer the platform does not have (a V-tail on a drone) is a doubt. Your own thresholds
  still win. Without a chosen profile the report only says what the names suggest.
- **The end-to-end example has something for every check.** *Help ▸ Examples ▸ GNC end to end* now holds a second
  navigation solution (it resets, and logs its roll in radians), a frequency sweep in the roll-rate command, modes that
  change the command chain (manual: straight to the surfaces; attitude hold: no acceleration command) and the vehicle's
  mixer in its model file - and its written report says what each check finds.
- **Frequency sweeps (end-to-end report, `[[chain response]]`).** A chirp in a loop's command or a mixer input, or
  ArduPilot's System ID (SIDD / SIDS), is found by itself and measured as a frequency response: gain, phase and coherence
  point by point (a frequency the coherence does not support is not judged), the bandwidth, the delay, resonances, the
  gain and phase margins of a closed loop, the plan against what was swept, and two sweeps of the same path against each
  other. For a sweep into the mixer, the report says whether the loop above it was closed around it. A loop swept past its
  bandwidth is no longer called "off its command": its tracking is judged outside the sweep. Five thresholds in Settings.
- **Units, frames and wrapping across the chain (end-to-end report).** Every quantity carried at two stages - a roll in the
  truth, the navigation and a loop; a command and its measured value - is compared: a unit's factor between them (57.3,
  100, 3.6, feet, knots, g, 1000), up against down (NED / ENU), heights from different origins, an angle wrapped ±180 in one
  and 0-360 in the other, seconds against milliseconds, and the delay from one stage to the next. Each mismatch is one
  finding naming both signals; names that both declare their units are only a conversion.
- **The mixer's round trip (end-to-end report).** The mixer fitted from the recording is taken back through its own
  pseudo-inverse (can each axis be commanded alone?) and through the vehicle's mixer in the model file - written as a
  matrix (`mixer.<output>.roll / pitch / yaw / thrust`) or as the motors' places and spins (`mixer.<motor>.x / y / spin`):
  which output behaves as which, each axis' sign, an axis leaking into another (a threshold in Settings). Each axis' sign is
  also checked against the body rates, and the report says which axis gives way while outputs sit at their stops.
- **Control per mode (end-to-end report).** The control stage says which loops are closed in each mode (attitude → rate →
  surfaces, energy → throttle...); a controller whose P, I, D and feed-forward terms are recorded gets each term's share,
  the integrator winding up while the output sits at its stop, and whether it resets at each mode change; and the throttle
  is set against the pitch (how much they move together, and how far behind).
- **Guidance per mode and its command chain (end-to-end report).** The guidance stage now has a table of every mode
  segment against every loop - in control, recorded but not in control, not recorded - with the command chain it makes
  (outermost first: course → altitude → acceleration → attitude → rate → surface), and one row per mode change: what
  entered and left the chain, each command's jump, how long its loop took to settle, whether it started inside its
  band; back-and-forth mode changes are found. The acceleration loop is checked in every segment against the
  acceleration really achieved (the truth's, else the IMU's - on the body's axis or the path's, whichever the command
  fits). A command that sits clipped at its own limit is said; a moving target gets its range, closing speed and
  line-of-sight rate. New threshold: *An acceleration command off the acceleration achieved*.
- **Navigation in full (end-to-end report).** Every navigation solution is now checked, also one given in metres from
  an origin (an EKF's lanes, e.g. ArduPilot's `XKF1` / `NKF1` with `ORGN` - before they were found and left out):
  against the truth in position (horizontal and height apart), velocity and attitude (the heading wrapped), with the
  drift per minute and its resets (a jump its motion does not explain); against each other, their spread, and which
  one the vehicle flew on and when it switched. A filter's recorded innovations and test ratios are read (a ratio over
  its gate is a finding). The sensors: each gyro against the truth's body rates, each accelerometer against the
  specific force its motion makes, a three-axis magnetometer as a levelled heading, and a scale factor for every
  sensor; two signals a unit's factor apart (57.3, 9.81) are said and then compared. A table per solution and per
  IMU axis; seven new thresholds in Settings ▸ Events found by themselves.
- **The path against every waypoint (end-to-end report).** The guidance stage now lists every waypoint in a table -
  reached or skipped, in order, how near and when, the altitude at it against the planned one, each leg's
  cross-track and a circle flown on a leg. A mission recorded as a list (an autopilot writes its items when they are
  sent, e.g. ArduPilot's `CMD`) is read too, with its edits in flight; commands with no position are listed, not
  judged. A circle is judged against its own centre and radius (before: "not judged"), and the mission itself is
  checked: two points at one place, a turn sharper than the vehicle can fly at the speed it flew (from *Largest
  roll*), a point planned below the start. Two new thresholds in Settings ▸ Events found by themselves: *Off a
  waypoint's planned altitude* and *Off its own circle*.
- **Suggested runs follow the study's envelope.** On a study's table, Suggested runs keep every set on the values the
  study allows (a list, a step, its bounds), and a table of sets spread over the envelope now gets sets at the edge
  and near the best too - before, those found nothing there and the empty corners came off the allowed values.
- **A round that comes back is shown in Results.** Round 1 of a study that has its goal opens in Results (not Data);
  when a later round comes back, a notice offers *Show in Results* (every round's runs) - on the study table's Next runs
  the next round is often set up at once, so the screen does not jump there; on the study's empty Results page it is
  shown by itself.
- **The best run, in one clear place.** A study's Next step and the Results page (when no table is open yet) show a
  card: the best set that holds every condition, its score, the round it was found in and how many sets hold, with
  *See it in Results* (opens every round's runs with that set marked). When no set holds yet, the card shows the
  closest one and the condition it misses.
- **Run from the app: start over, run a suggestion, change the goal (the owner's findings on the PID example).**
  Reset asks whether to start over from round 1 - the rounds' folders are moved aside into `next/old_<date>` (kept) - so
  a new run no longer needs the folder deleted by hand. The suggested sets of Next runs have *Run these N as the next
  round* (exactly those sets, not the strategy's choice). A goal of limits only works (no "has no objective"); when the
  goal changes, the rounds before it are not compared with the rounds after it (Rounds says "another goal"). Switching
  between this PC and a wrapper keeps each one's command. Run settings say how your program learns the results folder
  ({{results_dir}} in its command or parameters file) and warn when nothing tells it; the time limit is the app's
  watchdog, not a parameter of your program. The start grid and *near the best* stay inside an envelope typed as text
  (they went over 0..1). A save dialog no longer suggests a name with ":" (Windows refused "PID in wind: …"). A click on
  Fail (or any group) in Results shows those sets - it no longer drew every line thick.

## 1.54.0 – 2026-12-14

**Highlights:** one test method for every report - a first page that answers alone (the verdict against what you
declared, the identity, how it was checked, the failed events with their time, value, unit and margin, one evidence
plot), every number traceable to the report's results file, agreed and signed by five reviewers (an academic, an
engineer, a manager, a marketing person, a quality engineer); the Checks panel and `check` on the same vocabulary;
every example card with its picture; easy to find and try - a live report on the site, `signalviewer-cli examples`,
`llms.txt`, the results file's JSON Schema, an MCP Registry entry.


- **Reports open with everything a reviewer signs against.** The first page of the automatic report, the comparison and the campaign: the question, an identity line (files, date, length, phases, profile with its version, the report's id and revision, when it was made, the configuration), how it was checked (time base, sample rate and so a time's resolution, the data-quality gate, what was not evaluated), the failures as events with ids (findings at the same moment merged into one line), and an evidence plot - the worst failure with its limit (a model against its test: both overlaid with the tolerance band; a step: its final value and the overshoot allowed). Results rows carry units on every number, the rule and the window, a step's metrics from the step, and the check's id; Method defines every step metric. A pass on a signal with a gap longer than 1 s is inconclusive, and Data quality names it. The chain's table says observations (no ✖, no "Verdict"), and a copter is no longer asked for 6-DOF, model or mixer signals. results.json adds the report id, the events and page 1's items; observations read "outside" / "inside", never fail / pass; ids are the same in every language. The statistics moved to the appendix.
- **Every example card on the welcome page has its picture** (only the six of *Start here* had one).
- **Easy to find and to try, for people and AI agents.** A live report on the documentation site - the example flight
  log judged against the drone profile, nothing to install; `signalviewer-cli examples` lists the examples and
  `signalviewer-cli examples ardupilot` writes one and gives its path, so one `uvx --from signalviewer …` line makes a
  report from nothing; `llms.txt` on the site; the results file's layout published as a JSON Schema
  (`results.schema.json`); `server.json` for the MCP Registry (`uvx signalviewer cli mcp`).
- **A report's first page and its results file say the same events.** Each item on the first page is an event of the
  results file - the same id, time span and merged checks; its line gives the worst value with its unit, the margin and
  the time in full. A failed check now says how long it was outside its limit and when ("140.41 (outside the limit
  4.4 s in all, within 138.4 – 142.8)"), and an event spans that time, not only its worst instant; comparison,
  regression and campaign tables carry units on every number; m/s² is written one way.
- **One vocabulary: the Checks panel, `check` and the report say the same.** ✔ PASS / ✖ FAIL only against what you declared - limits, a checks file, your own check profile; – not evaluated (a check that could not be made, or had nothing to judge); waived - a check the checks file marks `"waived": "the reason"` is listed with its reason and never fails. What the app finds by itself - a log's health findings, the data quality, the automatic flags - is an *observation*: counted apart, never "failed" and never red (the Checks button and the strip's chip turn red only for a declared criterion). **Changed for CI:** `check --auto` no longer fails on the app's own findings - they print as `OBSERVATION`; add `--strict` to declare the app's thresholds as your criteria (its problems and warnings then fail). `check`'s last line starts with the verdict (`FAIL: 5 passed, 1 failed, 0 not evaluated`); `--json` adds `verdict`, `not_evaluated`, `waived` and `observation` to its counts (the earlier keys stay); in JUnit a waived check is *skipped*.
- **Several runs read as a campaign; two runs read as what changed.** The *Several runs* report (and `report --runs`) opens with the same verdict as one run, then each check's pass rate across the runs, the worst run (the smallest margin), and the checks that are intermittent - passing in some runs, failing in others; each run's own verdict below. The counts say they are per check × run. A capability index (Cpk) is given in the appendix only when a check was judged in 30 runs or more. The *Comparison* report (and the automatic report of two files) starts with the change: what fails only in the second run, only in the first, in both, and what moved most - then the signals' differences. Without a checks file or a chosen profile both read the suggested profile's limits and say they are observations, never failures. New parts for your own reports: `[[campaign]]`, `[[campaign cpk]]`, `[[comparison]]`.
- The *model against its flight* example's report now judges the model against its declared tolerances (`[[fidelity]]`) before showing where the two differ.
- **Every report comes with its results file** (`<report>.results.json`, beside it): the files and checks file it was made from (with short hashes), the app version, the command that makes it again, and one row per check - criterion, measured, limit, margin, where, and the threshold's source. Only a requirement in your checks file (or a rule of your own check profile) can fail; what the app finds by itself is an observation, counted apart. The same inputs give the same file, byte for byte.
- **A model against its flight, in the report.** Open a simulation and a test with a tolerances file beside them and the automatic report aligns them on a command, gives each signal's NRMSE, largest difference, lag and correlation, overlays the worst two, and judges only against your tolerances (`[[fidelity]]`; Theil's U folded). The tolerances file may name the signal to align on: `"alignOn": "ATT.DesRoll"`.
- **What changed since the last report.** `report --against old.results.json` (or `[[regression FILE]]` in your own report) compares with an earlier report's results: newly failing, fixed, still failing, moved, new and gone checks - one line on the first page, a table with limits, before and now, and the counts in the new results file for CI.
- **A profile for each kind of vehicle.** Aircraft, UAV, drone, missile, ship and ground vehicle - the kinds of the map's objects - each judged against its own limits (a drone: roll, pitch, climb rate, vibration; a ship: roll, pitch, speed, cross-track, never altitude), found by role in any recording's names, degrees from radians converted. Choose it in the report's library (*Profile*), with `[[profile drone]]`, `--profile drone` on the command line, or by setting an object's kind on the map; without a choice the kind the names suggest is shown and its limits are only observations. A pass now says how close it came (the nearest sample to the limit and the margin left). Your own limits: a profile file with `"base": "drone"`.
- **The automatic report opens with a verdict.** ✔ PASS / ✖ FAIL / ? INCONCLUSIVE against your declared criteria (a checks file or your own profile), the counts, the files and a short configuration hash, "Automatic - not reviewed", what it was checked against, the failed criteria with their margins and the top three events - then Results, the observations, Coverage, Data quality, How it was checked and the statistics last. What the app finds by itself is an observation (⚠), never a Fail; a recording with too many missing values makes a Pass inconclusive. New parts for your own reports: `[[bottomline]]`, `[[verdicts]]`, `[[coverage]]`, `[[quality]]`, `[[method]]`.
- **Findings that happen together are one event.** The summary of a report lists "137.4 – 143.4 s: Control · RATE.R off its command - with it 2 more findings" once, instead of three lines that say the same moment.
- **Loops are judged only while flying.** Control loops and moments are judged in the airborne (or armed) part of a recording, so a jolt on the ground before take-off is no longer a finding. A signal that is an exact copy of its command is not judged ("nothing to judge"), an actuator output with no feedback is no longer marked sound, and a value resting at exactly 0 (1e-12) is no longer "stuck".
- **No more numbers like -4.712e-09 in reports.** In the statistics and the commanded-vs-actual tables a value far below the rest of its row (rounding noise) reads 0.
- **Fewer, clearer ready reports.** *Report* ▸ *Ready reports* now offers the *Automatic report* (everything found; with a checks file it ends with how to reproduce the verdict from the command line), *Comparison*, *Several runs*, *End to end*, *Lab sheet* and the Sweeps reports. *Verification*, *Control review*, *Navigation review*, *Link review* and *Full flight / test report* are gone - the automatic report has every part they had. The app and `signalviewer-cli report --auto` now write the very same text. Reports written from the old ones still open.
- **A limit of your own check profile reads in Hebrew** in the Checks panel and in the report's *Automatic check* ([[health]]) when the app or the report is in Hebrew ("3 חריגות, הראשונה ב-…"), as the requirements already did. The command line's lines stay English.
- **Presenter view thickens every plot's lines**, not only the time plots': X-Y, spectrum, step response, envelope, the 3D axes and the map's tracks.
- **The lab folder gives more than templates.** Beside `templates/` and `settings.json` it may now hold `study_templates/` (Sweeps ▸ *From a template*, marked *(lab)*), `structures/` (message structures and decoding templates in the Messages library, marked *lab*) and `examples/` (**Lab files** in the Open dialog) - all read-only, for every student on the machine. Settings ▸ *Lab folder* lists what it gives.
- **For a course: a lab sheet and written feedback per student.** *Report* ▸ *Ready reports* ▸ **Lab sheet**: the question, an empty *Your answer*, the requirements judged on the student's own file - write the question, save it, and each student exports one PDF to hand in. `docs/command-line.md` has the recipe for one feedback PDF per submission (`report --auto submissions --out feedback/` with the class's `checks.json`). The Hebrew requirements line no longer says "ריצה אחת ריצות".
- **A homework example** (Help ▸ Examples ▸ *homework - a second-order step, simulated and measured*): what most students' first file looks like - a second-order system's step, the simulation (MATLAB `.mat`) and a noisy bench measurement (CSV), the assignment's requirements in `checks.json` (overshoot, rise, settling, steady-state error), a layout that opens on the step, and a two-page written report (task and theory, method, the verdict for both files, the numbers, discussion, conclusion). Its line shows the measured step's numbers in the Inspector's *Step response*, then Compare, then the report. The same layout opens your own pair of files with signals `u` and `y`.
- **The HTML report's plots name their value axis** as the PDF's do ("pitch [deg]", or the plot's own *Value axis* label).
- **Report: *A value* starts from your signal.** The value form's signal box starts with the selected signal (else the first one on the plots), lists the open signals as you type, and a name that no open file has is said at once instead of a red field later. With the app in one language and the report in the other, a line above the ready-made parts says they follow the report's language.
- **Hebrew reports say the requirements in Hebrew.** A requirement's sentence (settling, overshoot, rise time, steady-state error, fastest change, tracking a reference) reads in Hebrew in a Hebrew report, its numbers kept left to right; a title over several runs no longer turns a file name around ("6 ריצות (s01.csv … s06.csv)").
- **Several students' files on one plot.** The same signal from several files shows each file's short name beside its letter in the legend (and the letter's tooltip names the file); the *Found in …* line offers a choice of every open file with something found, not only the last one; the Runs matrix hides the panel behind it and offers an example measure (*e.g. the max of Pos*) before the first one.
- **Step responses read the same everywhere.** A noisy first sample no longer moves a requirement's overshoot (the step starts from the median of the samples before the response leaves); the requirement's settling message says its band and the moment it counts from, and *Found by the app* says its band (±5 % of the step, wider on a noisy signal) and that it counts from the step. A command made of held steps is judged by its steps - no more "stays away from Pos_cmd" tracking warning for every student. `signalviewer-cli compare` reads `gain` / `offset` in the tolerances file, as Compare's *Pair signals* does.
- **Hebrew documentation caught up.** The README's Hebrew section has *where it fits*, the formats table and the documentation links; the Hebrew report guide (`docs/reports.he.md`) now has every section of the English one - plots and values, outside tables and pictures, writing, the presentation, when something cannot be filled - and the Hebrew Launcher page has *a sweep wrapper on this PC*, the run-settings tables and the example cases. Buttons are named as the Hebrew app names them.
- **A CSV column named with its unit as the ending has that unit.** `pitch_deg`, `alt_m`, `rate_deg_s`, `speed_kmh`: the unit is shown beside the signal, on the plot's axis, and a signal made from it follows it (`pitch_deg * pi / 180` is in rad). The signal keeps the name it has in the file, so sessions and templates open as before.
- After a session or a template opened with a file missing, the message says "1 of the work's files was not found" - not "1 file from the last workspace were not found". The Open dialog whose last folder was moved away starts in the nearest folder that is still there, not on "Folder not found." with an empty path.
- Compare's *Parameters* no longer reads a lone letter before a number in a file name as a parameter: `s01_cohen` … `s06_friedman` are six students, not "s = 1 … 6". `mass2.4`, `run_012` and `k=3` are read as before.
- **Copy as MATLAB code**, beside *Copy as pandas code* (a plot's ⋯ ▸ *Save / export*): a CSV is read by MATLAB's own `readtable` (the span on screen kept by its time column); any other file through the app's reader from MATLAB's Python (MATLAB R2024a or newer).
- With several files open, the strip above the plots says "this file: 10 s" - the length of the file it describes, not of the time bar, which spans every open file.
- Shortcuts are written one way everywhere - `Ctrl+Shift+O` in the command palette and the shortcuts screen as in the File menu (it said `Ctrl ⇧ O` there).
- The trail row's *The rest faint* ends in "…" when the timeline is narrow, instead of being cut.

- **Sweeps, smaller things from the reviews.** A study run from the app is remembered when the window reloads - *Continue* names it and opens it again; the status line names the open study (it said "Study: –"); the steps no longer say "no runs yet" after the demo's rounds; when the best set sits on the edge of a parameter's values the answer says so ("widen the range in Columns"); *Next round* is no longer the main button once the loop has converged; a folder of recordings counts its measures and says "no limits yet" (not "0 scenarios · 0 parameters"); a parameter with no values typed yet says so instead of "continuous"; a new study no longer asks the server for a ranking before its first round (a 400 on every edit, seen in the browser's console).
- **A lab folder for a classroom** (lecturer review M3): one folder - beside the app, or named by `SV_LAB_DIR` (a
  network share too) - gives every user of the computer the lab's templates (read-only, in the library with the
  built-in ones) and default settings; each student's own choices stay on top. Settings shows the folder in use. No
  lab folder: nothing changes. See *Install ▸ For a lab*.
- **Presenter view** (Settings ▸ Look, and `Ctrl+K`): larger text and thicker plot lines in one switch, for a
  projector. Only how things are drawn changes - nothing in the work.

## 1.53.0 – 2026-12-14

**Highlights:** Sweeps explained and working - *Run from the app* has **Try it with an example**: fourteen guided cases of one PID model (how runs start, how results come back, each way of choosing the next round with its stop, design choices) that run to their end with their defaults, a checklist above the steps and **Try it ▸** beside every choice; design choices nested to any depth (*Option (compare)*: each value at its own best tuning, found by itself in a table's empty cells); new columns from a formula first (deg → rad, sin, the mean of several columns); *Judge each set by* worst / mean / median / 90 % / best; the best set in Results; groups that do something; the space (*Columns*) and the round (*Next runs*) each in its own place. A welcome page with the examples in front. For teaching and coursework (two reviews by a student and a lecturer): a grade sheet and `check` on a folder, the requirements table a row per student, a session that opens beside its files on another computer, settling time from the step, step-response numbers in the Inspector, Simulink files with several outports, units on made signals, Compare against a reference file and with signals named differently. Everything of the round also for AI agents (`study-<name>` commands and MCP tools).

- **Sweeps: a round that failed is no longer a dead end.** When no run of a round gave a result (your program failed on every run), fix it and press the round's button again: the same round is sent again, not a new one chosen from nothing; the card says *Round 1 brought nothing back*, the reason is shown beside the buttons and *Reset* works. The results folder of each run is created before your program runs (a plain `open()` of its result no longer fails). A small envelope typed in full offers *Run all of it* instead of the start grid's few values, and *Paste a header line* takes the columns before the first result-like name (overshoot, energy, ...) as the inputs.
- Reports delivered as PDF, Word or slides list every point of *What to look at* instead of printing "and 1 more - show them", which only a page can unfold. The *How to reproduce* command lists the files by name (it followed the order they were opened in), and a report's file name is no longer cut in the middle of a file name with a `…` in it.
- **Compare against your solution.** Compare's *Compare against* has **A reference file… (your solution)**: pick a file that is not open - it opens and becomes the baseline for every chosen run. Without a tolerance, the verdict card now lists each run's distance from it (`differs by 9.6 % RMS on average · most in RPM`), the farthest first; with one, the runs that fail most come first.
- **A grade sheet.** `signalviewer-cli check submissions --grades grades.csv --pattern "s{id}_{student}"` writes a row per student: the fields of the file's name (an ID such as `012345678` keeps its leading zero), each requirement's measured value and its verdict, how many it meets, and a score in % - a UTF-8 CSV that Excel and Moodle open. The folder table and `summarize` add each requirement's measured value (`value: …`) and `requirements met (count)` beside the 1 / 0 columns; a number with a leading zero in a file's name stays text there too.
- `signalviewer-cli check FOLDER` judges the recordings in the folder (as `summarize` and `report` read one) - it used to take the folder for a file and find no checks file, although `checks.json` was in it.
- **The report's requirements table reads at class size.** With more than four runs (a class's 30 submissions, a Monte-Carlo folder) `[[requirements]]` - and the ready report *Verification against the requirements* - puts a row per run and a column per requirement, each cell the measured value with ✔ / ✖ (`62.04 % ✖`), and how many requirements the run meets (`1 / 2`); 30 columns squeezed until "pass" broke in two are gone. `[[requirements | failures]]` shows only the runs that fail.
- **A session opens on another computer, or after its folder was moved.** A session copied with its data - to a USB stick, a shared drive, the lab's PCs - opened empty with *Locate…*, although its files lay right beside it. *Open session* now looks beside the session file first (by the path relative to it, then by the file's name), and *Save session* stores that relative path too. Sessions saved before still open, and find a file of the same name beside them.
- **Settling time and overshoot measured from the step.** In a folder table, `summarize` and the Runs matrix, *Settling time (2 %)* counted from the start of the recording - a step at 2 s read 3.5 s where the requirement said 1.5 s. It counts from the step now, as the requirement does, and *Overshoot (%)* takes the level before the step (one noisy first sample no longer moves it).
- Texts with the same name in them twice ("…then **Summarize {folder}**") showed the raw `{folder}` the second time - 41 messages in all; each place is filled now.
- **The welcome page puts the examples in front.** The three ways into Sweeps (*Continue*, *I have results*, *Run from the app*) and the examples come first: a gallery to filter by area - *Start here* (six, one per area), *All*, *Flight logs*, *Signals*, *Messages*, *Sweeps*, *Reports* - so every example is one click from the start, not only from Help ▸ Examples; under *Sweeps*, the guided cases of *Run from the app* (one click opens a case ready to run, with its checklist). Recent files and sessions are one compact list beside them: five, the rest behind *N more*. In English and Hebrew, both themes; on a narrow window the list goes under the examples.
- **Sweeps: each choice of running says what it does, and *Try it* opens it working.** In *Next runs*, each way of choosing the next round and each run setting (one at a time / in parallel, a wrapper, how results are merged, emptying the results folder, what a failed run does) has a one-line hint, and **Try it ▸** beside it opens that choice's guided example, ready to run.
- **AI agents: everything of the Sweeps round, also for agents.** Every study command is now a command of `signalviewer-cli` and so a tool of the MCP server: `study-example` (a guided example by name, written fresh), `study-set` (the space, round 1, every next-round engine - the envelope's next part, near the best, genetic, my optimizer, a new envelope by hand - how the runs start, the merge, the stop conditions, how a set is judged, the design choices and their branches), `study-loop` (round after round to the stop), `study-show` (all of it read back as JSON, with each branch's best). `sweep` takes the question flag by flag: `--goal`, `--judge mean`, `--condition "overshoot_pct <= 15 @ 80%"`, `--derive` (a new column from a formula), `--where`, `--role`, `--options auto` (the best set per design choice), `--group` and `--export`. The `signalviewer-sweeps` skill runs a built-in example end to end.
- **Sweeps: try *Run from the app* with an example, then put your own program in.** *Run from the app* has **Try it with an example**: a small PID model built into the app, one case per choice: how the runs start (one at a time, in parallel, a wrapper that gets the whole round, the round as one `envelope.json`), how results come back (merged by a program of yours, the results folder emptied first, a run that fails on purpose), how the next round is chosen (the envelope's next part, near the best, genetic, my optimizer, a new envelope by hand - each with its stop condition), and design choices (a two-level PID / LQR tree run from the app, and the same as a finished table with empty cells, recognised by itself). A case opens fresh with everything filled in and a four-line checklist above the steps - press *Send round 1*, see what should happen, press *Run until a stop condition*, then where your own program goes (its source is one click away). It runs on any machine: the app's own Python starts it. Also: *My optimizer* with no command of yours runs the example optimizer instead of failing, and why the loop stopped by an error is said beside its buttons. `signalviewer-cli study example <name> --out <folder>` writes a case for the command line, and `study loop` now stops at the study's own stop condition.
- **Sweeps: groups that do something.** A click on a group (*Hold every condition*, *Fail*, the Pareto front or one of yours) used to change nothing you could see. Now its sets are drawn thick in the parallel plot and marked in the sets table, and its numbers stand beside All's (the goal and each output, mean per set; min – max on hover). Each group's menu (right-click, or *More…*): *Compare* it with the active group (side by side, the difference), *Keep only this group*, *Exclude it* (the Keep / Exclude steps, on the whole table) and *Export its runs*. *Save as group* says it waits for a drag on an axis, and the first time a short how-to with a picture shows how a group is made.
- **Sweeps: the best set lives in Results.** *Results* opens with the best-set card - how many sets hold, the best set's goal and parameters, each limit's margin, and what to do with it: *Open it*, *Run near it* (a study run from the app: the next round chosen near the best; a table alone: Next runs' *Near the best*) and *Export* its runs. The Goal step keeps one live line (`27 of 45 sets hold · best energy_wh = 47.7 · Results →`); the set is no longer shown twice.
- **Sweeps: how a set is judged, said and chosen.** The goal judged each set at its worst case over the scenarios whatever *Outputs per set* said - the control misled. Now the Goal step has **Judge each set by**: the worst case (the default, as before), the mean, the median, the value 90 % of the runs reach, or the best case; the goal's label says the choice (`energy_wh · mean over scenarios (minimize)`), and the Pareto objectives, robustness and *Decide* follow it. A condition can be met *in at least N % of the combinations*. *Other outputs shown per set as* (mean, min, max ...) now sits above the sets table it changes, and changes only the other outputs - before, in a study with a goal, every output was shown as its max. A study run from the app and Results now agree: the study's *mean over scenarios* is the goal's judge (and the loop's ranking takes the median, 90 % and best case too). Old studies open as before (worst case).
- **Sweeps: changing values by a formula first, a cell correction last.** *Table tools* opens with *New column from a formula*: pick a column and a one-click transform - × factor, + offset, deg → rad, rad → deg, abs, sin, cos, wrap to ±180 / ±π - or the mean / min / max / sum of several columns, and the formula is filled into the editor; each makes a new column (`roll_deg_rad`, the raw one stays), its name and formula editable. The same editor opens from a column's axis menu (*New column from a formula…*). New row functions: `deg2rad`, `rad2deg`, `wrap180`, `wrappi`, `hypot`, `pow`, and `mean(a, b, …)`, `sum(…)`, `min(…)`, `max(…)` of any number of columns (a missing value makes a mean or a sum missing; min and max skip it). *Fix a value* is now *Correct one cell (a typo or a bad result)*, folded last, saying when to use it; saved corrections keep working.
- **Sweeps: design choices, nested to any depth.** A third kind of input beside a parameter and a scenario: an *Option (compare)* - a choice you make only after seeing each value at its own best tuning (PID or LQR; under PID, filter A or B). In *Columns*, *Design choices* holds the tree: under each value the parameters that exist only there, and further options; a table brought from outside is recognised by itself (*Find in the table*: `kp` empty on the LQR rows -> `kp` under PID). *Results* shows the tree: each branch its best set (every scenario still has to hold), the best of each level, the price of the others, and *no set holds* with the closest set. A parameter outside its branch is *not applicable*, never a missing result - and so is a condition on an output only another branch has; a condition can also be limited to one branch (*Applies in: only in controller=PID*). *Next runs* runs every engine branch by branch (the envelope's next part, near the best, genetic, my optimizer, a new envelope by hand, and round 1): each branch its own space and its own best, the round their union; *Branches* stops a branch by hand or by a rule (worse than the best branch by more than X % for N rounds). The space is counted branch by branch, and `envelope.json` / the parameters files say each run's branch, with the other branches' parameters empty (`null`). The tree can be drawn in a study run from the app too (Columns, no table yet). Saved in the study (`options`, `next.branches`, `next.branch_rule`); old studies have none and open as before.
- **Sweeps: the space and the round, each in its own place.** *Columns* defines the space - every value that may be run; *Next runs* shows it read only (*Edit in Columns*) and chooses what each round takes. *A new envelope by hand* is now edited right there, filled from the space (narrow a range, add values between, how many to take, the round counted as you type) instead of a prompt when the round is sent; a value beyond the space asks *Widen the space?* so the two never disagree. The examples no longer say *Round 1 cannot run yet - a range for each parameter*, and round 1 is counted the same everywhere (the guide, the card, the Map).
- **Sweeps: the Goal step is never cut.** With *Run from the app* (or a study before its first round) the Goal table was capped at a narrow width and its last columns - *At most* and what to optimise - were cut off; it now takes the whole step, at every window size, in English and Hebrew.
- The user guide inside the app (Help → User guide, F1) showed its links as raw Markdown - `[Name your signals](naming.md)` - in both languages; it shows their words now.
- The playback bar's *The rest faint* was cut to "The re" whenever a side panel was open; the trail slider gives way first now.
- **Simulink files with several outports open with every signal.** A *Structure with time* saved from a model with two or more root outports (`yout.signals` a 1×N struct array) opened with only `tout` - its signals were dropped without a word. Each outport now loads, named by its label (`yout.u`, `yout.y`), also from v7.3 files; a cell array of vectors loads as `data{1}`, `data{2}`; one signals struct labelled `"u,y"` over two columns gives `yout.u` and `yout.y`.
- **Step response in the Inspector (as MATLAB's `stepinfo`).** Select a signal: *Step response* gives its overshoot, peak and peak time, rise time (10 → 90 %), settling time in a band you choose (±2 % by default, said beside the number) and, with a final value given, the steady-state error - in the cursors' region, else what is shown, counted from the step. The step's moment is taken from a command beside the response (`u`, `cmd`) when there is one, else detected, or typed; a response in other units than its command just needs its final value. The numbers are the command line's `check` numbers; *Copy* puts them on the clipboard.
- **Made signals carry their unit.** *Create* has a **Unit** field beside the result's name; left empty, the unit follows from the signals: `pitch [deg] * pi / 180` is in rad, `rad()` / `deg()` give theirs, a derivative of m is m/s, an integral of m/s is m, a sum or difference of one unit keeps it, a filter or a gain keeps it. It is written after the name as a file's header writes it (`pitch_rad [rad]`), so the plot's axis and the report show it.
- `run.py --port N` when the port is taken (often by a Signal Viewer already running) now says so - "port N is in use (another Signal Viewer?) - open http://127.0.0.1:N in the browser, or start with another --port" - instead of ending with a traceback; the app window shows the same words.
- **Compare a simulation with a measurement whose names differ.** Compare has **Pair signals named differently**: a signal of the baseline file (`y`) and its counterpart in the other files (`pitch_deg`), with a gain / offset onto the baseline's scale - then it is compared like any shared signal (similarity, verdict, tolerance band, worst moment). The pairs are kept in the tolerances (*Save…*), as `{"as": "pitch_deg", "gain": 0.0333}` - the entry the command line's `compare` already reads for `as`. Time vectors (`tout`, `time`) are no longer listed as signals that are "100 % the same".
- **Report plots for a lab report.** A time plot in the PDF / Word report now labels its value axis with the signals' unit (`pitch [deg]`, `roll, pitch [deg]`); the figures are numbered (*Figure 1. …*) with their caption after the number; a plot's caption is set from its ⋯ menu (*Caption for the report…*, one Undo).
- **Pick a signal into a formula.** *Create ▸ Formula* has **Insert a signal…** beside the function buttons: the open signals by file, inserted at the caret as the formula names them (`{pitch [deg]}`, `{file:name}` when several files have it) - no name typed from memory.
- Hebrew: the formula's help line showed `{Speed [m/s]}` and `{file:name}` turned around; the code in it now reads left to right.
- Messages no longer pile up over the plot: only the newest is shown whole; the older ones still up fold to one line under it (hover opens one).
- The Open dialog no longer shows a rename and a 🗑 beside every file the mouse passes: they appear on the file you picked (or reach by keyboard); F2 and Delete still work, and a delete is still asked first and goes to the recycle bin.
- The *Found in …* line no longer announces a homework file's plain `u` as "Actuators (1 signal)": actuators are named when one says so by its name (motor, servo, throttle…) or when there are several, as *Actuators and control outputs*.

## 1.52.0 – 2026-12-13

**Highlights:** run an envelope from the app, round after round - Sweeps opens on one welcome (*Continue* · *I have results* · *Run from the app*) and its five steps serve every way in: the envelope typed in *Columns* as in MATLAB (`Kd: 1:1:15, 18`) and counted without being listed, the goal set before any run, and *Next runs* about running - one at a time or in parallel, a time limit, retries, a wrapper that takes the whole round as one `envelope.json`; the result files of any name matched to their runs, merged into one table per system with a `round` column and checked as the round runs; the next round from the envelope's next part, near the best (one engine for every suggestion), a genetic algorithm or your own optimizer, until a stop condition; study templates and a new example. And Signal Viewer for AI agents: `info` / `stats` / `when` / `overview` / `plot` on the command line and from Python, an MCP server, nine skills and a `guide` that says where to start, `view` of what the app shows, reports as Markdown, a map and a saved session's report made without a window, and a page checked as its reader will see it.

- **The command line for scripts and AI agents.** `info` now gives each signal's unit, rate, kind (number, state, text, bytes), min / max and a state's text values (`--match "*temp*"`, `--limit` for a file of thousands of signals). New: `stats` (min / max and when, mean, RMS, std on every sample - in a time range, only where a condition holds), `when` (each stretch where a condition holds, how many, how long; exit code 3 when never), `overview` (the phases and what stands out: gaps, stuck or saturated signals, spikes), `plot` (a picture of signals over time, their spectrum or x-y, one panel each with `--panels`, drawn as the app draws so a short spike is never left out) and `describe` (every command and flag as data). `--version`; with `--json` an error is JSON on stdout too. The same from Python: `rec.info()`, `rec.stats()`, `rec.when()`, `rec.overview()`, `rec.plot()`.
- **`open`: show the user a file from a script.** `signalviewer-cli open run.csv` opens it in the running app (as a second start does), or starts the app with it. The Portable runs the command line too: `SignalViewer.exe cli info run.csv`.
- **An MCP server for AI agents.** `signalviewer-cli mcp` lets an agent (Claude Code, Codex, Cursor and others) use every command as a tool - `claude mcp add signalviewer -- signalviewer-cli mcp`. The tools are made from the command line itself, answer its JSON, and `plot` and `map` answer the picture too, so an agent looks at the data it talks about. Local only (stdin / stdout), no new dependency; commands that change your machine beyond the file asked for (cache, history, readers) are not offered.
- **A map from the command line, as you would make it in the app.** `map` takes an object the names do not tell by its signals (`--object "Truck=gps_lat,gps_lon,gps_alt"`), reads the recording's names file as the app does (its objects now count in `objects`, `compare-objects` and Python too), draws places from a KML, GeoJSON or CSV file (`--places`), a `--title`, the objects at a moment (`--cursor`), and writes Google Earth's `.kml` besides the offline page, the picture and the 3D view. `plot --out plot.html` writes an interactive page. Python: `rec.add_object(...)`, `sv.map_html(rec, path, places=..., title=...)`.
- **Reports as Markdown.** `report --auto` / `--runs` / `--doc` with `--out report.md` writes the report in Markdown - its tables as Markdown tables, each plot a picture beside it - for a wiki, a merge request, or an AI agent to read and tell you what it found.
- **Ask about what is on screen.** `signalviewer-cli view` (and the MCP tool `view`) tells an agent what the app shows now - the files, the tabs and their plots, the time each shows, the cursors and your notes - so "what is the peak in this plot?" or "what happened at the cursor?" is answered on exactly that.
- `stats`, `plot` and `when` take a signal name with its unit in brackets as it is (`"ctrl.alt [m]"` was read as a pattern and found nothing).
- **The agent finds its way.** `signalviewer-cli guide` (and the MCP tool `guide`) says which guide fits the task - explore, check, compare, map, report, sweeps, messages, show - and `guide map` gives its steps: the same text as the skills, for an agent that cannot load skills. The MCP server also offers each guide as a prompt (in Claude Code `/mcp__signalviewer__map`) and as a resource, and tells the agent to start with `guide`.
- **A saved session's report from the command line.** `signalviewer-cli render work.svsession --out report.pdf` (or `.html`, `.docx`, `.pptx`) makes the report written in the app - or with `--tab`, one tab as a page - without opening a window: the app's own page runs headless, so it is the same file the Report button makes, and your last work and settings are not touched. Exit 1 when a file of the session was not found or a reference names nothing.
- **See an exported page as its reader will.** `--check` on `map`, `plot` and `report` (and `snapshot page.html` for any page) opens the page with the computer's own Chrome, Edge or Chromium - headless and offline - writes the picture it drew beside it and exits with 1 when the page looks blank or its script failed: a map is handed over only once its tiles and tracks are seen on it. Over MCP the picture comes with the answer.
- **Skills for AI agents.** Nine skills teach an agent to use Signal Viewer the way an engineer would: explore a recording, check it against requirements, compare runs, put them on a map, write a report, work with many runs, decode bytes, and show the result in the app - every number from the tool, never read off a picture. `signalviewer-cli skills install` puts them where Claude Code reads skills (`--for agents` for Codex, Cursor and others, `--project` for this project only); in Claude Code the repository is also a plugin marketplace: `/plugin marketplace add DavidAlpert11/SignalViewer`.

- **Sweeps: one welcome for every way in.** The Sweeps screen opens on three columns - *Continue* (the last studies, or a saved one), *I have results* (one *Open a file or a folder…*: a table, a folder with a file per run, or a folder of recordings, told apart by itself; asked only when the folder holds both) and *Run from the app* (*Start from nothing*) - each with its *Examples ▾*. *File ▸ New study…* shows the same screen.

- **Sweeps: the five steps from the start.** A study started from nothing opens every step before it has data: *Columns* holds what varies and how to run it, *Goal* the study's limits and what to optimise, and *Data* and *Results* say what comes next instead of being greyed out. The step bar says where the study stands (*envelope 14,436*, *no runs yet*, *after round 1*). A table of recordings names its steps *Measures* and *Limits*.

- **Sweeps: the envelope is typed in Columns.** A study run from the app defines its runs in *Columns*: the columns its program will write (*+ Column*, or *Paste a header line…* of a results file - each column's role guessed), each one a parameter, a scenario, an output or not used, and for the inputs the values to run as in MATLAB (`Kd: 1:1:15, 18`, `Ki: 1:0.01:5`, `wind: 0, 5, 10`) with their count. Tiles say how many runs are *in the envelope* and *not run yet*; the side holds *Linked parameters* (that move together) and the *Conditions on the inputs*. The values are kept as typed in the study file. With a table of results open, its own *Columns* shows the same *To run* column beside the values in the data: type more values to ask for more runs.
- **Sweeps: running is the last step.** How to run (this PC, a wrapper, a farm; the command) is *Run settings* in *Next runs*, and *Send round 1* is the next round's button there - after the columns and the goal, as the steps go.
- **Sweeps: the goal before any run.** A study run from the app says what is good in *Goal* before round 1 - the same table as for a table of results: at least / at most on an output or an input, and what to optimise (or an expression; other conditions under *More options*). The inputs show their envelope, the outputs *no runs yet*. It is the study's one goal: with a table of the study open, its *Goal* edits the same limits. *Next runs* no longer asks for the goal itself - it points to *Goal* while there is none.
- **Sweeps: Next runs is about running.** Its side holds *the next round* - round 1, or the loop's buttons and its live strip, with the table's *Suggested runs* folded in it - and *Run settings*. The middle has three tabs: *Rounds* (one row per round: how its sets were chosen, sent, back, failed, the best so far and the change, *Open its runs*; the convergence chart), *This round's runs* (each run and its state) and *Map* (the maps with the suggested sets marked, or what round 1 will run).
- **Sweeps: one table per system, every round in it.** The rounds of a study run from the app are no longer tables of their own: each system's results are one table (`next/collected_<table>.csv`) with a `round` column - the navigator lists the study's tables with their rounds counted, *Round: All ▾* in *Data* and *Results* keeps one round's runs, *Colour by round* in Data's parallel plot, and *Open its runs* in *Next runs ▸ Rounds* opens that round. Older studies open the same way: a file without the column gets its round from its folder.
- **Sweeps: one way to choose the next runs.** A table's *Suggested runs* and a study's next round (the loop, `study next`) now come from the same place: the kinds you know from *Suggested runs* (the edge, near the best, where tables disagree, the empty corners, what is missing, the robust ends), worked out on the study's ranking and snapped onto its envelope. A table whose runs are not a full grid now finds the neighbours of a set along each parameter too.
- **Sweeps: the envelope is counted, and round 1 takes part of it.** *Columns* counts the runs the envelope holds and how many have not run yet on the server - linked parameters moving together, the conditions on the inputs held, an envelope of billions counted without being listed (*≈* when it is estimated). In *Next runs*, round 1 takes the start grid as before, or *the first* n sets, a *spread* of n over the whole envelope (the same ones each time), the sets *where* a condition holds, or *all* - and says what that is (*Round 1: 240 of 111,132 runs*), with a warning over 10,000 runs. A range with no step is continuous: only *Spread* takes from it. From the command line: `study pool STUDY --pick first --n 20`.
- **Sweeps: where the runs write, and each row found its run.** *Run settings* say where the runs write - a folder (a new study: its own per round) and its files (`*.csv`, `statistics_*.csv` …): any file names, one row or many per file, or one file a wrapper wrote for the whole round. Each row is matched to its run by its file (`{{results_file}}`), the run's id in the file name, a `run_id` column, or its inputs (within a tolerance, so a program that rounds them is fine); a program's own run numbers are kept as `program_run_id`, and rows of no run are kept with `matched = 0` and counted. *Empty it before the round*: ask (with the folder and how many files), always or never - only the folder's result files, and only a folder inside the study's folder. Command line: `study submit --clean`.
- **Sweeps: how the next round is chosen, and when to stop.** The loop's card in *Next runs* says how the next round is chosen: *the envelope's next part* (the first or a spread of the sets not run yet), *near the best* (as before), *my optimizer* (your program gets the state - the envelope, every run with its score and whether it holds, the goal - and writes the sets to run; they are snapped to the envelope and the ones tried are dropped; `examples/run_envelope/my_optimizer.py`, and `optuna_optimizer.py` for Optuna), or *a new envelope by hand* (typed when you send the round, kept in its record). *Stop when*: a number of rounds, of runs, better by less than x % in N rounds, the goal reaching a value, or hours - *Run until a stop condition* stops at the first and says which.
- **Sweeps: a round checked as it runs.** *Next runs ▸ This round's runs* is live: each run waiting, running, done, failed (its exit code) or over its time limit, how long it took, and its own log a click away. The round's check says how many were sent, came back, failed, gave no result, which rows match no run, duplicate rows, and the outputs *Columns* expects that no row has (also in `round_<k>/round_report.json`). *Re-run failed* sends only those again; *Merge again* reads the results again after you fixed files by hand. *Run settings ▸ One table from*: the app (every file of the folder), your wrapper's one file, or your own merge program (`{{results_dir}}`, `{{out}}`). Command line: `study merge`. When nothing comes back, the loop stops with the round's check and the end of a run's log.
- **Sweeps: how each run is started.** *Run settings* on this PC: *One at a time* or *In parallel* (cores − 1 to start with), a *time limit per run* (a run still going is stopped and counted as failed - the log says so), *if a run fails: try again N times, then go on or stop the round*, and *a work folder per run* for programs that write files beside themselves (kept or deleted). *Stop now* beside *Stop after this round* ends the runs going now and starts nothing more. New placeholders for your program: `{{results_file}}` (the exact file to write), `{{results_dir}}` and `{{envelope}}` - each round's `envelope.json`, the whole round in one file for a wrapper that takes it at once (`sweep_wrapper.py --envelope`).
- **Sweeps: the next round bred by a genetic algorithm.** *Next runs ▸ The next round: chosen by* has *genetic*: each round breeds new sets from the best ones so far (sets that hold first, by their score; then those that fail, by how far) - every child a value of the envelope, never a set run before, always within the conditions on the inputs. Its settings beside it: population, mutation, elite and a seed (the same study gives the same rounds). For many runs a round, where *near the best* is for a few hundred. Several systems: the shared parameters are bred, each child runs in every system's scenarios.
- **Sweeps: a new example - an envelope run round after round.** *Help ▸ Examples* (and *Run from the app ▸ Examples ▾*): a PID loop in wind plays your program - it reads one run's JSON and writes `statistics_<n>.csv`; the envelope is typed in *Columns* (`Kd: 1:1:15, 18`, `Kp: 1, 2`, `Ki: 1:0.01:5`, three winds), the goal is `overshoot < 5`, `phase_margin > 45` and the least energy; round 1 runs, is merged and checked, then genetic rounds until the stop. Beside it in `examples/run_envelope`: the wrapper way (`sweep_wrapper.py --envelope`), a merge program, and two optimizers of your own (plain Python, or Optuna). It opens from a copy of its own in `~/.signalviewer/examples_work`.
- **Sweeps: study templates.** *File ▾ ▸ Save the study as a template…* keeps a study run from the app - its columns, goal, how it runs and how the next round is chosen, and the scripts it runs from its folder, not its rounds (in `~/.signalviewer/study_templates`). *Run from the app ▸ From a template ▾* starts a new study from one (the examples' studies are there too); saving it puts its scripts beside it. Not the table templates (*Save as a template…*: a table's roles and view).
- **Command line: `study wrap` runs any Python script in the app's own process** (no Python of yours needed) - a sweep wrapper, a run, an optimizer, a merge program; and `sweep_wrapper.py --sim my_run.py` runs that file in the wrapper's process.
- **Sweeps: the system's table follows each round.** With a study's table open in *Data* while the loop runs, each round that comes back is in it at once (before, it kept round 1's runs until it was opened again); open in another tab, it says it changed and *Refresh* reads it.
- **Command line: `study loop` chooses each round as the study says** (`next.strategy`: the envelope's next part, near the best, genetic, your optimizer) - before, always near the best; `--strategy genetic` (or another) for one run of the loop.

## 1.51.0 – 2026-12-11

**Highlights:** the automatic report opens on its answer - one sentence and the key numbers first, each section closed under its heading with its first line, its plots and its map read right; a Sweeps table gets an automatic report before any question is asked (the best parameter set by its worst case, what moves each result, the failures, what to try next); the report as a presentation - a short deck or a lecture, PowerPoint or one HTML page of slides, every slide fitted to its frame; Undo and Redo on the decision page; Messages - import a definition, any CRC, byte stuffing, sequence counters and the device's time, find bytes, the messages as a table; the examples rebuilt as 17 short finished stories and a ballistics lecture ready to teach; a states strip per tab; country borders on the 3D map; the names file - correct the commanded / measured pairs the names guessed, kept beside the recording; the automatic check holds on recordings nobody prepared for it (a clock time, a time column in ms, an angle with no unit) and runs from the command line (`check --auto`); and for the second recording and the tenth - what changed since last time, a rig's history and a baseline from your good runs, findings set aside, units understood, one names file for everything guessed from names; an inspection mission's coverage and clearance as signals, the navigation's own uncertainty judged, glTF models with their colours; big files checked against free memory and Sweeps on millions of runs in the background; small windows that fold.

- **A sensor's noise from the test.** *The physical model from the flight* now fits each sensor's noise too (1 sigma of its error against the truth, with its bias and delay taken out, and a 95 % interval). With the simulation open first, the factor to put on the sensor model's noise is listed with the other corrections (the bridge example's barometer: ×5).

- **The model against reality: its tolerance in Settings.** *Settings ▸ Events found by themselves ▸ The model against reality* (or `fidelityTol` in a recording's thresholds file) sets the share beyond which a measure of the simulation and the test counts as different (30 % by default); the report says which tolerance judged.

- **glTF models and colours.** A 3D model at a place can be a glTF 2.0 file (`.gltf` or `.glb`, its node tree applied, y up by default), besides OBJ and STL. A model's colours come with it: an OBJ's materials and a glTF's base colours, each part drawn in its colour on the 3D map (a texture as its mean colour).

- **The mission as signals.** End to end opens a *Mission* tab with the coverage (% of the points to inspect seen so far) and the clearance (metres to the nearest body) as signals over time, the required coverage as the limit, so the moment a point was missed or the vehicle came near is under the cursor.

- **Is the navigation's own uncertainty right?** In every recording with a truth, the end-to-end check compares the navigation's error with the uncertainty it reports about itself (`ins.pos_std`, `hAcc`, `eph`). A filter whose error is beyond 3 sigma more than a tenth of the time is marked *trusts itself too much*; one that never comes near its sigma gives up accuracy it has. The bridge example's field test trusts itself too much.

- **Sweeps on millions of runs.** On a table of more than 500,000 runs, the question's answer, the summary and the charts' numbers are worked out as a background job: the jobs bar shows it with Stop, and the page keeps its last answer meanwhile.

- **Big files: a memory check before reading.** A file that clearly does not fit in the free memory is refused with the two numbers (needed / free) and what to do, instead of the computer swapping for minutes (`SV_NO_MEMCHECK=1` skips it). `SV_PROFILE=1` adds each phase's seconds to a background job's answer.

- **Small windows.** A map pane narrower than 480 px keeps only its ⋯ button, with the whole toolbar inside it, so the track stays in view. The Sweeps charts and the Decide page's figures keep their words readable in a narrow card. Under 1000 px the side panel and the Inspector take turns: opening one folds the other, and the panel comes back when the Inspector closes.

- **One place for what the names do not tell, finished.** The recording's names file now also keeps an object by its signals' names (Objects ▸ *Advanced…* ▸ *Keep with the recording*: found by itself on every recording with those names, in the app, the report and the command line), a found object's class (`"roles"`) and a signal's unit (`"units"`); Checks ▸ *What the names told* lists them.

- **My conditions.** Conditions can be kept in the app's folder, by signal name, and added to any session: *My conditions ▾* in the Conditions panel - save one or all, add one or all back, export them to a file for a colleague and add from a file.

- **Stretches together in reports.** `[[stretches {Speed} > 12; MotorTemp]]` draws every stretch where a condition held, lined up at its start as the app's occurrences view does: one line per stretch on all its samples, their mean and the band around it, with a table of each stretch and the count, the total time and the longest. The report library lists the session's conditions.

- **What changed since last time, by itself.** A file with the same signals as one checked before says so when it opens - "run_014.csv against run_013.csv: MotorTemp 6 higher, 2 new findings" - with *Compare* one click away.
- **The history of a rig.** Every recording the app or `check --auto` checks is kept as one row of a small local table (in the app's folder). Checks ▸ *History of this kind of recording* lists them with their problems and warnings, and says which finding began when; `signalviewer-cli history FILE` prints the same.
- **A baseline from your good runs.** *Mark as a good run* in that section: from three good runs on, a signal outside what they did is a finding of the automatic check ("outside what your 3 good runs did").

- **Set a finding aside.** A finding of the automatic check can be marked *Not a problem here* (this recording) or *Never for this signal* (any recording that reads the same names file). It is kept in the names file, counted apart under *Set aside (n)* with *Bring back*, and the report says how many were set aside and which - nothing is hidden.

- **Units understood.** The unit at the end of a signal's name (`Speed [km/h]`) - or given in the names file's `"units"` - is now used where two signals are compared: a command against its response (the report's tracking, the chain), one signal in two files (Compare, with a mark on the row), a signal against a checks file's limits (`"unit": "mbar"`). Units of one kind are converted (deg / rad, m/s / km/h / kt, bar / mbar / psi, °C / °F / K and more); when only one side names its unit, or the two cannot be converted, it is said.

- **The report says it sampled nothing.** The overview of each file says how many samples were read, that every number in the report uses all of them, and that plots are reduced for drawing only (each pixel's lowest and highest value kept).

- **Copy as an issue.** Each finding in Checks has *Copy as an issue*: its sentence, the file, when, the signals
  behind it and the thresholds in force (with where each came from), as Markdown to paste into GitHub, GitLab or Jira.

- **The strip's selection says how long it lasts.** Picking stretches on the lanes above the plots (a click; Ctrl or
  Shift + click: *or* on the same row, *and* on another) now says the time they cover in all beside their count.

- **Names on the 3D map keep clear of each other and of the vehicle.** A mode's or an event's name takes the first
  free place around its point - right or left, below or above - away from the objects' models and names, on a faint
  dark backing so it reads over the track; with no place free it is hidden (its dot stays).

- **The trail row stays on one line** under the time slider with a side panel open at 1366 px: the slider gives
  way first, then the last check's words (*The rest faint* broke onto a line of its own).

- **An event's name is written once.** In a tab of several plots a log event's name (*Vibration compensation OFF*)
  is written in the active plot only; the others keep its line and marker (hover still names it). It was written
  side by side in every plot.

- **Flags on the strip no longer pile up.** Automatic flags closer together than one marker on screen are one marker
  with their count (a pill for ten or more), worked out on the strip's real width - three markers drawn into each other
  read as "(C(C(O)".

- **The Checks button says how much there is to look at.** A number on it - red when something failed, amber when
  there are only points to look at - counted as the strip above the plots counts them, also with the strip hidden (it
  used to mark a flight log's errors only).
- **Automatic report beside the suggested views.** A new file's empty plot offers *Automatic report* next to the
  views that fit it: one click writes the judged report of the open files.

- **A `Date` column is joined to the clock time.** A logger's `Date, Time` columns now make one moment: a recording
  over several days keeps its order and reads as a date. The day order is taken from the column (a day above 12 tells
  it); when nothing tells, day first is read and the note says so.
- **Several recordings in one file are said.** When a file's time starts again (a logger that appends each run to the
  same file), the notice says so and **Open as N files** opens each part as its own recording (*run (2/3)*), in place
  of the whole sorted together.
- **The automatic check that did not run** has its own test (Checks in amber, *Try again*).

- **A clock's time reads as a clock.** A file whose time is a date and a time (a Unix time stamp, a column of
  date-times) shows its time axis as the time of day - *2026-03-01 10:42:07* on the first tick, then *10:42:17* … -
  not 1,772,359,327. Opened beside a file that starts at 0, the notice offers **Start each file at 0** in one click
  (its time offset, with Undo) instead of a shared timeline decades long.

- **Motors at rest are not at their stop.** The end-to-end check no longer counts an actuator's time at its
  minimum before take-off or after landing (disarmed, before its first movement) as saturation: *at its minimum 9.9 % of
  the time* was the motors waiting on the ground. A stop held in flight still counts, of the time flown.

- **A heading's mean on screen is its mean direction.** The legend's statistics, the Inspector and Compare's
  table of runs now average an angle that goes through its wrap (359° → 1°) as the report does: a heading that spent
  the flight around north reads about 0°, not 180°, and two files 4° apart differ by 4°, not 356°.

- **The automatic check on recordings nobody prepared for it (an outside review).** A recording whose time is a clock
  time (a Unix time stamp, 1.7e9 s) with a command's step in it no longer stops the automatic check and the automatic
  report (*Unexpected error: Format specifier missing precision*). A check that cannot judge a signal now says so as
  a warning of its own - *this check could not be made on these values* - and every other check still runs: the
  answer is never an error, and never a green "nothing found" over a check that did not happen. A flag that only
  toggles between two values (a heartbeat bit, a relay) is no longer reported as an oscillation; very large numbers
  are judged.
- **An angle named without a unit wraps the same way everywhere.** `yaw` against `yaw_cmd` through 0 / 360 (or
  0 / 2π): the Checks panel said an RMS error of 2 while the same report's *Commanded vs actual* said "max 358". Both
  now read the unit from the values when the name has none (named like a direction, every value within one turn,
  sweeping most of it), radians included. Comparing two files still assumes nothing without a unit.
- **Reports count one in the singular:** "1 commanded / measured pair", "1 step", "one moment worth a look"; in
  Hebrew "פעם אחת" (was "1 פעמים"). A pair followed exactly (error 0) is no longer listed under *What to look at* or as
  a special moment.
- **A time column that names its unit is read in that unit.** `time [ms]`, `t_ms`, `stamp_us`, `Time (min)`: the
  plot's axis said ms, but the report, the checks and the command line wrote the same numbers as seconds and Hz -
  "Duration 59900 s", "oscillates at 0.000167 Hz" for 0.167 Hz, settling times a thousand times too long. A file you
  open now is put in seconds, with a note when it opens (*time read as ms … Time axis… changes it*); the Time axis
  dialog shows the conversion and takes it back. **A session, an autosave or a template's files saved before keep the
  time they were saved on** - their cursor, zoom and notes do not move.
- **A clock time is said as a date.** A recording whose time is seconds since 1970 (a Unix time stamp, a column of
  date-times) says when it starts - in the note when it opens and in the report's first line - instead of a bare
  1772359200 s.
- **Files that did not open.** A logger's `Date` and `Time` columns: the clock time (10:00:00.250) is the time, as
  seconds of the day. A time column that holds no numbers is named in the message, with its first value, instead of
  "check the delimiter, header row and time column".
- **Checks says when the automatic check did not run** - in amber, with *Try again* - where it used to read as
  "nothing to check" under a green verdict.
- **Shorter, truer lists of findings.** The same finding of numbered channels is one line ("RCOU.C1–4: at its minimum
  (1000) 9.9 % of the time", was four). A command's step smaller than three times the measured value's own noise is
  not read as a step ("overshoots its steps by up to 712 %" on a rate loop is now 39 %). The mean and spread of an
  angle that goes through its wrap (a heading around north) are its mean direction and the spread around it, in the
  overview table and in each state. *Commanded vs actual* names its column *Mean error* (was *Bias*, beside the
  check's different *lasting offset*).
- **The automatic check from the command line:** `signalviewer-cli check runs/*.csv --auto` - what the app's Checks
  finds by itself, as pass / fail with an exit code, JUnit XML and `--json`, with no checks file to write first; a
  warning is printed and passes, `--strict` makes it fail; with `--checks` both are judged.
- **Small things on the screen.** Checks' four tabs sit in two rows of two in a narrow panel (*The file* used to drop
  to a row of its own); the start page's opening sentences break into lines of like length; the trail's length field
  no longer repeats the word written beside it; the run-at-a-glance strip counts a health check that did not run as a
  point to look at. A clock time written as text goes on through midnight (23:59:59 → 00:00:00 is the next day, not a
  fall back to 0).
- **A little faster, the same output.** The automatic report of a million-row recording in about 8 % less time: a
  commanded / measured pair is followed once for the whole document, and three smaller savings. Every page compared
  before and after, to the letter (30 reports and findings of ten recordings, English and Hebrew).
- **Correct the pairs the names guessed.** *Checks ▸ What the names told* lists every commanded / measured pair and
  where it came from. *Not a pair* leaves a wrong guess out, *Add a pair…* names a command and its response whose
  names do not tell it; both are kept in a names file beside the recording (`<name>.names.json`, or `names.json` for
  a whole folder) and used everywhere - the checks, the chain, the dashed setpoint, the report and the command line
  (`--names FILE`). *Mark a signal…* leaves a signal out of what is found (no pair, no loop) or reads it as a state.
  The section has its own Undo.
- **Help ▸ Newer versions (Releases page)…** opens the project's Releases page in your browser and says which version
  you have. The app itself still never goes to the internet.
- **Undo on the Sweeps report page.** The parallel plot's filters and choices (*Show*, *Colour by*, the sets) can be
  undone and redone, step by step - with the page's buttons or Ctrl+Z / Ctrl+Y - as on the decision page.
- **Lighter report pages.** What a page wrote again and again is written once - the time several signals share, a map
  tile that is the same picture in many places, a Sweeps table's column names - with every value still in it: the
  ballistics lecture's page is 1.7 MB instead of 2.2, the Sweeps examples 1.2-1.3 instead of 1.4-1.5. Pages saved
  before open as they did.
- **Clearer words in a first look (the first-user pass):** "1 check" (was "1 checks"), and in Hebrew a count of one
  reads in the singular ("קובץ אחד", not "1 קבצים"); a path in a Hebrew message keeps its order; the built-in
  templates' names in Hebrew; one Hebrew word for a multirotor; the Decide question's values and scenarios read left to
  right in Hebrew.
- **Opening a .dbc by itself** says what it is for: open the CAN log, the .dbc in its folder is used by itself (it said
  "Unsupported file type").
- **Command line:** `check` on a recording whose folder's `checks.json` was made for other recordings says so in one
  line (as Checks in the app shows nothing to judge), instead of an error per check; a failed limit reads "above the
  upper limit" (was "above hi") with times like "120.8 s"; the help has no internal task codes and every argument
  says what it is.
- **The work's name is whole in the top row** ("Untitled" was cut to "U…" at 1280 px); the Search box drops its key
  hint first.
- **A window 800 px wide fits.** The top row's buttons narrow (Live by its icon) instead of the work's name and the
  search being drawn over File, and the playback row takes a second line - nothing scrolls sideways, in English and
  Hebrew.
- **Kind of vehicle for the automatic checks.** Settings ▸ Events found by themselves ▸ *Kind of vehicle* - aeroplane,
  multirotor, missile or ground vehicle - sets the attitude, angle of attack, load factor, rate and speed limits and the
  model's check for that kind at once (each still yours to change). Kept with a recording's thresholds file, said in
  Checks and in the report's words. Old settings and files stay *Generic* - judged as before.
- **CAN: Vector `.blf` and ASAM `.mf4` logs, and CAN FD lines in `.asc`.** A BLF or MF4 bus log opens with the
  `.dbc` beside it, as a candump log does; an MF4 measurement file opens its channels with no `.dbc`; a file cut short
  keeps the frames before the cut and says so. BLF and MF4 need the optional `[can]` part (`pip install
  "signalviewer[can]"` - python-can and asammdf, not in the installer or the portable packages); without it the app
  says what to install. CAN FD lines in Vector `.asc` logs are read everywhere.
- **A formula can bridge a gap.** *Create signals ▸ Formula ▸ Missing values ▸ Bridge the gap* draws a straight line over
  an input's missing stretch (a state holds its value); the new signal is marked with the gaps bridged.
- **A slow device's replies are paired.** A message stream has *Reply within (s)* in its framing (0.5 s when empty): a
  device that answers in 0.7 s gets its latency and its unanswered requests, kept with the session.
- **A side file of parameters.** `<recording>.params.json` beside a recording, or a `params.csv` in its folder (a `file`
  column and a column per parameter), gives the run's parameters - in the Log panel, Compare's two runs and the Runs
  matrix, ahead of constant signals and numbers in the file name.
- **Report templates to a file.** *Export my templates…* / *Import templates…* in the report's Insert library move your
  report templates and parts as one file, to send a colleague.
- **A layout template carries your groups of signals** (by signal name), made again when it opens on another file.
- **Notes are drawn on the interactive HTML report's plots.** A note on a plot (a moment or a stretch) is a dashed line,
  or a shaded stretch, with its text at the bottom of the plot - as in the PDF and Word reports. Before, the HTML report
  only listed the notes under its summary.
- **`report --template` makes the template's written report.** A template saved with the report you wrote in the app
  now makes that report from the command line too - of all the files together when the template has several slots
  (as the ballistics lecture) - instead of only the report of its tabs.
- **State names on report plots no longer overlap.** On a plot of a flight mode (or any state) in the HTML report, the
  PDF, Word and the decks, each name stays over its own stretch: a short stretch shows "ALT_…" or nothing instead of
  writing "LOITER" over "ALT_HOLD". Click the plot in the HTML report and the legend names the state at that moment in
  full; zoomed in, the state in force is named at the left edge.
- **A sharp map for a short flight in the report.** The map page of a saved report chooses its zoom levels from the
  track's size: a flight of a few hundred metres gets map tiles at zoom 16-18 (it got 13-14, stretched and blurred), drawn
  from the same offline map; a long flight keeps the levels it had. The map picture in PDF and Word and the 3D ground
  are sharper for a small track too.
- **The map and 3D pages of a Hebrew report are in Hebrew.** The time reads "12.30 ש'" (it read "s"), and the line at the
  bottom (what the page holds, the map's sources) is in the report's language.
- **A lecture deck no longer shows eight plots in a row.** In *Lecture*, a section's first two plots get a slide each
  and the rest share one slide of small plots (the ones past six are named in its notes): the end-to-end example went
  from 34 slides to 20, the ArduPilot flight from 22 to 16. *Short* is unchanged.
- **Hebrew decks read right.** A plot slide's title is its section's name and the plot's own title (signal names, units)
  is on the line under the plot, so "[Pa] BARO[0].Press · ההקלטה" no longer appears; a line in Hebrew that holds a
  signal name runs right to left in the HTML deck as in PowerPoint, and the slide number reads "3 / 16".
- **Completing a column name in a Sweeps formula no longer scrambles what you type next.** Pressing Tab on a suggested
  name and typing straight on (" * 2") could put the characters in the wrong order ("energy_wh 2 *"); the caret is now
  after the completed name before the next key is read.
- **The automatic report reads better in Hebrew.** The line under each closed section runs right to left even when it opens with a file or signal name; the trajectory table gives its units in the report's language and the highest and lowest altitude also relative to the start.
- **Undo and Redo on the decision page.** On a Sweeps decision page (the study across working assumptions, saved as HTML), trying a proposal that loosens the limits, typing a limit, leaving a case out or pressing Reset can now be undone and redone: ↶ / ↷ in the page's bar, or Ctrl+Z / Ctrl+Y (Ctrl+Shift+Z). Dragging the tolerance slider is one step.
- **Presentations that fit their slides.** Nothing goes past a slide's edge any more: the PowerPoint measures its text and tables and makes the text smaller or cuts a long table to the rows that fit ("… 12 more" in its last row), and the HTML deck fits each slide to the screen the same way. Plots are drawn larger, so their labels can be read from the back of a room; each plot's slide is named after the plot instead of repeating its section's name; a short deck's slide without a plot shows its points and its table instead of one line; Hebrew tables read right to left; formulas in the text show as characters (ρ, v₀², θ) instead of LaTeX.
- **A Sweeps table gets an automatic report too - before you ask it anything.** New part `[[sweep auto]]` (and `[[sweep]]` on a table with no goal or limit set yet): the best parameter set by its worst case over the scenarios and how often runs failed, then what moves each result (how much of its spread each parameter and each scenario explains, with the mean per value drawn), the failures and where they happen, the sets that hold up (worst cases ranked, how many no other set beats on every result - directions guessed from the names and said so) and what to try next (a best value at the edge of the range, combinations never run). The *Automatic report* adds it for every table open in Sweeps; from the command line `signalviewer-cli report --auto --sweep results.csv`, alone or beside recordings. Example: `examples/sweeps/drone_tuning_auto_report.html`. (AR 4)
- **The report's map opens on the whole track.** A map in a saved report that opens folded showed only the middle of the track when unfolded (it was sized before it had a size); it now fits the track when it is first shown, until you move it. The 3D map page fits the track to its frame the same way. The automatic report no longer plots a latitude and a longitude as two lines beside the map that shows them. (AR 2, AR 3)
- **The automatic report opens on its answer.** New ready-made part `[[answer]]`: one sentence worked out from what the report found (how many problems, the largest with a link to it, the warnings - or that nothing was out of the ordinary) and *At a glance*, the key numbers (duration, distance, highest above the start, fastest, the mode most of the time, the requirements met). The automatic report, the ready reports, the templates and `signalviewer-cli report --auto` start with it in place of the table of contents. (AR 1)
- **The report as a presentation.** *Export ▸ Presentation* makes a deck from the same report: *Short* (the answer and one slide per section with its key plot) or *Lecture* (every section's points, formulas and tables, each plot on its own slide, the full text in the speaker notes) - as slides in one offline HTML page (arrows, full screen, notes, print) or as an editable PowerPoint file, in English or Hebrew. Also from the command line (`--format pptx`, `--deck lecture`). The ballistics lecture comes with its slides. (RP 8)
- **The map in the HTML report looks like the map in the app.** The map's page (in a report, a replay page or its own HTML file) now colours a track by a state with its key or by a value with a colour scale, marks a target, impact or waypoint with the points it held numbered and its line and distance from the vehicle, puts the log's events on the tracks, draws two signals as arrows along a track and shows the height profile when the map had it. Its footer says what only the app shows (the video and the cockpit view). (RP 6)
- **Every example's report answers on its first screen.** The 13 examples' reports open with their question and its answer in two lines (the verdict and what to do; the ballistics lecture with what the students will learn); the details stay folded below, and the table of contents that only repeated the folded headings is gone. (RP 7)
- **A states strip per tab, with as many states as you need.** The band of states above a tab's plots takes more states: *+ state* adds one (a control mode beside the flight mode), a lane's menu moves it up or down, and *Copy the strip to* puts the strip on another tab or every tab. A report, a picture or a replay page of the tab now shows the strip too (it was left out): once above a stacked tab, on each plot of a grid. (RP 10)
- **A tab in the report looks like the tab.** A tab laid out 2 by 2 or 2 by 3 that you put in a report is 2 by 2 or 2 by 3 in the HTML, with the tab's column widths; a narrow window shows one plot a row. In PDF and Word such a tab is two plots a row. (RP 5)
- **The chain in one line.** New report part `[[chain strip]]`: the stages of the guidance-navigation-control chain in order (6-DOF → model → sensors → navigation → guidance → control → actuators → mixer), each with a dot for its worst finding and a link that opens its section. It heads the end-to-end example's report and the ready *chain* report. (RP 4)
- **What to look at leads to each problem.** Every finding in a report's *What to look at* has a *details* link to the section that found it (the stage itself, not the table that also lists it), which opens there; *and N more* unfolds in place. New in the report's text: `> [!MORE] title` folds the lines under it in the page (printed, PDF and Word show them). (RP 3)
- **A saved report reads in a minute.** The page opens on its answer (What to look at); every section, and every subsection in it, is folded to one line with a coloured dot for the worst it holds and its first sentence. A click opens it; *Open all* / *Close all* at the top; a link to a heading opens its section, and printing opens everything. The end-to-end example's report went from 15 screens to one: each stage of the chain (6-DOF, model, sensors, navigation, guidance, control, actuators) is a line that opens to its table and plots. The preview while writing, PDF and Word stay fully open. (RP 2)
- **A command, its execution and their difference: the difference on its own axis.** The end-to-end report's plots of a loop against its command now show the difference on the right axis (it has other values). In the app, a difference you create from two lines of a plot goes on that plot's right axis by itself. (RP 9)
- **Report plots read right.** A state such as a flight mode, drawn beside values, is now a band of its states above the plot in the app's colours (the HTML, PDF and Word alike), not a line of numbers on the values' axis. A plot's title no longer breaks the report's outline. The verdict marks (sound, limitation, error) are coloured dots that show in every font. (RP 1)
- **Signals at different rates in one CSV table.** A table with one time column where each row holds only the signals that came at that moment (the rest empty) now opens with every signal on its own samples: a 1 Hz altitude in a 50 Hz table is 1 Hz, not dots with gaps between them, and a fast signal skipped where only a radio packet came has no holes. A real dropout of a dense signal stays a gap, and so does one of a slower signal. *Import options → Signals at different rates in one table* turns it off. The new example folder `examples/multirate/` has one recorder written three ways (HDF5, a CSV with a time column per group, and the empty-cells table) with a README on how to record signals at different rates. (FI 18)
- **F5 no longer reloads the window in Sweeps or Report.** Only Recordings caught F5 / Ctrl+R; in Sweeps they reloaded the whole window, and when that reload could not read the app's files it showed *Signal Viewer did not start*. Now F5 refreshes the Sweeps table and never reloads the page. That page also stopped blaming a new WebView2 for missing files: it says whether the app's server stopped or its files are missing, and to start Signal Viewer again.
- **Keyboard and contrast.** Menus work with the keyboard: the first item is focused when a menu opens, ↑ ↓ Home End move, → opens a submenu and ← returns. *Help ▸ Examples* has real group titles that a screen reader announces. A step of an example's guide line takes the keyboard (Enter runs it, Esc closes the line), unless you are typing in a field. In the light theme a state lane's stretches are outlined, so pale states (yellow, pink, light blue) keep their shape on white. (FI 14)
- **One Hebrew vocabulary.** The Hebrew interface, reports, examples and guide use one word per idea (סיגנל, עמדת ניסוי, בתים, עלרוד…). A checks file can name each requirement in Hebrew too (`"names": {"he": "…"}`): a Hebrew report and the app in Hebrew show it, CI keeps the English name. The examples' requirements have Hebrew names. (FI 13)
- **No pieces of trail left behind when the time moves.** Moving the time slider back and forth on a 3D map could leave stray pieces of trail where the vehicle had been. When the time lands where a vehicle has no position (before its start, after its end, or in a gap in its GPS), the glow of its last 10 seconds and its line to the ground now go with it. (FI 17)
- **A map opens with its whole track in view.** The 3D view's fit stands as far back as the view's narrower angle needs: a wide, short map pane showed the CAN example's drive with its far end cut, and a small flight looked like a speck from 1.5 km. (FI 2)
- **A scaled signal shows its new unit.** A plot's scale (a template's knots × 1.852) puts km/h on the axis and after
  the value; a scale that is no known conversion is written beside the unit (`kn ×2`).
- **End to end is offered only for a real chain.** *Found in this file* no longer claims a guidance-navigation-control
  chain on a pump's bench run or on loops alone: it needs a guidance stage (an altitude, speed or course loop, a
  guidance group, waypoints) or a truth with a navigation solution; the chain's ready report follows the same rule.
- **A template keeps a plot's own settings.** A histogram's bins and percentages, the contours' bands, a
  spectrogram's top frequency, the axes' limits, the legend's place and the spectrum's order marks (their speed
  signal found by name in the next file) come back as saved; older templates open as before.
- **Command / response pairs across groups.** A group of commands pairs with the one signal of that name in another
  group - Simulink's `cmd.pos_cmd` / `plant.pos` - and ArduPilot's `CTUN.DAlt` / `CTUN.Alt` and `DCRt` / `CRt` are
  pairs: the servo example and the flight log now show their tracking in `[[tracking]]` and Checks.
- **A measurement in whole units is no longer read as a state.** A temperature in whole degrees or an altitude in
  metres with a few levels stays a value when its unit (`[degC]`, `[m]`) or its name (temp, alt, pressure...) says
  so; a state's own word (mode, gear, status...) keeps a state a state. Right-click ▸ *Read between samples as* still
  corrects either way.
- **Short bursts are found whole.** A burst of up to a quarter of a second - 25 samples at 100 Hz - is one spike from
  its start to its end; before, a 0.2 s burst at 100 Hz was missed, and one noisy sample could split a burst so that
  no piece of it counted.
- **Files with no common time are no longer called "the same".** `[[differences]]` on two recordings whose clocks do
  not overlap says so, with each file's time span, and points to *Align time with another file*.
- **A CAN multiplexer's switch is no longer judged as a signal.** The DBC's `M` signal (which page a frame carries)
  is marked as the switch; Checks no longer warns that it oscillates.
- **An example's guide line is one short sentence.** What it shows and the next step fit on one line, the step count
  is dots, and the longer explanation is the line's tooltip.
- **Messages: text streams in the report, decoding templates that travel with the files.** `[[messages]]` on a port's
  NMEA-like text gives a table per sentence id (count, rate, period, the bad checksums) instead of "no messages"; the
  GPS example's report shows it. A `.svdecode.json` beside the recording is offered as the file opens, and a layout
  template keeps the message streams of its files - opened on the next recording, it decodes them by itself.
- **Captures and raw dumps open as byte signals; messages decoded from the command line.** A `.pcap` / `.pcapng` gives
  one signal per UDP or TCP stream (each byte at its packet's time); a `.raw`, `.dump` or a `.bin` that is not an
  ArduPilot log gives one signal of bytes. `signalviewer-cli messages` decodes a byte signal by a structure or a
  decoding template, writes the recording, and fails a CI job when messages are bad (`--max-bad`, `--junit`).
- **Messages: import the definition you have.** Step 3's library menu imports a C header (structs, bit fields, arrays,
  ids from `#define`s), an ICD table as CSV (columns by their names, any order) or a MAVLink XML (wire order, enums,
  and MAVLink's own CRC with crc_extra). What the file does not say of the frame is taken from the frame the app found.
- **Messages: wider lengths and ids, layouts by a mode byte, arrays.** A length of 2-4 bytes in either order (a
  2-byte one found by itself), a 2-byte message id, one id whose layout a mode byte chooses (*if byte … = …* beside
  the message), and arrays - a field repeated a number of times or as many as another field says (satellites in view),
  each element a signal of its own.
- **Messages: the sequence counter and the device's time.** A field can be marked as the sequence counter (any width,
  wrapping) or as the device's own clock - a proposed structure finds both by itself. The recording then has the
  messages missing before each message and the delay from the device; the panel says how many were missing or
  repeated, the largest delay and the device clock's drift in ppm.
- **Messages: what the timing shows, in words.** Beside each message in the list (step 4), from all its messages: one
  rate (every 20 ms, its jitter), two rates, bursts (5 messages 2 ms apart, every 108 ms) or no steady rate - and the
  gaps where messages were lost, with how many. The same words are on its interval histogram (*Message timing*); the
  serial-link example opens the RX timing in its second step.
- **Messages: find bytes, and the messages as a table.** *Find bytes* looks for a pattern (hex, `??` for any byte) in
  the whole stream: how many places, how regularly, the message each one is in, the first places with the bytes
  around them. *Save the messages as a table…* writes every message as a CSV row - time, message, id, length, status
  and its bytes in hex, the bad ones included.
- **Messages: links with byte stuffing.** SLIP, HDLC-like (7E / 7D: PPP, many radios) and COBS links have no header to
  find - their delimiters frame the packets and their escapes change the bytes inside. They are now found by
  themselves, the stuffing undone before the messages are read (the values as sent, a CRC over them found), or chosen in
  *Framing ▸ Stuffing* and in the structure. A packet whose stuffing is broken is counted as a broken message.
- **Messages: any CRC.** A link whose messages end in a CRC that is not one of the seven fixed checksums read as having
  no checksum. Now the common CRCs are found by themselves - CRC-8, CRC-8/MAXIM, CRC-16 CCITT, XMODEM, KERMIT, X-25,
  Modbus, ARC, CRC-32, CRC-32C - and any other is given by its parameters in the structure (*Checksum ▸ CRC by its
  parameters…*: bits, poly, init, reflected in / out, xorout, the byte order on the wire). A *to byte* beside *from
  byte* says where the covered bytes end when the checksum does not cover everything before it.
- **"Where it would land if it fell now" offers every track on the map.** On a map with many objects it offered only
  some of them (on the Ballistics example two of the four flights): a track whose name says neither truth, navigation
  nor receiver was left out silently. Now every track of every open file is offered and ticked; an object that cannot
  be continued - a marked point (target, waypoint, impact), one with no altitude, a prediction itself - is still
  listed, greyed, with the reason beside it. *All* / *None* is one click, the points of all the chosen objects come in
  one step (one Ctrl+Z takes them off the map), and the message's *Undo* removes the signals made as well.
- **Country borders and names on the 3D map.** The 3D map now draws what the flat map did: the dashed country
  borders, lying on the ground, and the names of countries and places (in the app's language, more as you come
  closer) over the offline map and the satellite photos. The *Borders* switch of the *Map* background picker turns
  both on and off, for the flat map and the 3D map together.
- **The examples, rebuilt (EX): 17 examples, each a short finished story of one area.** Help ▸ Examples is now six
  groups, in one style ([the examples](docs/examples/index.md), in Hebrew too). An example opens on a **prepared
  layout in your language** - its tabs, its map, its written report - with a **guide line of two or three steps**
  whose buttons do the step, ending in the report; every one has a page in the docs with "try it on your own data".
  - *First look*: **a flight log, start to finish** (the track in the colours of the flight modes, 3D, the attitude
    view, the health check that finds a loose propeller, the report) and **a pump on a test bench** (a new run in
    Parquet: five requirements drawn as limits, two failing from one cause - a worn impeller - and the efficiency
    made by a formula).
  - *A model against its requirements and reality*: **a simulation against its requirements** (a Simulink servo and
    an HDF5 process model, each judged), **a model against its flight** (two clocks aligned in one click, the
    differences ranked), **guidance, control and navigation - end to end** (one recording of an autopilot's whole
    chain on four tabs - the path with its waypoints, the attitude view, each loop against its command, the navigation
    against the truth; the guide shows the events found by themselves and continues the track to the ground; the
    report has the final table of every stage), **a bridge inspection - simulation and field test** (the two paths
    and what the vehicle believed on the 3D map and from above; the guide puts the bridge's 3D model and the points
    to photograph on the maps; the report has the mission, the model against reality and the physical model from
    the flight) and the ballistics lecture.
  - *Find what went wrong*: **a fault in one of three flights** (a third run - the fix, flown - shows the cause is
    the motor's headroom, not the payload: What changed?, the Runs matrix, conditions) and **an engine on a dyno**
    (its map as contours, and a new run-up at 2 kHz: the spectrogram, the spectrum and the envelope find a mount
    resonance and a bearing defect).
  - *Bytes, messages and buses*: **a serial link, from bytes to signals** (five recordings: both directions in one
    signal, structure files, bit fields and states used in conditions, a battery controller with CRC-16 and a 24-bit
    field to repair by hand, the link's next day compared), **a GPS receiver under a bridge** (NMEA as a recording,
    the fix lost and found by its checks, the serial port decoded), and new: **a CAN bus with its DBC** (a candump
    log: named signals with units, value tables, a multiplexed message; a wheel-speed sensor drops out).
  - *Reports*: **a report and its template** - the written report, kept as your template, a Sweeps table added.
  - *Many runs (Sweeps)*: the settings that hold in every scenario, a tuning and its working assumptions, a folder of
    recordings (and a Monte-Carlo folder), a smart sweep on your PC (and one gain set for three drones) - each now
    with its guide line.
  - The welcome screen's six cards: the flight log, the pump, the model against its flight, the fault in three
    flights, the report, the working assumptions.
  - The older entries left the menu (a drone flight, the same mission flown twice, three car runs, the process plant,
    cruise control, Monte-Carlo, one tuning at every payload, three drones, messages to signals, one link recorded
    twice, the three report templates): what each showed is inside one of the examples above; their files are still
    in `examples/`.
  - Along the way: a condition on a state's text (`{Mode} == "AUTO"`) on a file without that signal says the signal
    is missing instead of an error; a report value of one file among several (`{file.csv:Roll}`) works from the
    command line; an HTML report with a contour or histogram plot draws its other plots too; a report's `{{ }}`
    value finds a signal by its name without the unit, as the command line does.
- **Reports to open on the site.** The Gallery opens with whole reports the app made of its examples - the ballistics
  lecture (English and Hebrew), the Sweeps decision page, the Across report - live in the browser.
- **A ballistics lecture, ready to teach (BL): a model, a firing, and the report the app makes.** Help ▸ Examples ▸
  *exterior ballistics - a model against a firing (lecture)* ([guide](docs/ballistics.md), in Hebrew too).
  - *The model* - `examples/ballistics/ballistic_model.py`, a point-mass exterior-ballistics model short enough to read
    in class (standard atmosphere, drag against Mach, wind, Coriolis, RK4 to the ground); it runs by itself with numpy.
  - *One shell flown four ways*: in vacuum (against the closed-form parabola), by the model under test, as a radar
    measured it, and by the model given the measured wind - on the 3D map, from the side, speed / Mach / drag, the
    model against the measurement, and the model's own checks (the analytic difference, the energy balance).
  - *The report* comes with the example (Report ▸ preview, PDF, Word, HTML; English and Hebrew): what is checked and
    how, the equations, the trajectories, the key numbers, the miss and its reasons, questions for the students. The
    same report from the command line is in the folder (`lecture_report.html`, `lecture_report.he.html`).
  - *A firing table* for Sweeps (`firing_table.csv`): elevation × muzzle velocity × air - where the best elevation is.
  - A report made from the command line now draws `[[plot xy X, Y]]` as the app does.
- **The maps' trail, the attitude view and Continue to the ground (MV).**
  - *The Trail slider is always under the time slider* (as in Tacview), for every map of the tab: left - the object
    alone, between - the last seconds, right - from the start up to the object. **Whole track** beside it (pressed to
    begin with) draws all of each track; moving the slider leaves it.
  - *The trail goes with the map into the report*: the picture (PDF, Word, PNG) draws only the trail set, the rest
    faint when *The rest faint* is on; the map and 3D pages of an HTML report start on it and have the same slider and
    *Whole track* under their time slider (instead of the toolbar's whole / 60 s / 20 s).
  - *The attitude view draws each object as its own kind* - aircraft, UAV, multirotor, missile, ship, vehicle. Changing
    an object's icon used to leave the same small aircraft.
  - *An attitude view opened on its own offers the map's objects*: **Use the map's objects (N)** beside *+ Add an
    object* brings the objects already set on the maps, with their sources, colours, icons and the reference.
  - *Where it would land if it fell now* asks **which objects** when the map has several tracks (the physical model,
    the GPS, a navigation solution…): a box per object, all ticked - and adds only the impact point on the map, no
    plot of its own. It is now the map's one command of this kind: the separate *Continue to the ground* left the
    menu (at the end of a cut recording the point is where it came down; *End to end* still draws the whole fall).
  - *The fall is more exact*: it is flown in the **standard atmosphere** (the density falls with height as in ISA, as
    the lecture's model), and with the ballistic coefficient left empty **the drag is estimated from each track
    itself** - from how fast it loses its energy; the message says the value found (0: no drag; a track under thrust
    shows no drag and falls without one).
- **An inspection mission end to end (IN): the structure on the maps, the Mission stage, the model against
  reality.** For a vehicle sent to inspect a structure - a bridge, a mast, a tank - planned in a simulation and then
  flown ([guide](docs/inspection.md)).
  - *A site file beside the recording* (`<name>.site.json`, or one `site.json` for a folder): the structure's bodies
    (a footprint between two heights), the points to inspect, the sensor's range and field of view, the distance to
    keep. *End to end* puts the bodies and the points on every map; **an area place with a top height is a body on the
    3D map** (Places ▸ edit an area ▸ *Base height*, *Top height*; GeoJSON and KML with heights are read and written).
  - *End to end has a ninth stage, **Mission***: which points the sensor really saw (in range, in the field of view,
    from the front of the surface, nothing in between, a photograph taken) and why each of the others was not; the
    nearest to each body, when, and for how long inside the distance to keep - nearer than the vehicle's own size is a
    collision; and, with the truth and a navigation solution, **what the vehicle believes it inspected against what
    it did**. In the report: the points' table, the coverage and the distance over time, the path on a map with the
    structure. With several recordings (Monte-Carlo runs): one row each and in how many the coverage was reached and
    in how many there was a collision, with the 95 % interval.
  - *The model against reality* (Report ▸ library ▸ End to end; `[[chain fidelity]]`): the simulation opened first,
    the test second - every measure the chain takes of an element both have (each loop's delay, error, overshoot;
    each actuator's rate and time at its stop; each sensor's noise, bias, gaps; the navigation's error; the level the
    thrust works at; the mission), the ones more than 30 % apart first, each with what in the model to check.
  - *The physical model from the flight* (Report ▸ library ▸ End to end; `[[chain identify]]`): the vehicle's physics
    fitted from the recording itself - thrust per unit of command and the command that holds the weight, drag forward
    and sideways, each axis's authority and damping, each loop's and actuator's time constant - each with its 95 %
    interval and how well the relation holds on the part of the recording the fit did not see; what the recording
    does not move along enough is said to be not found. With the simulation first and a flight second: **the factor
    to put on each parameter of the model**, what it usually means, and the corrections as data to apply.
  - **A 3D model at a place (OBJ, STL)**: a map's menu ▸ Places… ▸ *3D model from a file…* - the file's point
    (0, 0, 0) is put at a latitude, longitude and height, with a heading, a scale (metres, millimetres) and the up
    axis; drawn as the mesh on the 3D map and as its outline on the 2D map and in the report. A site file takes
    `models` too: the mission's distance and line of sight are then judged against the mesh itself (or it is only
    drawn: `"look": true`). The bridge example has a detailed bridge. STEP / IGES / glTF: export as OBJ or STL.
  - *The mission in the report ends with the structure and the path in 3D*: a picture in a PDF / Word file; in the
    page a scene to turn, with a time slider and the navigation's error drawn.
  - *An end-to-end report opens with what is checked, and how* (`[[chain method]]`; first in the ready *End to end*
    report): the principle - each stage judged on its own against the stage before it - then per stage what is
    checked, how, against which bounds (the ones in force), whether the recording has it and what to record when it
    does not. The same for any vehicle.
  - *A recording that ends in the air*: with no drag in a parameters file, the fall to the ground now uses **the drag
    the recording itself shows** (fitted from its forces and speed), and the report says which drag was used - the
    model's, the fitted one, or none.
  - *The example* **a bridge inspection - simulation and field test** (Help ▸ Examples): a multirotor around a bridge,
    the simulation, twelve Monte-Carlo runs and the field test, where no GPS under the deck and steel near the compass
    make the vehicle believe it photographed points it never saw.
- **A pass over every area as a first-time user (AU51): what was broken, unfinished or unfriendly in the existing
  features.** Nothing new to learn - the same controls, now doing what they say.
  - *Plots:* switching a plot from X-Y or Map to another type keeps the X signal as a line; saved sessions and the
    restore after a reload keep the **zoom and the cursors** (not carried to another recording by *Apply to other
    files*); the stage bar wraps on a narrow window instead of cutting off buttons; *Rename the plot…* also for plots
    with several lines; the Inspector refuses an empty or zero Scale and a lower limit above the upper one, and shows
    the line width it kept; *Save as an interactive page* has its own dialog title.
  - *Formulas and new signals:* an unknown name is suggested the way it can be typed (`{Speed [m/s]}`); `and`, `or`,
    `not` work between conditions; `if` / `else` point to `where()`; the Low-pass / High-pass cut-off starts at a
    value that fits slow data; a result with no values says so; in Hebrew the formula buttons are no longer mirrored;
    Export recording checks its condition before asking for the file.
  - *Checks and Compare:* the **"not following" check no longer shades a whole run** when command and response differ
    only by noise - its threshold never goes below 3 times the pair's own sample-to-sample noise, so only the real
    stretches are marked; Compare says why two runs cannot be compared (they do not overlap in time) and keeps both
    files' parameters in view; Checks ▸ *Open Settings* lands on *Events found by themselves*; the Found bar's *End to
    end* chip grows with its label; the 6-DOF tab no longer puts the stage's ✖ on every plot.
  - *Files and the shell:* **Settings search really hides** what does not match; after a reload the work keeps its
    session name and unsaved mark; opening a session over unsaved work asks first; a CSV with no header row keeps its
    first row as data (Col0, Col1…); a CSV that is not UTF-8 is read as Windows-1252 instead of showing `�` in names;
    Import options says so for an empty file; the top bar's Search no longer covers File at 112% / 125% text size;
    Clear everything no longer leaves "not found" errors; save dialogs say what to do in an empty folder.
  - *Sweeps:* the report no longer fails when a point plot has a text column on an axis; a table with duplicated column
    names opens (`name.1`, `name.2`), an empty or header-only one says what to do - also when a study is already open;
    with many tables open their tabs scroll and the top bar stays whole; in Hebrew a limit such as
    `roll_error_deg <= 5` reads left to right; the Columns table is readable in a narrow window; a table with no
    parameter column says the Results step needs one; a text column is guessed as a scenario, not an output; the
    report's *Sets on screen* matches the table.
  - *Maps and 3D:* the Attitude plot draws when the first object is added after choosing it; the map background picker
    scrolls inside a short plot (*Keep this area offline…*, *Add a map…* always reachable); when an online layer or
    your own tile server cannot be reached the status bar and the picker **say the offline map is shown**, and adding
    a tile server warns when it does not answer; the relation box shows `0°` and `0 m`, not `2.441e-4°` and `-0 m`;
    the Story button turns into *Stop* while it plays; the Place dialog says a position is needed.
  - *Messages and Live:* the Live mode settings scroll inside a short window (Listen always reachable) and Esc closes
    them; **a link recorded live as bytes is framed like the same bytes from a file** (the edges of received chunks no
    longer pick a wrong header); a structure header that is not hex is refused; Live errors name a missing serial port
    once and refuse a name that is no connection; *Name your signals* and *What can it do?* fit their dialogs.
  - *Report:* a `{{ }}` value with a name the page could not resolve shows the real reason (*Unknown signal… Did you
    mean…*); `[[tracking | tol xx]]` says the option needs a number. The Report screen **stacks its parts in a
    window 1100 px wide or narrower** (they were three strips a third of the height); with no recording open it says
    so and what to do; a Hebrew report says a failed requirement and what to record for a missing stage in Hebrew; a
    logo that cannot be used shows its reason in view; a saved PDF / Word's path stays on screen 12 s.
  - *Closed after the pass:* creating a signal says **"Made X" with an Undo** that deletes the signal and its plot line
    together; the Time axis message with its Undo stays until dismissed or the next change of the workspace; the start
    card goes away once something is plotted; a histogram of a state signal labels its bars with the state names, and
    *Use as X axis* on a state signal says why it cannot; a short, narrow plot with many signals puts their names beside
    the plot so the curve stays visible; *Open last work* brings back the session name and the unsaved mark; a Sweeps
    report chart that cannot be drawn is replaced by a line saying which columns and why; **a CSV that is not UTF-8
    with Hebrew letters in its first lines is read as Windows-1255** (otherwise Windows-1252); a short headerless
    semicolon file with decimal commas keeps its first row; Compare's "the runs do not overlap in time" is in Hebrew
    too; the *Objects found* and *New place* dialogs have side padding. Docs: the GPS NMEA, end-to-end report and
    fall-shadow pictures are in their pages; features and limitations follow the round.
- **The automatic report, read as the person who receives it (AR51).** Made on ten recordings, in English and Hebrew,
  as a page and as a PDF, and read as pictures:
  - *Nothing empty:* sections with nothing to say (the automatic check, the scenario, special moments) are left out, and
    a `checks.json` made for other recordings no longer adds an empty *Requirements*.
  - *A delivered file has no editing hints:* "(| top N for more)", "choose another with | ref NAME" and the like stay in
    the Report's preview; a PDF, Word, saved page, Confluence page or command-line report leaves them out.
  - *Hebrew:* **a Hebrew sentence that opens with a file or signal name is laid out right to left** (page, PDF, Word);
    the requirements table has one unit style; counts read right ("1 step", "1 error, 2 limitations") in both languages.
  - *Plots in PDF and Word:* a stretch's plot scales to the stretch with its limit lines in view, a state's axis has
    whole ticks, the legend moves off the data, the time axis says *Time [s]*.
  - *Several runs:* the title says "N runs (first … last)", the lines are labelled by run only, and a signal is named as
    setting the runs apart only when the difference is more than noise - otherwise the report says none does. From the
    command line a notes file among the recordings is skipped by name and the report is of the rest.
  - *What is in it:* two files with the same signals share one statistics table; constant signals take no plot slot and
    are marked; a free-text log (MSG.Message) is not the scenario; a column with no values is named instead of "no
    missing values"; "and N more" where a list is cut (changes, oscillating signals); the fastest speed says it is
    computed from the positions; one number style per table row.

## 1.50.0 – 2026-12-09

**Highlights:** the automatic report on any recording - the verdict against the requirements, the app's own check, every signal plotted and each signal's mean in each phase; several runs in one report - side by side, and what sets the runs where a result is different apart (from the recordings, or a Sweeps table's columns); the automatic report from the command line; a track continued to the ground after a log cut in the air, and its shadow - where it would land if it fell now; events marked as findings in the report; the report's panels sized by dragging; the guidance-navigation-control chain checked end to end, each stage on its own - the 6-DOF, the model's data (aerodynamics, inertia, CG, thrust) for physical sense, sensors, navigation, guidance loops and the path against its waypoints and target, attitude and rate loops, servos and the mixer - with a tab per stage, a report whose final table says which part has errors or limitations, and a guide of what to record at each stage; the end-to-end example with a fault in every stage; copy any text the app shows; *What can it do?*; the trail under the timeline.

- **The automatic report is everything found - on any recording, not only a flight log.** One click (Report ▸
  *Automatic report*) now also writes: the **verdict against the requirements** first, when a checks file is beside the
  recording; **the automatic check** - what Checks finds by itself in each file (a flight log's vibration, GPS, battery,
  EKF and motors; any file's values that are not numbers, oscillations, commands and their responses; your own rules),
  a row per finding and when, as the new part `[[health]]`; and the **chain's final table** when two stages of the
  guidance-navigation-control chain or more are recorded. A bench or engine recording with a phase column gets a table
  of **each signal's mean in each state** (time-weighted, on every sample), and **every signal is plotted** - those of
  one unit that show in one range together, eight plots (`[[overview | plots N]]` for more or fewer; the option was
  documented and refused before).
- **Several runs in one report: side by side, and what sets the different ones apart.** With a few recordings open,
  the new part `[[runs]]` writes a row per run - the signals whose mean differs most between the runs, a run far from
  the others marked - and plots those signals with every run's line. To understand **why a result is different in
  some of the runs**, write the result: `[[runs max Temp]]` finds the runs where it stands apart (the largest gap in
  the values), `[[runs max Temp > 60]]` takes the ones your rule names. Every other number of the runs - each
  signal's mean, maximum, minimum, spread and final value on all its samples, the recording's length, the file's
  parameters, the parameters in the file names (`| pattern kp_{kp}_wind_{w}`) - is then asked whether exactly those
  runs sit apart in it: first what separates them completely (*all above* / *all below*, the ranges do not overlap),
  then what leans clearly to one side; the result and the top signals are plotted with the different runs in one
  colour and the rest in another. A result that changes smoothly, with no group apart, gets what it rises and falls
  with instead (rank correlation). The report says the odds that a meaningless number separates so few runs by luck -
  it shows what goes with the difference, not its cause. `[[runs why]]` (five runs or more) finds the result by
  itself: the number that splits the runs most clearly into two groups. A ready report **Several runs** (three files
  or more) and the automatic report have them; keep your own with *Save as my report template…*.
- **The same question in Sweeps:** `[[sweep why COLUMN]]` / `[[sweep NAME why COLUMN > 3]]` asks a table of runs
  which other columns - numbers or text - set the rows where a column is different apart, on every row of the table.
  In a grid of parameters the answer is usually a corner: *the crashes all have kp = 0.1, filter = 40, strong gusts and
  the heavy payload - only 5 of the other 806 rows have all of these at once*.
- **The command line makes the report.** `signalviewer-cli report --auto run_*.csv --out report.html` writes the
  automatic report of the files together - the same parts under the same headings as the app's one click (`.html`,
  `.pdf`, `.docx`; `--lang he`); `--out` a folder gives one report per file; `--runs` the several-runs report;
  `--doc my_report.md` a report you wrote - Markdown with the ready-made parts, `[[plot A, B | 10..60]]` and
  `{{ max(A) }}` values. `signalviewer-cli why table.csv --result overshoot [--rule "> 5"]` asks a table file what
  sets the different rows apart (`summarize` makes such a table from a folder of recordings).
- **Every threshold of the automatic checks is yours - seen and set in the app.** Settings ▸ *Events found by
  themselves* now holds all of them, in parts: a command and its response, navigation, the 6-DOF's bounds (pitch,
  sideslip, the negative angle of attack and load factor, speed… were fixed numbers), **a sensor against the truth**
  (the bias that is an error for altitude, heading, speed, range and position; the delay and the gap that are a
  limitation), the path, actuators and the mixer, **a flight log's health** (vibration, clipping, GPS satellites and
  HDop, EKF variance, board power, the motors' balance) and any file's own check (oscillation, a response away from
  its command, a step's overshoot). A finding's sentence says the threshold in force (*Vibration above 25 m/s²*).
  The same thresholds judge everywhere - the Checks panel, *End to end*, **the report** (its `[[chain]]` and
  `[[health]]` used the defaults before, whatever Settings said) and the command line.
- **A magnetometer is compared from true north.** *Magnetic declination* (Settings, east positive) is added to a
  magnetometer's heading before it is compared with the truth's yaw - where the declination is 5° a sound
  magnetometer no longer shows a 5° bias.
- **An airframe that is not a conventional aeroplane.** *The model: judge the coefficients as a stable aeroplane's*
  (Settings) can be switched off: only what physics requires is judged then (mass, inertia, the CG's limits).
- **A recording's own thresholds file - shown and controlled in the Checks panel.** Checks ▸ *Thresholds of the
  automatic checks* says what judges the open recording: your Settings (and how many are not the default), or the
  thresholds file kept with it - `<name>.thresholds.json` beside the recording, else `thresholds.json` in its folder -
  with each number that differs from your Settings. From there: *Keep my Settings with this recording* writes the
  file (every threshold, so the recording is judged the same on any computer and in CI), *Take the file's into
  Settings*, *Write my Settings into the file*, *Remove the file*. The file comes before Settings, in the app, in the
  reports and in `signalviewer-cli report` (`--thresholds FILE` names one for every recording of the call). A report
  judged by anything but the defaults says so under the part: where the thresholds came from and each one that is
  not the default.
- **A signal's name with brackets can be written in a part**: `[[runs max VIBE[0].VibeZ]]`.
- **What to look at says a thing once.** A signal that spikes five times in four seconds, or six signals that spike in
  the same second, took all seven lines; they are one line each now (how many, from when to when, which signals), a
  largest error that the commanded-vs-actual part states with its numbers is not repeated, a line says how many more
  findings are below, and a note no longer carries two dots.
- **A short burst is a spike.** The recording's own flags looked one sample to each side: a pressure jumping for ten
  samples and back was in no list. A burst of up to a quarter of a second that leaves and returns in one sample each is
  flagged (the overview strip, Special moments, What to look at); a quick manoeuvre is not.
- **A state written twice is shown once** in the report (a mode's name and its number: *the same stretches as …*).
- **Fixed: a whole-number measurement taken for a byte stream.** An engine's throttle in whole percent, swept 10..100 at
  every speed, was framed as "messages" and left out of the report's statistics and plots; a signal that moves in small
  steps is a measurement.
- **The guidance-navigation-control chain, checked end to end - each stage on its own.** From the names alone the app
  finds the 6-DOF, its model data, the sensors, the navigation solutions, guidance loops (acceleration per axis,
  altitude, climb, speed, course - and the TECS speed weight per mode), attitude and rate loops, servos and a mixer, and
  checks each on every sample: the 6-DOF's bounds, jumps, gaps and energy; the model's coefficients, inertia, CG and
  thrust table for physical sense (a parameters file beside the recording, `<name>.model.json` / `.csv` / `.m`); each
  sensor's bias, noise, delay and gaps against the truth; each navigation solution against the truth, itself, its IMU and
  the IMU integrated with the GPS; how each loop follows (a response at its own rate limit is a limitation, a loop not in
  control in a mode is not counted); the path against its waypoints and target (passing distance, cross-track, miss
  distance); servos' delay, rate limit and saturation; the mixer's matrix fitted from the data and its type (quad X / +,
  hexa, octo, V-tail, elevon, conventional). Every element ends as sound, a limitation, doubtful, an error or not checked
  (with what to record). In the report: `[[chain]]` (or `[[chain guidance]]`, `[[chain table]]` …) writes a section per
  stage and the final table.
- **The end-to-end example has every stage now, with a fault in each** - an alpha excursion, a model coefficient with the
  wrong sign, a magnetometer 8° off, a GPS dropout, a navigation jump, a waypoint missed by 150 m, a ringing pitch-rate
  loop, a slow aileron servo, ailerons at their stops in the turn; the waypoints lie on the path flown.
- **Ctrl+K: a command before an ability of the map** - "template" + Enter opens the template library again (since
  *What can it do?* joined the list, its entry came first).
- **Continue a track to the ground.** A recording cut short in the air - a crash, a power loss - is flown on from its last
  state as a body with no lift and no thrust (gravity, and drag from a ballistic coefficient or the model's file) to the
  height it started from: the map's ⋯ ▸ *Continue to the ground (ballistic)…*, from the end or from any moment (the
  cursor), a red track beside the recording. *End to end* does it by itself when a recording ends in the air, and says
  where and when it lands.
- **Where it would land if it fell now** - the shadow of a track: for every moment, where a ballistic fall that began then
  would reach the ground - an impact point on the map that moves with the time, and the time to the ground in a plot.
- **The 6-DOF's mass properties over time** - thrust, Ixx / Iyy / Izz and the CG beside the mass in the recording guide
  and the example; checked: thrust never negative, the inertia physical at every moment, the CG inside the model's limits.
- **Mark an event as a finding** - ☆ on any event in Checks ▸ Events (a command not followed, a navigation jump…) or
  *Mark the warnings* at once: each becomes a finding over its time, listed by the report's `[[findings]]`; the ready
  report *End to end* has a section *The events marked as findings*.
- **The report's panels can be sized** - drag the lines between the library, the text and the preview (← → on a focused
  line; a double click puts it back); kept on this computer.
- **A report's PDF tables wrap long cells** onto more lines (a row as tall as its tallest cell) instead of printing
  them over the next column, and a long table goes on over the next pages by the lines its rows take. *What to look
  at* says a finding once when two parts find the same thing.
- **Name your signals: what to record at each stage, and what the app checks** - a table in the guide (and on the docs
  site), the model's parameters template, and six new rows to build a recording with: the 6-DOF's extras, sensors,
  guidance loops, attitude and rate loops, servos, the mixer.

- **Copy any text the app shows** in its own window too - values, signal names, findings, messages, the report: select
  it and Ctrl+C, as in a browser (the window had text selection off). Buttons, tabs and menus stay unselectable, so a drag
  over them selects nothing.

- **What can it do?** Every ability of the app on one page, by task (get data in, look, compare, check, many runs,
  bytes, report): what each does, where it is in the app, and *Show me* - its example, opened with its guided steps.
  From the welcome screen, *Help → What can it do?* and Ctrl+K, which now finds abilities by their words ("attitude",
  "trail", "report").
- **Prepare your recording** is a card on the welcome screen (Name your signals: which names make the app find pairs,
  objects, modes and navigation errors), beside the map of abilities, the tour and the guide.

- **The trail moved under the timeline, as in Tacview.** A *Trail* row under the time slider sets every map of the tab:
  off draws the whole track, on draws each track only up to where its object is now - the slider from no trail to the
  whole way, the seconds typed beside it, the rest faint if you want. It now holds at once (before Play or the first
  move of the time) and on a track coloured by the flight modes in 3D, which stayed whole before.

## 1.49.0 – 2026-12-08

**Highlights:** guidance, control and navigation end to end - one click lays the chain out, and the app marks by itself where a loop did not follow its command (or was not in control at all), where a command jumped and where the navigation disagrees with the IMU; a builder and a guide for naming your signals; angles from quaternions, an attitude view of every object, aim points and a Tacview-like trail on the map; a new end-to-end example; and a page for each kind of file people search for.

- **The documentation site is easier to find** (R2): a short page for each kind of file people search for - ArduPilot
  logs, PX4 logs, MATLAB / Simulink `.mat`, MCAP / ROS 2, CAN with DBC, large CSV / Parquet / HDF5 (*Open your
  files*) - and every page with its own description for search results.

- **Pictures of what only it does** (R1): the README opens with six of them at a glance, and guidance, control and
  navigation end to end has its own picture (README, the site's home page, *Name your signals*, the gallery), as has a
  folder of recordings summed up as one table.

- **A new example: guidance, control and navigation - end to end** (N13, Help ▸ Examples): every layer named the way
  the app finds it (modes, guidance with its waypoints and a target, control, actuators, a 6-DOF truth and its INS, one
  IMU) and three faults to find - a phase flown by hand (*not in control*, information), the INS's velocity jumping
  (*Check the navigation*), its position walking 25 m away (*far from the truth*). Open it, click *End to end* in the
  Found line, then Checks ▸ Events.

- **Templates, pictures and reports keep up** (N12): a template saved from a tab keeps the map's trail (its length,
  *The rest faint*), the attitude view's camera and *Relative*, and a point aimed at as a point; the map's picture (PNG,
  PDF, Word) and its HTML page draw points aimed at as points (⊕ ⊗ ◆ ◎ in the picture); the attitude view is said to stay
  in the app when a report or page leaves it out (the map's 3D view carries the attitudes); the report's track parts
  ([[trajectory]], [[navigation]]) leave a held waypoint / target out.

- **Attitudes in one place** (N11): a new plot type, *Attitude* - every object of the plot at one centre, its model in
  its own colour, turned only by its roll / pitch / yaw at the time (nothing moves), so differences of attitude are seen
  at a glance; drag to turn the view, or *Behind* / *Side* / *Top* / *3/4*; *Relative to the reference* turns the
  primary's heading to 0. A box gives each object's three angles and its difference from the reference. A map's menu:
  *Attitudes in one place* puts it beside the map with the same objects.

- **Points aimed at on the map - not tracks** (N10): positions named as a target (`target`, `tgt`, `aim`, `goal`), an
  impact point (`impact`, `poi`), a waypoint (`wp`, `waypoint`, `dest`) or a commanded position (`cmd`, `cmd_pos`,
  `setpoint`, or `lat_cmd` / `lon_cmd` after the role) are found by their names. When their values hold between steps
  they go on the map as points: every point held (waypoints numbered), the one in force at the time marked by its kind
  (⊕ target, ⊗ impact, ◆ waypoint, ◎ command) with its name, and a dashed line from the primary object with the
  distance. One that moves stays a track (a moving target). *+ Object ▸ Advanced… ▸ Drawn as* changes it; Name your
  signals can build such a recording; the guide lists the words.

- **Is the navigation right?** (N7): a file with a navigation solution and an IMU (or a velocity of its own) gets the
  find *Check the navigation*: the position against the velocity (m/s), the velocity against the accelerometers turned
  to north / east / down with gravity (m/s²), the attitude against the gyros (deg/s) - each a signal in a tab of its
  own with its limit (Settings ▸ Events found by themselves), and the stretches over it among the events. Also from
  Python's derived operation `navcheck`.
- **End to end: guidance → control → actuators → navigation** (N9): a file with two of these layers or more gets the
  find *End to end*: a tab per layer (guidance's signals and its own commands, every command with its response, every
  actuator), the objects on a map, the navigation's checks and the events - where a response does not follow, shaded.
  Help ▸ Name your signals has *An end-to-end recording* (mode, `gdn.*`, `ctrl.*`, `act.*`, `nav.*` / `ins.*`, `6dof.*`,
  `imu.*`) to build one and try it, and the guide a section on how to record it. The example recording's accelerometers
  are now what the platform really feels (its navigation checks pass).

- **Events the app finds by itself, for every file** (N8): the Checks panel's *Events* tab is there for any file (not
  only flight logs) and lists, beside the log's own events, what the recording gives without anyone marking it: a
  response not following its command, each change of a state (a text column, numbers with names), each big step of a
  command, a navigation solution far from the truth of its platform, and a navigation solution that does not agree
  with itself or its IMU (below). ] / [ step through them; the map's Story takes the warnings among its moments.
- **A loop not in control is not an error** (N6): where a command is recorded but the vehicle is flown through other
  channels, the app tells it apart - a flight mode in which the response goes its own way most of the time, or a
  command frozen while the response moves (and does not close on it) - and lists it as information (*not in control
  of … in MANUAL - likely flown through another channel*), not as a warning. The command / response plots are shaded:
  amber where the response does not follow, a grey strip where its loop is not in control.
- **Settings ▸ Events found by themselves** (N6): every threshold - off by how much of the command's range, for how
  long, the steady delay taken out, telling a loop not in control apart, the shading, state changes, a command step's
  size, the navigation error in metres and the navigation checks' limits.

- **The trail's slider on the map bar** (N5, as Tacview's trail length): drag it - the left end is no trail (the object
  alone), the right end the whole way from the start, between the last seconds (1 s up to the recording's length, on a
  log scale). The map redraws as you drag, letting go saves it with the map (one Undo); 2D and 3D alike. ⋯ ▸ Trail keeps
  the exact length, *As Playback*, *No trail* and *The rest faint*.

- **posx / posy / posz: ECEF, ENU or NED by the values** (N1): a position whose names give no frame is no longer always
  NED - its values decide: about the Earth's radius from the centre is ECEF (no origin needed), z mostly above 0 is ENU,
  else NED. The objects list says *ECEF (by its values)*, *Why?* says how it was decided; Advanced… still lets you
  choose. Help ▸ Name your signals builds an ECEF recording too. Also in Python (`objects()`) and the REST API
  (`/api/objects/frames`).
- **Angles from a quaternion** (N3): a file with a quaternion (qw..qz, q0..q3, q[0]..q[3], q_w…) and no roll / pitch /
  yaw of its own gets the find *Angles from the quaternion* (the *Found in this file* line, the file's menu, Ctrl+K):
  roll, pitch and yaw in degrees as editable formulas (q2roll / q2pitch / q2yaw), in a new tab. Name your signals has the
  row too, and can build such a recording.
- **A guide to hand to whoever writes the logs** (N2): Help ▸ Name your signals ▸ *Save the guide…* writes the whole
  guide as a Markdown file in the app's language - how to build the log (time first, one prefix per thing, the role as
  the last word, units, frames and origins, truth / navigation, commands) and every name the app recognises for
  positions, angles, quaternions, velocities, classes, units and commands. The docs' *Name your signals* page carries the
  same guide, written from the same tables, so it cannot drift from the app.
- **Where a response does not follow its command - in the events** (N4): every command / response pair the names give
  (roll_cmd / roll, DesRoll / Roll…) is checked; each stretch off by more than 10 % of the command's range for 0.5 s or
  more (a steady delay up to 1 s is taken out first, so a response that only lags is not flagged) is an event *Not
  following*: ] / [ step to it, the Log panel lists it, and plotting the pairs from *Found in this file* says how many.

- **The map's trail, its own length** (MT1): the map's and 3D view's ⋯ ▸ *Trail* - as Playback (as before), *All the way
  up to now*, or *The last N seconds* - always ending where each object is at the time; *The rest faint* draws the whole
  track behind it. Saved with the map (one Undo).
- **Several files: all their objects in one click** (MT2): with objects in more than one open file, the map's head
  offers *Objects of all N files* beside *+ Object* (and the *Found in this file* line offers the same); each object is
  named with its file (*GPS · flight_b*), also in the *+ Object* list.
- **Objects found by posx / posy / posz** (MT3): a position in metres named *posx, posy, posz* (also *posX*, *pos_x*,
  *position_y*, under any prefix) is now a map object - taken as NED (x north, y east, z down), the list says
  *NED (assumed)* and *Why?* explains it; ENU is one choice away in *Advanced…*. Like every local position it needs an
  origin (an *origin.lat / lon / alt* group is found by itself). A written frame (*ned.x*) still wins.
- **Build a recording the app understands by itself** (MT4): Help ▸ *Name your signals* is now a builder - tick what your
  recording should have (command and response, objects as lat / lon / alt or posx / posy / posz, truth vs navigation,
  modes, sensor copies, actuators, byte columns, many runs), the CSV header follows (Copy), and *Make this recording*
  writes one with made-up data in the app's folder and opens it, so each find can be tried before anything is recorded.
  Reached also from the *Found in this file* line's *Why?*, the file's *Found in this file ▸* menu and *+ Object*.
- **Every signal field: just type** (MT5): a signal field (an object's latitude, Create signals' A and B, …) starts its
  search with the first letter typed on it - no click first; ↓ opens the list. In an object's form each field lists the
  likely names first (lat / latitude for the latitude, north / posx for N), until something is typed.
- **vx, vy, vz minus vx1, vy1, vz1 in one step** (MT6): select the six signals any way (Shift for the first three, Shift
  again for the other three, or Ctrl+A on a search) ▸ right-click ▸ *Create signal ▸* - *Differences in pairs: v* − v*1
  (3 pairs)*, *Sums in pairs*, or *Another operation on the pairs…* (×, ÷, |A − B| in Create signals, already paired).
  The pairs are found by the one difference that pairs them all (vx with vx1), whatever order they were chosen in - the
  first chosen is A; names with nothing in common pair as chosen (the first half with the second). The new signals are
  one group, *v − v1.x / .y / .z*, one Undo. Create signals' *Pairs ▸ by names* pairs them the same way.

## 1.48.0 – 2026-12-08

**Highlights:** the Sweeps *Decide* tab - three offers (best result, compromise ★, safest), a trade-off chart and one
answer-first report (page, PDF, Word) that looks like the app; calmer, readable screens (text never under 11 px, the
map's cards, the top bar's search, the welcome on a laptop screen); reports that keep every chart and fit a phone.

**Behaviour changes to know about:**
- The legend's *Statistics of the shown window* and the *run at a glance* mean are now weighted by time (as the Inspector
  and the Runs matrix): numbers change for unevenly sampled signals only.
- The map's data box writes one precision per unit and follows the *Units* setting (feet and ft/s with imperial).
- The Recordings tool rail is no longer shown beside the Report.
- A map tile missing from the disk answers HTTP 204 (not 404); an unknown source or a tile off the grid is still an error.
- The health check of a file with nothing to judge answers an empty result instead of an error.

- **Sweeps: "no set holds" is said once** (R48-J2): with no parameter set holding every limit, the Goal and Results
  side panels said it twice (the count, then the best set's box). The count says it; the best set's box now names the
  limit that blocks most and keeps its two links (what blocks it, what it would take).
- **One mean everywhere: the shown window's and the at-a-glance mean are now weighted by time** (R48-I1): on a signal
  sampled unevenly (bursts, gaps, logging on change, a rate that changes) each sample now counts for the time it stands
  for, as the Inspector, the Runs matrix, the folder summary and `cli summarize` already did since 1.41. Before, the
  legend's *Statistics of the shown window* and the *run at a glance* mean took a plain mean of the samples, so the
  fast part of a recording outweighed the slow part and the same signal showed two different means in one app (a
  signal at 10 for 1 s at 1 kHz and 0 for 99 s at 1 Hz showed 9.1; it now shows 0.1). These two numbers change only for
  unevenly sampled signals; evenly sampled ones show what they always did. Lowest, highest and the samples counted are
  unchanged. The tooltips say *time-weighted*.

- **Top bar: the search reads whole at 1280 px** (R48-J1): the search button showed "Comma… Ctrl K" in a window 1280
  px wide; it now says "Search" (Hebrew: חיפוש) with its key, the tooltip keeps "Commands and signals (Ctrl+K)", and
  in a narrow window (1100 px and below) it is just the icon, with nothing cut.
- **Map: the camera bar is one compact row on a small pane** (R48-H2): in a small map pane (the flight example at
  1280x720) the bar shows icons only (words are in the buttons' names and tooltips) instead of covering a third of the
  track; every camera action is still on it, in 2D and 3D.
- **Messages with no file says what to do** (R48-H3): the page's main area, which the left text points to ("say which
  signals carry the bytes below"), was blank with no file open; it now says to open a file, and why. With a file that has
  no byte stream the form that names the signals is there, as before.
- **Saved reports on a phone: charts stay readable** (R48-H1): in the saved HTML report a chart keeps a minimum width
  (one pixel per point of the figure, so its text is never smaller than about 10 px) and scrolls sideways inside its own
  box on a narrow screen; the page itself does not scroll sideways. PDF and Word are unchanged.
- **PDF reports: tables that fit, every picture drawn** - a wide table's columns take the room their content needs
  (headers wrap, the type gets smaller when needed) instead of printing over each other; fixed: now and then a chart was
  replaced by its name in brackets in PDF and Word.
- **Decide: the Showing line agrees with the cards** (R48-B8): when no set holds every limit, the line above the
  decision no longer says *holds every limit*; it names the limit the shown set breaks.
- **Checks ▸ Limits has a next step** (R48-G4): with no limits set, the line carries *Set limits in the Inspector* - it opens
  the Inspector on a plotted signal of the file, where a limit is set; with nothing plotted it says to plot a signal first.
- **Map: names of objects at one point no longer overlap** (R48-E2): two flights that start at the same place (a
  comparison) print their names on separate lines, in the flat map and in 3D.
- **Check messages read cleanly** (R48-G3): *overshoot 10.78 % of the step 0 → 10*, *steady-state error 0.0001583* -
  about four significant digits, no exponents, and a step that starts at noise (6e-05 of a step of 10) reads as 0. Only
  the wording changes; the measured values and the verdicts are the same.
- **Messages opens on a stream** (R48-G2): with two files open (the serial-link example) the page no longer shows only
  "Choose a stream on the left" - the first stream is open at once; a stream you pick stays. A log's message types
  now sit in the left column beside the streams.
- **Offline map: a missing tile is quiet** (R48-E5): with no internet a map tile that is not on the disk is answered
  "none" (HTTP 204) instead of a 404 - the console stays clean and the map draws its offline state; an unknown source
  or a tile off the grid is still an error.
- **Welcome screen on a short window** (R48-F6): on a laptop screen (1280 x 720) the start page shows all six example
  cards in two rows of three, with the "More examples" line, without scrolling.
- **Skip to content** (R48-F5): the first Tab stop is a *Skip to content* link (seen only while focused) that jumps past
  the top bar to the area's own content.
- **Checks says why it is off** (R48-F4): with no file open the Checks item in the rail can be reached with the keyboard
  and pressing it says "Open a file to check it…" (it was a disabled button no key could reach).
- **File tags readable** (R48-F2): the letter on a file's coloured tag is dark on a light colour and white on a dark one
  (at least 4.5:1, also for a colour you picked); the green ✓ in the Checks rows reads on its dot in the dark theme.
- **The Report from Sweeps starts with the Sweeps report** - opened from Sweeps on a report nobody wrote yet, the Report
  offers *Start with the Sweeps report* in one click (one Undo back) instead of the empty generic report; a report you
  wrote is never replaced. Recordings' tool rail no longer stands beside the Report, whose tools it does not act on.
- **Checks: no console error on a file with nothing to judge** (R48-G1): opening a simulation / HDF5 example no longer
  logs a failed request; the health check answers an empty result for such a file (a file that is no longer open is
  still an error).
- **Decide: tighter, calmer charts** (R48-B7): *Same answer as Signal Viewer* (an internal check) moves under *For
  engineers*; in the app the decision view drops its own header (the side panel says the goal) and its wide margins -
  the saved page keeps them; the charts' axes have round ticks, and the critical limit's chart is drawn at the goal
  chart's scale (one text size).
- **The Sweeps report looks like the app** - sets that hold are green as on screen (they were orange); the Lines, the
  maps and the point plots are drawn like the Across charts and are live in the HTML page (hover, legend, zoom), with
  pictures kept for PDF and Word; parallel-plot axis names are whole and never overlap; numbers in Hebrew tables read
  the right way round.
- **Decide: every set with its parameters' names** (R48-B6): the offers, the *Showing* line, the *Tune for…* buttons,
  the tables and the report's decision part write a set as *kp 1.4 · kd 0.12 · filter_hz 60*, never bare values.
- **Decide: the way out said once** (R48-B5): *Decision needed* no longer repeats how far each limit must move; it
  links to *What it would take*, which keeps the bars and the one *Apply*.
- **Readable text everywhere** (R48-F1): nothing on screen is set smaller than 11 px at the default text size - the
  rail's names, the small captions (AUTO, IDLE), units, key hints, file tags and chips. The three smallest sizes are
  now one size; the tool rail's names still fit (*Investigate*).
- **Map: cards no longer cover a small map** (R48-E1): on a small map pane (under about 560 x 320 px, measured on the
  pane) the colour key, the data box and the relation box are one-line chips that open on click, one at a time; nothing
  lies over the camera bar. Every value is still there.
- **Map data box: one precision per unit** (R48-E3): height 0.1 m, speed and climb 0.1 m/s, angles 0.1 degree, the same
  on every file (feet and ft/s with the imperial setting) - not "-198.07 m" on one file and "-200 m" on another.
- **Map, light theme: readable note and name** (R48-E4): *Reduced quality* and the data box's object name pass 4.5:1
  (the object's colour is a dot beside its name); the note is 11.5 px.
- **Decide: no empty card** (R48-B4): an offer that does not exist (*Safest: no setting holds in every case*) is one
  line under the offers; the real offers take the room.
- **The Across report in plain words** - its title asks the question (*Which setting to choose when payload_kg is not
  known for sure*); *energy_wh at every value* no longer joins values in likelihood order with a line that looks like a
  trend, and two sets with the same result both show; the Summary is one readable line per set; the parallel plots'
  axes carry round numbers.
- **Decide: one colour meaning** (R48-B3): green - holds every limit in scope; red - breaks one; amber - the recommended
  offer that breaks one (a risk taken knowingly). The recommended offer carries a *★ recommended* badge instead of
  being told by green.
- **Reports: one width for text, one for figures** - text keeps a reading measure, every chart, table and the decision
  block the same column width; a wide table scrolls inside its own box and a phone no longer scrolls sideways. The best
  parameter sets show each limit as one column - worst (margin).
- **Report tables: numbers written one way per column** - no more 0.833333 beside 0.4 or 132.556 beside 47.86: each
  column of the Sweeps tables has one number of decimals, enough for its values (exact ones such as 0.01 stay so).
  The CSV export keeps every digit.
- **The Sweeps report states the answer** - it opens with a sentence, not a table of counts: how many parameter sets
  hold of how many, the best set with its parameters, its goal value and its margin to each limit; when nothing holds,
  which limit blocks and the closest set. Then the counts. In Hebrew too.
- **Decide: the decision first, the setup on one line** (R48-B2): the working assumptions, their likelihood order and
  the combinations fold into one line (*3 assumptions · 26 of 27 combinations · most likely 2 / 6 / 20 - Edit*) that
  unfolds; each value in the order shows its place apart (*#1* then the value).
- **Reports: the zoom hint where the plots are** - *Drag to zoom · wheel to zoom…* is no longer printed at the top of
  every report before its first word: it stands small above the first live plot, and a report without plots has none.
- **Reports: the ready reports' prompts stay out of the saved report** - *Write the conclusion here.* and the other
  prompts a ready report starts with are shown dim in the preview until you replace them, and are no longer written
  into the HTML, PDF, Word or Confluence page.
- **Decide on a plain sweep opens on the answer** (R48-B1): with no column studied value by value, the tab shows the
  study's own decision - the best set with its parameter names, its goal and margin to each limit, the runners-up and
  what each gives up; *study a column value by value* is the next step below it.
- **Decide: three offers and the decision, nothing else on the way** (owner: "a tool to decide - one greedy offer with
  a good result and sometimes a risk, one really safe with lower performance, and a compromise in between"): the
  Sweeps tab *Across a column* is now *Decide* and opens on three offers side by side - the best result for the plan,
  the compromise ★ (the best trade between the plan and the rest, recommended) and the safest - each with what it gives
  if the plan is right and what it costs if not; then the decision needed (use ★, or the best result and its risk, or
  the safest and its price) and one main picture: the trade-off when a setting holds in every case, else *what it would
  take* (each limit's move, *Apply*). It is the same view as the saved page and the Report; the engineers' charts are
  the report's appendix (*The report shows*: the decision, or with the engineers' appendix). PDF and Word open on the
  three offers too. Fixed: the page's what-ifs kept an old likelihood order after the study's changed.
- **Choose between the best, with a picture** (owner: "the 2nd or 3rd best in one assumption may fall less in the
  other and be better overall - a visual chart to decide"): the decision page has a trade-off chart - every candidate
  setting a point, what it gives up in the planned case against the most it loses in the others, red where it breaks a
  limit; the settings nothing beats in both joined and the best trade starred and said in words (the #4 setting for
  payload 1 gives up 3.3 % there and loses at most 1.5 % elsewhere, while the best for it breaks a limit in 2 other
  cases). A click shows that setting under *Tune for…*; *Present* has it as a slide; PDF and Word carry the sentence.
  Fixed on the way: *Present*'s 4th slide was empty, and in a Hebrew report the decision block was cut on the right.
- **A parameter's options side by side** (owner: "a parameter we hesitate to choose - the set of the other
  parameters best for one option and for another; like a working assumption, but without 'what if we are wrong'"):
  in *Across a column* a parameter (listed under *Parameters - compare the options*) is studied option by option -
  the best option, what else changes with it, each option's best set scenario by scenario with its price against the
  best, the next best sets, the condition that limits each and its margin, and where nothing holds the closest set
  and what it breaks. The report has the same part (page, PDF, Word, `[[sweep across options]]`). Scenarios stay
  "what if it turns out otherwise".
- **Save the report and Put in the report make the same report** (owner: "Save the report makes one report, Put in
  the report another"): *Save the report…* as a page is now the very page the Report writes for the study's text
  (which *Put in the report* brings there to edit); its decision part is live in it - the recommendation, the decision
  needed, *Tune for…*, all options, *Present* over the whole window - in the report's own theme. PDF and Word carry the
  decision as a picture, words and a table.
- **A big table's report saves, and says why its decision is not live** (owner: "with a file too large, Save the
  report said it does not work"): past 250,000 parameter sets × cases the page keeps the decision's picture, words and
  table and says in one line why the live block (Tune for…, Present) is left out and how to get it (fewer parameter
  values or cases). The Across limits (values, combinations, working assumptions) now say which control lifts them.
- **The differences report: how many signals and from what change** (owner): in the Report's library, *Comparing
  files* has *Signals on top* and *A change counts from (%)* beside the baseline - the part it inserts and the ready
  reports carry them (`[[differences | top 10, small 5%]]`); the defaults are in Settings (6 signals, 2 % of how much a
  signal moves). The report's first line says the tolerance it used. The *Differences - top 12* item is gone (the field
  does it).
- **Operations on several signals at once** (owner): *Create signals ▸ Two signals ▸ Pairs* - three chosen as A and
  three as B (or the same names in two files, `IMU.x/y/z` and `IMU2.x/y/z`) give A₁ − B₁, A₂ − B₂… at once, paired by
  name or by order, one group named by the pair, one Undo. A selection offers them in *Create signal ▸* and Ctrl+K:
  two signals - A − B in one step; the same names in two files - the differences in pairs; two or more - their
  magnitude ‖·‖ or the new *RMS across* (√ mean of the squares, also under *Several*).
- **The report carries its author** (owner: "let an organisation or a person add a logo that identifies them as the
  report's writer"): *Settings ▸ Reports ▸ Sign the reports* - a logo, the organisation, the author (the computer's
  user name by default) and a footer line ("Company confidential") in the header of every written report: the page,
  its Confluence copy, PDF and Word; in Hebrew the logo is on the right. Off by default. *Keep mine in this report*
  puts it in the report, so a team's template signs its reports. Settings has a *Reports* group now (with the
  differences' defaults and *How to reproduce names files by*).
- **Sweeps ▸ Columns: the counts in one row** (R48-A1): Runs, Parameter sets, Combinations, Sets missing a combination and Runs with no result are one compact row above the roles table (they wrap only in a narrow window) - the table starts ~240 px higher.
- **Sweeps: the side panel scrolls wholly above its buttons** (R48-A2): the step's buttons (← Goal, Next runs →) are the side panel's foot, below its scrolling part - the last block (*The journal*) is no longer hidden under them.
- **Sweeps ▸ Goal: see the data before choosing a limit, and what blocks** (R48-A3): the Range column draws each column's distribution on the whole table (every run of an output, every set of a parameter; a lone extreme run still shows) with your at-least / at-most limit on it. When no set holds, a line under the table names the limits that block - how many sets would hold without each - and *the first holds at …* moves that limit there (Undo takes it back). Worked out by the server on every set.
- **Sweeps ▸ Charts: the limits on the charts, one layout for every card** (R48-A4): a Points, Histogram or Box chart of a column the goal limits draws each limit as a dashed red line (on a condition's worst case too). Every chart card has the same first row - the kind, then *In report*, expand and the menu at its end; its group and columns below. A Points chart fills its card. The legend names only the groups drawn (no *holds* when no set holds).
- **Sweeps ▸ Next runs: the map as big as its place** (R48-A5): a map takes the width there is (several share it) and is drawn at its own size - its cells grow, its labels are readable (12 px) instead of a ~400 px tile scaled down to 9 px text. The same data; the Charts tab's Map too.
- **Sweeps ▸ Results: when no set holds, a way on** (R48-A6): the best set's box no longer ends at *No set holds yet*: it names the limit that blocks most (*roll_error_deg <= 1.5: 28 would hold without it*) and leads to *What blocks it* (the Goal step's line, where one click moves a limit) and *What it would take* (Decide).

## 1.47.0 – 2026-12-07

**Highlights:** a **decision page** for working assumptions - one page from the question to a choice a manager can
make (the recommendation, the decision needed and its price, each case one click away, *Present* as slides), with
the engineers' detail folded under it; working assumptions ordered from the most likely; the Across report's charts
interactive; the Sweeps charts easier to read.

- **One Across report, the decision first** (owner: "the Across report and the decision page describe the same
  problem with two reports"): the decision part first in every Across report (the page, PDF, Word, *Put in the
  report*), one *Save the report…* button (the separate *Decision page…* is gone); a question the decision cannot
  answer gets the report alone, saying why. Command line: `--out report.html` (`--format decision` still works).
  Example: `examples/sweeps/mission_assumptions_report.html`.
- **Sweeps charts readable with many values** (owner: "the legend has more than two entries, the chart only red and
  blue; nothing may overlap"): in *Across* and its report each chosen set has its own colour (blue, orange, green…,
  never the red that means "fails"), and the conditions have colours of their own; with many values or combinations
  the values under the x axis are slanted, the words over crowded violins give way to their marks, the loss table
  becomes a row per combination, and a parallel plot shows a few of an axis's names, evenly, its values over the
  lines. In the charts desk the *Lines* chart gives each axis room (a slider for the rest) and its values a halo,
  bubbles are see-through with the small ones on top, and the map's numbers are dark on light cells and white on dark.
  The Sweeps report (`[[sweep]]`) the same: its *Lines* figure with names and values large enough to read, its map's
  numbers by the cell's shade, its points ringed.
- **A decision page for working assumptions** (Sweeps ▸ Across ▸ *Decision page…*; owner: "help a manager decide"):
  one HTML file that goes from the question to a choice - the question in one sentence, the **recommendation** in plain
  words (one line per case: limits met, which limit breaks and by how much, or no setting works there and what it
  would take), the **decision needed** with its price (accept a breach, take the setting that works everywhere, or
  loosen named limits - *Apply* shows the result at once), *Tune for…* each case (the goal and every limit as violins,
  every run a dot, the critical limit named), all options at a glance, and a folded part for engineers (the limits,
  each case alone, side by side, the plan, greedy / balanced / safest, loosen the limits, every set, a decision
  record). **Present** shows it as 9 slides (arrows, Esc). What-ifs work in the page without the app, the default
  answer is checked against Signal Viewer's own; English and Hebrew, light and dark, offline. Also `signalviewer-cli
  sweep-across --format decision` and the report part `[[sweep across decision]]` (PDF and Word get the words and the
  table). Example: `examples/sweeps/mission_assumptions_decision.html`.
- **Working assumptions from the most likely to the least** (Sweeps ▸ Across a column; owner): order each
  assumption's values (‹ ›) and the combinations are studied, drawn and listed in that order - the most likely
  combination first, then those one step from it; the report says the order. The example *a sweep: three working
  assumptions* opens with one (2 kg, 6 m/s, 20 °C most likely). Command line: `--order payload_kg=2,1,3`.
- **The Across report's charts are interactive** (owner: "I want it interactive"): in the HTML page - the saved
  report and the Report's preview and *Save as HTML* - every chart of *Across a column* is live: the mouse shows each
  point's numbers (the value, the scenario of each run, the set it belongs to, how many runs a dot stands for on a big
  table; a parallel line shows its run on every axis; a heat-map cell its words), a click on a legend entry hides that
  set, Ctrl+wheel zooms, a drag moves, a double click goes back. Hebrew in the charts is laid out by the browser. PDF
  and Word keep the pictures.
- **The Sweeps charts are easier to read** (owner: "the Y axis has no numbers, the chart is barely visible, also
  exported"): the histogram, the box and the History chart have numbers and grid lines on both axes; Points keep their
  points off the frame, larger (6 px), with tick marks; the contour plot keeps its first tick (0.1); the matrix's
  points stay whole at a cell's edge. *Export PNG* is twice as sharp (high resolution: four times). In Hebrew the
  numbers stay beside their axis.
- A report's wide table (an Across matrix of 26 combinations) scrolls on its own instead of widening the page.

## 1.46.0 – 2026-12-06

**Highlights:** **Working assumptions** - mark the payload, wind or temperature you planned for in the Columns step,
and Sweeps studies every combination of them: the set chosen for one, run at all the others, and which assumption
costs most when it is wrong; a new example with three of them. A big Sweeps table opens in the background, with a progress bar and
Cancel, and about three times faster.

- **Working assumptions - Across several columns at once** (Sweeps): a new role in the Columns step, *Working
  assumption* - a scenario you choose the parameters for that may turn out otherwise (the payload planned, the wind
  forecast, the air temperature). With two or more, *Results ▸ Across a column* studies every combination of their values: the
  set chosen for one combination, run at all the others - where it holds, which condition limits it, how much worse it
  is than each combination's own best, and the robust choice. New: **Each working assumption alone wrong** - for each
  chosen set, the combinations where only one assumption differs: in how many it still holds and the largest loss, so
  the assumption whose error costs most is the one to pin down first (in the tab, the report - a table and a heat map
  - and `[[sweep across sensitivity]]`). *Combinations* picks every combination the table has or **by index** (the
  1st value of each together, the 2nd...), and each combination can be unticked to leave it out (one that cannot
  happen); combinations with no runs are greyed. The work runs in the background with a progress bar and *Stop*, so a
  big table never holds the app. A Sweeps template carries the assumptions to the next table by name. New example
  (Help → Examples): **a sweep: three working assumptions** - payload, wind and air temperature, 26 of 27 combinations
  (a 3 kg delivery in 12 m/s on a 40 °C day is not flown): the payload wrong costs most, a cold day breaks the tuning
  chosen for 20 °C. Command line: `sweep-across --column payload_kg --column wind_mps [--pairing index] [--drop 3,12]`.
- **The goal at every value** (Sweeps ▸ Across a column, and its report): a chart of what the goal you optimize
  actually gets at each value or combination - a grey band from the worst to the best set that holds there, that
  value's best, and each chosen set on it (✗ where it breaks a condition; the values that chose the same set share one
  line). The report's part `level`; the bundled example reports have it.
- **Big tables open without holding the app** (owner: an 800 MB file took long): Sweeps opens a table as a background
  job - the progress bar with *Cancel* after a moment, the rest of the app usable meanwhile; the columns are described
  on several cores and the cache copy for the next time is written after the table is open (a 400 MB CSV of 3 million
  rows: 6.5 s → 2.3 s here).
- **Across a column on a big table, and in the report** (owner: an 800 MB CSV waited at *Across a column* and at *Put
  in the report*): the runs are read a whole column at a time, the answer is kept for the report (asked once, not
  again for every part), and the pictures of millions of runs are drawn per pixel - every run counted, none left out
  (violins: one dot per pixel with its count; the parallel plot: a density image past 3,000 lines). On the page, a
  value with more than 2,000 runs carries each pixel's count instead of every run (the violins weigh them; a note
  says so). A table of 2.7 million runs (220 MB) here: the tab 53 s → 4 s, the report's pictures about 5 minutes →
  5 s, the page's answer 19 MB → 0.3 MB.

## 1.45.0 – 2026-12-06

**Highlights:** One report for everything: the recordings' plots and several Sweeps tables by name in one document;
the Report has one place and returns to where you were; and **report templates** - a full flight / test, Sweeps, and
both together - opened on their data from Help → Examples and kept as your own in one click.

- **Report templates** - three new ready reports for a whole round of work: *Full flight / test report* (every part
  the open recordings have - the recording, the requirements, the scenario, commanded vs actual, navigation, messages,
  the differences, how to reproduce the verdict), *Sweeps report* (each open table's answer, a section per table) and
  *Recordings and Sweeps together*. A template names no file - each part fills from what is open when the report is
  made - so it can be kept (*Save as my report template…*) and used on the next flight. **Help → Examples → Report
  templates** opens each on its data (a test mission with its new requirements file, a table of tuning runs, both),
  writes it in the Report and keeps it as your template in one click. The list of your templates now updates at once.
- **One report of the recordings and of several Sweeps tables**: `[[sweep NAME]]` puts the answer of the table of
  that name (any table open in Sweeps, any case, the extension optional) in the report - beside a recording's plots,
  two tables in one document; Sweeps' *File ▾ → Report…* now writes the table's name, so choosing another table in
  Sweeps no longer changes the report. Plain `[[sweep]]` is the active table, as before; `[[sweep NAME across KEY]]`
  one part of Across a column. A name not open says so in its place; the editor suggests `sweep <name>` for each
  open table. A report opened before Sweeps was visited (a reload of the window, a session opened) opens the last
  studies by itself instead of saying *Nothing open in Sweeps*. Fixed: coming back to Sweeps from another area
  (or the report) after a reload of the window opened every study a second time.
- **The Report has one place**: Sweeps ▸ Results no longer has a Report tab of its own - the report is *Report* in the
  top row (Sweeps' *File ▾ → Report…* and Ctrl+K put the study in it and show it). The journal (the final story or
  everything, a line left out, where the analysis starts, the iterations) is folded in Results' side panel, under
  *Now shown*. Opened from Sweeps, the report's *Report* button (pressed again) goes back to Sweeps; Ctrl+K ▸ Report and
  an *added to the report* notice's *Report* now show it from Sweeps too; a click on an area while the report is shown
  goes to that area (Recordings then shows its plots, not the report). A study saved on the old tab opens on the
  parameter sets.

## 1.44.0 – 2026-12-04

**Highlights:** Sweeps studies a column **value by value** - the parameter set chosen for one payload (mission,
scenario) run at the others: where it still holds, which condition limits it, what it costs against each value's own
best - scenario by scenario, as violins coloured by the value the set was chosen for - and the one robust set that
fits every value - as charts, and as an **automatic, configurable report** (page,
PDF, Word, the report document, the command line).

- **The Report is beside the areas**: *Recordings · Sweeps · Report* at the top - one report document for all of them
  (it left the Recordings rail; the same button goes back to where you were; Ctrl+K as before).
- **Sweeps: Across a column - a set chosen for one value, at the others.** Choose the parameters for one payload (a
  mission, a scenario - any scenario or parameter column) and see how the same set behaves at its other values:
  *Results ▸ Across a column* chooses the best set that holds for each value on that value's runs alone, then runs it
  at every other value - where it still holds and where it fails (the condition that fails named), which condition
  limits it at each value (the smallest margin, as a share of its limit, outlined), and how much worse its goal is
  than each value's own best; *the robust choice* is the one set that holds at every value with the best worst case.
  **Scenario by scenario**: at each value, a violin per chosen set (coloured by the value it was chosen for) of its
  goal in every scenario against the worst case of that value's own best - the price of a value other than planned -
  and one such chart per condition against its limit, with the runs past it and the limiting condition marked.
  **Each chosen set, run by run**: a parallel plot per set (every run at every value through the scenarios, the
  conditions with their limits and the goal), coloured as you choose - the goal, the set's rank at that value or any
  column. **The report's words are yours**: any heading or note can be rewritten (kept in the study and its template,
  so the next table's report is the same; `--config` from the command line); *Hold* is now *Hold every condition*.
  In the saved page (HTML) that plot is **live**: choose the colour (any column or the rank), show or hide sets, and
  drag along an axis to keep only the runs in that range on every plot at once (the picture stays for printing).
  The parallel plot has **the parameters as its first axes**, and the page can show **every set in one plot** (the
  chosen ones bold): keep a weight, a scenario or a condition's good side and see which parameter values are left.
  **Put in the report** puts it into the report document as **your own text** - headings and notes to edit there,
  each chart and table a live `[[sweep across …]]` made again from the table open in Sweeps.
  The example's report is in the repository (`examples/sweeps/payload_transfer_report.html`, how it is made beside it).
  The values to choose for, the best *k* per value (a flat optimum) and what the report shows are yours to set, and
  are kept with the study. **An automatic report**: *Save the report…* writes it as a page, PDF, Word, Markdown or its
  numbers as CSV; *Put in the report* carries it into the report document (`[[sweep]]`, so also Confluence); and
  `signalviewer-cli sweep-across results.csv --question study.svsweep --out across.html` makes it in a script or CI
  (exit 1 when no single set fits every value). A new example, *a sweep: one tuning at every payload* (Help ▸
  Examples), opens on it.

## 1.43.0 – 2026-12-02

**Highlights:** two new plot types - a **histogram** of any signals and **filled contours** (contourf) of one signal
over two others, in Recordings and in Sweeps, computed on every sample - with a new example, *an engine map*. The whole
written report goes **live onto a Confluence page**, and every send says how to put it in an exact spot. Sweeps takes
**Export…** of what you choose (table, kept runs, answer, charts, Confluence) in one go. The top row has **Refresh** and
**Clear ▾** of its own; IMU → track keeps the gyros in reach and its solutions appear in *Add an object*; a
message's structure now gives each message's timing (duration, interval, the silence before it) as signals.

- **Refresh and Clear in the top bar**: *Refresh* (re-read every open file, F5) and *Clear ▾* (from this tab's plots to
  everything) are buttons of their own beside *File ▾* and *Templates ▾*, shown while files are open - no longer an
  icon in the side panel's head and a submenu inside *File ▾*.
- **One "File" only**: the side panel of the open files and their signals is now called *Data* (Hebrew: נתונים) - it
  was *Files*, beside the top bar's *File ▾*.
- **Send to Confluence says how to choose the spot**: the first question (the page's link) explains the places on
  offer - the end, the start, under one of the page's headings - and how to put a plot in an exact spot: edit the page
  in Confluence, type `[[signalviewer]]` on a line of its own where it should go (`[[signalviewer: its title]]` for a
  particular plot), publish, then send.
- **The whole report to Confluence**: the Report panel's *Export ▾* → *Send the whole report to Confluence…* puts the
  written report - its text, tables and every plot live (zoom, cursor, all the samples) - on a Confluence page, in one
  frame that grows to the report's height; where on the page is chosen as for a plot, and a report sent again replaces
  its earlier copy in place. A Sweeps answer put in the report (*Report…*) goes with it.
- **Histogram plot** (a plot's type: *Histogram*): how each signal's values are spread - every sample between the two
  cursors when they are on, else of the whole signal - on shared bins so several signals compare (bars overlap,
  see-through). Bins automatic or 10 - 200, counts or % of each signal's samples; the legend shows mean ± standard
  deviation and how many samples were counted. In reports (page, PDF, Word) as a picture.
- **Filled contours, X-Y-Z** (a plot's type: *Contours (X-Y-Z)*): Z as colour bands over X and Y - three signals, Y and
  Z read on X's samples (an engine map: speed, load → temperature). Every sample counts: averaged per small cell, then
  joined by a linear interpolation; across a gap far wider than the samples' own spacing (inside a track's loop) the
  plot stays empty rather than invent values, while the space between neighbouring lines of measurements (an engine
  swept at fixed speeds) is filled. 5 - 30 bands, a colour scale, the X, Y and Z under the mouse. In reports as a picture.
- **Sweeps: a contour pane** (Charts → a pane's *Chart*: *Contours (X-Y-Z)*): two columns on the axes (the first two
  parameters), a third as the colour (the goal, or a result) - of the runs the brush keeps, all of them (above the
  drawing cap the server grids every run).
- **A new example: an engine map** (Help → Examples → *an engine map - contours and a histogram*): an engine on a
  dyno, swept over speed and load. It opens on its map - fuel per kWh and the exhaust temperature as contours over
  RPM and throttle, the efficient island plain to see - and one click shows the spread: the vibration's histogram with
  its two humps (calm, and a resonance band).
- **Histogram and contours a click away**: right-click a signal → *Histogram of this signal*; several selected →
  *Histogram of these*; three selected → *Contours: X … · Y … · colour …* (the menu names which is which); Ctrl+K →
  *This plot as a histogram* / *as contours*. In Sweeps, *Add chart* offers contours third (two parameters on the
  axes, the goal as the colour).
- **IMU → track: the gyros always in reach.** A file with logged angles *and* gyros says so beside the attitude's
  choice, with one click to integrate the gyros (6DOF); with the axes set to NED / ENU (a simulation's own
  acceleration, which needs no attitude) the form says why the attitude is gone and leads back to body axes and the
  gyros. The three attitude choices wrap in a narrow panel instead of being cut off.
- **IMU → track solutions in *Add an object*.** A solution computed here is offered beside the objects found in the
  files (its name, position, velocity and - from the gyros - its attitude), also one made without a map: its position
  on Earth is made when it is added (a solution aided by a GPS or given a starting point).
- **ArduPilot guidance loops, ready-made.** The templates checked the control loops (attitude, rates); now the guidance
  loops too: *ArduPilot · Guidance loops* opens Plane's **L1 navigation** (cross-track error and its integral, bearing,
  distance to the waypoint, demanded vs achieved roll) and **TECS** (height, climb rate and airspeed demanded vs flown,
  the throttle and pitch it asks for), Copter's **position controller** (north, east, down - target vs actual position
  and velocity; the older NTUN too) and the altitude - whichever the log has. Each is a template of its own as well,
  and `signalviewer-cli report --template "ArduPilot · Guidance loops"` writes them for a folder of logs.
- **Messages: each message's timing.** Once a message's structure is known, the recording has per message type how
  long each message took on the line (its first byte to its last), the interval since the previous one of its type,
  the line's silence before it and its length - every message. *Message timing* (step 4) opens them as histograms;
  they plot, compare and take conditions like any signal. The report's table per type adds the duration (median /
  longest).
- **Sweeps: Export… - take what you choose** (File ▾ → *Export…*): one dialog, the study's exports ticked together - the
  whole table (as the study edits it), the runs the filters keep, the answer (every parameter set, its goal and
  conditions), the charts on the Charts tab (a PNG each) and the study's report to a Confluence page (the answer, best
  sets, maps and point plots, live). Tables as CSV or Excel. The files go into one folder chosen once, named after the
  study; Confluence asks for its page and where on it.

## 1.42.0 – 2026-12-02

**Highlights:** *IMU → track* (Create signals) turns accelerometers and gyros - of a flight, a vehicle or a
simulation - into position, velocity and attitude (6DOF) in a frame of your choice, alone (dead reckoning, with
stops held at zero) or corrected by the GPS with a 15-state Kalman filter (it also finds the gyro and accelerometer
biases). The initial conditions - of the motion and of the filter (P0, Q, R) - are fields of their own, as are the
integration step and the update rate. Each run is a named solution on the map; *Compare…* sets them against the one
already in the file. Three new validation cases (32 in all).

- **IMU → track** (Create signals): position and velocity from three accelerometers and the attitude (logged roll /
  pitch / yaw, a quaternion, or the gyros integrated here), alone (dead reckoning) or aided by a GPS (position, or
  position and velocity: a Kalman filter that also finds the accelerometer bias, smoothed backwards over the whole
  recording; a GPS jump is left out and counted). The initial conditions are fields of their own: start time, a still
  stretch at the start (bias and levelling), starting point, starting velocity, starting roll / pitch / heading
  (heading found from the GPS with gyros). Outputs in NED, ENU, ECEF or LLA (position) and NED, ENU, body or ECEF
  (velocity), and the track put on a map or the 3D view as an object. The signals are found by their names
  (`IMU.AccX`, `GyrX`, `xacc`, the log's attitude and GPS).
- **IMU → track for simulation data, stops and a GPS outage**: the acceleration may be a simulation's own (without
  gravity) and already in NED / ENU (no attitude needed) - found by itself (an accelerometer always feels g) and said
  when the track is made. *Stops* holds the velocity at zero where the vehicle stands still (found by itself; steady
  motion is not taken for a stop), which keeps dead reckoning from drifting between stops. *GPS outage from / to*
  leaves the GPS out of a stretch and says how far the IMU alone drifted.
- **IMU → track, 6DOF**: with *Gyros - 6DOF* the gyros give the attitude and the accelerometers the velocity and
  position, from the initial conditions (attitude, velocity, starting point); the attitude is now an output too
  (roll / pitch / yaw from the gyros) and turns the object on the map.
- **IMU → track: a 15-state Kalman filter and comparing solutions.** With gyros and a GPS the filter now also
  corrects the attitude and finds the gyro bias (15 states, closed loop - it stays right on long recordings and large
  gyro biases); 9 states (the gyro attitude as it is) can still be chosen. The filter's initial conditions and noise
  are fields of their own (*Kalman: initial conditions and noise* - P0 per state, Q, R; empty: chosen by the case).
  Each run has a *Solution name* (`ins_imu_only`, `ins_gps_15st`...), so runs with and without the GPS, with 15 or
  9 states, sit side by side; without a GPS the track can start at the GPS's first sample (not used to correct). The
  file's own solution is put on the map as the reference, and *Compare…* in the message compares positions,
  velocities and angles of every run with it.
- **IMU → track: the step and the update rate.** *Integration step dt* averages the IMU over each step before
  integrating (each step's velocity and angle change are kept): an hour at 400 Hz with 15 states goes from ~16 s to
  ~4-9 s with nearly the same track. *Kalman update every … s* uses one GPS sample per interval - also a way to see
  what a slower GPS would give.
- **Validation**: three IMU → track cases (dead reckoning against the closed form, a gyro turn, the gyro bias found
  by the GPS-aided filter) - `signalviewer-cli validate` now runs 32.

## 1.41.0 – 2026-12-01

**Highlights:** a review of the whole app before a complete release. Conditions and formulas with a mode no longer
depend on the order you write them in, and the last mode of a recording lasts to its end; limit checks fail on an
infinite value; the Runs matrix's mean, RMS and std are weighted by time. One way to make a report: Sweeps' answer is
a part of the report document (`[[sweep]]`). Sweeps has one Hebrew name (מעטפות ריצה) and its column role is
*Scenarios*. A session no longer sets your theme, language or text size. No point is left out of a map picture, a
report map or the offline 3D page; plots and the Sweeps brush are faster. The README and the PyPI page are rewritten.
(1.40.1 was not tagged; its changes are part of this release.)

### Automation and results
- **Conditions and formulas with a mode (or another state): the result no longer depends on the order you write
  them in.** `{Mode} == 6 and {Roll} > 5` used to find nothing, while `{Roll} > 5 and {Mode} == 6` found the
  stretches. A state no longer cuts the result off at its last change: derived signals (formulas and operations such
  as add, subtract, max), Export `--where` and measures with *where* now run to the end of the other signal.
- **The last mode of a recording** (e.g. LAND until the log ends) now lasts to the end of the file in a condition on
  states only.
- **Limit checks** (Checks, `cli.py check`, reports) now fail on an infinite value (an overflow). Before, it was
  skipped and the check passed.
- **`cli.py sweep --question study.svsweep`** asks the same question as the app: a column removed in the study's
  cleaning step is ignored.
- **`cli.py report`** exits 1 when a file could not be read or its report could not be made.
- **Runs matrix and folder-summary measures:** mean, RMS and std are weighted by time on uneven sampling, as the
  Inspector's statistics (the Runs matrix says *time-weighted*). With a *where*, the weights are taken on the whole
  signal before the stretches are kept. Also in `cli.py summarize`.
- **Formulas:** an empty signal, or one with a single sample, gets a clear message. The run-at-a-glance max/min time
  skips infinite samples.

### One report
- **Sweeps' answer is a part of the report document**: *File ▾ → Report…* (or the Report step's *Report…*) puts
  `[[sweep]]` into the report and opens the Report screen, where it is saved as HTML, PDF or Word beside the rest of
  the work. With a study file open the part is the study's (set-up, shared answer, rounds); else the active table's
  (the question, how the answer was reached, the journal, the figures on screen, the best sets, where it comes from).
  The report library lists it under *Sweeps*; `[[sweep | table]]` gives the best sets only. The two Sweeps report
  dialogs are retired; the answer table as CSV is *File ▾ → Export the answer (CSV)…*. Old `.svsweep`, study and
  session files open as before; `cli.py sweep` and `cli.py report` are unchanged.
- **Sweeps: a study no longer stays "computing" for ever** when you switched to another study (or another area) while
  its answer was on its way; the answer now lands on its own study.

### Clearer
- Sweeps has one Hebrew name, **מעטפות ריצה** (no more סריקה / סוויפ); the English docs say *sweep*.
- The Sweeps column role for what you don't choose (wind, payload) is **Scenarios**; *conditions* are only the
  goal's rules. Saved files are unchanged.
- One name for the **Runs matrix** everywhere.
- *From a folder of recordings…* in one place (Sweeps' File ▾ and Ctrl+K).
- The Sweeps study file's name and unsaved dot are in the top row; closing the app warns about an unsaved study.
- Sweeps' marks (best set, disagree, robust) in the theme's colours.
- One name for clearing this tab's plots (stage bar ⋯, Ctrl+K, File ▸ Clear).

### Settings and look
- **A session or the autosave no longer sets the theme, language or text size**; they follow your Settings and
  otherwise the computer. Before, opening a colleague's English session kept a Hebrew user in English, and the app
  stopped following the computer's light / dark after one restart.
- Fields and Settings' section chips in the theme's colours (dark).
- English singular also after describing words ("1 derived signal", not "1 derived signals").
- The Hebrew Settings hint names the commands as the Hebrew menus do.
- The RTL fold arrow, the Inspector's name for screen readers, and the stage bar in a narrow window.

### Faster, and no point left out
- **Map pictures, report maps and the offline 3D page keep every excursion of a track**: they thinned a long track
  with a plain stride, so a one-sample jump could vanish.
- Faster full-view plot data for medium files (block summaries from one block per pixel).
- The brush's selection on big Sweeps tables about 4× faster.
- The flat map and the X-Y-Z plot load when first used (a smaller start).
- Fewer redraws while the cursor moves.

### README, PyPI and the docs site
- The README, rewritten: *Why Signal Viewer* in eight one-line points, *Where it fits* (PlotJuggler / Foxglove,
  Simulation Data Inspector, flight-log viewers) right after them, the tour without repeats, and the Hebrew section
  mirroring the English.
- The PyPI page links to the Hebrew overview and guide instead of showing the Hebrew left to right; classifiers and
  keywords for simulation and test engineers.
- The docs home names the welcome screen's six examples as they are; the *Live data* card names serial, UDP and TCP;
  shared links show a title and a preview picture (Open Graph / Twitter); the install page's test counts are current.

## 1.40.1 – 2026-11-30

**Highlights:** `pip install signalviewer` installs everywhere it should. On Python 3.15 and on Windows on ARM the
install failed on a computer with no C compiler; a library with no ready-made build there is now left out there only,
and the file that needs it says why. And the app works with the oldest library versions it allows - with an older
FastAPI already installed, every request used to fail. And installed with pip it opens in its own window on Windows
and macOS, as the installer does.

- **`pip install signalviewer` works on every Python from 3.9 to 3.15, and on Windows on ARM.** The install
  failed on a computer with no C compiler (most Windows PCs) wherever a library had no ready-made build, because pip
  then tried to compile it: on Python 3.15 (h5py, lz4, zstandard) and, on every Python, on Windows on ARM (pyarrow,
  python-bidi). Those libraries are now left out there only; the app installs and runs, and a file that needs one
  says why (HDF5 / MATLAB v7.3 and `.mcap` on 3.15: use Python 3.14 or earlier; Parquet on Windows on ARM: use the
  x64 Python). Hebrew in reports needs no python-bidi there (matplotlib orders it). 32-bit Python on Windows is still
  not supported (numpy, pandas and scipy have no 32-bit builds) - the install page says so. Exporting a selection as
  `.h5` or `.parquet` without its library now says what to install instead of failing with a Python error.
- **The app works with every version `requirements.txt` allows (the lowest included).** Tested with each library at
  its lowest allowed version: with an older FastAPI (0.110-0.115) already installed, every request of the app
  failed - fixed. Parquet files did not open with pyarrow 12, Word reports needed python-docx 1.1, and mcap before
  1.2.1 / mcap-ros2-support before 0.5.5 installed a stray `tests` package into Python: the lowest versions are now
  pyarrow 13, python-docx 1.1, mcap 1.2.1 and mcap-ros2-support 0.5.5.
- **`pip install signalviewer` opens the app in its own window on Windows and macOS** (it brings pywebview there), as
  the installer and the portable packages do; `signalviewer --browser` opens it in the browser, and the app falls
  back to the browser by itself when the window cannot open (no WebView2 on Windows). On Linux the window stays
  `pip install "signalviewer[desktop]"` (it needs GTK or Qt from the system).

## 1.40.0 – 2026-11-30

**Highlights:** a quick app that always answers. Zoom, cursor and editing never wait behind an analysis: the heavy
analyses run in processes of their own, and a request the screen gave up on is dropped instead of queued. The app
starts with a splash and completely empty, and offers the last work in one click; decoding templates decode a new file's messages in one
click; a folder of runs can be measured with your own Python, file by file; Clear and closing a file take every
panel's results with them. And the last open tasks closed: Settings finds a setting as you type, Ctrl+K and the report
editor's toolbar speak in words, the app loads only your language at the start, and a plot copies itself as pandas
code.

- **The screen never waits behind an analysis (PF6).** The Python-heavy analyses - a byte stream's messages, a
  channel's anomalies, decoding by a structure, the guided Messages steps - run in worker processes; the requests of a
  zoom, the cursor, the report or the file list are answered by the app's own process, free of them. Measured with six
  analyses running on two 1.2 M-byte recordings: a data request 105 ms (p95) before, 10 ms now - and the analyses
  themselves finish sooner (4.9-7.8 s instead of 7.7-11.8 s), side by side. A request made for a view that moved on
  (a newer zoom, cursor or edit) replaces the one still on its way: the page gives it up, and an analysis whose asker
  left is not started - no queue of stale requests. A worker never outlives the app: if the app is killed, its
  workers end within a second.
- **A splash while the app starts (PF10).** The window opens at once with the app's mark, name and a moving bar; the
  server starts behind it (seconds on a cold start) and the app takes its place once drawn - the same splash in the
  browser while the page loads. A server that cannot start is said in the window instead of a blank one.
- **Quick zoom on decoded messages (PF1).** A recording made from messages has a `message` signal that changes at every
  message; the overview strip took it for the run's phases and drew one button per message (50 000+), drawn again at
  every zoom step and cursor move - a zoom took 2-3 s. A signal that changes more than 300 times is no longer taken
  for the phases, and a row with more stretches than the strip can show draws the tiny ones as one block (*N short
  stretches*, a double-click zooms in). A zoom step: 2-3.5 s → 0.13 s.
- **The app starts completely empty (PF2).** Reopening every file of the last work (and making its messages again)
  made the start slow. Recordings and Sweeps start empty; **Continue where you left off** opens the last work in one
  click - on the start page, in *File ▾* and Ctrl+K (Sweeps: on its start page). The last work is not written over
  until this start has work of its own; a reload of the window keeps the work as it was.
- **Decoding templates (PF7).** A stream's whole set-up - which signals carry the bytes, TX / RX or a direction column,
  each direction's structure, the messages left out - saved from its ⋯ menu as a decoding template (`<name>.svdecode.json`
  in the structure library's folder, a file to share). A file with the same signal names is offered it as it opens
  (a note with **Decode**) and on the Messages page: one click defines the stream and makes its recordings. The
  structures themselves stay in the structure library, as before.
- **Your own Python as a measure of a folder of runs (PF8).** In a folder summary (*Sweeps → From a folder of
  recordings*, the Runs matrix, `signalviewer-cli summarize`), a measure can be an operation of your operations folder:
  `{"name": "p2p", "signal": "ATT.Roll", "python": "mine.py:p2p"}` - the number it returns, several results at once
  (a dict: a column each, numbers or short texts), or a statistic of the signal it returns (`"op": "max"`); `"signals": [...]` for several inputs, `"params"` for its parameters. The files
  are read one at a time (the runs are never all loaded) and your code runs in its own process; a file it fails on is
  named and the rest go on.
- **Pictures from PowerPoint and Word into the report (PF11).** A slide or shapes copied from PowerPoint paste as their
  picture (before: their words only); Word's text with a picture in it pastes the text and then the picture. Tables
  from Word and Excel, and screenshots, paste as before.
- **Ctrl+K: Enter right after typing (PF12).** A command row the pointer rested on in the full list, then a quick
  search and Enter, did nothing (the row picked was past the end of the shorter list); Enter now runs the row picked, or
  the first.
- **The Messages page works on the stream chosen (PF3).** With two files holding the same stream names, choosing the
  second file's stream showed its title over the first one's definition and results; the editor now follows the
  choice, and its title names the file.
- **Clear and close follow everywhere (PF5).** Closing a file drops its byte-stream definitions, the state lanes it gave
  to every plot, and what the panels kept about it (data quality, the log, the strip's selection, condition results, a
  comparison table). *Clear everything* also empties the investigation's steps and the conditions' results. *Clear →
  All the work* (the files stay) now takes all the work: tabs, notes, conditions, message streams, lanes, the
  investigation's steps, derived signals and edits - one Undo puts it all back.
- **Quicker (UR18).** Back from Sweeps to Recordings is about twice as quick (the plots stay ready underneath); a map
  example shows its map sooner (about 1.5 s -> under 1 s here) - the map's code starts loading as the pointer reaches
  its card or as a template with a map opens.
- **Smaller things (UR13-UR17).** The file panel's count says *73 signals*; *Restyle all lines* (the width and style of
  Settings → New lines given to every line drawn) moved from Settings to the plots' ⋯ and Ctrl+K; the overview strip's
  how-to line goes by itself after a few seconds (then in its tooltip); every input of Create and of the report's *A
  value* has its name for screen readers, and a line's × says *Remove <its name>*; the *+N views* count is quiet.
- **The report editor (UR12):** one undo / redo (the top row's, and Ctrl+Z in the text) - the editor's own pair is
  gone; its tools stay on one row, those that do not fit in its ⋯.
- **Sweeps, calmer (UR11).** The table's name once in the top row and once in the Tables list (not four times); *Tick
  rows to open their recordings* is a quiet line until you tick one, then the button; number columns' names sit over
  their numbers, on the right.
- **Messages, smoother (UR10).** *Add a stream* no longer proposes a signal that is not bytes (it asks you to choose);
  with one file the page opens its first stream; the serial-link example leaves no empty tab before its plots; *Make
  one channel* is not offered again for a pair already read as one link.
- **The overview strip's flags row (UR9)** shows only when there are flags, named whole (*Flags*).
- **The offer of a right axis or a plot of its own (UR8)** goes by itself after 12 s, at once when the Report or
  another page takes the plots' place, and no longer covers the plot's time axis.
- **Live settings in one place (UR7):** *File ▾ → Live mode settings…* - the Messages page's hints now say so (they
  named a *Live ▾* that does not exist).
- **The top row's middle (UR6).** The search for every command and signal (Ctrl+K) sits in the middle of the top row
  and is wider; beside it, the work's name - its session file, or *Untitled* - with a dot while there are unsaved
  changes (a click saves it, Ctrl+S).
- **An empty start is the welcome alone (UR5).** With no file open, the plots' bar is hidden and the side panel stays
  closed (the rail is there to open one): the welcome sits in the middle with its six examples in view.
- **The opening splash, once (UR3, UR4).** In the app window, Back (Alt+Left, a mouse's back button) no longer
  returns to the splash; the window's splash and the page's are the same - in your language and in your theme from
  the first moment (no dark → light → dark flash).
- **A map beside its plots (UR2).** The ArduPilot example opens on *Flight*: the map, its track coloured by the flight
  mode, beside altitude, roll (desired / actual) and vibration on one time axis - Play moves them all. *Position on the
  map* for one file (and the *a drone flight* example) puts the map beside the object's altitude and speed. Templates
  can colour a track by a signal and put a line on the right axis.
- **The welcome page's lines centred (UR1)** under the title, and the line under the example cards too.
- **The Messages page finds its streams sooner (PF4).** The checksum search runs on all the frames at once, the CRC-16
  in the standard library's C code, the frame walk on all headers at once: the first scan of two 1.2 M-byte TX / RX
  files took 10.7 s, now about 6 s in one process (and in parallel with the others since PF6). A session with recordings
  made from messages makes them again side by side, not one after another.
- **Messages: *The channel* after the steps (UR19).** A stream's page starts with the four steps you work through;
  the channel's checks (patterns, anomalies, files compared) follow them, folded until step 2 has found the messages,
  then opened by themselves - fold them away and they stay folded.
- **Ctrl+K reads quicker (UR20).** One *Confluence…* entry instead of four - Enter shows its four ways (send or copy,
  the plot or the tab; Backspace goes back); the right column holds the shortcut only (the category is the list's
  header); "Clear: the report" no longer has a capital after the colon.
- **The report editor's toolbar in words (UR21).** What goes into the text - a table, math, a LaTeX block, a callout,
  a page break, a picture, a comment - is one **Insert ▾** menu, first on the row, instead of the glyphs ! ↧ </> ∑ TeX;
  the direction button says **RTL** / **LTR**.
- **Settings: find a setting (UR22).** A field at the top finds a choice by any word of its name or its hint (the
  rest hidden; Escape empties the field first), and the sections are a row to jump to - both stay at the top while
  the dialog scrolls.
- **A lighter start (UR23).** The app loads only its own language's words: the Hebrew dictionary (290 KB) is a part
  of its own, fetched before the first frame when the app starts in Hebrew (no English flash), at once when you switch
  to Hebrew, and otherwise a few seconds after the start (for a report written in Hebrew). An English start loads
  about 1470 KB of JavaScript before its first frame, where the 1.40.0 review measured 1770 KB.
- **Copy as pandas code.** A plot's *Save / export ▸ Copy as pandas code* puts a few lines of Python on the clipboard
  that read the plot's signals from their files into a pandas DataFrame with the app's own reader
  (`sv.load(path).to_dataframe([...], t0, t1)` - the same table and span as *Export data*); one DataFrame per file, a
  signal made in the app named in a comment.

## 1.39.0 – 2026-11-27

**Highlights:** a communication channel checked, and what a file allows found by itself. TX and RX - in one signal,
two signals or two files, even with two clocks apart - become one channel of requests and replies in one click; every
anomaly is counted on every message and drawn on a time strip, each said to be the link's or most likely the
sniffer's; similar recordings are compared by themselves and the one that stands out is marked; a new example (one
link recorded twice). *Found in this file* says at once what the app can do with a file from its signal names, and
*Name your signals* tells what to record.

- **One channel from separate TX and RX (CH1).** When a file holds the bytes sent and the bytes received in two
  signals (`tx_byte`, `rx_byte`; uplink / downlink...), the Messages page says they look like the two directions of one
  link: **Make one channel** keeps them as one channel of requests and replies in the session at once (one Undo).
  *Add a stream → TX and RX* keeps the pair at once too.
- **A channel's patterns and anomalies at a glance (CH2, CH3).** A stream on the Messages page now opens with **The
  channel**: what repeats beyond the messages' content (each direction's header, length, type byte and checksum; which
  request each reply answers, how many were answered and how fast; the handshake and when it came again) and what
  breaks it - bad checksums, broken frames, frames of a wrong length, unknown types, a counter or sequence number that
  skips or repeats, a type that goes silent, requests with no reply, requests sent again, late replies, reconnects, a
  handshake whose steps differ. Every message is checked; a chip per kind gives its count, a time strip draws each one
  in a lane of its kind, and a click on a mark or a row of the list puts the cursor there on the plots. *Plot the
  messages* adds an **Anomalies** plot - the count so far, a step at each one - beside the data.
- **The same channel in similar files (CH4).** *Compare with similar files* in the channel puts every other open file
  with the same signals beside it, read the same way: a row per file, a column per kind of anomaly, each count against
  this file's (more in red, fewer in green). The report's `[[messages]]` adds the same table - with one file, the
  channel's anomalies by kind.
- **Every stream's anomalies at once (CH7).** The Messages list says for each stream - one file by itself, before
  anything is opened - how many anomalies it has (✓ none), each kind in its tooltip; a channel's two directions are
  read together (requests and their replies).
- **TX in one file, RX in another (CH8).** *Add a stream → TX and RX* takes the two signals from any open files, and
  the list offers a channel by itself when one stream **answers** the other (a reply echoing its request's id, a
  handshake) - not only when their names say TX and RX - in one file or in two files of one link.
- **A clearer Messages page (CH13).** The channel leads with its anomalies and whose they are; what repeats beyond
  the content is one line that opens into its details; the same pair of TX / RX names in several files is offered once
  (*Make one channel in each*, one Undo); a byte stream's bursts and the empty cells of a TX / RX table are no longer
  called missing values or gaps by the data-quality check when a file opens.
- **Similar files compared by themselves (CH10).** With other open files holding the same signals, the channel shows
  the same channel in each of them without a click (up to eight; more: a button): a row per file with a small strip of
  its anomalies over time, a bar for each count, each count against this file's, a count far above the other files'
  marked ⚠ - and **what differs between the files**: the file that stands out, a message type only one file has, a
  rate or a reply time far from the others', another header or checksum. The report's `[[messages]]` says the same.
- **Two loggers, two clocks (CH9).** When TX and RX were recorded by two loggers whose clocks disagree, hardly any
  request reads as answered. The app pairs requests and replies by the id the reply echoes, whatever the delay: the
  list offers them as one link saying how far apart the clocks look, and the channel moves RX's file by that much in
  one click (its time offset, with Undo).
- **The link's, or the sniffer's? (CH12)** A recording made by a sniffer can have glitches of its own while the bytes
  between the devices were fine. Each anomaly now says whose it most likely is, read from how the link itself
  behaved: **the link's** (a request sent again, no reply until the handshake came again, the device's counter stopped
  with a silence, a late reply), **likely the capture's** (a request with a bad checksum answered all the same, a
  request missing from the capture whose reply is there, the device's counter running on through a silence) or **no
  effect seen** (the link carried on). *Whose:* filters the strip and the list; marks are solid, hollow or faint; the
  list, the comparison and the report count the three.
- **Example: one link recorded twice (CH5).** *Help → Examples → one link recorded twice* - TX and RX in two signals,
  every kind of anomaly injected, a sniffer's own glitches among them, the second recording on a worse day: make one channel, see its anomalies, compare
  the two, write the report.
- **Found in this file (AU1).** What the app can do by itself with a file, found from its signal names, is now said
  as soon as it opens - one quiet line below the file list: command / response pairs, objects with a position, truth
  vs navigation errors, modes, sensors in several copies, actuators, byte columns, an envelope of several runs. Each is
  one click; *Why?* names the signals it matched; × hides the line for that file and is remembered. The file's
  right-click menu (*Found in this file ▸*) and Ctrl+K list the same finds (before, plotting the command against the
  response was found only by searching the palette).
- **Truth vs navigation in one click (AU2).** A truth (`truth`, `6dof`, `physics`, `sim`…) and a navigation system
  (`nav`, `ins`, `ekf`…) of the same platform are paired by their names; one click puts both on a map and opens
  *Compare objects…* on them - position, velocity and attitude errors with their statistics. A group name may start
  with digits (`6dof.lat`).
- **Sensors in several copies (AU3).** `IMU[0]` / `IMU[1]`, `imu1` / `imu2`: a plot per field with every copy, so the
  copy that disagrees shows.
- **Name your signals (AU4).** *Help → Name your signals* lists every automatic find, the names it recognises, a CSV
  header to copy and a new example recording that triggers all of them (*Help → Examples → what the app finds by
  itself*); also in the docs (`naming.md`, Hebrew too).

## 1.38.0 – 2026-11-26

**Highlights:** calm, clear, any data. A calmer screen - one *File ▾*, language and theme in Settings, fewer words and frames, each action in one place; a workbench for any simulation or test data, not only flight logs - requirements in a checks file (settle, overshoot, rise, steady-state error, rate, tracking, order) judged in *Checks*, in a verification report, per run in a folder's table and by `signalviewer-cli check`; an automatic look at every file; templates and examples for simulations first (a Simulink servo, an HDF5 process, a Monte-Carlo folder, a model against its test).

- **A calmer top row (CC1).** One labelled **File ▾** holds what is done with files: open files, open a session,
  recent files, save the session, export a recording, live links (MAVLink, a serial port, UDP / TCP) and **Clear ▸**.
  The language and the theme are chosen in **Settings** (the first group; also Ctrl+K), not three more buttons; the
  Inspector's switch moved to the end of the plots' bar; *Templates* and *Live* show once files are open.
- **Sweeps has one way through (CC2).** Its second toolbar row is gone: *Open*, *Study* and *Clear* are the top row's
  **File ▾** (reload and *Follow the file* there too), and its undo / redo are the top row's.
- **Requirements, not only limits (CC11).** A checks file (`checks.json`, `<name>.checks.json`) judges how a signal
  behaves: `settle` (in a band by a time), `overshoot` (% of the step), `rise` (10 → 90 %), `sserror` (steady-state
  error), `rate` (fastest change), `track` (within a tolerance of a reference signal) and `order` (one moment before
  another) - beside the ranges it always had (old files read the same). The same verdict in *Checks* and
  `signalviewer-cli check` (exit code, JUnit), each failure with what was measured and when.
- **Every file gets an automatic look (CC12).** Beside a flight log's health check, the *any data* profile looks at
  every file: numbers that are not numbers inside the run, a signal that oscillates, and every commanded / measured
  pair (`Pos_cmd` / `Pos`, `DesRoll` / `Roll`) - how far it stays from its command and how its steps overshoot and
  settle. Your own rules: a JSON file in `~/.signalviewer/profiles` (a checks file's entries, applied to every file whose
  signals match). *Checks* says which profiles looked.
- **Simulink's names (CC14).** A *Structure with time* (To Workspace) is named as the model names it -
  `plant.pos`, not `plant.signals.values`; MATLAB objects only MATLAB can open (a Simulink Dataset, `logsout`,
  timeseries) are named when the file opens, with `tools/matlab/sv_export.m` to save them readably.
- **Examples of simulations and tests (CC16).** A Simulink servo judged by its requirements, a process simulation in
  HDF5, a Monte-Carlo folder (a row per run in Sweeps), a car's cruise control against its test drive. The welcome
  shows six cards, generic first; *Help → Examples* lists every example by task, the flight logs last.
- *Checks* is lighter (CC7): at most four tabs (*Checks*, a log's *Events*, *Parameters*, *The file* - with the
  instruments and a log's hardware as its sections, no tabs of their own), and a failed limit in plain words (*above 85 – 30 times*).
- **Fewer words on screen (CC3).** Empty places say one short line - *No notes yet*, *No conditions yet*, *None
  yet* - with the explanation in its tooltip.
- **Create starts with *What to make* (CC6)**: one list (one signal, two, several, a formula, frames, Python) with a
  line each, instead of six tabs; its fields follow.
- **The Report's head (CC8)**: one export button (the page, or the PDF through LaTeX), every format in **Export ▾**,
  the report's language, Markdown / LaTeX, theme, *Empty* and *Start again* in its ⚙.
- **Command and response (CC15)** - a new built-in view for any file: each commanded / measured pair (`Pos_cmd` /
  `Pos`, `DesRoll` / `Roll`) in a plot of its own; offered on the empty plot when a file has pairs.
- Small targets (a legend chip's ×, a list's ×, a tab's close, a plot's drag handle) take a click within 24 px
  (CC10). Sweeps says *1 limit* (not *1 limits*), and its *neighbours hold* column shows – while the goal has no limit
  (CC19); a finding's time range reads left to right in Hebrew. Compare's difference plot names its unit (CC20).
- A derived signal named by a long formula gets a short name (48 characters, ending in …); the whole formula stays its
  formula (CC20). A name you give is kept as given.
- The app's code is loaded in parts - React, uPlot and the two language tables apart - none over 500 kB (CC23).
- The frontend's lint (oxlint) runs in the quick check and in CI against a baseline: a new warning fails, the old
  ones are fixed over time (CC18).
- Fixed: **a derived signal's formula (and a Sweeps column or condition) with a number past about 1.8e308, or nested
  deeper than Python can follow (hundreds of `-` or brackets), answered *Unexpected error … please report it*.** It
  now says what is wrong - *The number 100000000000… is too large*, or *The formula is nested too deeply … split it
  into simpler parts* - like any other mistake in a formula.
- **The span's actions in the plot's menus (CC4).** With two cursors, *Note*, *Find similar* and *What changed?* are
  the first lines of the plot's **⋯** menu and of its right-click menu - no bar of their own in the plot's head.
- **Templates for any data first (CC15, CC17).** Three new templates made from the file itself: *Actuator effort and
  saturation* (u, motors, servos, valves, throttle, PWM - a plot each), *Frequency content* (every signal as a
  spectrum) and *Many runs as an envelope* (the signals three or more files share). The library lists *Any data*
  first; the flight logs' templates are grouped under *Flight logs · ArduPilot / MAVLink / PX4*. Words in the maps and
  the step response say *recording* and *track*, not *flight*.
- **A verification report (CC15).** The report's new part `[[requirements]]` judges every run against its checks file
  - the verdict, a row per requirement (a column per run for a Monte-Carlo folder), what was measured against its
  limit and a plot of each failure; the ready report *Verification against the requirements* puts it first and says
  how to reproduce the verdict. `signalviewer-cli check` with no `--checks` reads each file's own checks file, as
  *Checks* does.
- **Many runs, each with its verdict (CC13).** A folder of runs with a `checks.json` beside them (a Monte-Carlo batch,
  a parameter grid) gets the requirements in its runs table: a column per requirement (1 met, 0 not) and *requirements
  met* - filter on it in Sweeps; `signalviewer-cli summarize` writes the same columns.
- **Compare says when a difference is only noise (CC20).** A run's RMS difference no larger than about twice the
  baseline's own sample-to-sample noise reads *≈ noise* beside it; the tooltip gives the ratio.
- Sweeps' *Next runs* says less (CC3): what each kind of suggestion looks for, the *Explore* and *Split* explanations
  and the step's intro are tooltips; the counts and the budget stay on screen.
- **Fewer frames (CC10).** The plot's signal chips and kind button, the keys' boxes, Sweeps' step cards (only the step
  on screen is framed) and the secondary buttons are tinted instead of outlined - about a third fewer outlines across
  the screens. Sweeps' *Goal* has one way on (the side panel's *See the results →*) and its table's explanation is the
  limit columns' tooltip.
- Clearer where to look (Phase 3, a first user's tries): *Checks* says where requirements come from when a file has
  none; the Report's head reads *Save as HTML* and *PDF, Word… ▾*; "1 file", "1 plot" instead of "1 files", "1 plots".

## 1.37.0 – 2026-11-26

**Highlights:** **The app says what it checked - and only that.** Green in Checks and Sweeps means checked and fine; with nothing to judge it says so, and the automatic flags are counted. *What changed?* counts that add up, with times on the plots' clock. A report that names files, not your folders. A labelled *Open* in the top bar, and Compare's similarity list that no longer replaces your plot.

- Fixed: **Checks no longer says "all good" when nothing was checked.** With no limits, no checks file and no log health
  check, the verdict was a green *Nothing outside its limits, no data problems found* - even above a motor the app
  itself had flagged flat at its limit. Now that verdict is grey and says that nothing was judged yet; the automatic
  flags (a signal frozen or flat at its limit, a gap, a spike) are counted in the verdict and listed as their own
  cards, each a click from its moment. Green keeps one meaning: checked, and fine. *Sweeps* in the same way: with no
  limit in the goal it says that every set is shown and none judged, instead of "45 of 45 sets hold" - its groups
  *Hold every condition* / *Fail* and the table's holds column read "–", and the table shows every set.
  Where a file has a judge of its own - a log's health check, a checks file - its findings come first and the
  automatic flags after them (three shown, "+N more"); the *Checks* chip on the strip counts the same parts as the
  panel ("Checks: none failed · 3 to look at · 19 automatic flags").
- Fixed: **the report you send says what it should and nothing more.** *How to reproduce* names each file by its name,
  its samples and when it was saved - not by the folders of your computer (Settings -> *Files in a report: Full path*
  brings the full path back); a derived signal's parameters read `window=5, kind=mean`, not JSON; the process line
  counts only what there is, in its number ("1 analysis step recorded", no "0 faults"). *What to look at* puts the
  recording's flags first (a signal flat at its limit before a gap or a spike); a change of state - a log's boot
  messages, a mode change - is a moment in its table, no longer a warning at the top.
- Fixed: ***What changed?* counts that add up.** One line under the answer now accounts for every signal asked about,
  each once - "13 signals: 6 changed · 5 did not change · 2 left out as telling nothing"; the headline and the filter
  count the same way (before: "5 signals changed", "6 of 6" and a total of 14 for a file of 13). The first change is
  given on the plots' clock and from the span's start ("Wind at 38.02 s (-0.38 s from the span's start)"), and the
  span line says what the relative times count from. One name for the action everywhere: *What changed?* ("1 signal",
  not "1 signals"). The caveats ("likely is not proof of cause") and the usual-level line are unchanged. The timeline
  says why the event's own signal has no bar of its own (it is counted in the headline).
- Changed: **the top bar's folder is a labelled *Open*.** It opened a *session*, while a folder everywhere else means
  "open a file" - and there was no way to open a data file from the top bar. *Open ▾* now offers *Open files…*
  (Ctrl+O), *Open session…* (Ctrl+Shift+O) and the recent files; its label folds away on a narrow window like the
  others.
- Fixed: **a click in Compare's similarity list no longer replaces your plot.** It put the signal into whichever plot
  happened to be active, silently. The first click now opens a *Similarity* tab of its own, and later clicks flip
  through that one plot - your tabs, plots and layout stay as they were (one Undo takes it back). The list says so,
  with *Shift+click: a new plot here*. The tab is found again after a restart (no second one), and its name follows
  the language.
- Fixed: **an example's last line goes once you move on.** After its last step an example's line stayed above every
  panel - over the Report editor, the Messages steps, Checks - taking two or three lines on a small window. It now
  stays while its answer is on screen (no timer: it is there to be read) and goes when you open another panel or
  another file; *Help -> Examples* opens the example again.
- Changed: **Compare says what its numbers are.** The similarity % has a definition where it is shown (100 % minus the
  RMS difference as a share of the signal's range - why signals in different units can be ranked together); the
  selected signal's RMS Δ and Max |Δ| carry the signal's unit, and *Correlation* is written out. The ranking is
  unchanged.
- Changed: **the automatic flags on the run-at-a-glance strip are easier to hit** - the ring stays 12 px, its click
  target is 24 px.

## 1.36.0 – 2026-11-24

**Highlights:** **One app, not separate sections.** Investigate, Messages, Checks and the Report open as pages in the plots' place, all in the same frame - a list on one side, the thing you work on beside it - and step back beside the plots when an action needs them; Sweeps reads the same way. *Messages* has one clear form to say which signals carry bytes. And every example is built in front of you, two or three steps each, from the raw file to its report.

- Fixed: **a link recorded on Windows could have its bytes out of order in time.** Windows' clock moves in steps of
  up to ~16 ms, so packets that came in the same step were stamped with one time and their bytes overlapped. The
  receiver now stamps with a high-resolution clock, and a recording is always read in order - also one made before.

- New: **Investigate, Messages and the Report are pages of one app.** The workspaces you read and work in open on the
  whole screen in one frame - the head where the plots' bar is, the demo's line under it, a list on one side (the byte
  streams, the conditions, Checks' sections, the report's parts) and the one you work on beside it. Messages opens as a page; Investigate opens as a
  page while *What changed* is shown and beside the plots while you place the cursors; anything they do that needs the
  plots (a new tab, the cursor moved by you) brings the plots back with the panel beside them; playback does not, so a
  page stays a page while it plays. The ⤢ / ⤡ in the head moves a page beside the plots and back, and each panel
  remembers your choice. The tools that act on the plots (Files, Create, Compare, Checks) stay
  beside them. The Inspector belongs to the plots: it is not shown beside a page and comes back with the plots (its
  top-bar button says so while a page is on screen). *Checks* joins the same frame: beside the plots by default (a
  finding or an event is a click to its time), and with the ⤢ in its head a page - the file and its sections (checks,
  events, parameters, the file, instruments, hardware) in the index column, the section read beside it. *Sweeps* reads
  the same way: its row of steps is the page's head, with the study's name where a page has its title, the study's
  column beside the step worked in.
- New: *Messages* - **one clear place to say which signals carry bytes.** *Add a stream* opens a short form: one signal,
  the two signals of a link (TX and RX), or byte columns with one message per row (the byte_0..byte_N columns of a
  file in one click). It is open by itself while no stream is found. Before, two signals or columns needed a
  right-click in Files (still there as a shortcut).
- Changed: **examples built in front of you.** *A serial link*, *messages to signals*, *a GPS receiver's raw NMEA* and
  *a test report, step by step* (was *a report made for you*) open as they are - the raw bytes, the two runs - with a
  line of steps above them, counted (2/3): each step says what is on screen and what to do next, its button does it
  (look for the messages, plot them, write the link's report; open the link, use the structure files, make the
  recordings; the track, then speed and satellites; rank where the two runs differ, then write the report). *Show the
  result* does every step left at once, and a step you do by hand (a panel opened from the rail) moves the line on.
  Opening an example whose files are already open now starts its line too. The other demos lead on the same way, two or three steps each: the
  flight (play it, what Checks found, its report), two flights and the car's three runs (rank the differences, then the
  report), the bench and the ArduPilot log (Checks, then the report), the model against its flight (align the clocks,
  then rank where they differ) and *Find out what went wrong* (the cursors around the first bump, then *What changed?*).

## 1.35.0 – 2026-11-23

**Highlights:** **A report editor that behaves like an editor, and Messages you can undo.** The report's text has its own Ctrl+Z - a whole run of typing or a piece the app put in, with the cursor where it was - comments with Ctrl+/ (left out of the report, plots and values inside them too) and the line keys of a code editor. In *Messages* one field is removed alone (Undo in the notice), a stream can be forgotten or taken off the list, and *Add a stream* defines any signal - another TX, another link. *What changed* keeps the spans you asked about before, a click away. And the file dialog no longer loses a click made while a folder loads.

- Fixed: the **file dialog lost a click** made while another folder was still being listed: after a path typed and Enter,
  the old folder's list stayed clickable; a file picked there was dropped when the new list came and *Open* stayed
  disabled. Now the old list takes no clicks (and dims if the new folder is slow) until the new one is shown.

- New: the report editor has **its own Undo**: Ctrl+Z goes back a whole run of typing, or a piece the app put in (bold, a
  plot from the library, a paste), with the cursor where it was - not one letter at a time; Ctrl+Y / Ctrl+Shift+Z redo.
  Also as ↶ ↷ in the editor's toolbar.
- New: **comments in the report** - Ctrl+/ (or the toolbar's `<!>`) makes the selected lines a comment, `<!-- … -->`
  in Markdown, `%` in LaTeX, and makes them text again. A comment stays in the text and is left out of the report,
  references inside it too. And line keys: Tab / Shift+Tab indent the selected lines, Alt+↑ / Alt+↓ move them,
  Ctrl+Shift+D duplicates them (listed under ? in the editor).

- New: *Investigate* - **more than one What changed.** With the two cursors around another span, *What changed between the
  cursors?* opens it and the one shown goes to *Asked before*: a click shows it again, its ✕ takes it off the list,
  *Clear all* takes them all. ✕ on the one shown closes it.

- Fixed: *Messages* - **removing one field removed its whole message.** Each field is now one row (name, byte, type, order,
  unit) with its own ✕ always in sight, and the field's conversion (scale, add, formula) folds under it; a removed field
  comes back with *Undo* in the notice. A whole message is removed only from its own 🗑 button, after a question that says
  how many fields go with it. Messages fold to their header.

- New: *Messages* - **a byte stream can be taken away.** Each stream's ⋯ menu: *Start over*, *Forget the definition* (a
  stream the app finds by itself stays listed) or *Remove from the list* (a stream added by hand) - asked first, one Undo.
  **Add a stream** at the top of *Byte streams* defines any signal of the open files - another TX, another link - without
  the right-click.

## 1.34.0 – 2026-11-22

**Highlights:** **An interactive plot straight onto a Confluence page, and messages from bytes to variables made plain.** *Send to Confluence…*: paste the page's link - the plot or tab is on the page, live with every sample, where you put `[[signalviewer]]` or under the heading you choose (set up once: the address and a token; try it with no Confluence: `tools/try_confluence.py`); drag a plot or a tab out of the window - a folder gets the interactive page, Chrome opens it, Word gets a sharp picture. *Messages*: every message counted and in its order, one message's variables plotted alone; the bytes as hex, numbers or ASCII, doubles and text, a conversion formula; any column as the direction; a header told from a footer by the pauses. Every plot zooms its values too. LaTeX built in - nothing to install.

- New: **Send to Confluence** - the easiest way to put an interactive plot or tab on a Confluence page: the plot's ⋯ menu (or a tab's menu, or Ctrl+K) → *Send to Confluence…*, paste the page's link, OK. The app attaches it and adds the macro that shows it - live, every sample - nothing to save, drag or paste. Set up once in *Settings → Confluence*: the address and a personal access token (*Save and test* says who you are). Sent again, the page shows the new version. **Where on the page:** write `[[signalviewer]]` in the page where the plot should go (`[[signalviewer: its title]]` for one plot), or choose when sending - the end, the start, or under one of the page's headings; sent again, a plot stays where it is (moved by hand too), and a copy on another page still shows it. Confluence Cloud has no macro that draws it in the page: there it gets a link that opens it live. **Try it with no Confluence:** `python tools/try_confluence.py` runs a stand-in on this computer.

- New: **drag a plot or a tab out of the window** - by the plot's ⠿ grip or the tab itself. On a folder or the desktop it becomes an interactive page (HTML, every sample); on Chrome or Edge it opens there; in Word, an e-mail or an editor its picture with the title. After a drop outside the app, the toast offers *Send to Confluence* (live in the page) and *Copy for Confluence*.

- New: **Copy for Confluence without the HTML macro** - Confluence Data Center keeps that macro off by default. *Settings → Confluence → The macro that shows it → Signal Viewer macro*: an administrator installs the Signal Viewer user macro once (the button beside it saves its template, with the steps), and the copy becomes `{signalviewer:file=…}`, pasted with *Insert → Markup* - the plot or tab as live as before.

- New: **Settings → Copied pictures** - *As on screen*, *High (×2)* (the default) or *Print (×3)*: *Copy image* and the picture in *Copy for Confluence* are drawn again from the data at that many times the pixels - sharp in Word, a slide or print.

- Fixed: **the values axis zooms too, everywhere** - in the app an XY plot, an FFT, a step response and the envelope zoom both axes like a time plot: the drag's direction picks the axes (sideways x, up / down y, diagonal a box), the wheel around the pointer (an XY plot both axes, else x; over the value axis or with Shift the values, Alt x only, Ctrl both - as on a time plot), a double click shows everything (an XY plot's y no longer jumps back after a zoom). In the HTML page the same, and a time plot's values zoom by an up / down drag or the wheel over its value axis.

- New: in the HTML page (a report, a tab, a Confluence copy) the **time plots of a tab zoom together and share the cursor** - a drag, the wheel or a double click on one moves them all, a click places the cursor (and its values) in every plot. The 🔗 button at the top makes each plot zoom on its own again.

- Fixed: in the HTML page (a report, an interactive plot, a Confluence copy), an **XY plot zooms both axes** - a box zooms x and y together, the wheel zooms both around the pointer (Alt: x only, Shift: y only), a double click shows everything again. Before, the y axis jumped back to fit and the wheel did nothing.

- New: *Messages* step 4 lists **every message in the stream with its count and share** - a histogram of the messages, the types not described yet too. Untick one to leave its values out of the recording (still counted); **Plot** beside a message shows that message's variables alone, a plot per variable. The recording has a new signal, **`message`**: which message passed when, by name - a lane under its plots shows the messages in order.

- New: *Messages* - **the bytes as hex, numbers or ASCII** (or hex with the character under it), and pointing at a byte shows what the bytes from it read as: 16 / 32-bit LSB and MSB first, float, **double**, text. A byte's menu offers a **double** (8 bytes) and **text (ASCII)** to the end of the values, each choice showing the value it reads there. A value can take a **conversion formula** on its raw value `x` (`x*0.01 - 40`), as any formula in the app; text in a binary message becomes a text signal of the recording.

- Better: *Messages* proposes a message's variables more often right - a **16-bit counter** (LSB or MSB first) is one value, not a byte and a type; **a double** (8 bytes) and **text** (ASCII) are recognised; a message's trailing 00 / FF is no longer taken for a footer; a byte that changes slowly is not proposed as the type byte. A type byte proposed by mistake: its menu says **Not the type byte**. The Messages panel opens wider (520 px; drag its edge as before).

- New: **any column can say a byte's direction** - not only a TX / RX text column: a node address, a port, any column with 2 to 32 values. In *Messages* step 1, choose the column, then its value for TX and its value for RX (each shown with how many samples have it); bytes with its other values are in neither direction, and the panel says how many.

- Fixed: *Messages* took a message's **footer for its header** when the recording started inside a message (from the bytes alone, a footer frames the stream as well as the header). When the stream pauses between messages, the app now goes by the time: a header comes right after a pause, a footer right before one. Step 2 says so, and each repeating pattern's tooltip shows how often it comes right after or right before a pause.

- New: **LaTeX built into the app - nothing to install.** *PDF (LaTeX)* and reports written in LaTeX now work on any computer, offline: the app carries the Tectonic engine (XeLaTeX) and a small bundle of TeX Live files (~13 MB) - what the reports need, Hebrew included, and the usual Overleaf packages (amsmath, mathtools, booktabs, tabularx, siunitx, TikZ, hyperref, geometry, fancyhdr, listings…). A TeX Live / MiKTeX on the computer is still used first, for every package; a package the built-in LaTeX lacks is named in the error. A formula matplotlib cannot read and no TeX can draw (matrices, aligned equations) now shows in the page as MathML instead of an error.

- Fixed: a formula in the report (e.g. `$v = \frac{d}{t}$`) sometimes showed as an error or in another style - two previews drew it at the same moment and matplotlib's formula drawing is not thread-safe (145 of 160 drawings failed in a test that does that); they are drawn one at a time now.

## 1.33.0 – 2026-11-21

**Highlights:** **LaTeX in the report, and from raw bytes to variables in four clear steps.** Write the report in LaTeX as in Overleaf - your preamble and packages, with the app's plots, ready-made parts and values still in it - previewed as the PDF your own TeX makes, offline, or sent to Overleaf as a project; LaTeX blocks and any formula in a Markdown report drawn by TeX. A byte signal opened in *Messages* now walks you through it: what it carries, the byte patterns that repeat and the first messages byte by byte (click a byte to say what it is), each message's values as you define them, and a recording saved as CSV like any input.

- New: **from a raw byte signal to its variables in four clear steps** (the Messages panel; owner: "alone it was not clear how to go from the raw signal to the recording's variables and the message's definition"). Open a stream: **1** what it carries (TX, RX, both with a direction signal, or a TX and an RX signal); **2** the messages in the bytes - the **byte patterns that repeat** (the header, a message's start, the footer) with how often, the template proposed by itself in one line, and **the first messages byte by byte, each byte coloured by its role** (header, length, type, a value, checksum, footer); **click a byte to say what it is** (the header ends here, the length byte, the type byte, the footer, *a value starts here* - 8 / 16 / 32-bit, signed, LSB or MSB first, float - or *not a value*), click a pattern to use it as the header or the footer; text sentences show their parts between the commas; **3** each message's **values in the first messages**, updated as the template changes, with the form / JSON; **4** **make the recording**, **save it as CSV / Parquet / MAT / HDF5**, plot the messages, add them to the report. The whole stream is counted by the template (messages, bad checksums, types not described). [Messages](docs/messages.md).
- New: **LaTeX in the report - as in Overleaf, offline.** *Report → Written in → LaTeX* turns the report into a LaTeX document (your preamble, packages, `\section`, `align`, `tabular`, `\includegraphics`…) while `[[plots]]`, the ready-made `[[parts]]` and `{{ values }}` keep working in it (a figure as vector PDF, the part's sections and tables, the number on every sample); **the preview is the PDF** this computer's LaTeX makes, and an error says its line in the text (a click goes there). In a Markdown report, a ` ```latex ` block (and any formula mathtext cannot read - matrices, `aligned`, `cases`) is drawn by TeX in the page, the PDF and Word. Two new outputs: **PDF (LaTeX)** - typeset here (XeLaTeX: Hebrew and system fonts; LuaLaTeX; pdfLaTeX) - and **LaTeX (.zip)** - `main.tex`, the plots as vector PDF and a `latexmkrc`, ready for Overleaf's *Upload project*. It uses the TeX installed on the computer (TeX Live / MiKTeX / MacTeX, once, then offline); without one the .zip still works. [Writing a report → LaTeX](docs/reports.md#latex-as-in-overleaf-offline).
- Fixed: in Sweeps, a step clicked right after a round of the loop (e.g. *Results* while the round's first results were still being read) was undone a moment later - the screen went back to *Next runs*. The click now stays.
- Fixed: after a recording was made from messages, a Save / Open dialog could start in a folder that does not exist ("Folder not found").

## 1.32.0 – 2026-11-20

**Highlights:** **ready reports made of ready-made parts, and bytes to signals.** A serial link, a radio or a bus recorded byte by byte - or heard live on a serial port, UDP or TCP - is decoded by itself: its messages, their structure (proposed by the app or written by you: 16-bit values LSB or MSB first, 32-bit, floats, bits, a footer) become a recording of their own, a raw NMEA file opens as a track on the map, and a *Link review* report says what passed on the link - which message answered which, what went unanswered, the handshake. **One Messages panel** holds all of it: the byte streams of the open files, the message types of the logs (MAVLink included), the links running now and a library of structures. And: **ready reports made of ready-made parts.** Beside the report's text, the app shows what the open files have - commanded / measured pairs, map objects, states, files to compare - and one click writes an *Automatic report* (or a control review, a navigation review, a comparison of the files) made of parts you then edit: commanded vs actual, navigation errors between objects, the scenario and its special moments, and - with several files - the signals that differ most and the central region of the change, zoomed. Tables pasted from Word or Excel become tables, pictures are kept in the session, and your own report templates come back in any session.

- New: **ready reports.** *Report* → the list on the left starts with *Ready reports*: *Automatic report - everything found*, *Control review*, *Navigation review*, *Comparison of the files* (each offered when it fits). One click writes the report - a title, *What to look at*, the parts that found something, each under its heading, and a place for the conclusion - replacing a report nobody wrote yet, or going in where the cursor is. It is ordinary text: delete, move, write around it.
- New: **ready-made parts, by category**, each one click or drag: **commanded vs actual** `[[tracking]]` - every command and its measured value, paired by their names (`DesRoll`/`Roll`, `roll_cmd`/`roll`, `alt_target`/`alt`, `…_setpoint`…), with the RMS and largest error and when, the bias, the delay, each step's overshoot and settling time, and pass / fail against a tolerance (`| tol 2, outside 1%`); **navigation between objects** `[[navigation]]` - each object's position, velocity and attitude errors against the reference - one plot per axis, every object (and every file) a line in it - against a reference the app guesses (a simulation's truth, else a receiver) and you can change; **the scenario** - `[[states]]` (each mode / phase / status as a time line: stretches, durations, where), `[[trajectory]]` (distance, farthest, highest, fastest, and every file's track on a map) and `[[moments]]` (one time line of the special moments: phases, a status lost and back, leaving and returning to the ground, the largest errors, a signal stuck or at its limit, gaps, spikes); **what to look at** `[[summary]]` - the most important things the other parts found, worst first. Every number on every sample; a part that finds nothing says so.
- New: **the main differences between files** `[[differences]]` (two or more files open): every shared signal compared with the baseline (the file named *ref* / *baseline* / *golden*…, else the first; changeable), ranked by how much it differs as a share of how much it moves - **overall and in its own region**, so a signal the same everywhere but in one place stands out; **the central region of the change** and the first signal to diverge; the top signals zoomed on their region with every file's line, a plot of where the files differ, states and parameters that differ, the rest in a table at the end.
- New: **a table of contents** `[[toc]]` (the headings, the parts' too, as links that jump to them; the ready reports start with one) and **My parts** - select any piece of a report and keep it under a name, one click into any report.
- New: in a plot with **a second value axis** (in the report's page, PDF and Word) each axis is titled with its lines' names - the right one in its line's colour - so it is clear which axis the error is read on.
- New: **a plot from names in the text**: `[[plot Roll, DesRoll | 10..60]]` (a name in several files is drawn from each; `plot xy Lon, Lat`).
- New: **paste tables from Word, Excel or a web page** - they become tables (Hebrew kept, merged cells repeated); Word's headings, lists, bold and italic come too (Ctrl+Shift+V: plain text). **Pictures** - pasted, dropped or with the 🖼 button - are kept in the session (made smaller), travel with it and with templates, and go into the page, the PDF (now drawn there too) and Word.
- New: **your own report templates**: *Save as my report template…* keeps the report under a name, offered again under *Ready reports* in any session. A template saved from the template library now carries the written report, and brings it to a session that has none.
- New: **a recording overview for any recording** `[[overview]]` (not only flight logs): each file's signals, duration and rate, its data quality, every signal's statistics and its first signals plotted - the automatic report starts with it, so a car's, a bench's or a simulation's recording gets a report too.
- New: **demo recordings** for the report - *Help → Examples → a report made for you* opens them with the automatic report (`examples/report_demo`, written by `tools/make_report_demo.py`): one generic test mission with a scenario, four commanded / measured pairs, a truth, an estimate and a receiver - and the same mission with a gust and the receiver lost in the middle.
- New: **messages in a byte stream.** A signal holding a link's bytes one by one (a serial port, a radio, a bus) - or columns `byte_0…byte_N`, one message per row - is decoded by itself: the header, the length byte, the type byte and the checksum (sum8, xor8, CRC-16 CCITT / Modbus, Fletcher-16…) are found, broken messages resynced and counted. Open it in the **Messages** panel (or right-click it → *Decode as messages…*): say what it carries - only TX, only RX, or both with a column that says the direction of each byte (and which value is TX) - kept in the session; it makes a tab with the bytes, the message type, the length, the interval and checksum good / bad; the report part `[[messages]]` (and the ready report *Link review*) gives the number of messages, **the packet's make-up** (the fixed header, the length and type bytes, the payload per kind, the checksum or none), a table per type (count, rate, period, jitter, length, checksum errors), the order they repeat in and the messages in order as they came, the gaps, and plots of the messages per second and the intervals by type. A link recorded both ways in one signal with a direction column (TX / RX) is split into its two streams, and **the two directions are put together**: which message answers which (the request's sequence byte echoed, found by itself), answered / unanswered requests and when, retries, the reply latency (mean, 95 %, largest) and its plot, and the handshake at the start and every reconnect. Demo: *Help → Examples → a serial link, byte by byte*.
- New: **messages to signals.** Describe what each message holds - or let the app propose it from the stream: the header, the length and type bytes, the checksum, and each message's fields guessed from how they move (16-bit values **LSB first or MSB first**, signed or not, 32-bit integers and floats, counters, flags) - and the values become **a recording of their own**: `ATTITUDE.roll`, `STATUS.battery`… for plots, the map and the report. Binary or text: **NMEA 0183 is built in** (`$GPGGA`, `$GPRMC`, `$GPVTG`… - latitude / longitude from `ddmm.mmmm`, the time from `hhmmss`, `*HH` checked), and any other `$…,…` sentence gets its fields by place. A message can end with a **footer** (fixed end bytes such as `0D 0A`; with no length byte it ends there; the app proposes it). Edit the structure as a form or as JSON, save it in the structure library (a `.svmsg.json` file) and use it again; the session keeps it and makes the recording again when opened. A raw **`.nmea` file opens as a recording** at once (its position a track on the map). Examples: *Help → Examples → messages to signals* and *a GPS receiver's raw NMEA*.
- New: **listen to a serial port (UART), UDP or TCP.** *Live ▾ → Listen to a link*: a connection (`COM5` with its baud, `udp:0.0.0.0:5600`, `tcp:host:port`, `tcpin:0.0.0.0:port`) and the messages' structure (from the structure library - NMEA built in -, a `.svmsg.json`, one kept in the session, or plain bytes). What comes in is recorded to a file (`.svraw`, the structure beside it) that opens at once and is followed live - the decoded values grow on the plots and the map; *Stop* keeps the recording. Nothing is sent. `tools/send_link_demo.py` plays the examples' streams over UDP / TCP to try it without a device.
- New: **one home for messages - the Messages panel** (on the left, beside Investigate and Report). It lists **the byte streams** of the open files with their messages at a glance - how many, the header, the checksum and its errors, each type and its rate - and opens each one in place: what it carries, its structure, then *Plot the messages*, *Make the recording* or *Add to the report*. **The message types of the open logs and recordings** - MAVLink `.tlog`, ArduPilot `.bin`, PX4 `.ulg`, a link's recording - with their fields, how many and how often (a click plots one). **What is running now** - a link, MAVLink (started and stopped in *Live ▾*). And **the structure library**: NMEA built in, your structures (*Save to the library* - `.svmsg.json` files in `~/.signalviewer/structures`, to copy to a colleague) and the ICD layouts of the readers folder, offered in the panel and in *Live ▾ → Listen to a link*. A link recording opened without its structure says so, with a button to the panel. *Decode as messages…* on a signal opens the panel on it (it was a dialog); Ctrl+K → *Messages*.
- New: **clear only the report.** *Clear → The report* empties the report's text and pictures (its title, language and theme stay; it asks first, one Undo brings it back), and the Report screen's ↺ offers *Empty* beside *Back to the report made from the open tabs*. *Clear → All tabs* now says when the written report still points at the tabs that went, with *Clear the report too*.
- New: **the training film is narrated** - a voice says what is done and why, over ten chapters (a new one on messages; reports with the ready-made parts) - [docs/media/training.mp4](docs/media/training.mp4), about 7 minutes.
- Fixed: a long table in a PDF report ran off the page; it now goes on over the next pages.

## 1.31.0 – 2026-11-18

**Highlights:** **write the report like a document.** *Report* now opens an editor in place of the plots: write it like Markdown, put a plot or a whole tab in with `[[Attitude.Roll]]`, a value with `{{ max(Roll) }}` - computed on every sample, over a time window, while a condition holds, of a formula, or kept in a variable - and math with `$…$`. The page it makes is shown beside the text as you type, and HTML, PDF and Word are made from the same text.

- New: **the report is a document you write** (*Report* on the left; the same button goes back to the plots). Headings, bold and italic, lists, tables, callouts (`> [!FINDING]`, `> [!WARNING]`…), links, your own pictures, page breaks and math (`$\omega_n = \sqrt{k/m}$`), each paragraph right-to-left when it starts in Hebrew. `[[tab]]` puts a whole tab in, `[[tab.plot]]` one plot (by name, or `tab2.plot3`), with `| 10..60` for a time window and `| no table` / `| table only`; `[[notes]]`, `[[findings]]`, `[[investigation]]`, `[[process]]` and `[[verdict]]` the parts the report always had. `{{ max(Roll) }}`, `{{ mean(Speed, 10, 60) }}`, `{{ rms(Roll - DesRoll, when="Gust") :.2f }}`, `{{ stretches("Gust") }}`, `{{ peak = max(Roll) }}` then `{{ peak * 2 }}` - signals by name as in formulas, every value worked out on all the samples. See *Writing a report* in the documentation.
- New: **a live preview** beside the text (*Write · Both · Preview*): exactly the page the HTML file will be - interactive plots, the statistics tables, the time bar.
- New: **nothing to type by heart**: the *Insert* list beside the editor puts a tab or a plot where the cursor is (click, or drag it into the text), *Value…* writes a value (a signal, a statistic, the whole recording / between the cursors / what the plot shows, a condition); typing `[[` or a name inside `{{ }}` offers the names (Tab takes the first); **Add to report** in a plot's ⋯ menu, a tab's right-click menu and Ctrl+K adds it at the end; a toolbar for headings, lists, tables, math, callouts and page breaks; Ctrl+B / Ctrl+I.
- New: **what cannot be filled is said** - a tab or plot not there, a closed file's signal, an unknown condition: a red ⚠ with the reason in the preview and the files (never an empty cell or an old number), counted at the top; saving asks first.
- Changed: **the Report panel became the editor.** A report made before opens as the document its form made - its title, introduction, the process in brief, Compare's verdict, the investigation, its tabs' plots (the ones unticked stay out), the summary and the notes, in the same order - and the session is not changed until you edit it. Each pause in typing is one Undo step. Compare's *Report…* adds the verdict to a report already written.
- Fixed: **Hebrew in PDF reports and pictures printed backwards** with a recent matplotlib (3.11, which orders right-to-left text itself): the app ordered it a second time. It is now ordered once, with older and newer matplotlib alike.

## 1.30.0 – 2026-11-18

**Highlights:** **plots into Confluence, live; copies of plots and lines; steadier with big files, a smaller download.** *Copy for Confluence* saves a plot or a tab with every sample and copies a few lines for Confluence's HTML macro: the plot is live in the page - zoom to every sample, the cursor, lines on and off, the statistics and the notes. A plot can be copied whole into another plot, and a line copied or moved to another plot from its legend chip. Many heavy computations at once no longer exhaust memory, and the packages no longer carry the examples' recordings (each is written the first time it is opened). (1.29.1 was never published: its build failed on Windows and macOS; everything in it is here.)

- New: **copy a plot to another plot.** *Copy to…* in a plot's ⋯ menu (or Ctrl while dropping the plot by its ⠿ on another plot) makes a full copy and leaves the plot as it is: an empty plot becomes the copy - its type, every line with its colour and style, its axes; a plot of the same kind gets all its lines added. *New plot on this tab* and *New tab* are there too.
- New: **copy or move a line to another plot from its legend chip.** Right-click a chip: *Copy to plot* and *Move to plot* list every plot, on any tab. (Dragging the chip still works - Ctrl while dropping copies; it now also reaches plots on other tabs through the menu.)
- New: **Copy for Confluence (interactive), every sample.** A plot's ⋯ menu, a tab's right-click menu and Ctrl+K save the plot or the whole tab as a page with all its data and copy a few lines for Confluence. Drag the saved file onto the Confluence page (it becomes an attachment), choose *Insert → HTML* (the HTML macro, which an administrator turns on) and paste: the plot is live in the page - zoom down to every single sample, the cursor's values, lines on and off - with its statistics table and the notes; maps and 3D views as in the app's HTML report. The page's editor holds only those few lines (a whole page pasted into the macro, megabytes, could stall it); the reader's browser loads the attachment, in a frame of its own that cannot touch the page's look, and several can share one page. Without the attachment the box says what to do. Pasted straight into a page without the macro, Word or an e-mail, the same copy gives a picture with the statistics table and the notes.
- Fixed: in a Hebrew report a negative number in the statistics table read *10.9-*; it now reads *-10.9*.
- Fixed: **many requests at once on big files no longer bring the app down.** A stress test (48 requests at a time on a 10-million-row table) took the server past 9 GB until the system stopped it: every FFT, statistics, spectrogram and new signal was computed at the same time. Now a few run at once (2–4, by the computer's cores; `SV_HEAVY_JOBS` sets it) and the others wait their turn - the same test stays near 4 GB, and drawing and the cursor keep answering in a few milliseconds meanwhile.
- Fixed: two new signals made at the same moment could take the same name, and the second replaced the first; listing the signals while one was being made could fail with *dictionary changed size during iteration*.
- Fixed: the template library - after *Change folder* the old folder could come back (a late answer of an earlier refresh), the note beside a file read "not open – choose a file" for a moment before the suggestion came, and a suggestion that failed left *Open* greyed out.
- Changed: **smaller downloads.** The installer, the portable packages and `pip install signalviewer` no longer carry the examples' recordings (about 12 MB; the pip package goes from 27 to under 23 MB): the app writes an example's files the first time you open it - a second or two, once per version, in `~/.signalviewer/examples` - the same recordings it carried before. From the source folder nothing changes. (`signalviewer-lite` offers the Parquet example only with its `[parquet]` extra.)

## 1.29.0 – 2026-11-17

**Highlights:** **no point is left out of a picture, and every number is of all the data.** Sweeps draws every run of a big table – where many runs pass a shade, the rare ones (the outliers) as their own lines – and Keep, Exclude, groups, exports, counts and the Charts use every run, never the runs drawn. X-Y, 3D, map tracks, error traces and the envelope keep every short spike of a long recording. Sweeps' plots stay smooth with hundreds of thousands of runs, and *Settings → Sweeps* sets how many runs are drawn as lines.

- New: **Sweeps draws every run, however many there are.** Above *most lines to draw* the parallel plot no longer shows a sample: every run is in the picture – where many runs pass, a shade (darker = more); the rare runs, the outliers, as their own lines – so a single run far from the rest is always seen. *Settings → Sweeps: above it, draw* can still choose a sample (said under the plot). The axes now always span the whole table (with a sample, a run missing from it could shrink an axis).
- New: **Settings → Sweeps: most lines to draw** (50,000 · 200,000 · 500,000 · 1,000,000 · No limit; 200,000 by default). Up to it, the Data step's plot and All runs draw every run as its own line – they drew at most 50,000. Above it, *Sweeps: above it, draw* chooses **every run as density** (the default, below) or a sample of the runs your filters keep (taken again as a filter moves, said under the plot). The count above the plot (*1,234 of 200,000*) is always of the whole table.
- Fixed: **Sweeps' All runs on a big table – Keep, Exclude, Save as group and Export shown now use every run.** Above 50,000 runs the plot draws a sample, and these four acted on the runs drawn: *Keep* could leave out sets that had matching runs outside the sample, and *Export shown* wrote only the sampled runs. They now ask for the whole table – the sets kept, the group and the file are the same however many runs are drawn. A group saved from a brush on a scenario or a run's result in All runs keeps the sets that have such runs (frozen ❄); a brush on parameters saves a live group as before.
- Fixed: **Sweeps' Charts in All runs count every run.** With more runs than *most lines to draw*, the histograms, boxes, correlations, the history and the point plots were worked out from the runs drawn (a sample); they now use every run – a point plot shows where many runs fall as shades and the rare ones as points. The matrix's small point plots no longer leave out every other point when there are many.
- Fixed: **a short spike is never left out of a picture.** X-Y plots, the 3D plot, an object's track on the map (2D and 3D), the objects' error traces, the Monte-Carlo envelope's band and What changed's small curves drew a long recording by keeping every n-th sample, so a glitch of one sample could be missing from the picture. They now keep, of each stretch, its highest and lowest values – every excursion is drawn – as the time plots always did. The error along a track (its median and 95th percentile) is now worked out on every sample.
- Fixed: **a Sweeps filter remembers the tab it was made in.** A filter dragged in *Parameter sets* on an output (its mean or worst case), the goal, a condition's margin, the rank or the score keeps parameter sets – in *All runs* it now shows **every run of those sets**; it was applied to each run's own value of the same name, or silently ignored when the runs have no such column. A filter made in *All runs* keeps runs – in *Parameter sets* it keeps the sets with at least one run that passes. A filter on a parameter is the same in both tabs. A chip above the plot says what was kept in the other tab and what is on screen with every filter (*Kept in Parameter sets: error 6 – 8 → 84 sets, all their 1,680 runs*), with × to clear it; Keep, Exclude, Save as group, Export shown, the Charts and the counts all follow the same rule. Older studies open as before: their filters count as made in *Parameter sets*.
- Fixed: **a Sweeps chart's axes span the sets it shows.** A chart of one group (*Hold every condition*) was stretched by sets it does not draw – one run of 250 in a failing set made the Pareto chart 250 by 250; its axes now fit its own sets. In a histogram, a bar of a single set among hundreds is now always seen (it could be thinner than a pixel).
- Changed: **Sweeps' Keep and Exclude act on what *Show* shows**, with no filter needed – *Show: Holds*, then *Keep*, keeps the sets that hold as a step (*Restore* undoes it), so Show can then be set to *All* or a group without losing it.
- New: **a *holds* axis on the Sweeps parallel plot** whenever the goal has conditions, reading ✓ / ✗ – drag on ✓ to keep the sets that hold.
- Changed: **Sweeps' parallel plot stays smooth with hundreds of thousands of lines.** Lines are drawn a few at a time, so the page answers at once – the first picture in a fraction of a second, the rest filling in – and hovering a line or dragging a filter on an axis no longer redraws every line (with 200,000 lines a drag froze the page for about a second at each move; now it follows the pointer). The lines a filter leaves out are drawn faint at any number (they disappeared above 60,000).
- Changed: **a Sweeps table saved as an HTML page carries every row up to *most lines to draw*** (it carried a 50,000-row sample) and draws them the way the app does – the first picture at once, the rest filling in, dragging a filter smooth.

## 1.28.0 – 2026-11-17

**Highlights:** clear to a newcomer, and **the window back to the data**: plots take more of the window (a one-row plot head, the flags on the mode lane, the cursors' times under the plot), one colour per file wherever runs are compared, a folder of recordings that reads as recordings, Sweeps' three equal starts and its answer in words, six example cards. **A folder of recordings becomes one table in Sweeps** – a row per recording,
the same measures in each, parameters from the file names – and ticked rows open together in Recordings (the
Fleet area is gone; this replaces it). **Sweeps is one flow:** *Send runs* asks only what varies, the scenarios
and how to run; round 1's results open as a regular table, and the loop asks for its goal only when it needs it. **A sweep wrapper** runs your one simulation for every set of inputs, written
as `name: values` lines with MATLAB-style ranges. **Each demo says what to do next**, with the button that does it.
**No zoom mode to set** – a drag zooms by its direction. **One button for the page you send**, a Map bar on one row,
runs A and B easier to tell apart, a checks file that gives the same verdict in the window and in CI, and clearer
formula errors.

- Changed: **the plots take more of the window.** A plot's title, type and legend share one row when they fit (the legend takes its own line only when it does not); *PLOT 1 · ACTIVE* is gone – the ring around the plot says which one is active; a plot with a single line no longer shows its name twice (rename it from the plot's ⋯ menu); the time axis is lower and says its unit after the last number (*240 s*).
- Changed: **at most two rows above the plots.** The automatic flags are drawn on the mode lane instead of on a row of their own, and a demo's line takes the place of the run-at-a-glance row until you act on it. Once its button was pressed the line goes (or says the next step) – it no longer keeps offering *Open Checks* after Checks is open.
- Changed: the two cursors' time labels are written under the plot, in the time axis' margin, instead of on the curves – nothing covers the data between the cursors.
- Fixed: a double-click on a signal in the list plots it once (it added the signal and removed it again). A single click adds or removes, as before.
- Fixed: **one colour per file when runs are compared.** Wherever a plot holds the same signal from two or more files, each line has its file's colour – A blue, B rose – matching the A / B badges. *A simulation against its flight* coloured its lines by signal because the flight log writes a unit after the name (*ATT.Roll [deg]*); the plot from the Compare table did too. A colour you set by hand stays.
- Changed: **a folder of recordings reads as recordings.** In Sweeps, a table made from a folder of recordings (or from the Runs matrix) has the steps *Data → Columns → Limits → Results*, counts *recordings*, and no longer offers *Send runs* or *Next runs* or speaks of parameter sets. The *A folder of recordings* demo opens with its answer: X8-A's vibration rose from 18 to 67 over its six flights – *Show X8-A* puts them on top, ticked, ready to open in Recordings.
- Changed: **Sweeps starts three equal ways** – *I have results*, *Start from nothing*, *A folder of recordings* – each one click, with its examples under it (*New study…* is in Open ▾).
- Changed: when the loop converges, its page writes the answer in words: the best set (*Kp = …, Ki = …, Kd = …*) and its value.
- Fixed: a study with tables but none open no longer reads *needs a table* under Columns and Goal – it says to open one of its tables; the status line says *1 table*, and *none open* when that is so.
- Changed: one set of rules for every formula – a signal's, a Sweeps column's and a study's constraints are checked the same way; a name with __ is refused everywhere (in Sweeps it was read as a column of that name).
- Changed (from the source folder): the built UI is no longer kept in the repository. The first `python run.py` builds it (Node.js LTS needed, about half a minute) and the next starts are immediate; it is built again only when the UI code changed. The installer, the portable package and `pip install signalviewer` carry a built UI, as before.
- Changed: the welcome screen shows six examples – an ArduPilot log, *Find out what went wrong*, a simulation against its flight, the same mission flown twice, a folder of recordings and the smart-sweep demo. Every example (also the drone flight, the car runs, the pump bench, the results table and the three drones) is in **Help → Examples**.
- Changed: **Sweeps is one flow, and runs are sent from *Send runs*.** *Define the problem* is now **Send runs** (Data's side, and *New study ▸ Start from nothing*): only what varies – values or ranges – the scenarios and *How to run* (this PC, a wrapper, a farm launcher; it was in Next runs). No outputs and no goal are asked for: round 1 is ready as soon as the parameters have ranges and there is a command, and **Send round 1** runs it (saving the study first). Its results – even one row – come in as a regular table in Data, and the usual steps follow: Columns (what varies already a parameter, the scenarios held, every other number an output), Goal, Results. **The loop until convergence lives in Next runs and asks for its goal there** (*The goal of the loop*, at the top: say it in the table's Goal step, or type what to rank by); *Next round* and *Run until converged* wait for it. **Clear ▾ › Everything** now closes the study file too (asked first; the notice's Undo opens it all again). Older studies with outputs and a goal typed in their set-up open as before – their goal is shown in Next runs – and the smart-sweep demo and *I have results* work as they did.
- Fixed: after clicking a button in the bar above the plots, **Space** pressed that button again instead of moving the cursor (it looked like Space did nothing). Space is now always the cursor; Enter still presses a focused button. In a sent page, **P** plays as in the app (Space still plays there).
- Fixed: a formula's syntax error now says where: *The formula ends too early: something is missing after '{ATT.Roll} +'*, or *Syntax error at character 14: …* in the text as you typed it (it said "near position 0"). An unknown function is named, with the closest one: *Unknown function: sqrtt() – did you mean sqrt()?*
- Changed: Settings – *Camera following an object* moved from *Time and cursor* to *Map and objects*, beside the camera of a new Map.
- Changed: **two runs are easier to tell apart.** The second file opened is now rose instead of teal-green (the first stays blue), so A and B no longer look alike where their lines overlap; colours you chose for a file are kept. A setpoint (DesRoll, roll_sp, …) is now drawn above its measured value, so its dashed line is no longer hidden under the measurement.
- Changed: **the Map's bar fits on one row.** It keeps the camera (*Free · On the object*), + − and fit, and *Story*; the rest – *Profile*, *Relation*, and in 3D *Data*, *Display*, *Events*, *Measure*, the third object and *Time: Shared · Own time* – is under one **⋯** button. With the Inspector open the bar no longer wraps to a second row over the map.
- Changed: **one button for the page you send.** The Report panel had *Make a replay page…* at the top and *Create interactive HTML* at the bottom – two buttons for the same offline page. Now there is one, *Save the page (HTML)…*, at the top: the plots, the map and the 3D view on one time, Play, the log's marks, opening on the moment you look at – with the report's title, notes and conclusion below when you wrote them, and the *Made with Signal Viewer* line at the end. Without a title it is named after the recording. *Open it* in the message shows it. PDF and Word stay at the end of the panel; Ctrl+K *Send this view as a replay page* still makes the page of the tab alone.
- Changed: **one word for a log's findings.** The chip beside the timeline now says *3 to look at* – the same words as the *Checks* pill above the plots – instead of *3 findings*. The report's process line about the autopilot's own messages now says what it counts: *The messages the vehicle wrote in its log: 0 errors, 2 warnings* (it read like a second, different health check). The how-to line of the strip above the plots (*Click: pick · Ctrl or Shift+click…*) is shown on the first file only; after that it is in the strip's tooltip.
- Changed: **the Fleet area is gone; a folder of recordings is now one table in Sweeps.** *Sweeps ▸ Data ▸ From a folder of recordings…* (also in Sweeps' *Open ▾* and Ctrl+K) reads every recording of a folder – any format, one file at a time – and gives one row per recording: the same measures in each (the highest vibration, the lowest battery voltage…) and parameters read from the file names (`{vehicle}_{date}`). A `measures.json` beside the recordings is used at once (the Runs matrix's *Save measures* now saves it there); without one, the folder's first recording opens with the Runs matrix and a line saying what to define, and *Summarize* then uses that folder without asking again. In the table, **tick rows and *Open in Recordings*** opens their recordings together, their signals side by side. The welcome card **A folder of recordings** shows it on ten flights of two copters: X8-A's vibration grows flight after flight (18 → 67), X8-B's battery drops on its last flight. Sessions and settings from before open as they did; an old `fleet.sqlite` in the app folder is left alone. The Sweeps data table now fills the page instead of scrolling in a small box.
- New: **a sweep wrapper – your one simulation, run for every set of inputs.** `examples/smart_sweep_demo/sweep_wrapper.py` (Python, nothing to install) runs one simulation per set of inputs – each run gets one JSON file with all its inputs and writes one row of inputs and outputs – and collects the rows into the sweep's table. Give it the inputs as lines like `Kp: 1, 2, 5, 8:0.1:9` and `wind: calm, gusty` (MATLAB-style ranges; every combination is run), as a table of rows, or let the app hand it each round's files. Run the same command again and only the missing runs run. Point `--sim` at your own program. In Sweeps, *How to run* has a third choice, **A wrapper on this PC**, with a button that puts the example wrapper beside your study. The smart-sweep demo now runs its rounds through the wrapper and shows how, including the command to run it yourself from its folder (README there).
- New: in a study's set-up, **what varies and the scenarios can be written as text**, one `name: values` per line (*Write as text*). Values and scenario fields everywhere take MATLAB-style ranges: `0:5:20` = 0, 5, 10, 15, 20.
- Fixed: the value axis of a plot rounded small numbers to one digit – ticks at 0.00025 and 0.00075 read `3e-4` and `8e-4`, and two neighbouring ticks could show the same label, so values near zero looked wrong. Small and large ticks now keep their digits (`2.5e-4`, `1.25e6`); the 3D chart's axis the same. The values themselves (cursor, legend, exports) were always exact.
- Changed: **each demo says what to do next.** Opening a demo from the welcome screen shows one line above the plots: what it shows and the next step, with the button that does it – *Align time* for the simulation against its flight (the two now lie on one another, Undo in the notice), *Put the cursors there* for *Find out what went wrong* (around the roll's first jump at 38.4–39.3 s, Investigate open on *What changed?*), *Rank the differences*, *Open Checks* or *Play* for the others. *The same mission flown twice* now opens with both tracks on one map before its Compare tabs, and the plain CSV flight opens its own map instead of a view named after ArduPilot. Close the line with ×.
- Changed: fewer notices over the plots. Opening a file no longer announces *text read as states* (those signals are marked *Aa* in the list), and *Template: 2 tabs, 4 plots opened* goes after 2.5 s instead of 4. What was lost or damaged while reading is still told.
- Fixed: a file's name in the file list could shrink to nothing next to its badges (an aligned log showed only `B  !1  -104.4s  BIN`). The name now keeps its room: the reload and ⋯ buttons take space only while the pointer is on the row, and in a narrow list the format badge (BIN, PARQUET…) is left out – it is in the row's tooltip. The list's header says *33 signals*, not just *33*.
- Fixed: **the window and CI now give the same verdict.** A checks file kept beside a recording (`<name>.checks.json`, or `checks.json` in its folder – the file `signalviewer-cli check --checks` reads) now runs in the app too: Checks shows each check passed or failed (a click goes to the worst moment), and the *Checks* pill above the plots counts it. The pump demo now shows *2 failed* (its motor temperature and a pressure spike), as its CI run always did. With nothing checked, the pill says *No limits set* instead of *0 failed*.
- Changed: **no zoom mode to set.** A drag on a plot zooms by its direction: sideways = time, up or down = values, diagonal = a box. Shift + drag still zooms only the values and Ctrl + drag always a box; the wheel zooms time (over the value axis: the values). The *Zoom: X / Y / XY* button, its **Z** key and its three Ctrl+K commands are gone. The button that links the plots' time axes now says *Link time* instead of "X".
- Fixed: moving around the 3D map with the network allowed, the map went black for a moment every few seconds and came back. Each time finer ground heights arrived in the background, the map reloaded its whole ground. Now only the tiles it asks for afterwards use the finer heights; what is on screen stays.
- Changed: **the Map's camera is now just *Free* or *On the object*** (2D and 3D). On the object, the camera stays on it as the replay moves it: drag to turn around it, and the wheel (or + / −) goes nearer or further – always towards the object itself, all the way in to sitting on it and looking wherever you turn. *From above*, *Around it*, *Behind it*, *Cockpit* and *Look at* are gone; a session saved with one of them opens On the object if it followed one, otherwise Free. In the flat drawing the **N** button turns the map with the object (its heading up) and back to north. The HTML report's map pages have the same two cameras. A double-click on the map now fits everything and sets the camera Free (it used to fight the camera that stayed on the object). A **double-click on an object** puts the camera on it, and *Ctrl+K* has *Map camera: on …* / *Free*. The 3D map has the 2D map's keys: **F** on the object / Free, **arrows** look around the object (Free: move over the ground), **+ / −**, **0** fits everything. The flight display shows by default while you sit on the object, and the wheel and drags now go through it to the map.
- Fixed: zoomed in on the satellite map (2D and 3D), places without imagery at that zoom showed grey *"Map data not yet available"* squares. Such tiles are no longer shown or kept: the closest zoom that has a picture is enlarged instead, and tiles already cached that way are put right the first time they are shown.

## 1.27.0 – 2026-11-16

**Highlights:** a redesign – a calmer look where the data speaks, plots that read like instruments; **Sweeps as one
study** in five steps, whether you start from results or from nothing, with **one set of parameters for many systems**
and **the loop** that runs your program or your farm until it converges, fast on a million runs; a map with its
background in one place, offline areas and your own maps; every analysis tool working on any data (flight, vehicle,
bench, simulation), not only flight logs; **a demo for every part of the app** on the welcome screen; and every
report opens with the process in brief. Also new: **export a part of a recording** (signals, a stretch, a rate –
CSV, Parquet, MAT, HDF5); **a Sweeps table from recordings** – measures defined on one run, applied to the open runs
or a whole folder; a Sweeps run **opens its recording** by its number; Sweeps columns with conditions and text, and
the table's own tools; **the commanded / measured pairs** plotted in one click. (Versions 1.27.0 and 1.28.0 were written up separately but never released:
this release holds both.)

### The look – a quiet frame, the data speaks

- A calmer look: a deeper background, whiter panels in the light theme, and amber kept for the cursor and time only – the selection, the active plot and the active area now use a neutral ink ring; warnings have their own colour. Every text colour meets WCAG AA in both themes.
- Numbers – cursor values, clocks, ticks, number columns – are drawn in IBM Plex Mono (bundled, works offline), so digits line up and read like an instrument.
- Buttons, switches, chips, menus and messages look the same everywhere (one definition each); menus and messages float on a softer shadow.
- The health check's findings are cards tinted by their verdict (green / amber-yellow / red edge), the first of the new card look.
- The welcome screen shows your recent files and sessions first (as two cards), then the examples by area.
- Settings > Look > *Mode band*: the states band inside the top plot or above the plots. Settings groups, the command palette and the dialogs in the new look; keyboard keys in mono.
- The command palette shows a zoom glass for the zoom modes and a chart for plot commands (it showed the reset arrow for all of them).
- The second trace colour is now bluish green (orange moved further down the list), so a trace never looks like the cursor.

### Plots and the frame

- **The plot card**: each plot's head names it (a small *PLOT 2 · ACTIVE* label over the title), says what it shows (*3 signals · two y axes*), and keeps its few actions at its end; the legend has a line of its own under it.
- The legend reads like an instrument: each line's value at the cursor in a monospaced, bold number with its unit after it, and the change between the two cursors (Δ) beside it.
- The state lanes of a tab (such as a flight mode) are a thin coloured band inside the top plot's card, lined up with its time axis, instead of a separate row above the plots.
- Plots: axis numbers in the mono face, a quieter grid, the cursor a dashed amber line with a dot on every curve, and limits drawn as dashed red lines (a short tick in the signal's colour tells several apart).
- The timeline shows the run's modes (or any state signal) as colour along its track, under the overview line and the amber frame of what the plots show.
- On demand, the legend shows the statistics of the time on screen beside each line – lowest, mean and highest – and they follow every zoom and pan (the plot's ⋯ menu › Legend).
- The file panel counts the open signals, and for a big file offers quick filters under the search while you use it – the groups the current tab uses first – one click shows only that group.
- One top row: the Recordings tools (open / save, templates, live, undo / redo, clear, Inspector) sit in the app's top bar, and the plot tabs moved into the bar above the plots – the plots gain 40 pixels of height.
- The Inspector reads more calmly: small section labels, numbers in aligned monospaced columns, and a star on each line's statistics pins that number to the run at a glance. On the timeline, warnings now have their own colour (amber is only the cursor).
- The open hint, the tour and the messages about logs say *logs (ArduPilot, PX4, MAVLink)* / *log* instead of *flight logs*; the map's menu says *Export the run*.
- The signal list: ☆ beside the search box pins the search as a chip under it (kept in the session and in a template, with Undo); a template's pinned searches show there too, with ✕ to unpin.
- *The run at a glance* shows the profile's numbers (max altitude, battery used … - pinned from the Inspector or a template) in mono beside the run's name: a click goes to its time, ⋯ unpins it, a signal the file does not have is said, not hidden; and a *Checks: n failed · m to look at* chip (limits, data quality, the log's own check) opens the Checks panel.
- Fixed: with several plots, the first click on a button in another plot's head (its kind menu …) was lost – the head no longer moves when the plot becomes active.

### Sweeps – one study, whatever the starting point

- **Sweeps: the table's own tools.** The Columns step has *Table tools*: drop every *Not used* column in one click (and bring them back), keep only the runs where a condition holds (`crashed == 0` – the runs count reads *812 of 840*), a column's shown name and unit (axes, tables and reports use them), and a value fixed by hand (a run's row, a column, the value – listed, each taken back with one click). Each is a step of the study: the file on disk never changes, Ctrl+Z undoes it, and it is saved with the study (older studies open as before).
- **A Sweeps table from recordings – define it on one run.** The Runs matrix (Investigate; Sweeps › Data › *From recordings…*) has *Measures*: a signal by name and what to take of it – max, min, mean, RMS, std, range, first / final value, the value at a time, when it peaks, overshoot, settling time – optionally only where a condition holds; each shows its value for every open run at once, so a wrong signal shows as “–” right away. *Parameters from the names*: `kp_{kp}_wind_{wind}` reads the parameters from the file names, no regular expression. *Open in Sweeps* takes them as columns. *Summarize a folder → Sweeps…* applies the same measures to every recording in a folder without opening them: the files are read one at a time in the background (progress, Cancel; the memory of one file – measured flat over 50 files of 2 million rows), and unreadable ones are named. *Save measures…* writes them for the command line: `cli.py summarize logs/ --measures m.json --out table.csv`. The measures are saved with the session.
- **A Sweeps run → its recording, by its number.** A table without a column of file names: in a set's details, *Where are the runs' recordings?* takes a folder and a file name made from the row – `flight_{run_id}.bin` (`{run_id}` is the Run id column, any column name in braces is that column, `*` matches anything), or nothing: the file whose name ends with the run's number. The set's runs then open their recordings in Recordings. The files are looked for only when a set is shown – nothing is read ahead; a run without its file is named with the name looked for. Saved with the study, with Undo.
- **Commanded and measured, in one click.** *Plot the commanded / measured pairs* (a file's menu in the signal list, or Ctrl+K for every open file) opens a new tab with a plot per pair – ATT.Roll with ATT.DesRoll, RATE.R with RATE.RDes … – the setpoint dashed; one Undo takes it back. A pair is two names that differ by a word such as des, desired, demand, cmd, command, sp, setpoint, target or ref, before or after the name (roll_cmd / roll, TargetAlt / Alt); the same pairs are drawn dashed wherever they share a plot.
- **Export a part of a recording** (the top bar's ⤓ beside Save, or Ctrl+K › *Export recording…*): the signals on screen or all of them; all the time, what the plots show, between the cursors, or only where a condition holds (`{Speed} > 12`, with seconds around it); as recorded or at a rate you choose – values interpolated, modes and gears held, smoothed first when the rate goes down so fast vibration does not fold into slow waves. CSV, Parquet, MATLAB .mat or HDF5, with units and a small `.export.json` saying what was taken; every file opens again in the app. One file, or one per open file. The same from the command line: `cli.py export --rate 50 --where … --out part.parquet`. The plot's *Export data* now holds modes and gears too (they were interpolated between states).
- **Sweeps: export the table as edited** – CSV, Parquet or Excel, with the removed columns out, the new columns in, only the kept runs, the fixed values, the shown names and units – and the recipe beside it (`table.csv.recipe.json`), so it can be made again. In the save dialog, a name typed with another offered extension (`runs.parquet`) is kept as typed.
- **Sweeps: columns with conditions and text.** A new column's formula takes `if(test, a, b)` (nested too), comparisons (also `0 < x <= 5`), `and / or / not`, `x in (1, 2)`, text columns (`name == "mild"`, `name in ("mild", "strong")`, `contains(name, "B")`, `text(x)`), `between(x, lo, hi)`, `bins(x, [0, 5, 10])` (categories *<0, 0–5, 5–10, ≥10*), `rank(x)` and `pct(x)` (its percentile in the table). A formula whose answer is text (`if(wind > 8, "high", "low")`) is a new condition – a scenario the sets must hold across, with its own card and values; a number one can be chosen as a condition too (*Use as*). Per parameter set, *share* of a condition column: in what share of its runs it held. A missing value makes a comparison missing, as in the signal formulas.
- **Sweeps: a study can start from nothing.** A study file may say its first round (`start`: how many values of each parameter's range, and each table's scenarios); the loop runs that grid first, then aims each next round. A study with one system (one table) is now ranked on its own - it used to ask for two tables.
- **Sweeps: one Undo.** Ctrl+Z undoes the last change you made in Sweeps, whether it was in a table's question or in the study's set-up (Common parameters) - they used to have two separate histories, chosen by which panel was open.
- **Sweeps: New study - I have results, or start from nothing.** *I have results* opens a table of runs with its answer at once and fills the study's set-up from its columns (parameters and their ranges, scenarios, outputs). *Start from nothing* is a set-up page: what varies (ranges, steps, how many values in the first round), the scenarios, what your program writes and what is good, and the command that runs one run on this PC or your farm's launcher.
- **Sweeps: one way through every study - five steps.** *1 Data · 2 Columns · 3 Goal · 4 Results · 5 Next runs* above a table and above a study file alike; each step says where it stands, and a step that needs a table says so. *Data* defines the problem: its tables - the layers of runs (each table open, the tables merged into it, each round the loop has run, new ones marked), Add table, Merge, and a clear *Remove from the study* on each (with Undo) - and, for a study started from nothing, what varies, the scenarios and the outputs. The tables' column is only in Data, and it can be resized. A study of several systems shows them together as a tab of *Results*.
- **Sweeps: Next runs - one place for the next parameter sets.** On one page: the sets proposed from the results so far (the re-run list, the suggestions and their settings - export them to run outside the app) and *Run from the app*: what the next round will run (for round 1: sets × scenarios = runs) or what is still missing, how to run (this PC or a farm, the command), the loop's buttons (Next round, Until converged, Stop), its progress and how it converges. *Only write the files* writes the next runs for a launcher of your own; *Run them* runs them with the study's command. A table opened alone gets *Run from the app…*, which makes its study file. Finished rounds come back as new tables in Data. The demo opens here.
- **Sweeps: one place to run the next round.** *Send to launcher* left the ranking's head: it is Next runs' *Run them*, beside *Only write the files*, with the runs' progress under them. The ranking keeps its CSV export. The demo's *How it works* is the study's *About this study* page in Data.
- **Sweeps: one Open menu.** *Open ▾* holds *New study…*, a table, a folder and *Open a saved study* - which opens either a table's `.svsweep` or a study file (`.svstudy.json`); the separate *Common parameters* submenu is gone. A study file is saved, undone and closed from the area's bar like a table (Study ▾ → Save, Undo, Clear ▾ → Close the study); the status line names the study and the part shown.
- **Sweeps: a table of a study is that table.** A study table's results opened from Data and its goal changed in its steps change the study's table too - the systems together rank with it, and one Undo takes both back. A table opened with *I have results* is saved as its own `.svsweep` again (it was saved as a study file). A round is marked *new* until you open it (it was never marked, the loop saving the study each round).
- **Sweeps: the open tables in the top row.** Each open table is a pill beside the area names (a click shows it, its × closes it) - the Sweeps bar keeps only its tools. Output columns have a colour of their own (violet), no longer the warning's yellow.
- **Sweeps: a report of the whole study.** With a study open, *Study ▾ → Report of the study…* writes one page (HTML, works offline): what varies, each table's goal and limits, the shared answer with each table's verdict, and the rounds run - in the app's language. A table's detailed report stays in its Results.
- Sweeps charts use the app's colours: amber is only the cursor's and time's - what holds is green, the best and what you selected are drawn in the selection ink, warnings in the warning yellow and proposed runs in blue.
- **Sweeps: a round opens as its table.** A round's results opened from the study's navigator read with that table's columns (parameters, scenarios, outputs) and goal from the study, so its answer is there at once.

### Map and 3D

- **Map: *Satellite + roads*.** A new background: the satellite photos with the roads and their names drawn over them
  (Esri), in the 2D map, the 3D view, exported pictures and offline map pages. Online and opt-in like every online layer;
  *Never use the network* still blocks it, and what was already seen stays available offline.
- **Map and 3D: a calmer frame.** The camera bar is one glass bar in the top corner, only as wide as its buttons; the data
  box reads like an instrument (labels quiet, numbers in mono) at the bottom corner, the attitude indicator and the
  relation box at the other; nothing covers anything else any more, in 2D and 3D, English and Hebrew.
- **Map: the background in one place.** A *Map* button in the corner of every map (2D and 3D) shows each background
  as a picture of the place on screen: Offline (the default), the online maps marked ☁ (greyed out, with the reason,
  when *Never use the network* is on), *Borders*, and your own maps. Opening it downloads nothing.
- **My maps.** *Add a map…* takes a raster **MBTiles** file (works fully offline) or your organisation's tile server
  (XYZ / TMS, e.g. on the local network) - used like any background in 2D, 3D and exports. *Never use the network*
  blocks a server on the internet but not one on this PC or a private address.
- **Keep this area offline…** Before going to the field, download an area's map tiles at chosen zooms (the size is
  estimated first; progress, Stop; the kept areas listed with their size and Delete). Only where the map's terms allow
  it: ground heights (open data) and your own servers. OpenStreetMap, Esri and OpenTopoMap forbid bulk downloads - the
  dialog says so; places you look at are still kept as before.
- **Map cameras named by what they do:** Free · From above · Around it · Behind it · Cockpit (3D), each with a small
  picture and a line saying what it does. From above never follows an object; Behind it is what *Track up* did (the
  separate Track up button is gone; the N turns a turned map back north) and no longer zooms in by itself. Saved sessions
  open with the same camera as before.
- **A quieter offline map** in both themes: land and water a step off the app's own colours, softer relief, roads
  muted by their order and wider when zoomed in - the tracks carry the colour. On the 2D map places sit under the
  tracks and objects.
- **Height profile.** *Profile* in the map's bar shows, under the map, the object's height and the ground under it along
  the distance - for any recording with positions. The cursor's moment is marked; a click there moves the cursor. Where
  the ground data is coarse it says so and how to get finer ground (.hgt files, or keep the area offline).
- **Arrows along the path.** Any two signals - north and east components such as a wind or a velocity - drawn as arrows
  along an object's track, on the map and in 3D. The object's settings offer the file's own pair by themselves (an
  ArduPilot log's estimated wind, a CSV's velocity).

### Any data: Checks, the file, parameters, live instruments

- **Report in the new look** (D6): *Send it as a replay* is an info card (amber now belongs only to the cursor and time), the plots' heading says how many go into the report, and an empty report says so in its own panel style.
- **Investigate and What changed in the new look** (D5): *What changed* opens with its answer as one tinted card – the first change and the likeliest to matter – with the caveat (*not proof of a cause*) in it; each onset row shows its time; *Stack in a new tab* is the one main action. *Investigate* starts with a card saying how to begin; the occurrences table has number columns and its statistic is translated (max / min / mean).
- **Compare in the new look** (D4): the verdict is a tinted card (green when every file passes, red when one fails), the numbers in mono columns; and below the list, **the parameters that differ** from the baseline file for each file compared (a log's parameters, a MATLAB file's settings, a number in the file name…), a value changed during the run shown from its start to its end. Wording: the sync messages say *the same run*, not *the same flight*.
- **Fleet in the new look** (D10): the fleet's numbers as large readouts, a flight's findings as coloured cards, the trend in a card with its limit drawn in red.
- **Live instruments, for any live source** (F4): *Checks > Instruments* shows big numbers – each signal's latest value at the time (while live: the newest data from a MAVLink link, data sent from Python or a file being written) – and the attitude indicator with heading, altitude and ground speed. A reading that stopped arriving says how old it is. Add or remove tiles there (Undo works); a template brings its own (the flight-log review templates: altitude, speed, battery, GPS fix, satellites, mode).
- **Create signals in the new look** (D3): the suggested frame conversions are the app's chips, the derived signals' heading shows how many there are, and an empty list says what will appear there.
- **Profiles** (D14): a template now also carries its *at a glance* numbers (up to four – the maximum, minimum, mean, first or last value of a signal over the whole run) and pinned searches for the signal list. The built-in ArduPilot, MAVLink and PX4 templates bring theirs (max altitude, max speed, battery used, lowest voltage…; ATT, VIBE, GPS, BAT…); a template you save keeps yours, so a test bench or a simulation gets its own. A number the file does not have is said, not hidden; the mean is the plain mean of the samples.
- **Checks, for any file** (D7): the Log panel became *Checks* and works with every recording, not only flight logs – one verdict, then tinted cards for your limits, the data quality and (for a log) the health check; *Parameters* for any file, with *compare with* another file (only what differs); and *The file* – its groups, rates, gaps, units and the values at the cursor; click a column to plot it.
- **Statistics of what is on screen** (F2): min, mean and max of each signal over the visible window, recomputed as you pan and zoom – fast on signals of tens of millions of samples.
- **The file** (F1): the structure of any recording – a log's message types, a ROS bag's topics, a MATLAB file's structs, a table's column groups – with each one's rate, samples, units, gaps and the time base; a live link's file as it grows.
- **The parameters of a run, for every format** (F3): a flight log's parameters, a MATLAB file's scalars, texts and struct fields, signals that hold one value, numbers in the file name – one list; and **two runs compared**, only what differs (a parameter changed during a flight counts by its start and its end). *Runs × conditions* now also shows a MATLAB file's settings and a log's parameters when they differ between the runs.

### Examples and fixes

- **A test-bench example** on the welcome screen: a pump on a bench, recorded as Parquet – phases as a state, units, a 0.2 s pressure spike, a 2 s gap and a motor temperature that creeps over its limit. Its `checks.json` runs in CI with `signalviewer-cli check examples/bench/pump_run_07.parquet --checks examples/bench/checks.json` (2 of 4 checks fail, on purpose).
- An example whose data no built-in view fits now opens with *Quick look* instead of an empty plot.
- The Checks count in *the run at a glance* opens Checks on that run (it opened on the first log).
- The flight templates (ArduPilot, PX4, MAVLink) and *Position on the map* open one map instead of a map beside a 3D view: the map's cameras (From above, Around it, Behind it, Cockpit) cover both, and its kind menu turns it into the 3D globe.
- Two films, made from the app itself: a 90-second demo for engineers, *Simulation vs. reality* (`docs/media/demo_simulation.mp4`, `tools/make_demo_video.py`), and a training film in nine short chapters (3½ minutes), slides then the app live – each demo opened once and used for the chapters that follow, the map already loaded when its chapter starts (`docs/media/training.mp4`, `tools/make_training_video.py`).
- The command palette has *Align time with another file…* (Ctrl+K) – for the file of the active plot; with one file open it says to open the other run first.
- The map's camera line (what the chosen camera does) shows for a few seconds when the camera changes, then fades so it no longer covers the map; pointing at the map's bar shows it again.
- The offline 3D page (a report's or an export's 3D view) has the app's cameras in the app's order – Free · From above · Around it · Behind it · Cockpit (From above was a separate ⊤ button) – and marks the chosen ones in the app's neutral ink instead of amber.
- Fixed: a `.svsweep` opened with *Open ▾ → Open a saved study* now finds tables named relative to it (a study copied to another folder said *File not found*).
- Fixed: **the browser running out of memory after opening maps several times**. A closed map kept its whole 3D drawing surface (graphics memory) until 16 had piled up; now a map gives its memory back as soon as it closes, and opening and closing maps keeps the memory flat. This was also behind *"Fragment shader failed to compile"* on some graphics cards.
- Fixed: a map no longer asks the server for the track of a file that was just closed (a "404" in the log when files were closed with a map on screen).
- **The file dialog works like a file manager**: *New folder* (to save into it at once), and on each file or folder *Rename* (F2) and *Delete* (Del) – asked first, then moved to the system's recycle bin, so it can be restored from there. Only in your own folders (the home folder and data drives); a file open in Signal Viewer is not deleted until you close it.
- **The start page is always one click away**: the app's name at the top-left (or Ctrl+K › *Start page*) shows the examples and your recent files again while your files stay open; *Back to your open files* returns to them.
- If the 3D map cannot draw on this computer (the graphics driver fails), it no longer stops with an error dialog: it draws again in its light mode, and if that fails too, as the flat map, with a note. The error goes to the app's log (Help › Copy error details).

### Welcome
- **The examples show what they are**: each card has a picture of the example's view (light and dark, the same
  in every language), the title and a line under it; 3 cards a row on a wide screen, 2 on a laptop, 1 on a
  narrow window. Two new examples: **one gain set, three drones** and the **smart sweep demo**. The pictures
  are made by the app itself (`tools/make_readme_media.py --only examples`).
- **A 30-second tour** for a new user (four marks, skippable, shown once; Help → *Tour* shows it again).

### The first minute with your own file
- An empty plot offers the views that fit the open files (*Quick look* and the templates) in its middle,
  where the eye is; the file panel's strip takes over once something is plotted.
- The start card names the next step for the file: compare the files, the log's findings, or judge it against
  a golden run.
- The status bar says *Shown reduced (min–max) – zoom in for every sample* – the numbers on hover.
- An empty file list and a log with no findings each say what to do.
- **Settings → Click places the cursor** (off by default): the first click on a plot puts the cursor there.

### Sweeps and the farm
- **Sweeps → Common parameters** (Open ▾): N sweep tables, each with its own scenarios, constraints and goal;
  the values of the shared parameters that hold in every table, ranked by the worst table (one goal) or on a
  Pareto front (different goals); each rejected value says which table, scenario and constraint failed and by
  how much; similar names (`P_gain` / `Kp`) are paired; a value's runs, the deciding one marked; CSV export.
  The whole question is a study file (`.svstudy.json`) built in the panel – the same file the API and the
  command line read.
- **Suggest next runs**: the next batch of candidate values (refine / boundary / gap, each with its reason)
  inside the search space, written per table with a stable `run_id`; done runs are recognised when their
  results come back.
- **Launcher mode**: hand a round to your own farm launcher – a parameters file per run from your template
  (`{{column}}` placeholders, XML / JSON escaped), your launcher's command line (shown once a session, run
  without a shell), results found by `run_id` or by values, failure markers and a timeout, or a local pool of
  workers on this PC. `tools/launcher_mock.py` to try it without a farm.
- **The smart-sweep demo**: a real (standard-library) simulator, a coarse start grid, then rounds of 20
  candidates; the workers filling and emptying, the tried gains by round, the convergence chart against the
  full grid, and the result in one sentence (here: the full-grid optimum after 1,728 runs instead of 111,132).
- **Run the loop** (any study, *Sweeps → Common parameters*): Signal Viewer as the manager of the runs – it proposes
  the next runs, starts your program on this PC (N at a time) or hands them to your farm's launcher, waits for the
  result files in the results folder, reads them, ranks and proposes again until the best stops changing; the
  exact command, the live strip, the convergence and every round on screen; a round with no result stops the loop
  with the end of the command's output. The study editor says how one run is started (the command, where it
  runs, where the results appear, the parameters file template).
- **The demo explains itself and becomes yours**: the question, the program's real input and output, the loop,
  and *Copy the demo to a folder…* – the copy opens as an ordinary study, ready for your own program.
- Command line: `python -m signalviewer.study rank | next | status | submit | wait | loop | demo | demo-sim`,
  also `SignalViewer.exe study …` from the Portable. Example data: `examples/drones/`, `examples/smart_sweep_demo/`.

- **Sweeps → All runs** shows each scenario column as an axis, after the parameters - how the runs spread over every scenario.
- **Sweeps**: with Common parameters open, the status line shows the study and how many values hold (it said *No table open*).
### A demo for every area
- **A demo for every area**: the welcome screen's examples are grouped by area, with two new ones - *a sweep: which settings hold* (opens on its answer) and *a fleet of flights* (opens on the copter whose vibration grows).
- **README and the documentation site** rewritten: a demo for every part, what it does for you with pictures, and how fast it is on big data.

### Faster on big data, with the same results
- **Sweeps is faster on big tables**: on a million runs, opening with the answer takes half the time (4.1 → 1.9 s), and switching between *Parameter sets* and *All runs* no longer works the answer out again (0.75 → 0.2 s back, 1.3 → 0.6 s to All runs). *All runs* draws a sample of 50,000 that keeps a run of every set.

### Reports that explain themselves
- **Every report opens with *The process in brief***: the data, what was checked (the log's own check, Compare's verdict, the investigation), what the report shows and the conclusion - and the Report panel says when no conclusion is written yet.
- **The live HTML page**: the Story card no longer shows, empty, over the plots before *Story* is pressed.

### Polish
- **What changed reads at a glance**: the Investigate panel is wider (its own remembered width), the how-to-read notes fold under one line that keeps *likely is not proof of cause* in sight, the time rows' axis no longer overlaps, and *who leads whom* names every dot. **Find similar** brings its new condition into view with its count.
- **No dead ends**: the Sweeps welcome offers both ways in – one results table, or several systems that must share
  one set of parameters (the demo, the three-drones example, a new or saved study); Compare with one file offers
  to open another or to compare inside this file; Investigate says how to start (two cursors around the moment,
  then *What changed between the cursors?*). Ctrl+Z / Ctrl+Y undo the study in *Common parameters*.
- **Create signals** shows its six kinds as an even 3 × 2 grid; **the Report panel** asks for a caption only when
  you want one (*+ caption* under a plot) instead of a box under every plot.
- **Templates**: the *Open* button stays in sight on a small screen (the list of tabs scrolls under it).
- A **disabled button** now looks disabled everywhere (in the dark theme an unavailable main button looked clickable).
- **A cleaner look**: in every two-or-three-way switch the chosen option is a clear raised pill; buttons ease into their hover; the Sweeps welcome shows its two ways in as two cards side by side.
- **Map in Hebrew**: the data box no longer covers the map bar when the bar takes more rows; the built-in views' plot titles (Map, 3D) are in Hebrew.
- **The plot's ⋯ menu** is shorter: every way to save or export the plot (data, pictures, the page, the flight for Tacview / Google Earth) is under one *Save / export*; *Copy image* stays at the top.
- **What changed**: with two files open, each signal in the time list says which file it comes from (the same name came twice).
- **Fleet**: the trend chart shows its values - the lowest, the highest and the limit beside its line.
- **Command palette (Ctrl+K)**: when something matches what you typed, only those results show - no more far-fetched letter matches mixed in.
- **Settings in groups**: Look, Time and cursor, Working, Network, then Map and objects and Storage.
- **Calmer maps**: a Map or 3D plot that is not the one being used keeps only + / − / fit; its camera, story and
  view buttons show when you use it or point at it. The map's hints wrap inside the plot, the "reduced quality"
  badge sits at the very bottom, and the data box moves below the bar - nothing covers anything.
- **What changed, at a glance**: a sentence (how many signals changed, the first, the likeliest to matter) and
  one row per signal – when it left its usual range, up or down, how likely – above the detailed list.
- **The Fleet says what it is for**: the questions it answers (which flights had errors, is vibration growing,
  is a battery losing capacity – one click each), the whole fleet at a glance (flights, vehicles, time in the
  air, flights with errors) with every flight on its date, and the trend names the first flight past the limit.
- **The Map's story keeps your camera**: with *Chase*, *On the object*, *Look at* or *Cockpit* chosen, the story
  moves the time and the camera goes on doing what you chose (it used to fly back to a general view).
- **A calmer screen**: fewer controls on the welcome screen, a plotted tab, Settings and Sweeps, nothing taken
  away – *Link value axes* is in the plot bar's ⋯ menu (and shows while on), the keyboard shortcuts in Help and
  on the ? key, Settings' *Storage* folded, the Sweeps welcome opens a table (a folder or a saved study from
  Open ▾). A plot area too short to read says so and offers one plot at a time.
- With two cursors their bar (note, find similar, what changed) sits in the plot's head, right of the legend,
  and no longer covers the log's event texts; the cursor buttons sit next to the zoom.
- The command palette (Ctrl+K) with nothing typed: your last 5 commands, then every command under its group's
  header; shortcuts in a column of their own; an icon on every row.
- The tab bar's badge reads "+8 views"; a flight log's signals listed flat show their message part dimmed; in
  3D the log's event labels make way for the objects' names and the modes.

### Safety
- **Ask before closing with unsaved changes**: closing the window when the work is not in a session file asks
  *Save / Don't save / Cancel* (in a browser tab, the browser's own question); Undo back to what was saved
  counts as saved; Settings can turn it off. Autosave stays as it was.

### Wow
- A tab's plots draw in once, left to right, the first time (never on a zoom; off for reduced motion and big
  data); skeletons while a plot or the first file loads; the cursor readout fades without jitter; every kind
  of button shows a focus ring in both themes and presses in; cards lift alike. All motion follows *reduce
  motion*.

## 1.26.0 – 2026-11-11

Highlights: **an HTML report is one live page** - one time bar for every plot, the map and the 3D view,
with Play and the log's marks; **the 3D view goes into reports and the replay page** - live in HTML (offline,
turn, zoom, follow), a picture in PDF, Word and PNG; **one Map with a 2D | 3D switch**, and "3D" alone now
means three signals on plain axes (XYZ).

### Added
- **The 3D view in reports, in the replay page and as its own file.** In an HTML report or a replay page the
  3D view is live: the offline map draped on the terrain, each track with a curtain to the ground and the
  flown part brighter, the models with their heading, pitch and roll; turn, zoom, *Follow* an object,
  heights ×1 / ×2 / ×5, hover for time, position, altitude and height above ground. It moves with the page's
  time like the map. In PDF, Word and PNG it is a picture. Its ⋯ menu also saves it as its own offline HTML
  page or as the picture reports use. Nothing comes from the internet (three.js is inside the file); a
  browser without 3D graphics shows the picture.
- **Every HTML report is live**: the time bar of the replay page at the bottom of the report - a click on
  any plot or the bar, or Play, moves every plot's cursor, the map and the 3D view; the log's errors,
  warnings, findings and notes are marks on it. The report keeps its layout, its statistics tables and a
  zoom per plot. PDF and Word show each plot, the map and the 3D view as an image.
- **One bar for the map in 2D and in 3D**, in the app and in the offline pages: the camera *General · On the
  object · Chase* on the object chosen beside it (the reference first), + / − / fit, *Relation*; each view's
  own extras after it. The camera stays when you switch between 2D and 3D. *Chase* in 3D sits behind the
  object looking where it goes; in 2D it is on the object, close, with its direction of travel up.
- **Closest in → go there**: in the relation box (the app and the pages) a click on *Closest in* moves the
  time to the moment the two objects are closest.
- **The offline pages**: a *Trail* (the whole track or its last 60 / 20 s), an attitude indicator for the
  object the 3D camera is on, and an address that keeps the view (`#t=…&cam=…&obj=…` - a link to the same
  moment, camera and object).
- **The 2D map's page and the 3D view's page work the same way**: one toolbar in both and the app's relation
  box in both: choose the reference
  and the compared object, swap them, fold it, or hide it with its button. The tracks look as in the app
  (a line, a navigation solution dashed, a receiver as points; a fixed width on screen in 3D); the pair has
  its rings and a dashed line with the distance.
- **The relation box in the app's 3D view**, as on the 2D map (the pair is chosen there); a third object
  stays in the 3D data box. A *Relation* button in both views' bars shows / hides it, and the box has its
  own ×.
- Python and the command line: `sv.scene_image(rec, …)`, `sv.scene_html(rec, …)`, `signalviewer-cli map
  flight.bin --3d --out view.png|view.html`.
- **Hide an object on the map**: the eye on its chip (Alt+click: only this one, again: all) - it is not
  drawn and not fitted, and keeps its place in the list, struck through; the relation box says "— hidden —".
  The offline pages' legend works the same way; pictures leave it out; a session keeps it.
- **A ground with relief anywhere**: when the network is allowed the 3D ground uses world elevation tiles
  (~30 m, kept in the tile cache), and your own SRTM `.hgt` files (`~/.signalviewer/terrain/`) work offline.
  The offline 3D page's ground reaches the horizon (fog, a sky, the sun from the north-west), has Heights
  ×10, says "flat here" when it is, says when only coarse heights are there, and names its grid in the
  footer. The PDF / Word picture shows the ground around the tracks too.
- **Export the flight** - one submenu in a map's ⋯ menu with three ways out: *Tacview (.acmi)*, **Tacview
  CSV files** (one per object, named as Tacview's CSV import wants; File → Open, then File → Merge) and
  **Google Earth (.kml)** (a track per object that plays with Google Earth's time slider when the log has
  dates). In Python: `sv.tacview_csv(rec, …)`, `sv.kml(rec, …)`.
- **Places, as in Google Earth**: the airfield, the range, the target, the ground station - named points
  (with an icon), lines and areas that are on every Map. Right-click on the Map → *Add a place here…*, type a
  position (`32.687, 35.39` or `32°41'13"N 35°23'24"E`), *Mark this spot* on an object's chip, or import
  `.kml`, `.kmz`, `.geojson` or `.csv`. The **Places** panel (the Map's ⋯ → *Places…*, or Ctrl+K "Go to a
  place…") lists *Places of this session* (saved with it and its template) and *My places* (yours, in
  every session); click one and the camera flies there; *Save this view* keeps a camera position by name.
  The mouse readout says "1.2 km from Runway 27"; the relation box can compare the reference with a place.
  Places go into the HTML pages, the pictures, the KML file and the ACMI file (as stationary waypoints).
- **Settings > Map and objects**: the icon a new object gets by its class (truth, navigation, receiver,
  other - no longer always an aircraft), the camera of a new Map, *Always flat* (the light drawing), the
  relation box and names shown or hidden, the track's width, the model size, distances and heights in
  m / km or ft / NM, coordinates as decimal degrees, degrees-minutes-seconds or MGRS, the folder of your
  elevation files, the export rate for Tacview / KML, and the Story. They apply to new things only - an open
  session or an object already made is not changed; *Reset this group* brings the defaults back.
- **The Map, worth stopping to look at**: a sky and the sun where it was over the flight (the recording's
  date when it has one, else mid-morning), soft shadows of the models when the camera is near them; a drop
  line and a dark disc under each object; its last 10 s brighter over the whole track; every camera change
  flies there; a **Cockpit** camera (looking where the object points, rolling with it); a **flight display**
  (attitude, ground speed and altitude tapes, heading) for the object the camera is on; a **mini-map** of the
  whole flight while the camera is close (a click flies there); and **the error, drawn** - when the pair
  in the relation box is one vehicle (truth and a navigation solution) a surface between their tracks
  coloured by the distance shows where the solution left the truth and by how much (the flat drawing
  colours the compared track). The same in the offline 3D page. On a computer without graphics
  acceleration (the light mode) the effects stay off.
- **Story mode - the flight tells itself**: *▶ Story* beside Play in a live HTML page (and on the Map's bar
  in the app) plays the flight as a short guided film: the time runs, slows at each moment that matters,
  the camera flies to the object, and a card says what happened in one sentence with its number - "nav is
  6.1 m north of truth", "Closest: 41 m", the log's errors and warnings, your notes, takeoff and landing,
  the highest and fastest points, the steepest bank, passing a place. The moments are diamonds on the
  timeline; ◀ ▶ step through them, Esc ends it, a click on the card stays there; a link with `#story=1`
  starts it. PDF and Word reports get "The flight in N moments": the table and the 3D picture at the first
  four. Settings > Map and objects: Story on / off and about 90 s · 45 s · 3 min.

### Changed
- **The Map is 3D**: no more 2D | 3D switch - the Map is the earth with its terrain, and "2D" is its camera
  **From above** (straight down, north up, the whole flight framed; *Track up* beside it). The mouse's
  position (latitude, longitude, ground height, distance / bearing from the reference) is shown in a corner.
  Maps saved before open From above; reports draw a From above map as the clear flat picture. Where the
  computer cannot draw 3D, the Map is drawn flat and says so.


### Fixed
- **The command line on Windows writes UTF-8**: `signalviewer-cli … --json` printed nothing (and failed) when
  a name held a character outside the Windows code page (`Δnorth`, Hebrew); its output is now UTF-8 on any
  console or pipe.
- **Tacview shows the aircraft, not triangles, and the file opens cleanly**: each object's `Name` is now a
  model Tacview has a 3D shape for (C172, MQ-9, DJI300, AIM-9M, Zodiac, Pickup by its kind) and its own
  name is the call sign; an object with no attitude is written without one (it no longer flies sideways
  with a frozen nose); a missing altitude or angle keeps the last value (no empty fields); an object that
  is gone for more than 2 s is removed and comes back as a new object; a long recording is written at a
  lower rate so Tacview stays responsive. Every file is checked against the ACMI 2.2 rules by the tests.
- **An object with no position is no object**: latitude and longitude 0, 0 (ArduPilot's EAHR without an
  external AHRS, a GPS before its fix) are a gap, not a point at 0° N 0° E. *Add all* leaves such an object
  out and says so; it is not drawn, not fitted and not exported.
- **A log with one faulty message type loads**: when the firmware writes one message type with a length
  other than its format says, that type is left out (the message says which, with both lengths) and
  everything else is read; before, a long log was refused as too damaged. The same when a message's
  format lists more (or fewer) column names than it has values - a Write() call in the firmware that got
  three more labels than values: which name is which value cannot be known, so that message alone is left
  out and the message says so. A message type with no format at all is skipped the same way. A log that is mostly damage is
  still refused, and a damaged one says how much of it was readable.
- `docs/validation.md` says the current version again (the release check failed on it).
- A 3D view was left out of reports and replay pages without a word; it is in now. A plot that still
  cannot go into a report (a video, occurrences) is listed greyed in the Report panel with the reason, and
  a replay page says what it left out.

## 1.25.0 – 2026-11-11

Highlights: **replay pages** - the tab as one HTML page to send, that opens in any browser on the moment
you were looking at, its plots and map moving together, with Play; **a timeline that maps the
recording** (the active line along it, what the plots show as a window to drag); **Δ between two cursors
in the legend**; **objects whose position is in metres** - NED, ENU or ECEF - found and added like
latitude / longitude ones, so every ArduPilot EKF lane is on the map beside POS; **the rings explained**
and the pair chosen in one place; **Compare objects…** - position, velocity and attitude of every object
against a reference, values and errors side by side with their statistics, and one click to the moment
of the largest error; **Compare with similar…** for signals whose names differ in one part; **plots move
to other tabs and into other plots**; **a map saves as a PNG or as one offline HTML file** and goes into
reports; **the whole process from Python, the command line and REST** with the same numbers; and a
human-factors pass - a flat line is offered the right axis or its own plot, one plot at a time (M), a
plain file opens with a suggestion instead of an empty plot.

### Added
- **Send it as a replay** (Report panel, first; Ctrl+K *Send this view as a replay page*): the tab on
  screen saved as one HTML page that opens in any browser with no install and no network, on the moment
  you were looking at (the cursor, else the middle of what is shown). One time for the whole page: a click
  on any plot, the timeline under the plots or **Play** (Space; ×0.5 - ×30) moves the cursor in every plot
  and the markers on every map, and the plots follow while playing; a drag zooms every time plot. The log's
  errors and warnings, the health check's findings and your notes are marks on its timeline - a click
  goes there. The address keeps the moment (`#t=…`), so a link can point at a time. The page says where it
  came from (*Made with Signal Viewer*, with the link to get it). After saving, *Open it* shows it in your
  browser. It is the HTML report in one more form - the same numbers, the same offline map.
- **The timeline maps the recording**: the active plot's first line is drawn faintly along it - where the
  action is, at a glance - and what the plots show is a window on it: drag it to move along the recording,
  pull an edge to zoom, double-click it to show everything; one Backspace undoes the move.
- **Δ in the legend**: with two cursors each line's chip shows how much it changed between them
  (cursor 2 − cursor 1, in its unit), beside its value - read at a glance, as on a scope.
- **Objects whose position is in metres - NED, ENU or ECEF - are found and added like latitude /
  longitude ones.** Every ArduPilot EKF lane (`XKF1[n]`, older logs `NKF1[n]`) is offered after POS with
  its own attitude and velocity and placed on the map through the EKF origin (`ORGN`); PX4
  (`vehicle_local_position`, through its own `ref_lat / ref_lon / ref_alt`) and MAVLink
  (`LOCAL_POSITION_NED`, through `GPS_GLOBAL_ORIGIN`) local positions too. Generic names work in any
  form: `tgt.ned.x`, `nav.x_ned`, `ship.ecefX`, `boat.pos.north / east / up` (ENU), `rov.pos.n / e / d`,
  with an `origin.lat / lon / alt` (or `ref_*`) group as the origin. *Why?* says where the origin came
  from; the found list shows each object's frame and origin ("NED · origin ORGN[0]").
- A local position with no origin in the file: *Advanced…* fills in the file's GPS (its first fix
  becomes the origin) and says so.
- **The rings on the map are explained.** Hovering an object says what its ring means (solid: the
  reference, dashed: compared with it); the relation box's header shows the two rings and chooses the
  pair - *Reference* ⇄ *Compared with*, with a swap button - and the 3D view uses the same header
  instead of its own selects. The object chips carry the same ring icons; Ctrl+K can set the reference.

- **Compare objects…** - one dialog for comparing the objects of a map or 3D view against a
  reference: position, velocity and attitude; their values, their errors or both; in NED, ENU, ECEF,
  LLA or along / across track. *Make* adds one tab per quantity (values left, errors right, plus the
  horizontal / vertical / 3D or speed error) - one Undo - and a statistics table of the errors (RMS,
  mean, max |error| and when, 95th percentile) to copy or save as CSV. Open it from the relation box's
  *Compare…*, the offer after adding objects, or Ctrl+K "Compare objects…".

- **Compare with similar…** - in a signal's menu and a group's menu in the signal list (and Ctrl+K):
  the signals of the same file whose names differ in one part only (`nav1` / `nav2`, `XKF1[0]` /
  `XKF1[1]`, `truth` / `nav`), one family per quantity (a group gives roll, pitch and yaw at once), in
  one tab: their values beside each one minus the reference, with the errors' statistics.

- **Move a plot to another tab** - drag its ⠿ handle onto a tab (Ctrl: a copy), or ⋯ → *Move to…* →
  a tab or *New tab*; the plot keeps everything (axes, cursors, a map's objects and pair). ⋯ → *Add its
  lines to…* (or Shift+drop onto another plot) puts its lines into a plot of the same kind. One Undo each.

- **Maps leave the app.** A map's ⋯ menu saves its picture (this view, or every track fitted) with the
  offline map, the tracks, the objects at the cursor, a legend, a scale bar and a north arrow - and
  *Save as HTML* makes a page that opens anywhere with no network: pan, zoom, a time slider that moves
  the objects, light / dark. Online imagery is used only from tiles already seen, always credited.
- **Reports include maps** - as a picture in PDF / Word, as the interactive offline map in HTML.

- **The whole process from a script, a shell or another program** - with the app's rules and numbers:
  Python (`rec.objects()`, `rec.object("XKF1[0]")`, `sv.compare_objects(...)` with `values()` / `errors()` /
  `stats()` / `to_csv` / `to_mat`, `sv.similar`, `sv.compare_signals`, `sv.map_image`, `sv.map_html`,
  `sv.report`), the command line (`objects`, `compare-objects` with `--tolerance` and JUnit for CI,
  `compare-similar`, `map`) and local REST (`/api/objects/detect`, `/compare`, `/similar`). Walk-through:
  [API](docs/api.md).
- **A line that looks flat beside larger ones is offered a way out - also in files with no units.**
  Adding a current of 12 A to a plot of 3000 rpm says so and offers *To the right axis* or *To its own
  plot* (nothing moves by itself; one Undo). Until now the offer was made only when the units differed.
- **A plain file no longer opens on an empty plot with no word on what to do.** When no template fits
  the file, the start card offers *Quick look* (every signal in a plot of its own); it leaves by itself
  with the first signal you plot.
- **One plot at a time** (`M`, or the layout button): the active plot fills the tab, `1 - 9` flip through
  the others, `Esc` returns to all of them. The layout is not changed. For small screens and for showing
  one plot to a room.

### Changed
- Differences of angles are wrapped: 359° − 1° is −2°, not 358° - in Compare with similar…, *Errors
  between two lines* and the error-segments table (degrees or radians, from the unit or the values).
- The relation box's four buttons are now one *Compare…*; *Plot the relation*, *Error signals*,
  *Differences* and *Overlay* are one-click presets at the top of the dialog, with the same results.
- Making the same relation or comparison again reuses the signals already made instead of adding copies.
- *Compare objects…*: in the tabs it makes, every line is named by its object (`XKF1[0]`, not
  `XKF1_0_vs_POS.dned.north`) and has the object's colour - the one on the map - in every plot (an
  object used to be one colour among the values and another among the errors). The statistics table
  says its units, names an object once per block and lines its numbers up; the dialog's contents no
  longer touch its edges, and the one-click presets look like buttons.
- The start card's suggested view leaves once you have two tabs of your own (it used to stay floating
  over a comparison's tabs).
- *Compare objects…*: the **time of the largest error** in the statistics is a way there - a click puts
  the cursor at that moment in every plot and on the map.
- A plot's ⋯ button is always in the head's far corner (it used to drop to a row of its own under a full
  row of chips - 30 px of a small plot's height, and a different place from plot to plot).
- The lines select beside *Compare…* in the relation box says what it chooses ("Lines: the pair"); it read
  as "Compare… the pair".
- Command palette: a command with no icon keeps the icons' column, so the labels line up.
- The overview strip explains its clicks only when it has something to click (a plain file with no flags
  and no state rows no longer opens under a line of instructions).
- Help ▸ Keyboard shortcuts: the mouse column is readable (long gestures wrap; the dialog is wider).
- A message with two buttons keeps its text readable (the buttons go under it when they do not fit).
- "Primary / secondary" is now "Reference / Compared with" (Hebrew: בסיס / מושווה) everywhere - the
  box, the chips, their menu, Help.

### Fixed
- A map of objects was left out of reports: it is now drawn.
- A request for more plots than a tab holds (or more signals than a plot shows) no longer drops the
  rest silently: it goes on in another tab, and a message says what was left out.
- An ECEF (or any converted) object is no longer offered again by the suggestion bar after it was added,
  and *Add all* can no longer add it twice.
- Origins and home points (`ORGN`, `HOME_POSITION`, `vehicle_local_position.ref_*`, `origin.*`) are no
  longer offered as objects of their own.
- A position in metres written in cm / mm / km is no longer added as if it were metres: *Why?* asks to
  convert it first.

## 1.24.0 – 2026-11-10

Highlights: **every object of a recording on the map and in 3D at once** - truth, each navigation
solution and each receiver found by their names, with *Why?* for every guess, each drawn as what it is
and given an attitude from its motion when it has none; **primary and secondary objects** with range,
bearing, closure and the angle off at the cursor, and their errors or differences plotted in NED, ENU,
ECEF or along the track in one click; **a map and 3D view that move smoothly** (drag, glide, follow,
track up, Chase and Look at); **export for Tacview** (.acmi); plots that change places, defaults for
new lines with dotted and dash-dot styles, and a whole group of lines styled at once.

### Added
- **Every map object in a recording, found and added at once.** *Add object* lists the objects found
  by their names - every prefix with a latitude and a longitude (`phys.*`, `nav.*`, `gps.*`, `ins2_*`,
  `sim.nav.pos.*`), classified as truth, navigation or receiver - with **Add all** (one Undo), **Add
  selected**, and **Why?**: which signals, by which rule, what is missing, what almost matched. Each
  object takes its signals from its own prefix only (no more GPS position with the navigation's
  attitude). Several navigation solutions and receivers are all proposed. NED / ENU / ECEF positions
  are found too. *Position on the map & 3D* adds every object of the file and says which, with *Why?*.
  A note in the dialog, the guide and the README gives the naming convention. Flight logs and CSVs with
  their names keep their pairing (POS with ATT); *Advanced…* opens the full form as before.
- **Objects found as soon as a file opens.** A slim line in the file panel says *"3 objects found:
  phys, nav, gps"* with **Add all** (onto the tab's map and 3D view, or a new map), *Choose…*, *Why?*
  and × to hide it for that file. Nothing is added without a click.
- **Each kind of object looks like what it is.** Truth is a solid line, a navigation solution dashed, a
  receiver's fixes are points (*Track* in the object's form changes it).
- **An attitude for an object that has none.** A GPS receiver (position only) is drawn by its motion -
  heading along the course over ground, pitch from the climb, roll unknown, the heading held while it
  hovers or stands (below 1 m/s, editable) - or with the angles borrowed from another object on the
  same vehicle (*Attitude* in its row or its form). Such an icon is drawn as an outline, its chip shows
  ≈ and says where the angles come from.

- **A map that is easy to move (Tacview-like).** Dragging follows the pointer and glides on after a
  quick drag; the wheel, **+ / −** and the keys zoom smoothly around the pointer; **Fit everything** and
  **Follow ▾** are buttons in the corner. Dragging while following moves the map around the object
  (*Back to following* puts it in the middle again). When the map has the focus: arrows move it, + / −
  zoom, F follows, 0 fits everything (Shift+←/→ still step the cursor). A one-line hint shows until the
  map is first moved. *Camera following an object* in Settings: smooth (default) or exact. **Track up**
  (the N button in the corner) turns the map so the followed object's heading points up.
- **3D camera: Chase and Look at.** *Chase* stays behind and above the object, turning with it; *Look at*
  looks from it towards the second object. Changing mode or object flies there instead of jumping, and a
  short hint says what the mouse does in each mode.

- **Primary and secondary objects, and what is between them (Tacview-like).** On a map with several
  objects one is the *primary* (a ring) and one the *secondary* (a dashed ring) - by default the truth
  and the first navigation solution (in a flight log the EKF and a GPS). Click an object (Shift+click:
  the secondary), use the chip's menu, or Q / Shift+Q and X on the map. A box at the cursor shows the
  range, horizontal distance, Δalt, bearing, relative bearing, closure rate, time to closest approach,
  heading difference and aspect; a dashed line with the range joins them (or the primary to every
  object, or none). From the box: *Plot over time* (range, Δalt, bearing, closure in a new tab), *Error
  signals* (horizontal / vertical / 3D, heading, roll, pitch errors against the primary - `nav_vs_phys.err.*`),
  and *Differences* / *Overlay* in NED, ENU, ECEF, LLA or the track frame - differences in NED / ENU are
  in the primary's local frame at each sample, overlays share one origin. All computed in the backend.
  When both objects have velocities (`<object>.vel.north / east / down`) their difference is plotted
  too. Right after objects are added, a line offers *Compare the objects with <primary> · frame · Make
  plots*. In 3D the primary and secondary have rings, a click picks them and the box adds closure and aspect.

- **Plots can change places.** Drag a plot by the ⠿ beside its title onto another plot, use *Move to…*
  in its menu, or Ctrl+Shift+arrows: the two swap (one Undo); the cells keep their sizes.

- **Defaults for new lines, and more line styles.** *Settings → New lines*: the width and style
  (solid, dashed, dotted, dash-dot) every new line gets; *Apply to all open plots* gives them to the
  lines already drawn (one Undo). The Inspector offers dotted and dash-dot too, and reports and saved
  pictures draw the styles as the plots do.
- **Export for Tacview.** *Export for Tacview (.acmi)…* in a map's or a 3D view's menu saves its
  objects as a Tacview ACMI 2.2 file: position, altitude above sea level and attitude as the 3D view
  draws them, the kind, name and colour of each object.
- **Style a whole group of lines at once.** *Style the lines…* in a group's menu in the signal list
  (a file's group or your own) gives every line of its signals one colour - or a different one each
  from the palette - a width and a line style, in this plot, this tab or every tab (the count of lines
  is shown). With several lines picked in the legend (Ctrl+click), the Inspector sets their colour and
  line style too, or opens the same dialog. One Undo takes it back.

### Performance
- **Smoother playback and map.** While playing, only what moves is drawn again: the panels, the file
  list and the plots' heads no longer re-render every frame. Dragging and zooming the map move the map
  already drawn and draw it properly once movement pauses: on the copter log a drag went from 471
  dropped frames to none, a wheel zoom from 315 to about 70 (headless, no GPU).

### Fixed
- *Choose…* on the "objects found" line opened nothing when the tab had no map yet.
- **Signal names with dots nest again, at any depth.** `phys.att.roll`, `nav.vel.north` and a MATLAB
  struct's `sim.nav.pos.x` are listed as a tree (phys › att › roll) whatever the number of signals -
  before, a file needed 40 signals to be grouped at all, and only two levels were shown. A chain of
  single levels is one row (`truth.pos`), a group of one signal is not made, and inside a group only the
  rest of the name shows (the full name stays in the tooltip and in search). A unit in brackets
  (`GPS.Lat [deg]`) does not split a name, nor does a number (`bus_1.5V`). Flight logs list as before.

## 1.23.0 – 2026-11-09

Highlights: **judge a run, from opening it to the report** - a golden run is remembered with its
tolerances, a new recording with its signals is offered to be judged against it, Compare opens on a
verdict per file, the worst failure and a report that starts with the verdict; **tolerances per signal**
in the same file `signalviewer-cli compare` reads, so the app and CI give the same verdict. **The numbers
are right in the hard cases**: every sample is judged, a flight mode is the mode in force, a missing
value is never dropped or made 0, filters follow time across gaps. **Results say what they rest on**
(trust badges, a data-quality summary of every file as it opens), one list of events with ] / [, less
on screen, plots that read better in both themes - and a faster, exact plot data path.

### Added
- **Judge a run, from opening it to the report.** Mark a file in Compare as a **★ Golden run** (its tolerances are remembered with it); a recording opened later that has its signals is offered *Judge it against <golden run>* on the start card, and one click opens the golden run beside it with its tolerances and Compare. Compare now starts with a **verdict** per file - ✓ all within, or ✗ how many signals are outside - with *Show the worst failure* (the signal with the largest share outside and its difference over time) and *Report…*: a tab of the failing signals and a report whose first section is the verdict table (each signal's tolerance and each file's pass / fail, share outside, largest difference). Without a golden run, Compare starts on a file named as the reference (golden, reference, baseline…) instead of simply the first.
- **Tolerances per signal in Compare, in the command line's file.** A tolerance was one for every signal in the app, while `signalviewer-cli compare --tolerances` read one per signal. Now the selected signal has *This signal's tolerance* under its comparison (± / % / time / the share allowed outside - empty fields show every signal's, greyed) and *Leave out of pass / fail*; signals with their own are marked ± in the list. *Save tolerances…* writes the file the command line reads and *Open tolerances…* reads one, and both judge a signal by the same rule (the share allowed outside included), so the app and CI give the same verdict.
- **What to know about a file's data, when it opens.** Each file is checked in the background, signal by signal: values missing, gaps (time with no data - the same rule as spectra, statistics and filters), repeated or backwards time stamps, and the logging rate changing (100 Hz, then 10 Hz). A file with something to say gets one note (*messy.csv: 2 of 3 signals need a look - missing values (1), gaps (2)… · Show*), a **!** badge beside its name, and its signals a mark with the details on hover; **Data quality…** (the file's right-click, or the badge) lists every signal and what was found - click one to plot it. A state or event signal (a mode, a message) is logged when it changes, so its pauses and repeated times are not counted. A clean file says nothing.
- **One list of what happened, and ] / [ to step through it.** The Log panel's *Events* now also lists the health check's findings, the named conditions' stretches and where plotted signals are outside their limits, with the log's modes, events, errors and messages - one list in time order, each kind a chip to show or hide; a click goes there (a stretch is shown whole). **]** and **[** move the cursor to the next / previous event of any kind (messages left out) from the cursor, in any file; the status bar says which (*◆ 3/24 · Mode · ALT_HOLD*). With a condition in focus, ] / [ still step through its stretches. Also in the command palette (*Next event*, *Previous event*).
- **Results say what they rest on.** A derived signal whose values were read between another signal's samples (a sum of a 100 Hz and a 33 Hz signal), whose filter ran on each stretch between gaps or on an even grid, or whose missing values were skipped or bridged, has a small badge - **≈** on its legend chip, a word in the list of derived signals (*interpolated*, *filtered by stretch*, *skipped missing*…) - and its tooltip says exactly what was done. Amber when missing data was handled, quiet for how values were read. A map or 3D object whose angle unit is *Automatic* has **≈** on its chip with the guess and why (*degrees - one of the angles goes beyond 2π*). The status bar says what leaves the PC: **● Online map** while an online map layer is on screen, **Network off** when *Never use the network* is on (nothing is said in the default, when nothing is sent).
- **The app's guesses are shown and can be corrected.** Whether a numeric signal is a state (held between its samples - a flight mode number, a gear) or a value (interpolated) was decided by the app alone; a counter of a few whole numbers was held, a mode logged as a float was interpolated. Now the signal list's right-click has *Read between samples as ▸* with what was detected and the choice - by signal name, in every open file, kept in the session and undone with Ctrl+Z; cursor values, formulas, conditions and operations follow it. The map / 3D object dialog's *Automatic* angle unit now says what it takes the angles to be and why (*automatic - degrees (one of the angles goes beyond 2π)*).
- **One design system** (26.U1): every text size, corner, spacing and colour of the interface comes from one set of tokens - a type scale of nine steps instead of about thirty sizes, five corner radii, a spacing scale, and semantic colours. Pass / fail greens and reds now follow the theme (they were fixed colours: green text on white was hard to read), and a few labels that ignored *Settings ▸ Text size* follow it now.
- **Plots that read better** (26.U2). New lines get a colour-blind-safe palette (Okabe & Ito's eight first), and every line is drawn at a contrast of at least 3:1 against the plot in either theme - a yellow on the light plot or a dark blue on the dark one is lifted just enough (the colour saved in a session is not changed). The hover points are rings in each line's colour, the crosshair a quiet dashed line in the theme's axis colour. Compare's difference chart is drawn at its real width (its numbers were stretched), on the plot's background with a frame; the tolerance band has its edges drawn, stretches outside it are a faint shade with a solid red mark along the bottom (the lines stay readable), and hovering shows each run's difference at that moment. One palette everywhere (What changed, conditions' plots and the fallbacks used their own).
- **Benchmarks of this version's changes** (P5): `python tools/benchmark.py --synthetic` measures, on generated data, a plot request with and without a time offset, a zoom step of 30 signals, a pan burst, the memory of a large log with changed signals and a live append on a wide CSV, each against a target (*Performance* page); `--json` for CI. `tools/benchmark.py FILE` works again (its requests were refused by the localhost-only check since 1.19).
- **Six new validation cases** (`signalviewer-cli validate`, the *Validation* page; 29 in all): a 5 ms violation in 2 million samples fails Compare (V24), a violation between two samples of a 10 Hz golden run fails (V25), a condition on a mode starts when the mode was entered (V26), a formula of a mode makes only values the mode has (V27), a sum and a norm with a missing input are missing (V28); and a plot request on a run with a time offset is not more than 2 times slower than without (V29).

### Changed
- **The map is offline unless you choose otherwise** (O1). The map's *Automatic* layer is the offline map the app draws from its own data again (1.22.0 had made it OpenStreetMap, which downloaded the tiles of the flight's area). The online layers are grouped in the layer menu as *Online – downloads map tiles*, and while one is used the plot shows an amber **Online map** sign. New: **Settings ▸ Never use the network** - the online layers are turned off and the app downloads nothing; `SV_OFFLINE=1` in the environment turns it on for a whole installation (shown locked in Settings). A session that chose an online layer opens with it, unless the network is off. README, SECURITY and the docs now say exactly what an online layer sends.
- **Less on screen** - only what applies. With something plotted, the file panel's template list is one line (click to unfold; the library and *Save as template* are also in *Templates ▾*); the mode strip's *+* and *hide* show when the pointer is over it; a map whose object already draws the track has no *Lon / Lat* pickers or alignment (*⋯ ▸ Lat / lon track* brings them back); the 3D view's *Save image* and *Remove* moved into its **⋯** menu. Visible controls in the ArduPilot example: 58 -> 54 on the Attitude tab, 80 -> 71 on the Flight tab (map + 3D).

### Fixed
- **Compare judges every sample, in both directions** (C1). Pass / fail, the share within tolerance and the largest difference were computed on the baseline's samples thinned to 200,000 (the command line) or 20,000-50,000 (the Compare list), and the run was only looked at the baseline's times - so a 5 ms excursion in a long recording, or a violation between two samples of a 10 Hz golden run against a 1 kHz run, could pass. Now they are judged on all the samples of both runs inside the overlap; only the drawn difference curve is thinned (its peaks kept). The command line and the app give the same numbers. For runs at different rates the share within tolerance is now counted over both runs' samples.
- **A flight mode (or any state signal) in a formula or a condition is the mode in force** (C2). A formula with a state signal interpolated between two modes - values the signal never had (between mode 2 and mode 5 there is no 3.7) - and a condition such as `{MODE.Mode} == 5` started halfway to the previous change (40.45 s instead of 46.41 s in the ArduPilot example). Now a state signal - text values, or a few whole numbers - is read as its last value at or before each moment, as the plots and the cursor already showed it; also in the two-signal and several-signal operations. Sessions saved before this version keep their numbers: their derived signals are restored with the old alignment (`"hold": false`); a derived signal made now is saved with `"hold": true`, so a session saved now opens with the mode held.
- **A missing value is never silently dropped or turned into 0** (C3). A sum or norm of several signals ignored a missing input (1 + missing + 3 gave 4), an integral counted a gap as 0 and went on, `!=` in a formula was true on a missing value, and an infinite result (1/0) quietly became a gap. Now a missing input makes that sample missing, an integral is unknown from a gap on, a comparison with a missing value is missing, and the number of infinite values is reported with the signal. In **Create signals**, a sum, mean, min, max, norm or integral has a *Missing values* choice: keep missing (the default), or use the signals that have a value / bridge the gap with a straight line (`"nan": "skip"`); the new signal is then marked in the list of derived signals (*skipped missing*, *gaps bridged* - hover for how many and where). **Sessions saved before this version keep their numbers**: their derived signals are restored with the old rules (`"nan": "legacy"`); changes on signals (*Edit* formulas) keep the old rules too.
- **A damaged flight log no longer invents signals, and a damaged PX4 log opens** (O2). A damaged block in an ArduPilot .bin could be read as a message of a real type - in the example log it added `IMU[149].*` (six signals that are not in the log); now the message just before a damaged block and an instance only damage made are left out, and the note after opening says so. A PX4 .ulg with a damaged parameter failed entirely ("could not convert string to float"); now it opens with that parameter left out, and samples whose time stamp only damage can make (a topic logged without time gaining one) are left out too, counted. A reader failing in a way nobody foresaw says what happened and what to do (another copy; *Help ▸ Copy error details*) instead of "Unexpected error".
- **A save that fails never leaves a broken file** (O3). Sessions, templates, the settings, reports (HTML / PDF / Word), plot images, exported CSV and the files Sweeps saves were written in place: a crash, a full disk or a power loss in the middle left a cut file where the good one was - and an HTML report was emptied before it was built, so a report that failed (a signal closed meanwhile) left an empty file. Now each is written to a temporary file next to it and replaces the old one only when complete.
- **Your own file reader cannot take the app down** (26.A2). A reader in the readers folder ran inside the app: one that crashed Python closed the whole app, and one that never ended held the file's opening forever. Now it runs in a process of its own, like the Python operations: a crash or a reading longer than 10 minutes (`SV_READER_TIMEOUT`) is stopped with a message naming the reader's file, and the next file opens as ever. (The Python API and the command line still run readers in your own script.)
- **Filters and smoothing follow time, not the sample count** (26.A3). A low- or high-pass filtered across a pause in the log as if the samples on both sides were neighbours, and after a change of logging rate (100 Hz, then 10 Hz) it cut a slow tone in the slower part; a smooth or RMS window was a number of samples, so it meant something else on every signal. Now a filter runs on each stretch between gaps, an uneven stretch on an even grid of its usual step (as the spectra do), and smooth / RMS windows are in seconds (*Window (s)*, about 10 samples of the chosen signal to start with) - also in *Change this signal* (`smooth_s(x, seconds)` in formulas). Derived signals in sessions saved before this version keep their numbers (`"sampling": "samples"`); a change on a signal saved before keeps its old filter too.
- **Large values are drawn exactly** (P3). Values were sent to the plots as 32-bit floats: a Unix time or a counter near 1.7e9 was drawn in steps of 128 (a +-3 wave on it disappeared), and a latitude on the map was off by up to 0.2 m (an RTK track looked jagged; the map's objects were rounded the same way). Now each signal is sent relative to the middle of its values, so only its own variation is rounded (~1e-7 of it).

### Performance
- **A run moved in time (a time offset) is as fast as one that is not** (P1). Every plot redraw, cursor value, step to the next sample, statistics and spectrogram of a shifted run copied its whole time vector: with 20 million samples about 50 ms and 160 MB per signal per request (statistics 460 ms - their cache never hit). Now the window is shifted instead: about 3 ms and no copy, the same as without an offset.
- **One memory budget for results kept to be fast** (P2). Changed signals were kept by count (32 of them - at 20 million samples 5 GB), derived signals without any limit, spectra by their own 256 MB; now changed and derived signals, spectra, plot summaries and statistics share one budget in bytes (1 GB, `SV_MEMCACHE_MB`), the least recently used going first (12 changed signals of 20 million samples: 1.8 GB kept before, 0.9 GB now). Two requests at once could make a changed signal look missing for a moment; no longer. *Settings ▸ Storage* shows the memory used (*120 MB of 1 GB*, by kind on hover) and clears it.
- **Several files open at once** (P4). Files chosen together were read one after the other; now they are read side by side on the computer's cores, within a memory budget (half the computer's memory, at most 8 GB - `SV_OPEN_BUDGET_MB`; a file bigger than that is read alone). They are listed in the order chosen, and two files with the same name in different folders are named by their folders. Four 55 MB ArduPilot logs: 2.1 -> 1.4 s on two cores.
- **Faster, exact plot data** (P3). A zoom or pan made a request per step and every one was waited for; now the older ones are cancelled. The points come as raw binary arrays (a quarter smaller, decoded three times faster than before), and a time plot of many signals is put together twice as fast (30 signals: 160 -> 77 ms per redraw).

### Tests and CI
- The frontend's logic has unit tests (`cd frontend && npm test`, Vitest): undo / redo, opening old sessions, pairing, colours, the verdict, trust badges. The end-to-end tests wait for what they check instead of fixed pauses (78 pauses -> 30, each left for a reason). CI runs the unit tests, 18 end-to-end files instead of 3, and the benchmarks against their targets (`tools/benchmark.py --synthetic --check 3`).

## 1.22.0 – 2026-11-07

Highlights: **a flight log opens on what matters, and nothing covers it** - a template opens its
default tabs (the ArduPilot review: Attitude and Flight; the rest a click away), the flight mode is
one band over all the plots of a tab **with the cursor and the pointer on it**, the health check's
findings wait beside the timeline instead of over a plot, and a setpoint is dashed beside its
measured value. **Compare shows where and why a signal fails** (the difference over time with the
tolerance band, pass / fail per signal, as the Simulink Data Inspector). The pointer over a plot
moves a ghost on the map and in 3D. **Fleet is a work area** beside Recordings and Sweeps, and the
screen is calmer (107 -> 85 buttons in the ArduPilot example). A new name line: *Signal Viewer –
offline flight log & test data analysis*. Sessions and templates open as before.

### Added
- **Compare shows where and why a signal fails** (as the Simulink Data Inspector): with a tolerance every signal in the list has ✓ or ✗; picking one shows, under its numbers, each run's difference from the baseline over time with the tolerance band shaded and the stretches outside it in red (stretches a hair apart are one), listed below - a click on one puts the cursors on it and zooms there; a click on the chart moves the cursor.
- **Setpoint against measured value at a glance**: a setpoint beside its measured value in one plot - ArduPilot's DesRoll / Roll and RATE.RDes / RATE.R, PX4's roll_sp / roll and `<topic>_setpoint.x` / `<topic>.x` - is drawn dashed and a little faded by itself, and its legend swatch is dashed. Inspector ▸ *Line*: Auto / Solid / Dashed; a choice by hand wins (saved with the session).
- **The pointer over a time plot shows on the map and in 3D**: a faint copy of each object (the map) or a faint point (3D) where it was at the moment under the pointer - also while the cursors are on; it goes when the pointer leaves the plot and never moves the cursor or adds an Undo step.
- **A template opens its default tabs, the rest a click away**: a template can name the tabs it opens by default (*Opened by default* in the template editor; saved as the optional `defaultTabs`). Right after a file loads (and for the examples) only those open, with no question - the built-in *ArduPilot · Full review* and *MAVLink · Full review* open **Attitude** and **Flight** - and the other tabs wait in the views menu **▾** beside the tab bar's + (their number on it): open one, *Open all*, or *Don't offer these*; Undo puts an opened tab back on offer. A template chip with several tabs asks which tabs (All / None, the default ones checked); *Settings ▸ Opening a template ▸ Default tabs* skips the question. The library pre-checks the default tabs and has All / None. Templates and sessions without `defaultTabs` open every tab, as before.

### Changed
- **Navigation**: the work areas are a switch in the top row - **Recordings · Sweeps · Fleet** - and **Fleet is an area** of its own (it was a panel of the rail): the folders, search and trend beside the flights, the whole width; opening a flight goes to Recordings with its Log. Beside the tabs, **+** makes a tab and **▾** is the one menu for views: a new tab, a template or collection, and the tabs a template left out (their number on it). The rail keeps its tools in place - Log is greyed while no flight log is open. *Templates ▾* keeps saving a template and new collections.
- **The flight mode once per tab, with the cursor on it**: a tab whose time plots share the time axis no longer draws its shared lanes (the flight mode on the ArduPilot views) at the bottom of every plot - the plots get the height back. The mode is shown once: in the overview strip above the plots (its default row), or - when the strip does not show it - in a band right above the plots, lined up and zoomed with them. Cursors 1 / 2 and the pointer over a plot are lines on that row, with the mode under each named (*1 · AUTO*). A plot's ⋯ menu shows the lanes in that plot again (*State lanes in this plot too*). Tabs with one plot, several columns or unlinked X keep their lanes in each plot, as before.
- **Health findings no longer cover the plots**: once a flight log's view is open, the start card's findings fold into **N findings** beside the timeline (click: the list as before, with *Plot* and *All findings, events and parameters*; ×: put them away - the Log panel keeps them all), and every finding is a ◆ mark on the timeline: a click plots its signals in a new tab (findings close together are one mark with a list).
- **Less on the screen** (the ArduPilot example: 107 visible buttons -> 85, of which 59 controls - the rest are its data: signal rows, flight modes, flags, event marks): a flight log's signal groups start closed except those plotted (more than 40 signals); the template suggestions fold away once something is plotted (*▸ Templates (3)*); the plot type shows on the plot in use (or a non-time plot); the stage bar's two icon-only buttons (zoom back, clear the plots) are one ⋯ menu; the overview strip's how-to line shows until the strip is first used (then as its tooltip); its automatic flags are rings, named *Auto flags* and "Automatic flag (found in the data)" - the log's own events stay the ▼ marks on the plots. Words: "1 file" (not "1 files"), "2 tabs, 1 plot opened", and "3,840 points drawn for 12,300 samples" (with why) instead of "Showing 3,840 of 12,300 points".
- README: a new first picture (an ArduPilot flight on the map by flight mode, in 3D, Roll desired against actual and the vibration at the moment the health check found), then the map / 3D, health check and compare clips; the social preview is cut from it.
- The name line in the README, the docs site and PyPI: *Signal Viewer – offline flight log & test data analysis*; the site's first picture is the new one.
- The map's *automatic* layer is OpenStreetMap in the dark theme too (it was the dark grey map); the dark one stays in the list.
- The README's pictures and clips are in the dark theme.

### For developers
- `frontend/src/App.tsx` 632 -> 434 lines: the welcome screen, the tool rail, the plot grid and the keyboard shortcuts in their own files.
- The texts (`frontend/src/i18n.ts`, 3,610 lines) are split by area into `frontend/src/i18n/`: eleven files, each with English and Hebrew, merged by `i18n/index.ts`; imports are unchanged.
- `backend/app/store.py` split (1,495 -> 850 lines; no change to routes, API, sessions or behaviour): the Investigate computations are pure functions over a signal getter in `svcore/investigate.py` (unit-tested without a Store), live polling is `app/livewatch.py` (`LiveWatcher`), the file checks `app/filecheck.py`, the changes on signals `svcore/transforms.py`; `app.store` still exports the names it did.

## 1.21.0 – 2026-11-05

Highlights: tools from ArduPilot's own web tools, inside the app and offline - **Filter review**
(the IMU batch sampler, the harmonic notches and the gyro low-pass on the spectrum, with the
spectrum after the filters estimated), a **Step response** plot (as PID Review), a **Hardware**
summary of the log (as Hardware Report) - and a **time tolerance** in comparisons (as the Simulink
Data Inspector). With them, a review before the ArduPilot forum: **unrelated logs are no longer
called "the same flight"**, **tolerances the larger of abs / pct**, a **health check that reads the
log's own motor outputs, limits and battery timer**, **ERR / EV by name**, **old ArduPilot telemetry
no longer all errors**, **CSV with a decimal comma, ISO date-times or no time column**, Esc / Copy in
dialogs. Sessions, templates and studies open as before (old ArduPilot unit names are mapped).

### Added
- **Filter review** (ArduPilot): the IMU batch sampler (`ISBH` / `ISBD`) is read - `ISBD[0].GyrX` … at the sensor's rate (2 kHz and more), and `…Post` for the samples after the filters (`INS_LOG_BAT_OPT` 4 or 2). An FFT plot's **Filters** button draws the harmonic notches at the centre frequencies the log recorded (`FTN` / `FTNS` / `FCN`, else `INS_HNTCH_FREQ`) times their harmonics (`INS_HNTCH_HMNCS`, and `INS_HNTC2_*`), the gyro low-pass (`INS_GYRO_FILTER`), and for a gyro before the filters a dashed line: its spectrum after them, estimated with ArduPilot's own filter coefficients. On a real Pixhawk 6X log the estimate is within a factor of 2 of the measured `…Post` spectrum. New template *ArduPilot · Filter review*.
- **Spectra of signals recorded in bursts** (the batch sampler: 1024 samples every second or so) are averaged per burst ("averaged over N bursts") - bridging the pauses smeared the peaks.
- **Step response** plot type: signals in pairs (setpoint, measured), the loop's response to a step estimated from the flight (Wiener deconvolution over 2-second windows, averaged - as ArduPilot's PID Review and PID-Analyzer), with rise time, overshoot and settling; over the cursors' region when they are on; it says when the log is too slow (under 40 Hz) or the setpoint barely moves. A *Step response* tab in *ArduPilot · Rates (PID)*; in reports too.
- **Log panel ▸ Hardware**: board and firmware from the boot messages, frame, ESC protocol, loop rate, every IMU / compass / barometer from its device id (chip, bus, address - ArduPilot's own tables), GPS and battery monitor; *Copy* for a forum post.
- **Time tolerance in comparisons** (as the Simulink Data Inspector): the Compare panel's *Time tolerance (s)* and `signalviewer-cli compare --tol-time` / `"time"` in a tolerances file - a run may be that much early or late (the golden value's band is its lowest / highest within ± that time, then widened by `abs` / `pct`).

### Changed
- **Comparison tolerance: the larger of `abs` and `pct`** of the golden value, as the Simulink Data Inspector (it was the smaller). With a percentage the band closed to 0 wherever the golden value crossed 0, so a roll angle compared with `--tol-pct` failed at every zero crossing, and adding `pct` to `abs` made a check stricter. `signalviewer-cli compare` and the Compare panel alike; give `abs` too for a signal that crosses 0.
- **Health check, battery: below a limit for `BATT_LOW_TIMER` seconds** (10 by default), as ArduPilot judges it - a dip under a burst of throttle no longer makes a flight's battery "low". With `BATT_FS_VOLTSRC = 1` the resting voltage (`BAT.VoltR`) is the one judged.
- **ArduPilot units:** a heading is `[deg]` (was `[degheading]`) and a field of unknown unit has none (was `[UNKNOWN]`): `ATT.Yaw [deg]`, `CTRL.RMSRollP`. A session saved before opens with the new names; templates and check files match either.

### Fixed
- **A spectrum with very small values on a log axis no longer breaks the plot** ("Invalid array length": the axis' tick search never ended below about 1e-15 - a quiet signal, or a spectrum after deep filters). Values far below the largest are drawn at a floor (12 decades), in the app and in HTML reports.
- **A CSV whose first column is not a time** (no column named *time*, and the first one has text or goes down) uses the row number as its time, and the first column is a signal. It became the time anyway and **every row was sorted by it**, scrambling the file; a file whose first column is a name did not open. Live mode goes on counting.
- **The automatic signal alignment checks itself**: two altitudes or voltages that only climb or fall line up at some shift by chance (correlation 1.0 between two unrelated flights) - the pair must also change together there, else the way is *uncertain*, and the dialog says why.
- **CSV with a decimal comma (`1,5`, columns separated by `;`)** - from Excel or a logger in a European locale - is read as numbers. Each such column became a state signal whose "states" were its numbers. Also in Sweeps and in live mode.
- **ISO 8601 date-times in a CSV's time column** (`2026-01-01T10:00:00.5`) are seconds since 1970; they were read as nanoseconds (a time axis in the 10^18).
- **Health check, motors:** when the log has `SERVOn_FUNCTION`, only the motor outputs are checked (a gimbal, a gripper or landing gear on another output counted as a motor), and the finding names the motor (*Motor 3*), not its output. `MOT_PWM_MIN / MAX` of 0 mean the throttle channel's range (`RC3_MIN / MAX`), as in ArduPilot - not the highest output seen, which called a motor saturated.
- **Health check, battery:** the first battery is held to its own limits - with `BATT_LOW_VOLT` at 0 (no limit) battery 2's `BATT2_LOW_VOLT` was used for it.
- **ArduPilot errors (ERR) and events (EV) by name**: *Error: Radio failsafe*, *EKF_YAW_RESET*... (they were *subsystem 5* and *Event 62*). An error marked resolved (code 0) is no longer counted as an error, a refused mode change is a warning, and a lost GPS, a failed autotune, a helicopter rotor below its critical speed and a released parachute are flagged in the health check.
- **Esc in a file dialog opened over another dialog closes only the file dialog.** Esc in *Export CSV*'s save dialog also closed the table of all signals behind it (and the same over any dialog). And after a click on a part of the path (the folder became the current one) Esc did nothing.
- **Copying text works in the desktop window, with the right message when it cannot.** *Copy* in the Log panel's parameters, the Inspector's statistics table, the runs matrix, Investigate's moments and Sweeps' next runs used the browser's clipboard API only (a webview may refuse it) and said "Copying images isn't available" when it failed - now the same fallback as Copy error details, and a message about the clipboard.
- **A template is no longer suggested when it would open nothing.** *Flight on the map & 3D* was offered for a log with attitude and no GPS (the simulation example): its map objects need a position, and the click said "Nothing to open".
- **"Looks like the same flight" no longer offered for unrelated logs.** A .tlog's boot clock says how to put it on an autopilot log's time, not that the two are one flight: opening any .bin and any .tlog together offered to align them. The boot / events alignment is now confirmed by a pair of the same quantity (attitude, altitude, battery...) changing together, and never offered for two different vehicle types.
- **The Align dialog says why.** Under the boot clock and the matching events: "Confirmed: ATT.Roll and ATTITUDE.roll change together at this offset (r = 0.85)", or in red "Probably not the same flight" with the pair and its r, or that the vehicle types differ. Such a candidate can still be applied (two flights on one time axis on purpose). The "same flight" notice names the signal that confirmed it.
- **Old ArduPilot telemetry (before 3.4): boot messages are no longer errors.** Those versions sent STATUSTEXT on their own severity scale (LOW = 1); read as MAVLink's (1 = ALERT) the version banner, "Initialising APM..." and "Frame: QUAD" were errors and the health check said so. The scale is recognised from the banner; the firmware (`APM:Copter V3.x`) is shown again.
- **A failed arming check is a warning, not an error** (`PreArm: Motors Emergency Stopped` made a clean flight's health check red), in .bin, .tlog and .ulg alike.

## 1.20.1 – 2026-11-04

Highlights: **country borders on the satellite photos and clearer on the offline map** - with no
internet too.

### Added
- **Borders** beside the map's layer (offline map and satellite): country borders, with a halo so they read on any land and dashed so they are not taken for roads, and the country names (and on the satellite photos the places) in the UI language. On by default, kept with the session; the street maps keep their own borders.

### Changed
- The offline map's borders are stronger (they were thin and faint).

## 1.20.0 – 2026-11-04

Highlights: the owner's review notes. A **legend that neither jumps nor fills the plot** (beside the
plot when there are many signals), **made signals deleted and renamed from the signal list**,
**named, nested groups** of signals, a **map track coloured by the flight mode** or by a value, an
**example fleet** that shows what the Fleet is for, and in Sweeps **several objectives** ranked by
the Pareto front with a **Pareto chart** that is one click away, and **Clear** as in Recordings.
Sessions, studies and templates open as before.

### Added
- **The legend beside the plot.** A plot's menu has *Legend ▸ Automatic / Above the plot / Beside the plot / Hidden*. Automatic keeps it above while it fits in two rows and puts it in a column beside the plot otherwise (40 signals took a third of the plot): a row per signal, the values in one aligned column, a filter above 8 signals, the width dragged (double-click: as it was). Hidden says how many signals and shows it again in one click.
- **The line under the pointer in front.** The pointer on a legend entry (above or beside) draws that line in front and the plot's others faint.
- **Made signals managed in the signal list.** A signal made in *Create signals* has *Rename…*, *Change the formula…* and *Delete* on its right-click menu (and the Delete key, also for several selected). Deleting asks first when other made signals were made from it and deletes them too; one *Undo* puts all of it back, in every plot. A rename keeps its place: the plots, the groups and the signals made from it (their formulas' `{name}` too) follow. *Create signals*' own delete is the same one.
- **Your own groups of signals.** Select signals, right-click ▸ *Group these* / *Add to a group* ▸ *New group…* and name it; `/` in the name nests it (`Nav/IMU` inside `Nav`). *My groups* is above the files: drag signals onto a group, rename it, take a signal out, remove the group (the signals stay), add the whole group to a plot. Any open file's signals and made signals; saved with the session, undone with Ctrl+Z.
- **A map track coloured by a state or a value.** An object's dialog has *Track colour*: the object's colour, *By a state* (the flight mode is chosen by itself; the colours are the mode lane's) or *By a value* (altitude, speed - a colour scale). A key in the map's corner says what each colour is; the same in 3D. The plain track of the same position takes the object's colour.
- **The Fleet's example.** `examples/fleet`: ten ArduPilot flights of two copters over six weeks - one's vibration grows flight after flight until a flight crosses the limit with clipping; the other has a flight with poor GPS and one on a worn battery. The Fleet panel says what it is for and has *Try the example fleet*, which opens on the vibration trend. Made by `tools/make_fleet_example.py`; see the [Fleet tutorial](docs/fleet-tutorial.md).
- **Sweeps: several objectives, ranked together.** With two or more columns to optimize, the Goal step chooses how the sets that hold are ranked - *the weighted score* (the weights in the table) or *the Pareto front, then the closest to the ideal* - and has *Show the Pareto front* (the Results' charts, a Pareto chart added when there is none). With one, a line says how to add another.
- **Sweeps: a better Pareto chart.** Any two of the objectives on its axes (three or more: a chart per pair), the *balanced* choice starred (the front's set closest to the ideal, every objective counted the same), the Pareto level of each set in the table (*Pareto level*: 1 = the front, 2 = the next...).
- **Sweeps: Clear ▾** beside *Study ▾* - groups, charts, filters and the re-run list; the goal and the results (the columns stay); start the study over; or everything (every study closed, after asking - the notice's *Undo* opens them again).

### Changed
- **The legend's values no longer move it.** Each value keeps a place as wide as the widest it had, and the header never gets lower while the pointer is in the plot (it grew and shrank by a row as the numbers changed length). The time under the pointer moved into the plot's corner. A name that already says its unit (`Roll [deg]`) does not repeat it after the value.
- **20 colours** for new lines (10 before - an investigation with 30 signals repeated them every tenth line).
- **Big automatic groups nest again by the name** (`IMU[0]` ▸ `Acc` ▸ ...) - a group of 12 or more signals whose names go on with one more separator.
- **Sweeps: the tabs say how many lines they draw** - *Parameter sets · 45*, *All runs · 810*; when every set ran once a line says why the two look the same.
- **Sweeps: the Pareto front is found much faster** (10 000 sets and three objectives: 1.5 s instead of 46 s); levels past the tenth are counted together.
- The Fleet's trend follows the typed search (a vehicle's name: its flights alone), not the number's limit (that is the line on it).

### Fixed
- **Sweeps: *All runs* showed the parameter sets** while the runs were still being read - it now says *Reading every run…* until they are there.

## 1.19.0 – 2026-11-03

Highlights: **Sweeps, as the owner specified** - each table apart and merging into a new table
(by rows or on key columns), clearer Columns (conditions, identifiers, templates as files), several
goal rows edited at once, *Show: Holds ▾*, as many charts as wanted, the re-run list in Next runs with
the budget shared by mode, and **Split by** a condition to find the best set for each of its values.
In Recordings, a **derivative or integral of a signal's real updates** (a value computed slower than
it is logged), and plot **images for a report** (twice the pixels) or as an **interactive page**.
Saved studies and templates open as before.

### Changed
- **Sweeps / Data: each table apart, merging as a step of its own** (owner's spec). Every table you load is listed separately in *Tables in this study* - tick, show, export (CSV or HTML with the parallel plot, straight to the save dialog), close. *Merge* makes a NEW table from the ticked ones - rows added, or side by side on key columns (join); optionally a source column (its name editable) and duplicate rows removed; a preview says how many rows and which columns some tables lack (empty there). *Continue with* chooses the table - one, or a merged one - the next steps work on. *Add a table (merge)*, "keep the added table's" and *Close this table* are gone (close a study with its tab's ×). Saved studies keep every table and open as before.
- **Sweeps / Columns** (owner's spec): the roles are *Parameters, Outputs, Conditions, Identifiers* (a run id or a recording) and *Not used*, each explained in its header's tooltip. Above the table: undo / redo, *Reset to guessed roles*, *Template ▾* (Save to a JSON file to share, Load - with a summary of what matched, which new columns need a role - marked in the table - and which formulas were skipped), and the study's numbers in one row (the runs as *640 of 1,922* when conditions are filtered). The side panel: one sentence, each condition as a folding card (many values: a search, *+N more* with each value's runs, All / None on what is found, a min-max range), the new columns as a list (change, delete; the form opens on *+ Add*). The formula completes column names and functions (Tab / Enter) and shows its value in the first run, or what is wrong.

- **Sweeps / Goal**: a column is chosen by typing part of its name ("roll err" finds roll_error_deg; its role and range beside it) in *Must meet* and *Robust to*; Ctrl / Shift-click choose several rows of the goal's table and one bar sets their *at least* / *at most* (a value, or a % of each column's own range) and what to optimize; a new column says *new* until touched; a limit on a column deleted or *Not used* is said.
- **Sweeps / Results: Show: Holds ▾** (All / Holds / Fail / a group) replaces *Only sets that hold* - the table, the lines and the export show the same sets, those that hold first.
- **Sweeps: the re-run list lives in Next runs** (its count in the tab's name; each set with ×, Export, Clear); the button in the top row is gone, and adding a set says so with a link there.
- **Sweeps / Charts: as many as wanted** - *Add chart*, 1 / 2 / 4 in a row, each with *Duplicate*, *Remove*, export (PNG, a high-resolution PNG for a report, or the chart as a page of its own - HTML, the drawing itself) and *In report* (the report has the charts ticked; the others are dimmed).
- **Sweeps / Next runs: how the budget is shared** among the kinds - *Equal* (in turns, as before), *Proportional* (to what each kind found, at least one of each) or *Manual* (a number per kind; together they are the sets to suggest). Kept in templates.

### Added
- **Sweeps: Split by a condition.** A condition's card in Columns has *Split results by this*: the results then show *All together* or one value at a time (a set must hold in every combination of the other conditions with that value - the same goal), and *Best set per value* puts the values side by side (sets that hold, the best value, the best set); a click shows that value. *A group of each value* makes the sets that hold for each value a group of its own colour - for the lines, Show and every chart. A set added to the re-run list while a value is shown is kept with that value, and runs with the combinations of that value only. The report has the best set per value. Kept in templates (skipped, and said, for a table without that condition).
- **Derivative and integral of a signal's real updates.** A value computed slower than it is logged repeats itself - its derivative was zero, then a spike. In *Create signals*, a derivative or an integral now takes *Updates of the signal*: every sample, *at its own, slower rate* (Hz), or *where another signal is 1* (a 0 / 1 flag that marks each update); it is computed on those samples and put back on every sample. In formulas too: `deriv(x, 10)`, `deriv(x, {Flag})`, `integ(...)`.
- **Images for a report, and as a page.** A plot's menu adds *Save image for a report* (a PNG with twice the pixels) and *Save as an interactive page (HTML)* - the plot alone, as in the HTML report (zoom, lines on and off, values under the pointer). The 3D view's *Image* saves at the screen's size or at twice it.
- **Sweeps: zoom in the parallel plots** - the mouse wheel (Ctrl + wheel when the plot is wider than the screen: the wheel still moves it sideways) and + / − / *Reset zoom*, a drag pans while zoomed - to pick one line where they are dense. In Data, a click on a line shows that run's values and marks its row in the Table tab; a click on a column's name colours by it (its menu: right-click); the plot stays as left across tabs.
- **Sweeps in a small window**: the side panel is 220-320 px wide (drag), folds into a panel opened with its button below 900 px; wide tables keep their name column in place; long names are cut with … (whole in a tooltip); the step's button stays at the foot of the side panel.

### Fixed
- **Sweeps / Goal: a limit typed while a new answer arrived** could be lost (the box was made again); the box now keeps what is typed.

## 1.18.0 – 2026-11-02

Highlights: **Sweeps, redone simply** - four steps (Data, Columns, Goal, Results), the goal as one
table of *at least* / *at most* and what to optimize, and the results as parameter sets, all runs,
linked **Charts** (points, histograms, boxes, a correlation matrix, maps, Pareto, clusters, a
self-organising map), **groups** of sets, next runs and the report; the older tools are gone and
scikit-learn is no longer installed. **What changed first** now shows the changes in clusters, the
likeliest cause first, and who leads whom. **Live** moved to the Recordings bar. Fixed: refreshing
a file that is **still being written**. Sessions and templates you already have open as before.

### Changed
- **Sweeps, redone simply.** Four steps: *Data* (load, merge, the table and its lines), *Columns* (what each column is - parameter, output, scenario, run id, not used), *Goal* (one table: at least / at most on any column, what to optimize; the count and the best set follow each change) and *Results* (parameter sets and all runs as lines - Keep, Exclude, undo, redo, export -, charts, next runs, report). The older tools (Explore / ranking methods, which parameter matters, the model, maps and points tabs - both still chart kinds -, data health, running sets from the app, comparing studies) are gone, and scikit-learn is no longer installed.
- **Sweeps report: the maps and point plots on screen.** The *Map* and *Points* parts now draw the Charts' map and point panes (and next runs' maps), with how many beside each box; *Which parameter matters* is no longer in the report.
- **Live is in the Recordings bar**, beside undo - it follows the open files and MAVLink, so it belongs to that area; the top row keeps only what every area shares.
- **CI runs on a push only when asked** (`[ci]` in the last commit's message, or *Run workflow*); pull requests always.

### Added
- **What changed first: clusters, the likeliest first.** The changes that happen together are one line each (when, how many, the likeliest names), ordered by how likely a cause - strength, how early before the event, whether it stays changed, whether the other open runs have it too, whether its shape leads the event's signal, whether others follow it; hover a number for its parts (or order by time). An opened cluster has its own plot right there (every signal on its usual level and noise, the span shaded, a tick at each change), *Open as a tab* and *Add to the investigation*. Constant signals, clocks and counters and heartbeats are left out and counted; a log's names are grouped by message (ATT.*); the arrow keys walk the clusters. Above them, *who leads whom*: the likeliest of each cluster in time order, an arrow where the next clearly follows it (by how long, how well it matches).
- **Sweeps: Charts.** A desktop of 1, 2 or 4 linked charts - points, bubble, histogram, box, scatter matrix with Pearson or Spearman correlations, history, Pareto, the lines, a map, a comparison of the marked sets, and which conditions fail how often - each for all the sets or one group. All show the same sets in the same colours; a range dragged on a histogram (or a rectangle on the points, a click on a broken condition) filters every chart, the lines and the table.
- **Sweeps / Charts: the shape of the sets.** Two new chart kinds: *Principal components / clusters* - the sets on their first two principal components (or a map that keeps their distances), coloured by k-means or hierarchical clusters, the clusters kept as groups in one click - and a *Self-organising map*, a grid of nodes with how many sets each holds, darker at the borders between clusters; a click on a node keeps its sets as a group.
- **Sweeps: groups of parameter sets.** Filter on the axes and *Save as group* (a rule that follows new results; Shift keeps just the sets of now). The groups panel lists the automatic groups (all, hold every condition, Pareto front, fail, error, marked) and yours: colour, count, show / hide in every plot and the table, rename, freeze, union / intersection / difference. Colour the plot by group.
- **Sweeps: each set's status in the table** - a stripe for the sets that fail (amber) or miss an output (red), the failing condition's cells marked, and a tooltip *fails in k of n*; a column with each set's groups.

### Fixed
- **Refreshing a file that is still being written.** The read used to follow the writer to the end of the file - the progress stood at 100 % until the writing stopped - and the refresh after it could report the file as unchanged. Now a refresh reads the file as it was when the refresh began (a row still being written waits for the next read), the next refresh or live mode reads the rest once, and a file's text columns are no longer lost when it grew in between.

## 1.17.0 – 2026-11-01

Highlights: **Sweeps**, a second work area for the results of a run envelope - a table with a row
per run, and the question *which parameters hold in every scenario, and which of them is best?*
answered step by step: the columns' roles, goals with conditions and objectives (several, compared),
a parallel plot filtered as in HiPlot, maps, robustness, what to run next and a report of the whole
process; **Explore** tries a goal's limits, ranges and objectives as sliders, live in the lines and
the table. Also **work areas**, **names on the tool rail**, **a welcome screen that shows what the
app does** and **one place for messages**. Fixes: a **line width** you choose is drawn, and
**limits** show as soon as they are set. Nothing changes in results, sessions or templates you
already have.

### Added
- **Sweeps: Explore** - a new tab of the results, a draft of the active goal where everything works
  together: the goal's conditions dragged as *what if*, limits on the parameters (a range each),
  and the objectives - added and removed by typing, each with its direction, weight and an optional
  *good enough* threshold. At every move: a funnel (all sets → meet the conditions → within the
  limits → good enough), what each slider alone takes out, a strip under each slider of where the
  sets are (those left in green), the best set (and a note when a move changed it), the leading
  candidates with their margins, and with two objectives the Pareto plot (the front ringed, the best
  by the weights starred). Nothing is the goal until **Save as a goal** - a new goal or replacing
  the one it came from: the limits and thresholds become conditions, so the saved goal holds for
  exactly the sets Explore left. *Back to the goal* drops the draft. A condition can now be on a
  parameter too.
- **Sweeps: Explore, live in the lines and the table** - *Explore this goal →* in the Goals step
  (and beside the answer in the results) opens it with a draft of the goal. Every control is on
  screen from the start: a two-thumb range for each parameter (the whole range = no limit;
  *limited: N* says how many are narrowed, a box finds a parameter when there are many), and for each
  objective its weight (shown with one objective too - it counts from two) and a *good enough*
  slider whose far end is *no threshold*; conditions can be added in Explore itself. Beside the
  controls, the parallel plot and the table of sets show the draft at every move - what is left in
  colour, the rest greyed, the best set drawn thick, the table in the draft's order - with *N of M
  parameter sets left*. Dragging on a parameter's axis sets its limit. The table's Export writes what
  is left: the sets (CSV, in the table's order), their runs, or the interactive plot. *Back to the
  goal* shows the goal's own lines again; nothing changes the goal but *Save as a goal*.
- **Sweeps: the best set while a goal is edited**: the foot of the Goals step says how many sets
  hold and shows the best set with its goal - a condition, a direction or a weight changed there
  shows its effect at once, without going to the results (*Open it* goes there, with the set open).
- **Sweeps: the journal tells the final story**: the report's journal shows, by default, what the
  study ended up as - each goal's last version, the roles as their net change, the keep / exclude
  steps still standing; trials that were undone or overwritten (a tolerance added and taken away,
  a limit tried three ways) are not in it, nor is opening a file (*Where it comes from* names the
  tables). *Everything* shows the whole journal. In the Report step × leaves a line out of the
  report (↺ brings it back), and ⤒ on a line says *the analysis starts here*: what came before stays
  out. The report follows what the Report step shows.
- **Sweeps, next runs - compact, and more than CSV**: a parameter with one value in every
  suggestion is said once above the table, which shows only what changes (*show every column*
  brings the rest back); the value a suggestion moves is in bold. *Export the next runs ▾* writes the
  run list (each set × each combination) or the sets alone as CSV, TSV, JSON, a MATLAB struct
  array (.m) or a Python list of dicts (.py) - for a simulation script to read as it is - and
  *Copy the sets* puts them on the clipboard for a spreadsheet.
- **Sweeps, next runs - numbers that add up**: each kind says what it **found** and what it
  **took**, and the takes add up to the sets suggested; under the number asked: *up to N sets × M
  combinations = up to R runs*, and after suggesting, what came out (*N sets × M = R runs*) and,
  when fewer than asked, that the kinds ticked found only that many. How the number is shared is
  said: in turns, one of each kind ticked, then a second of each - a small number gives the first
  kinds one each, and what a kind cannot fill goes to the others.
- **Sweeps: an axis taken off comes back**: the axes taken off the lines lately - from an axis's
  menu or the column picker - are listed under the bar (*Taken off: + ki_roll*), one click each to
  bring one back; the picker's button says it adds as well as removes (*Columns: 8 of 22 (add /
  remove)*).
- **Sweeps: the sets shown as an interactive plot**: the table's *Export* also writes its sets -
  only those that hold, those a rectangle or a filter kept - as an interactive parallel plot (HTML,
  like HiPlot: drag on an axis to filter, click a line), besides CSV.
- **Sweeps, many columns**: when the lines are wider than the screen, a **slider** under them says
  which axes are on screen (*axes 5–13 of 42*) and moves along them - dragged, clicked, or with the
  keys (Home / End) - besides the mouse wheel; *Fit to width* puts every axis in and the slider goes.
- **Sweeps: the optimization in the plots, and choosing on a Pareto plot**: when a goal is set the
  lines get its axes - the goal, the **rank**, each further objective's worst case and the weighted
  **score** - so dragging on *rank* keeps the best few and the parameters' axes show what they
  have. In Points, **+ Pareto** plots the first objective against the second with the Pareto
  front's sets ringed and joined. **A rectangle dragged on any point plot keeps what is in it**: it
  becomes the filters of its two columns, so the lines, the table of sets, its Export (CSV and
  the interactive plot) and the report follow; a click on the plot clears it.
- **Sweeps: how the plots look, and the points in the report**: a **Style ▾** next to the maps, the
  point plots and *Which parameter matters* - the colour map (viridis, plasma, cividis, turbo,
  greys), a point's size and opacity, the grid and its minor lines, the numbers on a map's cells -
  kept with the study and used by the report. The point plots have their axes' titles and a grid,
  and go into the report; *Which parameter matters* has its axes' titles (the parameter, the goal)
  and a grid, on screen and in the report.
- **Sweeps: where the optimization shows**: the answer's panel shows **the best set** - its
  parameters and its goal (its score with several objectives, its worst case within the tolerance
  when robust) - and opens it. A map can be coloured by **the best goal** of each cell instead of
  the share that holds (*Colour*; with only something to optimize every set holds, so this is the
  default then), the best set has a ★, and each map says what its colour and its numbers are. With
  conditions but nothing to optimize the cells have no number any more - it was the share, *1*.
  The report's maps are drawn the same way, with a colour bar.
- **Sweeps: the whole process in the report**: each study keeps a **journal** - opened, roles
  changed, each goal as it ended up, robustness, columns taken out, keep / exclude, tables merged
  in, templates applied, suggestions made, files written, reports made - with the time of each
  (a run of edits to one thing is one line; undo is not a step of its own). Each table merged in
  starts an **iteration**: how many sets hold and the best goal after each, as a table and a plot
  of how the study converged. The report has both, and **Where it comes from**: each table read,
  its size, time and SHA-256 (to find the very same file again), and the app's version. The Report
  step shows the journal and the iterations on screen; they are saved with the study.
- **Sweeps templates**: *Study ▾ → Templates…* opens one dialog for them - save the study as a
  template (it asks before replacing one of the same name), see how many of each template's columns
  this table has and its goals, apply one (or double-click it), **export one to a file** for a
  colleague and **import** one (a taken name becomes *name (2)*), delete one. A template now keeps
  the maps, the table's columns, robustness and next runs' choices too - but not what belongs to one
  table's runs (keep / exclude steps, next runs' answer). *Save as a template…* stays in the menu,
  and also asks before replacing.
- **Sweeps: robust to a parameter, and next runs on the parameters you choose**: in Goals, **Robust
  to** takes the parameters a good set must not be fragile to (typed, as everywhere), each with how
  far it may move - ± a percentage, ± a value or ± grid steps. A set then *holds robustly* when every
  set within the tolerance holds too; the table gets *holds robustly*, the goal's worst case within
  the tolerance and how many sets that was, and only the sets that hold robustly are ranked. When
  the grid is coarser than the tolerance, the step says so. **Next runs** explores the parameters
  you choose - all, those on the maps, or typed - and the others stay at the values of the set each
  suggestion starts from; **Is it robust?** proposes the runs at the ends of the tolerance of the
  best sets. With several objectives *near the best* follows the weighted score. A suggestion that
  moves a parameter a map does not draw is marked apart on it; the suggestions and their choices
  stay with the study (after a restart too), say when the question has changed since, and go into
  the report's process with the run list written.
- **Sweeps: several maps and point plots**: **+ map** adds a map of two other parameters (each map
  has its own pair, × takes it away); with three parameters or more, *The others* chooses between
  every value (the colour is the share holding over all of them) and **a slice at the best set**
  (the others held at its values, which the map names). A line marks where holding begins. A click
  on a cell keeps its sets on the lines' axes (*Show the lines* goes there). **+ points** does the
  same for the point plots. Every map on screen goes into the report, each with its title (and the
  values of a slice); they are kept with the study and undone with Ctrl+Z.
- **Sweeps: the sets that hold, to take elsewhere**: the table of sets has its own bar -
  **Only sets that hold (n of m)**, its **Columns** (any column of the answer: outputs per set, new
  columns, scores...), pages instead of stopping at 300 rows, and **Export**: the sets as shown (a
  row each, the columns shown, in the table's order, holds as 1 / 0) or all their runs, as CSV. A
  click on a header sorts by it (again: the other way; *best first* goes back). The report's table
  (HTML, Word, PDF, CSV) is now the table on screen - its sets, order and columns - and the report's
  process says when only the sets that hold were shown and how the table was sorted. These choices
  are kept with the study and undone with Ctrl+Z.
- **Sweeps with many columns**: each axis of the parallel plot keeps room to be read, and the plot
  scrolls sideways - with the mouse wheel, as there is nothing to scroll up or down - instead of
  squeezing forty axes into the screen; *Fit to width* squeezes them in when wanted. The tooltip
  of a line lays its values out in columns. **Columns (n of m)** chooses what is shown, in the plot
  and the raw table, from one list: type part of a name, take every match in one go, or a group
  (parameters, outputs...) - it replaced *Show columns* and *+ axis*. In the table of sets the
  re-run box, the rank and holds / fails stay in view when it scrolls sideways. The steps' panel
  and the set's panel are dragged wider or narrower (double-click: back to the default) as in
  Recordings, and the steps' panel can be hidden (‹ at the start of the steps) for more room.
- **Sweeps: undo / redo, and the studies kept**: every change to a study - the columns' roles, the
  goals and conditions, what is shown (filters, keep / exclude, axes, *Start the study over*) - is
  undone with **Ctrl+Z** or the ↶ button in the area's bar, and redone with **Ctrl+Y** (a drag on an
  axis or typing a limit is one step; merging a table starts the history again). The open studies
  are kept as you work and open again, where they were, the next time the app starts (a table that
  cannot be read any more is named in a message). The area's messages - saved, exported, merged, or
  why something failed - appear in the app's one place for messages, and **Ctrl+K** offers the
  area's own commands (open, save the study, report, undo / redo, go to a step).
- **Sweeps, easier to undo and to read**: a merged table is taken out again with the × on its
  name (Raw results); *Close this table* is a button there too. A goal is deleted with the × on its
  tab or in the comparison table (the last one is cleared). *Show columns* sets the plot's axes - or
  the raw table's columns - to all of them, or to the parameters, scenarios, outputs, or the
  parameters and the goal. The plot says what one line is: a parameter set (all its scenarios
  together: outputs as their mean, the goal and conditions as their worst case) or a run (one
  parameter set in one scenario - one row of the table).
- **Sweeps, step by step**: the area is now a path through six steps, each with its own panel and
  a line saying where it stands - **1 Raw results** (the table page by page and sortable, or every
  run as a parallel plot; a second sweep is added here), **2 Clean columns** (take out the columns
  with one value or none, add columns made from others), **3 Scenarios & parameters** (a table of
  the columns with a choice for each: scenario, parameter, output...; the shape of the study
  follows), **4 Goals** (conditions met together - *and* - or any of them - *or* - and what to
  optimize; several goals kept and compared side by side: how many sets hold, the best, how
  robust), **5 Results** (the parallel plot filtered as in HiPlot, keep / exclude, the sets, why one
  fails, which parameter matters, the map, next runs, data health) and **6 Report** (the whole
  process). *Export the plot* writes the parallel plot alone as an interactive page, from the raw
  results or from the results. *Study > Start the study over* and *Close this table* say how to
  begin again. The example is new: a drone's roll controller - parameters kp_roll, ki_roll,
  filter_hz; scenarios wind, payload, gusts; outputs roll error, overshoot, energy... - with a
  second, finer sweep to merge.
- **Sweeps**, a second work area, for the results of a run envelope: a table with a row per run -
  parameters and scenario columns first, the outputs last (CSV, Parquet or Excel) - and the question
  *which parameters hold in every scenario, and which of them is best?*
  - **Columns**: each column's role is guessed - *Parameters* (what we choose), *Must hold across*
    (scenario, wind, seed: what we don't), *Outputs*, *Run id* or *Not used* - and so is its scale
    (linear, log, category, ordinal). Any of them can be changed; the changes are remembered for the
    next table with the same columns, and *Back to the guessed roles* undoes them. The shape of the
    study shows at once: parameter sets, combinations to hold in, sets missing one, runs with no result.
  - **The question**: which values of each must-hold-across column count; a goal (maximize or
    minimize an output, by its worst case over the combinations); conditions met in every
    combination, in at least *k*, or in every combination of chosen values. A set that misses a
    combination, or has a run with no result, does not hold.
  - **New columns**: a formula per run (`range_m / payload_kg`), or one value per parameter set - min,
    max, mean, median, P10, P90, spread... of a column, over all its runs or only some scenarios.
  - **Parallel plot**: a line per parameter set or per run; axes added, removed and dragged into
    order; each axis linear, log, category or ordinal, and reversible; lines coloured by any column;
    several ranges kept on one axis (drag, Shift-drag) or typed exactly; a histogram on each axis;
    hover shows a line's values, a click opens its set. What tells nothing can be hidden.
  - **The table** ranks the sets, best first, with each condition's worst case and margin; a set
    opens on the right with *why it fails* (which condition, in which combination, by how much)
    and all its runs, the breaking values marked.
  - **Re-run list**: chosen sets x their combinations (or only those missing or with no result) to a
    CSV the run envelope can read.
  - **Always opens**: whatever the guess, the table opens; with no parameter column yet, the columns
    come first and say what to choose. A folder of statistics files (one per run) opens as one table.
  - **Follow the file**: when the table's file changes, the study says so and reads it again (or
    by itself, with *Follow the file*), keeping the question, the view and the roles.
  - **Templates**: a study's roles, question and view saved by name, offered when a table with the
    same columns opens, applied in one click (what the new table cannot answer is left out).
  - **Several goals**: the Pareto front of the holding sets and a weighted score.
  - **Which parameter matters**: each parameter's effect on the goal (and on holding), in order of
    importance; **Map**: two parameters, the share of sets that hold and the best goal per cell;
    **Points**: any two columns.
  - **Next runs**: new parameter sets to run, each with its reason - the edge between holding and
    failing, near the best, where scenarios disagree, the emptiest corners, what is missing - shown
    on the map and written as a run list.
  - **Data health**: missing combinations, runs with no result, and runs that look wrong (an output
    far from its neighbours' in the same combination); any of them can be left out.
  - **Stability**: per set, the share of its neighbours that hold and how many steps it can move.
  - **Recordings**: a column of the runs' files opens a set's runs - or one run - in Recordings;
    *Runs x conditions* opens its table here.
  - **Merge** a second sweep into a study - finer somewhere, other areas - as rows of the same table
    (a `_source` column says where each run came from); where both ran the same run, keep the newer,
    the older or both. A saved study merges them again when it opens; the example has a second sweep.
  - **Keep / Exclude / Restore**, as in HiPlot: narrow what is shown to the lines the filters keep
    (the axes fit them) or to the rest, step by step; *Step back* and *Restore all* undo it.
  - **Export shown**: the runs on screen after the filters, every column, as a CSV.
  - **One place for each control**: the colour is chosen in an axis's menu (*Colour the lines by
    this*) - the bar above the plot only says what the colours mean, and offers holds / the Pareto
    front / one colour; axes move by dragging their names on the plot (the row of axis chips is
    gone, so the bar is one line and the plot no longer jumps); a column's scale is in its axis's
    menu, Columns only says what each column is. The area's bar: *Open* (a table, a folder, a saved
    study), *Study* (save, templates, report), *Export re-run list* (every combination, or only
    what is missing or failed).
  - **Report** (*Study > Report…*) of the answer and of how it was reached - the question, the
    process (tables merged, runs left out, each filter, each keep / exclude step, the re-run list),
    the parallel plot, which parameter matters, the map and the best sets - as **interactive HTML**
    (one file that opens in any browser, offline: drag on an axis to keep a range, click an axis's
    name to colour by it, the table follows), **Word**, **PDF**, or the answer table as **CSV**. A
    title and notes go at the top; the dialog shows the process as it will be written.
  - **Compare** two studies of the same sets (before and after a change), **save / open a study**
    (`.svsweep`).
  - **CLI**: `signalviewer sweep TABLE --question q.json` - exit 0 when enough sets hold, for CI.
  A million-row table opens in about a second; reopening it reads a compressed copy kept in the
  cache. An example table and the script that makes it (also in a big size) are in `examples/sweeps`.
- **Work areas** (the way Mission Planner has its screens): the top row now holds what is the same
  everywhere - the name, the area, search, live, settings, theme, language, help - and the row under
  it is the area's own: its session, plot tabs, templates, undo / redo, Clear and the Inspector. Today
  there is one area, **Recordings** (everything the app did so far), so only its name shows; areas for
  other kinds of work can be added beside it without moving anything in this one.
- **The tool rail has names**: Files, Create, Compare, Investigate, Report, Fleet under their icons -
  Investigate and Fleet were hard to find behind an icon alone.
- **The welcome screen**: a line on what the app is for, and the examples as cards - each with what it
  shows (a drone flight: map, 3D and attitude; an ArduPilot log: the automatic health check; find out
  what went wrong: Investigate…). They used to be one line of links that did not wrap: below 1920 px
  the last one (the Investigate example) ran off the screen.
- **One place for messages**: the start card and the messages are together at the lower corner of
  the plots, above the timeline. At most three messages show; older ones still up wait behind
  *+N*. **Esc** takes one step back: the selection, then the newest message, then the start card
  (it used to stay over the plots until its × was clicked).

### Fixed
- **A narrow window** (1024 px): the app was wider than the window - the top row could not get
  narrower, so the right edge of every area was cut; it fits now (the search keeps its icon). In
  Sweeps the step's *← back* and *next →* buttons went over each other in a narrow side panel and
  the plot's bar scrolled under its own scrollbar: they wrap. The steps, *Follow the file* and the
  re-run button get shorter in a narrow window; a map fits a narrow column.
- **Sweeps, the report's map** showed the largest goal of each cell as its best when the goal was to
  minimize; it shows the smallest now, as the map on screen does (one function makes both).
- **Sweeps, optimize**: with two or more objectives the sets that hold are now ranked by the
  weighted score - the weights decide the order (the first objective alone ranked them, the weights
  only moved the score column). The step says, in a sentence, by what the sets are ranked now; an
  objective is called *objective* (*+ objective*), not *goal* like the goal it is part of, and its
  column says *worst case (maximize)* / *(minimize)*: the smallest value over the scenarios when
  maximizing, the largest when minimizing. *Compare goals* shows the best set's score too.
- **Sweeps**: a parameter taken out in *Clean columns* is no longer offered by the map, next runs
  or the report's map (the map said *Choose two different parameters*); the marks of next runs are
  drawn on the axes the map shows; a goal's weight shows that goal's number after switching goals;
  saving or deleting a template says so (and says why when it fails).
- **Line width** had no effect on most recordings: a line with about a point per pixel or more was
  always drawn 1 pixel wide, whatever the width - in practice every long recording, even zoomed in.
  A width you set is now drawn; only lines at the default width keep the fast thin drawing.
- **Limits** (Inspector → Limits) were checked but their dashed line did not appear on the plot
  until something else about the signal changed (its colour, say). They show at once now.
- **Open files** was cut to "Open fil" (in Hebrew too) once files were open and the panel's head
  had its other buttons; it is the + alone then, its name in the tooltip.
- The messages no longer cover the timeline's speed and cursor controls.

## 1.16.0 – 2026-10-29

Highlights: **when the file on screen was saved, and whether a newer one is on the disk** - its time
on each file, amber when another program saved it again, a click (or F5) reads it; and fixes to
**Investigate** - above all *What changed first*, which on a span early in the file or a long one
said that nothing changed. Nothing changes in results, sessions or templates you already have.

### Added
- **When the file on screen was saved, and whether there is a newer one**: each file in the list shows the time its version on screen was saved to the disk (the date for another day); hovering adds when the app read it. When another program saves the file again, the time turns amber with ↻ - only the file's date is checked, every few seconds, nothing is read - and a click (or F5) reads the new version. The message after a refresh says, per file, *read again - saved at 21:24:07* or *not changed on the disk*, stays 10 s, and a new refresh replaces it instead of stacking up. (It used to say only "2 files refreshed", for 4 s - with small changes in the data it was not clear whether the file had been read at all.) In live mode the green dot stays as it was.

### Fixed
- **What changed first** on a span early in the file, or a long one, read the usual level from before the first sample: every signal had "no data" and the panel said *No signal left its usual range* - a wrong "nothing changed". The usual level is now read inside the data (the time before the span shrinks first, then the baseline), and a span with nothing before it says so: *pick a span later in the file*. *Find similar* reads it the same way.
- **Numbers with an exponent** in a condition or a new signal's formula (`Speed > 1e3`, `2.5E-3`, `1_000`) were read as a signal called `e3` / `E` ("missing in every file").
- **What changed first**: a state signal that went to a lower value was shown as rising (↑).
- **Hebrew** in *What changed first*: "no change" came before the other file's name, the file in the scope list was cut in the middle of its name, and times said "s" instead of ש׳.
- "1 stretches" → "1 stretch" (the condition count, the strip, the stretches table, the steps list).

## 1.15.0 – 2026-10-28

Highlights: **Investigate** - from "something went wrong in this flight" to an answer you can show:
name the moments that matter (conditions), see what left its usual range first and how long after,
check it against the other runs, and write it up with findings and a report. Also: **the error per
axis in one click**, a **file's time axis changed while working**, and **no more silent blank window**
on offline computers with an old Edge WebView2. Nothing changes in results, sessions or templates you
already have.

### Added

**Investigate** (the magnifier on the left; an example with a known answer on the welcome screen):
- **Conditions**: name the moments that matter (`Speed > 30`, `abs(Vz) > 5 and Mode == "AUTO"`, with hysteresis and minimum length) and see them in every open file - counted while you type, stepped through with `]` / `[`, shaded on the plots, combined, hidden, deleted with undo. With both cursors on, **Find similar** on the bar above them writes the condition for you, on the signal most unusual inside the selection (of all the tab's plots, not only the active one).
- **The run at a glance**: a strip above the plots, under their time axis, with the run's phases in the plots' own colours and a few automatic flags - a frozen or saturated signal, a gap in the recording, a glitch - and where the plots are zoomed; click to go there. Its rows are yours (any state signal or condition, added, replaced, moved, removed) and a click picks stretches (Ctrl / Shift+click: *or* in a row, *and* across rows), shaded on the plots, saved as a condition in one click.
- **The stretches of a condition, together**: a table of them (sort, click to go there, copy), all of them on top of each other in a new tab (lined up at start, end or peak, their mean bold), and **What differs inside** - the signals most different inside the stretches than outside.
- **What changed first?** On the selection bar: every signal of the event's file - also the ones on no plot - in the order it left its usual range around the span, with a small picture each and dashed lines on the plots; under each, the same signal in the other open runs at the same time (a run without the event that has the same change shows that change alone does not explain it). The ones the sample rates cannot order are grouped; a signal that was already drifting steadily (a used-energy counter, a clock) is judged against its own trend. For long logs: a filter, rows and whole groups taken out, groups that close. The **lag** between any two ("Roll follows Motor3 by 120 ms"), shown aligned on the plot. A click on a candidate opens it in a plot of its own (Ctrl+click: into the active plot). Candidates, with the warning that earlier is not cause.
- **Runs × conditions**: every open run against every condition - counts or total time, the parameters that tell the runs apart (constant signals, numbers in file names), the odd run marked, a click to its stretch, two columns against each other with a fitted line - and *Open a folder of runs…* for a whole Monte-Carlo set.
- **Findings and an investigation report**: a note can be a finding (open, explained, fault, rejected hypothesis) that keeps the view it was found in; **Steps so far** records what you do, grouped by kind (a group goes into the report, closes or is removed at once; a filter); the report can include the investigation - findings with their plots, rejected hypotheses, the analysis steps, conditions per run and how to reproduce it (HTML, PDF, Word).
- **Templates take the investigation along**: a template saved while investigating keeps the conditions (they are written by signal name); opening it on the next flight's file adds the ones not there yet, counted on that file at once.
- **An example with a known answer** (welcome screen → *find out what went wrong*) and a tutorial that walks through every tool on it (docs/investigate-tutorial.md, in Hebrew too).

**Plots and signals:**
- **One into each plot**: select several signals - a flight computer's X, Y, Z - and put one into each plot of the tab, beside the true X, Y, Z already there one per plot. They are paired by the part of their names that differs (X / Y / Z, [0] / [1] / [2], Roll / Pitch / Yaw), else by order; ones with no plot left get new plots. The added set has one colour in every plot, a message says what went where, and one Undo takes it back. In the ▾ beside *Plot them*, with *Each in a new plot* (and in the right-click menu of a selection or a group).
- **The error per axis in one click**: ⋯ on a plot with two lines - *Error: NavPos_X − TruePos_X*, or *Error in every plot with two lines* - opens the errors (second line − first, where both have data) in a new tab, a plot per axis titled with its RMS, mean and largest error and when it happened; the flight mode where it is worst is named when it stands out (1.5 × the next). The cursor goes to the largest error.
- **Time axis…** (right-click a file; it replaces *Time offset…*): another column as the file's time (CSV / text, MAT, Parquet), the unit of its time - ready conversions (ms → s, µs → s, s → min…) or any scale - and its offset, in one place. Before anything changes it says what the new axis looks like (only goes up / goes up and down / repeated values / missing values / long gaps, the unit its name says) and what will mean something else: the column leaves the plots it is in, new signals and edits computed against time (derivative, integral, filters, a shift in t) are computed again on the new axis, signals made from the column itself will fail, other open files keep their axis. A column that goes up and down needs a tick first, and offers an X-Y plot instead. With *Link plots* / *Link operations* on, the same change can be made on the other files. Cursor, zoom and notes follow the same rows; one Undo puts the file and the work back. Kept in sessions, refresh and live mode; in Python: `sv.load(path, {"time_scale": 0.001})`.
- **Columns with a time column of their own** (a `time_boot_ms` beside a time in seconds) can now be put in seconds: a scale of their own in *Time axis…*.
- **State lanes, where you want them**: right-click a lane (or its chip, or the signal in the list) → *this plot only*, *every plot of this tab*, *every time plot, all tabs*, or *Remove this lane*. **Always as a state**: by the signal's name, in every plot and every file, without setting it in each plot again.
- **Map objects from ECEF / NED / ENU**: *Position from* in the object dialog - the three components in metres, and for NED / ENU the reference point (the first sample of a latitude / longitude / altitude, or typed numbers). Made with the existing frame conversion when the object is saved; editing reads it back.
- **Smoothing a noisy position or vector**: *Smooth position (s)* on a map object, and *Create signals → Several → Smooth a vector* for any 2-3 components (a velocity, say): a centred average over a window in seconds, never across a gap, latitude / longitude handled across ±180. New signals; the recorded ones stay as they are.
- The object dialog says that the attitude can be a quaternion and that its angle unit only changes the drawing.
- **Safe graphics** (`--safe-graphics`, a *Signal Viewer (safe graphics)* shortcut in the portable package and the Start menu): draws without the graphics card, for a white or black window on virtual machines, remote desktop or old drivers. The 3D view keeps working.
- *Help → About* says which engine draws the app (WebView2 / Edge / Chrome / Firefox and its version) and whether in its own window or a browser.

### Fixed
- A long plot title no longer runs under the plot's buttons: it is cut with "…" (the whole of it on hover).
- Range notes kept only their start time in reports; they now show "from – to".
- **State lanes**: the end of a lane no longer looks like one more state with an unclear text - the lane's name was drawn over its last stretch; it is now in the margin left of the lane, and hovering a lane says what it is.
- **A blank white window** on computers with an old Microsoft Edge WebView2 (common offline): the UI was built for engines from 2023 on and did not even start there. It is now built for Chromium 87 / Firefox 78 and newer, with the few newer functions it uses added where missing. The launcher checks the WebView2 version; when it is too old it opens the app in a newer Edge or Chrome as a window of its own, else Firefox, else says in a message box what to install. If the page still does not start, it says why (engine, what to do, the log) instead of staying blank.

## 1.14.0 – 2026-10-26

Highlights: **very large flight logs** - a 1.2 GB ArduPilot .bin opens in seconds instead of not at
all, and reopens in a moment; **live mode keeps the map and 3D objects at the newest data**; the app
no longer stops under a browser tab left in the background; the disk space it uses for speed is kept
small, shown and clearable; and **signals are typed by name** wherever one is chosen, with its unit
and **unit conversions** (rad → deg, m/s → km/h, m → ft...) one click away. Nothing changes in
results, sessions or templates you already have.

### Fixed
- **Big ArduPilot logs (.bin) froze while opening**: the reader made several temporary arrays the size of the file, one of them 8 bytes per byte (about 13 GB of memory for a 1.2 GB log), and a log with many small damaged blocks was walked again from every break. A 1.2 GB log now opens in about 7 s with under 0.5 GB of memory; the progress bar moves, and Cancel works.
- **"Failed to fetch", then nothing works** (browser mode): the server stopped itself 30 s after the last ping of the page, but a browser slows the timers of a tab in the background to about one a minute - often in the middle of a long load. Now any request of the page counts, the page says goodbye when it closes, the limit is 5 minutes otherwise, and the server never stops while a file is still being read. If the server is gone anyway, the message says so and what to do.
- **Refresh and live mode did not move the object on the map / in 3D**: the data was read again, but the object stays at the time (cursor), and the time stayed where it was. A time at the end of the recording now moves on with new data (live mode puts it there when it starts); a time moved back stays where it is, and End brings it to the newest data again. In live mode an object whose track ends a moment before the newest data (GPS at 5 Hz, IMU at 400 Hz) shows its last state instead of disappearing.
- **Opens in the browser instead of its own window** (Windows portable): the window's .NET parts were blocked by Windows' "downloaded from the internet" mark, and the reason was never shown (the launcher has no console). The app now unblocks its own DLLs, finds the WebView2 runtime by its folders too, and when it still opens in the browser it says why (and writes it to the log).
- Refreshing one file is a background job with progress (a big file was one long request).
- Live mode: every update re-tested every signal of a file for "state signal" (up to 200 k samples each) and kept the answers forever - a slow memory leak and up to a second of work per update. Two timers of the page no longer send a request while the previous one is still unanswered (with a busy server, the same pushed data could be handled twice).
- The FFT cache could hold gigabytes (33 full spectra of long, fast signals); it now keeps up to 256 MB, and only the newest version of each signal.

### Added
- **`tools/live_demo.py`**: two objects that move - an aircraft flying circles and a ship sailing a zig-zag, written to two CSV files that keep growing - to see live mode on the map and in 3D without a logger. Open both, add an object from each (they fill themselves in), press Live.
- **Signals are typed, not scrolled for**, wherever one signal is chosen for a role - a map object's position and attitude, *Place on the map*, the state signal of error segments: type part of the name (as in the file list's search), arrows + Enter, from every open file (the main file's first, each marked with its file). Beside the field: the **unit the signal is in now**, and **ƒ** - change that signal right there (a unit conversion, a scale, a formula), e.g. angles that turn out to be in radians. Esc closes only the dialog on top.
- **Unit conversions** in *Change this signal…*: rad ↔ deg, rad/s ↔ deg/s, m/s ↔ km/h ↔ kn ↔ mph ↔ ft/min, m ↔ ft ↔ km ↔ NM, cm / mm → m, m/s² ↔ g, °C ↔ °F ↔ K, Pa ↔ hPa ↔ psi, ms / µs → s, deg·1e7 → deg. The conversions from the signal's unit are offered first (all of them when its name does not say). It is an in-place change like any other - composed with one already there, undoable, kept in the session - and the **unit shown** changes with it: on the axis, in the file list, in the legend ("Yaw [rad]" converted shows deg). The unit shown can also be typed.
- **Big .bin logs are read when used**: values stay in the file until a signal is plotted (a 16 M-sample signal is read in about 0.3 s), within a memory budget (`SV_LAZY_MB`, default 1536 MB); fields the log stores as float32 / small integers stay float32 (the same values, half the memory); several cores share the work.
- **A big .bin opens again in a moment**: its index (time vectors and message positions, about a third of the log's size) is kept in the cache folder and memory-mapped - 0.03 s and almost no memory for a 1.2 GB log. Used only when the log's size, time and contents match; not written for a log still being written.
- **Settings > Disk space used by the app**: the CSV cache and log indexes, copies of files dropped into a browser window, and map tiles - each with its size and *Clear*; *Clear all but the map tiles*. Nothing an open file needs is removed. Also `signalviewer-cli cache` (`--clear cache|uploads|tiles|all`).
- The cache keeps itself small: when a file changes, its old copy is removed (a big CSV that grows used to leave a full copy behind on every change); entries unused for 30 days go, and the cache stays under 5 GB (`SV_CACHE_MAX_GB`, `SV_CACHE_DAYS`). Copies of dropped files older than 7 days are removed at start.

## 1.13.0 – 2026-10-24

Highlights: **the work of one file, part by part, for another** - copy only the changes, only the
new signals, only the plots, or any mix, to a file that is already open (or one to open); and clear
one file's work only. And **other signals in an expression of x**: `sin(x) + Speed` on one signal or
a group. Nothing changes in results, sessions or templates you already have.

### Added
- **Copy the work to another file…** (a file's right-click; it was *Add a run with the same work…*): the target can be **a file that is already open** as well as a new one, and each part is chosen on its own - its changes (ƒ), the signals made from it, and its signals in the plots: on the same plots (to compare), in a plot of its own beside each plot in the same tab (side by side when every plot of the tab gets one; a tab without room for them - 9 plots at most - is copied as a new tab instead), in a copy of each tab, or not in the plots. *Link plots* and *Link operations* for what comes next are two separate boxes, off unless ticked.
- **Other signals in an expression of x**: `sin(x) + Speed` - wherever an expression of `x` is written (*Change this signal…*, the change of several selected signals, *Create signals → Expression in x*), another signal is written by its name (suggested while typing; `{Two words}` for names with spaces). It is the signal of the same file as `x` - for a group, each one's own file - as read from the file, so a group that includes Speed itself sees the same Speed in every one of them. Copied or linked to another file, the change reads that file's Speed. A name some file lacks is named, with those files. **`{run_b.csv:Speed}`** takes that one file's Speed instead, for every signal changed (the file as the file list shows it); it is kept by the file itself, so it stays right after saving and reopening the session and after *Replace the input files*. A name with spaces or brackets typed without braces is answered with the braced name (`{Speed [km/h]}`).
- **New signals made from two files belong to one of them**: a signal knows which of its sources are fixed - `{run_b.csv:Speed}` in an expression of x or a Formula, the baseline of a *Compare runs* difference - and belongs to the file of the others. So *Copy the work to another file*, *Link operations* and *Clear this file* treat it like any signal of that file: copied to a new run, `x - {run_b.csv:Speed}` reads the new run's x and still run_b's Speed, and the difference of each new run is against the same baseline. Signals of two files whose intent is not known (made before, or a formula whose names fell in two files) are listed in the copy dialog, each with a box: ticked, the new file takes the place of the copied one and the other file stays.
- **Clear this file ▸** (a file's right-click): its signals out of every plot (signals made from it too), undo its changes (ƒ), delete the signals made from it (and what was made from those) - one at a time or all of them; the file stays open, the other files keep their own work, and one Undo puts it back.

## 1.12.0 – 2026-10-22

Highlights: **one piece of work for many runs** - *Add a run with the same work* gives a new file
the changes, new signals and plots made for another (on the same plots, or in new tabs), and *Link
plots* / *Link operations* keep the files together from then on. **And several signals at once**:
select signals in the file list (Shift + click or Shift + drag for a range, and ranges add up: 1-3,
then 7-11; or Ctrl+click chips in a legend), right-click any of them and change all of them
together: `x*8` or `sin(x)` is applied to each one. *Create signals* takes your own expression in x
too. A new selection starts with one click after an action, a whole group is selected with its
checkbox, and the groups of search results can be closed. Nothing changes in results, sessions or
templates you already have.

### Added
- **The same change on several signals, from wherever they are selected**: right-click any of the selected signals in the file list (or of the Ctrl+clicked chips in a legend) for *Change the N selected…*, *Plot the N selected* and *New signals from the N selected ▸* (derivative and integral at once, one new signal for each). In the change dialog **x is each signal in turn** - `x*8` or `sin(x)` changes every one of them; the signals are listed and any can be taken out.
- **Your own expression in x** in *Create signals → One signal* (`x*8`, `sin(x)`, `deriv(x)/9.81`): on one signal or on each of several, as a new signal or changing the signal itself.
- **Ranges with Shift, as many as you need**: hold Shift and click signals 1 and 3 - or press on 1 and drag to 3 - and 1 to 3 are selected; let go of Shift, hold it again on 7 and click 11, and 7 to 11 are added (1 to 3 stay). Dragging near the edge of the list scrolls it.
- **A new run with the same work - next to the old one**: right-click the file you worked on → *Add a run with the same work…* and choose the new file (the newest one with the same name pattern is suggested). It gets the same changes (ƒ), the same new signals (signals made from signals too) and the same place in the plots - on the same plots to compare, or in a copy of each tab - and the first run stays. Again for a third and a fourth run. (*Replace the input files* still swaps files instead.)
- **Link plots and Link operations, each on its own**: two buttons at the top of the file list. *Link plots* (the former *Link files*): adding or removing a signal does it in every file - now for signals made from it too. *Link operations*: a change on a signal, or a new signal made from it, is made on the same signal of every file. Both are kept in the session.
- **Selecting a whole group**: while signals are selected each group has a checkbox (all / some / none of its signals); Ctrl+click on a group, or *Select these N* on its right-click, does the same.

### Changed
- **Starting a new selection takes one click**: after an action on the selected signals (change, plot, new signals) they stay selected for the next action, and the next Ctrl / Shift + click starts a new selection instead of adding to it. *Clear selection* is a button with its name, and Esc clears it (in the file list and its search box).

### Fixed
- While searching, a file or a group of the results could not be closed - a click on it did nothing until the search was cleared. It now closes and opens as without a search, and *Collapse all* / *Expand all* do all of them.
- *Change this signal…* on the right-click of a signal that was part of a selection changed only that signal (*Apply to 1 variables*); it now offers the change for all the selected signals.
- A second Shift+click range in the file list started from where the first one started (1 to 11 instead of 1 to 3 and 7 to 11), and Shift + drag dragged the signal toward a plot instead of selecting.
- In the legend, *New signals from these…* opened *Create signals* without the selected signals; they are now chosen there.

## 1.11.0 – 2026-10-21

Highlights: **easier to trust, report and contribute to** - every change is now tested on GitHub
(Python 3.9 and 3.12, the UI and a short run in a browser), *Help → Report a problem…* takes you
from an error to a filled-in report in two clicks, and `compare` can allow a few samples outside a
tolerance so one spike does not fail a matching run. Nothing changes in results you already have:
without the new option every sample must still be inside.

### Added
- **Every change is checked on GitHub**: the tests, the type checks, the numerical validation and a short run of the app in a browser on every push and pull request (the *CI* badge on the README).
- **`signalviewer-cli compare`: a few samples may be outside** - `"outside_pct": 0.5` in the tolerances (per signal or for all) or `--allow-outside 0.5` passes a signal when at most 0.5 % of its samples are outside the tolerance, so a spike at a step does not fail a run that otherwise matches. Without it every sample must be inside, as before.
- **Help → Report a problem…** copies the error details and opens the bug report form on GitHub in your browser: paste and send. Nothing is sent by the app; without internet it says the address to open on another computer.
- **Ways in for others:** a guide to contributing (`CONTRIBUTING.md`), forms for bug reports and ideas that ask what helps to fix it, a private way to report a security problem (`SECURITY.md`), and *Cite this repository* on GitHub (`CITATION.cff`).

### Fixed
- `signalviewer-cli compare` wrote "0.0 % of samples outside" for a signal that failed on a few samples; the share is now written exactly (*0.089 %*).
- `signalviewer.load()` in a script or a notebook printed a progress line (*[OK] Loaded …*) into your own output; it now goes to stderr, as on the command line.
- The PyPI page's *Documentation* link opens the documentation site.
- The README says what `pip install signalviewer` gives (the app in your browser; `[desktop]` for its own window) and what to do when Windows or macOS stops the first start of the unsigned packages (a new section in *Install*).

## 1.10.0 – 2026-10-21

Highlights: **numbers you can trust** - every computation checked against a reference
(`signalviewer-cli validate`, the new *Validation* page) and the readers checked against logs from
real vehicles; that work found and fixed wrong frequencies in spectra of logs with gaps, filters
cutting at −6 dB, time statistics of uneven sampling and samples moved by seconds in slow telemetry.
And **a simulation against its flight, start to finish**: a new example, a walkthrough, and
`compare --align` for CI. A new documentation site.

**Results that change from 1.9.0** (the old ones were wrong - see *Fixed*): FFT / Welch of signals
with gaps or lost samples; low- and high-pass filters (the cut-off is now the −3 dB point, as in a
derived signal or `lowpass(...)` in a formula, recomputed when a session opens); mean, RMS and std
of unevenly sampled signals (evenly sampled: the same numbers); the time of telemetry (.tlog)
samples when the radio delay varied; signals matched across files by name without the unit in
Compare and on the command line (more rows than before).

### Added
- **A simulation against its flight, start to finish** - a new example (welcome screen and `examples/sim_vs_flight/`): the same attitude test flown in a model (.mat, from 0 s) and on the vehicle (ArduPilot .bin, from boot), and a documentation page that walks through it - align in time, look closer, rank every signal, and the same check as pass / fail in CI. Made for this: `signalviewer-cli compare --align auto` (or `--align SECONDS`, `--align-on NAME`) lines the runs up first, and `{"as": "name"}` in the tolerances pairs signals named differently.
- **A new documentation site**: a front page that says what the app is for, with the download, the four things people do with it and why the numbers can be trusted; search; light and dark (following your system); the pages grouped into *Get started*, *Features*, *Quality* and *Development*; the Hebrew guide right to left.
- ***What works*, readable**: the one big table (cells a paragraph long, bold everywhere) is now a page with a section per area - opening files, file formats, plots, reading values, math and analysis, comparing runs, flight logs, map and 3D, reports, the command line - each with a picture, a list per feature and a jump list on top. Nothing was dropped: every item of the table is there, word for word.
- **Tested on logs from real vehicles**: public ArduPilot (.bin, .tlog) and PX4 (.ulg) logs, read by Signal Viewer and by their projects' own readers (pymavlink, pyulog) and compared field by field; and a way to run the same checks on your own logs (see *Development*). This found the .tlog timing fault below.
- **Validation: every computation checked against a reference** - FFT and Welch, low- and high-pass filters, derivative and integral, statistics, decimation, Compare (RMS difference, correlation, angles, time alignment) and coordinate frames (WGS84, body to NED): 23 cases, each against a closed-form result or a definition, never against the app itself. They run with the tests on every change; `signalviewer-cli validate` runs them on your own machine and installation (exit code, `--json`, `--junit` for a qualification record); the documentation's new *Validation* page lists them with the expected and measured values and the conventions (FFT amplitude, Welch units, filter cut-off, std). On 1.9.0 four of them fail - the three fixes below.

### Fixed
- **A simulation and its flight log would not compare or align by themselves**: Compare, *Align* and `signalviewer-cli compare` paired signals only by their exact name, and a simulation's `ATT.Roll` is the log's `ATT.Roll [deg]`. Names now match with or without their unit (when that is one signal in each file).
- **Align by signal could lock onto nothing**: where the two signals barely move (a command that is 0 before and after a test), a near-empty overlap could score higher than the real match - aligning the example above landed 70 s off. Overlaps where a side does not move are no longer counted.
- **Spectra of logs with gaps showed the wrong frequencies.** The FFT and Welch spectra took the samples to be evenly spaced at the record's *mean* interval, so one logger pause moved every frequency: a 37 Hz vibration in a 20 s record with a 2 s pause was shown at 33.3 Hz (dropped packets and NaN samples did the same). Now a signal with a gap, NaN samples or repeated time stamps is put on an even grid of its *median* interval, in time, before the spectrum - the spectrogram, which already resampled, uses the same grid. The frequencies are right; amplitudes are lower by about the share of time the gaps cover, and the plot says so: *⚠ 1 gap(s), 2 s bridged* (hover for the details). Evenly sampled signals and small timestamp jitter are used as before, unchanged.
- **Low-pass and high-pass filters cut at the frequency you enter.** The filters run forward and backward (no delay), which squares their response: a 4th-order Butterworth designed at the cut-off was at -6 dB there, not -3 dB - a "10 Hz" low-pass halved a 10 Hz signal. The filter is now designed for the two passes, so the filtered signal is at -3 dB (half power) at the cut-off, in *Create signals*, *Change this signal* and formulas (`lowpass(Roll, 5)`). Derived signals with a filter are recomputed with it when a session is opened, so their values change slightly near the cut-off. To reproduce a result in MATLAB or SciPy: `filtfilt(butter(4, fd/(fs/2)), x)` with `fd` ≈ 1.12 × the cut-off for a low-pass, 0.90 × for a high-pass (exactly: `svcore.ops.zero_phase_design_cutoff`).
- **Telemetry logs (.tlog): samples moved by seconds when the radio was slow.** Messages that carry the autopilot's clock are placed on it, but the reader told the autopilot's boots apart by assuming the radio delay varies by well under a second. A real log (ArduPilot's own vtol.tlog, delays from 0 to 4 s) became five "boots", and about one sample in ten was moved by 1 to 3 s and ended up out of order. A boot is now a stretch in which the autopilot's clock runs on (a reboot restarts it), with one offset for the whole boot: every sample keeps its exact place and order, also live. Checked against pymavlink on two real logs, one of them with five reboots.
- `python -m signalviewer.cli …` did nothing and exited 0 without a word; it now runs the command line like `signalviewer-cli`.
- **Mean, RMS and standard deviation of unevenly sampled signals counted samples, not time.** A simulation with a variable-step solver (1000 small steps in the first second, then 99 one-second steps) had a mean of 9.1 where the signal was 10 for 1 s and 0 for 99 s; now it is 0.1. When the samples are not evenly spaced each one counts for the time it stands for (half the interval to each neighbour) - in the Inspector (marked ⏱, hover for why), *only while* a state holds, Compare and the reports. A dropout (a step five times longer than the steps around it) is time with no data: it is not given to the two samples beside it. Evenly sampled signals, and small timestamp jitter, give exactly the numbers they gave before.

## 1.9.0 – 2026-10-20

Highlights: **into the test process** - `signalviewer-cli check` (limits as pass / fail, per flight mode) and `compare` (against a golden run) with exit codes and JUnit XML for CI; **any recording** - CAN logs with a .dbc, raw binary packets from a layout (ICD), and your own formats as a short Python reader; **a simpler top bar** - session, Clear ▾ (what to clear), settings and day / night as buttons; **never old numbers** after the data changed; a documentation site, and `pip install signalviewer-lite` next to the full package.

### Added
- **One Clear button with a choice of what to clear** (the top bar, also Ctrl+K; the eraser above the plots still empties this tab): this tab's plots, the other tabs, all tabs, or all the work on the data - tabs, notes, derived signals and edits - while the files stay open; each one is undone with one click. *Everything* (also closing the files) is still there, and still asks first.
- **CAN bus logs with a .dbc:** candump logs (`.log`), Vector ASC (`.asc`) and CAN frame tables (`.csv` with time, id and data columns) open as signals named *Engine.RPM [rpm]* - each message at its own rate - decoded with every `.dbc` next to the log or in your readers folder: Intel and Motorola byte order, signed, scale and offset, value names, float signals, multiplexed signals, 29-bit ids, CAN FD payloads. Frames whose id is in no .dbc are counted in the load report; without a .dbc the message says where to put one. Our own reader (MIT): nothing LGPL is installed.
- **Raw binary recordings from a layout (ICD):** a `<name>.icd.json` in the readers folder describes the packets - sync word, packet id and length in the header, and for each field its offset, type (u8 … f64), byte order, scale and offset, unit, bit field or value names - and Signal Viewer opens such recordings as signals named *NAV.alt [m]*, each packet type at its own rate. Time from a packet's field or from the header. Noise on the line, unknown packet ids and a cut-off end are skipped to the next sync and counted in the load report. A wrong layout says which packet and field. `signalviewer-cli readers --example-icd run.tlm` writes an example layout and a recording to try it on. (YAML layouts too when PyYAML is installed.)
- **Your own file formats:** a Python file in `~/.signalviewer/readers` with a function marked `@reader(extensions=[".kv"])` that returns the time and the signals makes Signal Viewer open those files - in the file dialog, by drag & drop, in Python (`sv.load`) and on the command line - like any built-in type: plots, cursors, compare, reports, checks. Text values (a mode as words) come with their names; each signal may have its own time. `signalviewer-cli readers --example` writes a reader to start from; saving a reader is enough, no restart. A reader that fails says the line in your file.
- **Pass / fail from the command line, for test benches and CI:** `signalviewer-cli check runs/*.csv --checks checks.json --junit results.xml` checks every file against limits - a whole run, a time window, or only while a state holds (*Speed below 76 km/h while DriveMode = CRUISE*, every stretch or the 2nd one) - and prints one line per check with where it first went outside and how far. `--template "My limits"` uses the limits you already set on signals in the app and saved in a template. Exit code 0 = all passed, 1 = a check failed, 2 = a check could not be made (a missing file or signal is never a silent pass); `--junit` writes results that CI systems show as test results. Example: `examples/checks.json` on the three car runs.
- **A run against a golden run, from the command line:** `signalviewer-cli compare golden.csv new/*.csv --tol-pct 2` - every signal both runs have, with the Compare panel's numbers (RMS and largest difference, correlation; headings wrap at 360°), the most different first. With a tolerance - one for all (`--tol-abs`, `--tol-pct`) or per signal in a `--tolerances` file, where a signal can also be skipped - a signal outside it fails the step (exit code 1); `--junit` for CI. Without one it only lists the differences.

### Changed
- **No File menu: its few entries are buttons in the top bar again** - open and save session, **Clear ▾**, settings, and a **day / night** button (one click instead of Settings). Opening files stays in the file list (Ctrl+O), recent files Ctrl+P.
- **A documentation site** (GitHub Pages, built from `docs/`): the user guide in English and Hebrew, every feature, the command line and file formats, install and build, map and 3D, performance and known limitations. The README is now a short front page that links to it.
- **A light install next to the full one:** `pip install signalviewer` still installs everything; `pip install signalviewer-lite` (about 350 MB instead of 760) is the core - CSV, MATLAB v5, ArduPilot .bin, CAN, binary layouts, every plot and analysis, HTML reports - with Parquet, HDF5 / MATLAB v7.3, MAVLink .tlog and live MAVLink, PX4 .ulg, ROS 2 .mcap, PDF / Word reports and the desktop window as extras (`signalviewer-lite[all]` for everything). A file or a report that needs a missing part says what to install, instead of failing or calling the file damaged. The installer and the portable packages have everything.
- **Python and the command line take signal names the way people write them:** `rec.signal("ATT.Roll")` finds *ATT.Roll [deg]* - the unit may be left out and the case does not matter, as long as the name means one signal (two signals with the same name and different units ask for the full name, never a guess). A name that is not there says which names are closest (*Did you mean 'ATT.Roll [deg]'?*). The same in `signalviewer-cli export --signals`.
- **`signalviewer.show(...)`:** with `pip install signalviewer`, sending data from a notebook to the open app is `import signalviewer as sv; sv.show(t, {"altitude": alt})` - no file to copy (the one-file client from *Save the Python client…* still works).

### Fixed
- **Never old numbers after the data changed:** a derived signal recreated under the same name (another cut-off, a re-opened session) showed the old spectrum; signals made with a Python operation kept their values after the operation's file was edited and *Reload* pressed; a plot or the small picture in the file list could stay as it was when a file was reloaded with the same number of samples; a large CSV copied over with the same size and time stamp was read from the cache; in live mode a value fixed early in a file (re-saved with the same size) was not read. Every one of these now reads the new data.
- A MATLAB v7.3 file opened without the `hdf5` extra said "not a valid MATLAB file"; it now says which extra to install.
- **The PyPI page shows the pictures:** the README's screenshots, clips and links pointed into the repository and were broken on pypi.org; the package's copy now points at the release on GitHub. The page also links the changelog, the issues and the releases. The README badge says Python 3.9+, as the package requires.

## 1.8.0 – 2026-10-20

Highlights: **easier to get and to start** - a Windows installer and a .zip on every release, *Open with* from Explorer (into the window that is already open), `pip install signalviewer`, and a user guide in English and Hebrew (F1); **a cleaner screen** - File and Help menus, one plot-type button and the legend beside it (more room for the curves), a right-click menu in every plot, Settings that are kept between starts; **new**: notes over a time range and how far apart two signals are per flight-mode stretch; **fixes** that matter for measuring: statistics that could show another signal's numbers, plots in a column that did not line up, trackpad zoom.

### Added
- **How far apart are two signals - simulation and flight, model and test:** *Create signals → Two signals* (A − B) shows the RMS, mean and largest difference over the time both have, and the same for each stretch of a state such as the flight mode; the stretch where they part ways is marked, a click shows it in the plots, a click on the largest difference puts the cursor there.
- **Notes over a time range:** with two cursors on, *N* (or *Note here…* on a right-click) writes a note that covers the time between them - shaded on every time plot, listed as "8 – 22 s" in the Inspector and in the report (HTML, PDF, Word).
- **Settings** (the gear in the top bar, *File → Settings…*, Ctrl+,): theme, text size, and how the timeline writes time. Kept on this computer between starts; opening a session (a colleague's, an old one) no longer changes your theme or text size.
- **`pip install signalviewer`:** the app as a Python package - `signalviewer` starts it, `signalviewer-cli` is the command line, `import signalviewer` reads recordings in scripts and notebooks. Built and checked (installed in a fresh environment and started) on every build; published to PyPI with the releases.
- **A user guide**, in English and Hebrew: twelve short sections from the first start to flight logs and live data. In the app: *Help → User guide* (F1); on GitHub: `docs/GUIDE.md`, `docs/GUIDE.he.md`.
- **Open files from outside:** *Open with* in Windows Explorer (offered by the installer for .bin, .tlog, .ulg, .mcap, .mat, .csv, .parquet and .h5 files; a saved session, .svsession, opens with a double-click) and `SignalViewer file.bin` on the command line. When Signal Viewer is already running the files open **in that window**, which comes to the front – several files chosen together open in one app, not one app each. `--new-window` starts a separate app. Your default programs for those file types are not changed.

### Changed
- **One way to change a signal itself, with one name:** *Change this signal…* (right-click a signal; it is now after Add / New plot) and *Create signals → Change this signal* are the same change (marked ƒ) and are called the same. A file's menu no longer has *Reload from disk* - the ↻ next to the file reloads it, F5 or the panel's ↻ reloads every file.
- **File and Help menus in the top bar.** *File*: open files, recent and favourites, refresh all files, open / save session, clear everything, each with its shortcut (they were three unlabeled icons). *Help*: keyboard shortcuts, the examples, copy error details, about (help was only a small "?" in the status bar).
- **The plot header is one line:** the plot's type is one button with its name (*Time ▾*) instead of nine buttons on every plot, and the legend sits next to it when there is room. In a small window each plot has about half again as much height for the curves.
- **Right-click in a plot** opens its menu: cursor here, second cursor here, note here, previous zoom, show everything, and the plot's options (export, images, axis limits, clear).
- **Downloads:** every release now has the **Windows installer** (`SignalViewer-Setup-X.Y.Z.exe`, for the current user, no administrator rights) and the Windows portable package also as a **.zip** (Windows 10 opens it without 7-Zip), next to the .7z packages, with a short "which file?" note on the release page. The installer is installed and started by the build before it is published.

### Fixed
- **A damaged autosave is kept:** when the last work cannot be read (the computer went off while it was being saved), the app starts empty as before, but now keeps the file as `autosave.damaged.json` and says where - the next autosave no longer overwrites the only copy.
- **Sending data from Python behind a company proxy:** the Python client no longer sends its data to the proxy (the app is on the same computer).
- The Inspector shows a value with as many digits as the legend chip.
- **Choices were forgotten at every start:** the panels' widths, the Inspector open or closed, the file dialog's sort and last folders, the MAVLink address. The app starts on a new port each time and the browser keeps such things per address; they are kept in the app folder now (what the browser still had is taken over once).
- **The timeline wrote time differently from everything else** (2:03.0 where the axes, the cursor and the Inspector said 123.4). It writes seconds as recorded now; the clock from the start is a choice in Settings.
- **Trackpads zoomed far too fast:** every wheel event zoomed by 25 %, and a trackpad sends dozens per gesture. The zoom now follows the size of the scroll (a mouse notch is still about 25 %), one gesture is one step back with Backspace, and a sideways swipe moves along the time axis instead of zooming out. The same in the spectrogram, X-Y, XYZ and map plots.
- **The keyboard-shortcuts list described the mouse wheel wrongly:** Shift + wheel zooms the values, Ctrl + wheel both, Alt + wheel the time; double-click shows everything (time and values).
- Hebrew: the theme button is called "ערכת נושא"; the Inspector button has a translated name.
- **The plot menu (⋯) was cut off in short plots** (several plots in a small window): *Axis limits* and *Clear plot* could not be reached. Menus are now drawn above everything.
- **Plots in a column line up.** With linked time, a plot whose value axis was wider (a unit label, larger numbers, text values) started further right, so the same moment was at a different place in each plot. The plots of a column now share one axis width; a spectrogram spans its signal's whole time like the signal's own plot (it covered only the part where its window fits).
- **An Envelope plot zooms with the tab's time plots** (drag, double-click, Backspace and R as in a time plot); before, its zoom was its own.
- **Statistics could show another signal's numbers.** With *only while* a state has a value, two signals of one file could show the same min / max / mean (one signal's numbers under the other's name); a report with scaled signals and a file reloaded with the same length could do the same. The statistics are now always computed from the signal they are shown for.

## 1.7.0 – 2026-10-19

Highlights: **every file has a colour and a short tag** (A, B, C…) - signals of the same name from
several files are told apart at a glance; **places in the file dialog** (favourite and recent
folders) and **Ctrl+P** quick open; a **second value axis** for signals in other units; examples
and template chips open **ready to look at**; telemetry exports where **each value has its own
time column** are read as such; **live mode** follows a MATLAB file that is saved again and again.

### Added
- **Places in the file dialog** (owner's request): a side column with the folders of the open files, **favourite folders** (pin the folder shown with ★ next to the path; × to unpin; drag to reorder; kept between sessions), **recent folders**, and this computer's home, Desktop, Documents, Downloads and drives. One click goes back to a folder you work in.
- **Ctrl+P – quick open:** type part of a name to open a recent file, or a favourite / recent folder in the file dialog.
- A folder with nothing to open says so, and how many files of other types it holds.
- **Every file has a colour and a short tag** (A, B, C…) (owner's request): with several files open the legend shows the tag in the file's colour instead of a long, cut-off file name, and so do the cursor values, the statistics and the signal pickers. The same signal from two files in one plot is coloured by file automatically; *Colour by file* in the plot's ⋯ menu does it for every signal. Click the tag in the file list to change the colour; *File options ▸ Short tag…* to rename it. Compare runs uses the same colours (unchecking a run no longer recolours the others). Saved in sessions.
- **A second value axis:** a signal in other units (speed and battery voltage) can go on the **right axis** with its own scale and unit - right-click its chip ▸ *To the right axis*; when you add a signal in other units than the plot's, a message offers it. Reports and saved images draw both axes.

- **Examples open ready to look at:** a welcome-screen example opens with its view already applied (the car runs and the two flights compared, the drone flight and the ArduPilot log in their views); Undo goes back to an empty plot.
- **Template chips open in one click** when it is clear which file goes where (right-click a chip for the library with its choices); with a choice to make, the library opens as before.
- **Columns with a time column of their own** (a user's request): in telemetry exports where each value has its own time column - told by the name (*Speed* + *Speed_time*, *ATTITUDE.roll* + *ATTITUDE.time_boot_ms*, or alternating *time, Speed, time, RPM*) - each value is drawn against its own time; no more X-Y plots of value against time. Works for CSV / text and MATLAB files, and for a *.tlog* that is a text table; it can be turned off in *Import options*.

### Changed
- Small windows: the file panel's header fits with several files (the link toggle is an icon); short plots show more value labels.
- In Hebrew, the built-in templates and the tabs they make are named in Hebrew.
- Clearer controls: the file list's signal menu offers **Add to / Remove from the active plot** (and *Scale, offset or function…* instead of *Change the variable…*); the zoom button always says *Zoom: X* (it was a second bare "X" next to *Link X*); *Clear everything* asks with a red *Clear everything* button; Compare runs shows one number per signal (the match %); Create signals: *This signal / Each of several*; *Templates…* left the tab menus (top bar, file panel and Ctrl+K have it).
- After a suggested view is opened, the start card keeps the flight log's findings (each a click from its moment) instead of closing.

### Fixed
- **Live mode with a MATLAB (or ULog / MCAP / HDF5 / Parquet) file that a program saves again and again:** it was shown only once the saving stopped (and live mode could stop itself as "idle" meanwhile); now it is read at least every 2 seconds while it changes. A slow read of a big file is no longer overtaken by the next poll.
- A click on **Create signal ▸** sometimes opened and closed its submenu at once.
- File dialog: **Tab** in the path box completes only what you typed; on a path left as it is, Tab moves to the next control (a keyboard user could not leave the path box).

## 1.6.1 – 2026-10-19

Highlights: a polish release after a review of every button. **Many tabs** are all reachable again
(an *All tabs* list, Ctrl+PageUp / PageDown); **Compare open files** gives every file its own
colour; **Compare runs** handles yaw / heading across north; the file dialog gets **Shift+click
ranges**, **Ctrl+A** and a last folder per use; dialogs and menus close with **Esc**.

### Fixed
- File dialog: a file clicked while the same folder was still being listed (or listed again) stays picked; *Open* no longer stays disabled.
- File dialog: **Shift+click selects a range** and **Ctrl+A** every file shown; saving a session, report or image no longer changes the folder *Open files* starts in, and a first save starts where your data is.
- Opening **several files at once** suggests *Compare open files* for all of them (it suggested a view for the first file only, or nothing), and the reading notes come as one message instead of one per file ("text read as states: DriveMode").
- Opening a file that is **already open** reads it again from the disk instead of adding a second copy without a word; *Open another copy* is offered in the message.
- **Dialogs take the keyboard:** Esc closes the file dialog (and Templates, confirmations) right after it opens, typing filters the list at once, and Tab stays inside the dialog. The layout and zoom pop-ups close with Esc.
- The plot's **⋯ menu** closes with Esc or a click anywhere else (it stayed open until the mouse passed over it).
- **Compare runs** treats yaw / heading / course as angles: 359° and 1° are 2° apart (the yaw of the two example flights showed an RMS of 75.8° instead of 21.8°, and came first as "least similar").
- First run: the template library no longer says *The templates folder is not available*.
- **Many tabs:** every tab can be reached again - an *All tabs* list next to +, the active tab is always scrolled into view, the mouse wheel scrolls the tabs, **Ctrl+PageUp / Ctrl+PageDown** go to the previous / next tab, and the command palette (Ctrl+K) has *Go to tab*. Many tabs no longer squeeze the search box.
- **Compare open files** (and Quick look) drew every signal in the same colour; now each file has its own colour, the same in every plot.

### Inside
- Running the tests no longer fills the developer's own recent files, autosave and uploads.

## 1.6.0 – 2026-10-18

Highlights: **two new examples** on the welcome screen - the same mission flown twice, and an
ArduPilot flight log with something to find - a single **Create signal ▸** in the signal menus, and
fixes for 1.5.0: the examples missing from the Windows package, the version shown in Help, the
flight date in Fleet and an Undo that could throw work away.

### New
- Example: **the same mission flown twice** - a calm flight and the same waypoints in a cross-wind
  (drift off the track, nose into the wind, gusts, more battery drain), for the map with two tracks
  and Compare runs.
- Example: **an ArduPilot flight log** (.bin) - a 4-minute quad-copter flight with every mode from
  STABILIZE to LAND, a mission, and one problem to find: the health check shows a vibration burst
  with clipping, the smart start offers "ArduPilot · Full review".
- Signal menus (file list and plot legend): one **Create signal ▸** with Derivative, Integral and
  *Other operations…*, which opens Create signals with that signal already chosen.
- The welcome screen names all the formats it opens (it still said "CSV or MAT").

### Fixed
- **Examples on the welcome screen are back** in the Windows portable package (the package left the
  example files out, so the "Try an example" line was hidden). An example is offered only when all
  its files are there.
- Help and *Copy error details* show the right version (1.5.0 showed "1.4.0").
- Fleet: flights from current ArduPilot firmware are dated by the GPS time in the log again (they
  got the file's date, wrong once the log had been copied). Folders already in Fleet: *Update* them.
- *Delete all derived signals*: its Undo now disappears with your next change instead of staying -
  clicking it later used to throw away what you had done since.

### Inside
- The app's state code is split by area (no change in behaviour); the backend's type check has no
  exceptions left.

## 1.5.0 – 2026-10-18

Highlights: **video synchronised with the data**, **your own Python operations** and **sending data
from Python**, the **Fleet** view over all your flight logs, and **ROS 2 (.mcap), HDF5 and Parquet**
files. (The 1.5.0 packages show "1.4.0" in Help - the version files were not updated for the tag.)

- **Video with the data**: a plot can now show a video of the test (plot mode *Video*: mp4, webm,
  mov…). It follows the cursor and the timeline (play plays it too), and playing or seeking in the
  video moves the cursor. *Line up…* lets the video and the cursor be put on the same moment
  (take-off, a step) separately, *Lock here* keeps them together from then on; the offset is saved
  with the session and can be typed.
- **Your own Python operations** (*Create signals > Python*): every function marked `@operation`
  in a `.py` file in your operations folder is listed, with its description and parameters, and
  makes a signal like any other (preview, live updates, sessions). *Make an example* writes a file
  with three to start from. The code runs in a process of its own: an error names the line in your
  file, an endless loop is stopped, a crash does not take the app down. Only your folder runs - a
  session or template keeps just the operation's name.
- **Send data from Python** (Jupyter, a simulation, a script): `show(t, {"altitude": alt})` with the
  one-file client (*Create signals > Python > Save the Python client…*; numpy only) puts the data
  in the open app - a new name lands in the active plot, sending the same name again updates it in
  place (plots and signals made from it follow). A pandas DataFrame works too (index = time). Only
  programs that can read your `~/.signalviewer/push.json` can send - it holds a token made fresh
  at every start.

- **Fleet** (the new rail button): add folders of flight logs (.bin / .tlog / .ulg, sub-folders
  too) and search every flight at once - by a finding (errors, warnings, vibration, GPS…), by a
  number ("vibration above 30"), by name / vehicle / firmware - and see a number's **trend** over
  the flights' dates (the limit drawn, flights over it in red, click one to open it). *Open here*
  opens a flight at its finding. *Update* reads only new and changed logs. Kept on this computer
  (`~/.signalviewer/fleet.sqlite`).
- **ROS 2 recordings (.mcap)** open directly - no ROS installation needed: every numeric field of
  every topic, each topic on its own time; images and point clouds are left out (listed), a
  recording cut off by a crash keeps everything before the cut. Foxglove JSON channels too.
- **Parquet files (.parquet)**: numeric, true / false and text columns, with the pandas index or a
  time column as the time.
- **HDF5 files (.h5 / .hdf5)**: every numeric dataset, matrix column and table field, with each
  group's own time.
- A file saved with the wrong extension that is really an MCAP or HDF5 file is named as such.

## 1.4.0 – 2026-10-18

Highlights: **real Butterworth filters** (the old Low-pass / High-pass were a moving average and
could silently show the raw signal - filtered signals in saved sessions now get correct, slightly
different values), **damaged files open** with what is still readable, **Help > Copy error
details** for bug reports, and an explicit **MIT licence**.

- Licence: Signal Viewer is now explicitly MIT licensed (`LICENSE`); the installer shows it and the
  README lists the licences of the bundled parts.
- Damaged files: a CSV with a few bad bytes (a flaky SD card, a bad copy) or a block of zeros (a
  file cut by a power loss) no longer fails as a whole - the damaged lines are skipped and the
  rest opens, with a note. A MATLAB .mat that ends in the middle (MATLAB stopped while saving)
  opens with every variable that was complete before the cut. Every format is now tested
  against hundreds of damaged copies of itself.
- Filters: **Low-pass / High-pass are now real Butterworth filters** (4th order, run forward and
  backward so nothing is delayed), in Create signals and in formulas (`lowpass(v0, 5)`). Before,
  they were a moving average - and when a filter could not be applied (a cut-off above half the
  sample rate, a time that does not increase) the raw signal was shown under the filter's name.
  Now the reason is shown instead. Filtered signals in saved sessions open as before but with the
  correct (slightly different) values.
- Help > **Copy error details**: the version, the system and the end of the app's own log, to paste
  into a bug report. Errors are now kept in `~/.signalviewer/logs` (nothing is sent anywhere), and
  an unexpected server error shows a readable message instead of "Internal Server Error".
- Running from the source folder: after `git checkout`, `pull` or `clone`, `run.py` could show an
  OLD build of the interface (it judged by file times, which git resets); it now asks git whether
  the interface changed since its last build, and builds it when needed.
- A damaged settings file (after a crash) or a template file that holds no templates is now
  handled with a clear message instead of an error.

## 1.3.0 – 2026-10-17

Highlights: **live MAVLink** (UDP / TCP / serial, recorded as you go), **the same segment
across runs** (e.g. the 2nd AUTO of every flight), **batch reports** from the command line,
**coordinate frames** (NED / ENU / body / ECEF / LLA) and a plain **3D plot**, a **smart start**
for the first file, a calmer plot toolbar, and a file list with units, rates and a small picture
of every signal. Note: pan is now **Alt + drag** (Shift + drag zooms the values).

- Coordinate frames: Create signals > Frames converts between NED, ENU, body, ECEF and LLA, with
  separate maths for a vector (velocity, acceleration… - rotated only; body needs the attitude,
  ECEF the vehicle's lat / lon) and a position (also moves the origin; NED / ENU are metres from
  a reference point - the first sample or one you enter). Creates three signals, one per axis,
  that update with their files and are kept in sessions.
- XYZ plot: any three signals as a 3D plot (a trajectory in metres, three sensor axes…) - not
  tied to the map. Rotate, move and zoom with the mouse; equal scale and "Z down" for NED.
  "Place on map" puts a track in NED / ENU metres on a map or 3D plot from an origin (the GPS's
  first fix, or typed in). Reports draw it in 3D.
- File list: every signal shows its unit apart from the name (it is no longer cut off at the
  end of a long name), its sample rate (in a wider panel, and in the tooltip with the number of
  samples) and a small picture of the whole signal - spikes included. Only the rows on screen
  fetch pictures; scrolling a file with hundreds of signals stays smooth.
- Calmer plot toolbar: ONE layout button (it shows the current layout; its popover has the common
  layouts and any rows × columns) instead of seven icons, and the zoom mode in a small menu.
  For one drag, Shift zooms the values and Ctrl a box, whatever the zoom mode (the wheel uses
  the same keys). **Pan is now Alt + drag** (or the middle button); Shift + drag zooms the values.
- Split a plot by dragging a signal (or a legend chip) to its right or bottom edge: a new plot
  opens there, the grid grows when it is full.
- Fixed: middle click on a tab did not close it on Windows (the browser's autoscroll took the click).
- The file list's selection is clearer: checkboxes appear only once signals are selected (not
  just for searching), and the bar says "N signals selected" with "Plot them" (one undo step),
  "Change them…" and "New signals from them…" and how to add or remove (Ctrl / Shift + click).
- FFT: motor orders - pick an RPM / ESC / motor-speed signal in an FFT plot and the spectrum is
  marked at 1×, 2× and 3× its mean rotation rate over the same window (between the cursors, or
  the whole signal), plus the blade-pass frequency for 2–5 blades. Saved with the plot.
- Frames: the conversion is suggested from the names - a GPS position to NED, a NED velocity into
  the body frame, an IMU acceleration into NED with the log's attitude (and its angle unit). The
  first suggestion is filled in when the tab opens; chips switch between them.
- Fixed: a flight log (.bin / .tlog) or .mat in a folder with remembered CSV import settings
  opened but showed "Unexpected error while reading the file".
- Fixed: opening a template right after choosing it could open it with no files (the files for
  its slots were still being worked out); "Open" now waits for them.
- Smart start: the first file opened into an empty workspace gets a small card with the template
  that fits it best ("Open it" - nothing is applied by itself) and, for a flight log, the three
  findings of the health check most worth a look, each with a jump to its time. The library and
  the card rank templates the same way.
- Batch reports: `python cli.py report --template "ArduPilot · Full review" --out reports/ logs/*.bin`
  makes one report per file (HTML, PDF or Word; `--lang he`), with the same template matching and
  drawing as the app. A file that cannot be read or has none of the template's signals is
  skipped and named. `python cli.py templates` lists the templates it can use (built-in and
  yours); `--template` also takes a template .json file.
- Compare runs over a segment: "Compare over: A segment" picks a state signal (flight mode, gear,
  any text column), a value and which occurrence (1st, 2nd… or last) - e.g. the 2nd AUTO of every
  flight. Each file is compared from the start of its own segment; the list shows where the
  segment is in each file (or that it is missing). Clicking a signal opens the files over that
  segment, aligned at 0, in a tab named after the segment; the comparison table names it too.
- Live MAVLink: Live ▸ MAVLink connects to a vehicle or simulator over UDP, TCP or a serial port
  and records the link to a .tlog (in ~/.signalviewer/recordings). The recording opens like any
  file and live mode follows it, so live and recorded data behave the same; Disconnect keeps it.
  Only listens by default; "Ask the vehicle to send data" acts as a minimal ground station
  when no other program asks for the data. A pill next to Live shows messages per second and
  turns red when the link goes quiet. Also in Ctrl+K.
- Frames: the three signals of a conversion are kept together as one group, e.g.
  `ned_Pos_lla` with `ned_Pos_lla.N` / `.E` / `.D` (the name you type replaces the default).
  The file list and Create signals show it nested; add all to the active plot or each to a new
  plot (right-click), remove the whole group at once. Older sessions open as before.
- Frames: Preview works - the three axes dashed in the active plot (with a key), or a plot per
  axis under the plots when their sizes differ (lat / lon vs alt); the preview plots are not
  saved and go away on Create or Clear. With a map, XY or XYZ plot active, the preview goes to
  the tab's first time plot (or plots of its own).
- Frames: choose where the three new signals go - the active plot, a new plot each, or none.
- 3D view on computers without WebGL (old or virtual machines, remote desktop; recent Chrome and
  Edge no longer emulate it): a simplified 3D view of the tracks instead of an error.
- `python run.py` from the source folder always shows the current UI: after a pull or patch it
  builds the UI once by itself (Node.js needed) into an ignored folder, without touching the
  tracked `frontend/dist`. `--build` / `--no-build` to force or skip.

## 1.2.0 – 2026-10-14

- Fixed: a web page open in your browser could, in principle, reach Signal Viewer's local server (DNS rebinding) and read or write files. The server now answers only requests addressed to localhost / 127.0.0.1.

## 1.1.0 – 2026-10-13

- File browser: type part of a path and pick from suggestions; Tab completes, ↑ ↓ choose,
  Enter opens. Clickable folder path (breadcrumbs). Type letters on the list to filter it.
- Folder listing no longer stalls on a disconnected network drive, and is faster on
  network folders. `~` works in typed paths.
- Envelope plot (Monte-Carlo, repeated tests): plot the same signal from many runs and switch
  the plot to Envelope - median, 5–95 % band and min–max; runs far from the rest are named.
  Reports (HTML, PDF, Word) show the envelope too.
- Limits: give a signal a lower and/or upper limit in the Inspector. The plot shows them as
  dashed lines; the Inspector says pass or fail, how often and how long the signal was outside,
  and lists each violation (click to zoom). Kept in sessions and templates; reports get a
  pass / fail column.
- Clearer panel names: "Create signals" (was Analysis) and "Compare runs" (was Compare).
- Spectrum plots: choose FFT or Welch PSD (averaged power spectral density - the usual view for
  vibration). Kept in sessions, templates and reports.
- Segments: show a mode signal (flight mode, gear, any text column) as states, and the
  Inspector lists its segments and the total time in each state. Click a segment to zoom to it
  and put the cursors on its edges - the statistics then cover that segment.
- Formulas: `deg`, `rad`, `wrap180`, `wrap360`, and roll / pitch / yaw from a quaternion
  (`q2roll(qw, qx, qy, qz)` …, in degrees).
- Command line and Python: `python cli.py info FILE`, `python cli.py export FILE --out x.mat`
  (or .csv; choose signals and a time window), and `import signalviewer as sv; sv.load(path)`
  for numpy / pandas. From MATLAB: `system('python cli.py export f.bin --out f.mat')`.
- Welcome screen: open a ready example in one click (a drone flight, or three car runs to compare).
- The Inspector starts closed and opens by itself when you select a signal or turn on the
  cursor. If you close it with its button, it stays closed until you open it again.
- "Clear all plots" has its own icon and offers Undo; it is also in the command palette (Ctrl+K).
  The live "Follow" choice is in one place: the plot bar while live mode runs.
- Fixed: an Undo button on an older message could undo a later, unrelated change.
- Fixed: a blank window on Linux systems whose locale is set to POSIX / C.

## 1.0.0 – first release

- Open CSV, MATLAB .mat (v5 / v7.3), ArduPilot .bin, MAVLink .tlog and PX4 .ulg files.
- Up to 9 linked plots per tab: Time, X-Y, FFT, Spectrogram, Map and 3D modes; two cursors,
  statistics, notes, zoom history and a timeline with playback.
- Compare runs: similarity list, automatic time alignment and a comparison table.
- Flight logs: flight modes, events, parameters and an automatic health check.
- Offline map and 3D terrain view with vehicle models, synchronised with the timeline.
- Formulas and analysis (filters, derivatives, integrals) that update with their sources.
- Templates and collections, sessions with autosave, live mode.
- Interactive HTML, PDF and Word reports.
- English and Hebrew (right to left), light and dark themes; runs fully offline.
