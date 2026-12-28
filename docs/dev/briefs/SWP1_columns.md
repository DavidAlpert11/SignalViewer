# SWP-1 brief C: Columns and goal, folders, words

**Goal and why.** The owner (2026-12-28): a header could not be pasted from the screen, names could not be added after it, limits were behind *+ limit or goal*, a text could not be a parameter, no choice of
folder for a study or a template, the results folder not found, the program must start in its own folder.

**Done when**
1. **Words can be a parameter.** `soft, hard` typed for a parameter stays a parameter (searched, like numbers); the user makes it a design option when each word should be answered at its own best. Today the screen and
   `study_edit.set_values` / `set_role` / `add` turn it into an option by themselves (`wordsOnly`, `values_reader ... choice`): that stops, for a column of either kind already chosen. The page says in one short line what each means, where the
   kind is chosen. The backend already searches words (`next_sets.words_of`, `study_advice._values`). Old studies keep their roles.
2. **Pasting.** *Paste a header line* and *Copy the header* in sight above the table (not in *More*). A line with tabs, commas or semicolons pasted into the empty row is read as names (one column per name), unless
   its other cells are numbers - then a name and its values as now (`pasteColumns.parsePaste`). Several names (`a, b, c`) can be added at once at any time, also when there are columns.
3. **Limits in sight.** Each result's row has *at least [ ]*, *at most [ ]* and *better: - / smaller / larger* as fields in the row, no *+ limit or goal* press. The weight shows only when two results or more have a *better*.
4. **Said where they are typed:** the values field says it takes ranges (`20 to 80 step 5`, `1:0.5:10`, `10, 20, 40`, `soft, hard`).
5. **The names of the kinds** (both languages; the study file's roles do not change): *Parameter to tune* / *Scenario (must hold in all)* / *Design option (each at its own best)* / *Assumption* / *Result* / *Not used*. Long in the
   list, short (Parameter, Scenario, Design option ...) where there is no room. One table of names, used everywhere the kinds are named (the setup dialog, the help, the exports read back the old names too).
6. **Folders.** On the Run screen's *how it runs* part, in sight: beside the command *Starts in: the round's folder / the program's folder / choose…* (offered with the exe's own folder named; today only in Advanced); *Results go to:* the folder with a
   picker and *Open*. *Save as…* for a study (Sweeps' File menu, and beside the study's name), and for a template: a folder may be chosen, and where it was saved is said. The pickers are the app's own open dialog.
7. English and Hebrew, right to left, both themes. Tests: Vitest for the parsing and the roles, backend for `study_edit`, e2e for pasting a header, a limit typed in the row, words as a parameter, the program's folder, *Save as* (one of them in Hebrew). Existing
   tests that pressed what is now in sight are changed to the new way, not loosened.

**Start reading:** `frontend/src/components/sweeps/PlanColumns.tsx`, `sweeps/{setup,pasteColumns,columnRoles,columnWords}.ts`, `RunSettings.tsx`, `RunHow*`, `sweeps/fileMenu.ts`, `backend/svcore/{study_edit,values_reader,study_templates}.py`, `app/routes/sweeps_templates.py`.
