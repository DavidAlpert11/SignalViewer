# SWP-1 brief S: nothing useful behind *More* when there is room

**Goal and why.** The owner (2026-12-28, with a picture of *Columns and goal* of a new study: one empty row on an empty screen): "the screen is almost empty - so why are all the options hidden in a *More* button that has to be opened to see them?"
This overrides the older rule T2 (*lean screen, two presses away*) for these two screens: **what fits is in sight**; behind a menu only what is rare or destroys something.

**Done when - Columns and goal**
1. **A new study with no column** does not show an empty table. In its place *How do you want to begin?* with ways of equal weight, each usable at once:
   - *Paste or type the names*: a wide text box (placeholder `Kp, Ki, wind, miss_m`), Enter or *Add columns*; tabs, commas, semicolons, several lines; the same function as *Paste a header line*;
   - *From a results file*: choose a CSV / Excel your program wrote; its header becomes the columns (their kinds guessed as when a header is pasted; its rows are not joined);
   - *From a template or an example*: the existing list / dialog of set-ups;
   - below, small and clearly marked *Example*: how a finished table looks (angle - parameter - 20 to 80 step 5; mode - parameter - soft, hard; wind - scenario - 0, 5, 10; miss - result - at most 30, better smaller) with *Start from this example* (an ordinary edit, one Undo).
   Nothing says *No goal yet* before there is a result column. *Next: run it* is not the black button while there is nothing to run.
2. **The parts** (*Conditions on the inputs, Linked parameters, Design choices, More on the goal*, Monte Carlo and what else is in the menu) are a row of buttons under the table, each with one short line of what it is for in its tooltip and its state when it is used (*Conditions: 2*). A press opens the part right there, under
   the row, another press closes it. *More ▾* leaves this screen; what only few need (*All tools…*) is the last button of the row.
3. The table's own menu per row (⋯) stays.
**Done when - Run**
4. Above the runs, tabs in sight: *Next runs · The runs of round N · Rounds so far · Map* (those that exist), instead of lines in *More*. *Add a run* and *Each run alone* are small buttons beside the table's title.
5. *Advanced* is a button beside *Try one* with what is changed in it (as said today), and opens under the title. *More ▾* keeps only what is left: *Start over* and what is there only while a round runs.
**Both:** English and Hebrew, right to left, light and dark, 1280 / 1440 / 1920 wide and 760 high: the table is still seen without scrolling when there are 6 columns. One black button a screen. A control in one place only. Short plain words.
**Tests:** Vitest where there is logic; e2e for the empty start (each way, one in Hebrew), a part opened and closed, the tabs, *Advanced*. Tests that press *More* on these screens go the new way (`grep -rn "ec-more\|rm-more\|All tools" tests/e2e`); the *lean screen* test's numbers are changed to what is there, with the reason.
Help texts, the guide (`docs/GUIDE.md`, `docs/launcher*.md`) and `commandWords` that say *More ▸ ...* for these are corrected.

**Start reading:** `components/sweeps/ColumnsPage.tsx` (PageHead, PartCard), `PlanColumns.tsx`, `ColumnsPart*`/`planParts`, `StartScreen.tsx`, `sweeps/{more,pasteHeader,setups}.ts`, `RunMore.tsx`, `RunPanel.tsx`, `RunTable.tsx` (NextTabs), `RunSettings.tsx` (Advanced).
