# oneapp: do Recordings, Sweeps and Report feel like one app?

**No.** They share a top bar, type and colours. They do not share a headline, a name for the thing you opened, a Save, an Undo or a way of saying "fine / not fine".
Three connections between areas are broken, and one makes the report say something false.
Closest to the approved sketch: **Sweeps step 1** (24 px/600 answer, 15 px reason, one black button, More). Copy that screen.

Pictures: `/tmp/claude-0/s/803361011348/scratchpad/lab/oneapp/`, light, 1440x900 unless said. Server stopped, repo untouched, no report file written. "Opinion" is marked.

## Worst findings

1. **BUG, wrong answer: opening recordings from a sweep makes an existing report false.**
   - Steps: open flight_A and flight_B > Report > *Make the automatic report*. It says "5 of 5 signals differ a lot" (14.png).
   - Then Sweeps example *a folder of recordings* > tick a row > *Open 1 in Recordings*. I did this twice.
   - The report, still titled "flight_B.csv, flight_A.csv", now says **"The files are the same in every compared signal"** (d4, 43.png). There is no notice.
   - Removing the two recordings brings the true text back (48.png). My guess: the part follows "whatever is open".
2. **Undo in Report removes plots you cannot see.** The first Undo takes back the automatic report. The second removes the Recordings comparison plots (`[[Compare 1]]` disappears from the text). There is no message. Redo restores both.
3. **"Open 1 in Recordings" seems to do nothing** (28, 31.png). The old plots stay, and I saw no toast 1.5 s and 3 s later. Only "3 files" at the bottom changes, and there is no link back to the sweep.
4. **Compare and Report disagree on the same two files.** Compare: "Different 3, Close 2" (06.png). Report: "5 with large ones".
5. **Checks contradicts itself.**
   - flight_A: grey "nothing judged yet", green "Nothing found", then green ticks on "RMS error 8 %" (07.png).
   - X8-A, Hebrew: "17 ממצאים" directly above a green "לא נמצא דבר" (h4.png).
6. **"Saved" is not saved.** After *Save as HTML* the toast says "Saved" and the title still says "Untitled ●" (18.png).
7. **Clicking the active *Report* tab throws you to Sweeps** (tested twice). Clicking the active *Recordings* tab stays put.
8. **Smaller bugs**
   - Sweeps Data says "every combination is shown" beside "No combination is shown: the filters leave none" (23.png).
   - The report preview prints literal asterisks: `*Write the conclusion here.*` (13.png).
   - A closed example's banner stays above another table (37.png).

**Good, leave it:** the workspace comes back after a reload, including the sweep ("Restored your last workspace"). "Plot removed · Undo". The *Clear everything* question. The file-open error, which says what to do (49.png).

## The table

| Thing | Recordings | Sweeps | Report | Choose |
|---|---|---|---|---|
| Biggest text | 13 px/600; the only 24-px-class slot is empty | Step 1: 24/600 + 15/400. Step 2: 13. Step 3: a 24 px "0" in a side card, the real answer in 13 | 14/600, the word "Report" | Answer 24/600, reason 15/400 |
| Panel headings | 13; sections 11, capitals | 11–13 | 14; sections 11, capitals | 13/600, no capitals (opinion) |
| Black buttons, besides the area switch | 0 with files open, 1 when empty | 3 when empty; 2 on steps 1 and 3, 3 on step 2 (one is the example banner's) | 2 when unwritten, then 1 | Exactly 1, top end corner |
| Save | File menu / Ctrl+S only | *Save ▾* in the step bar, and File | Black *Save as HTML*, which is an export | *Save ▾* in one place; Save = keep my work |
| Export | File, and right-click a plot | *Export ▾*, *Export the best ▾*, *Save ▾ > Export…*, File | *PDF, Word… ▾* | One *Export ▾* beside the black button |
| More | ⋯ (plot, toolbar) | *More ▾*, *Details ▾*, ⋯ in rows | Gear | *More ▾* for the screen, ⋯ for one item |
| Close | *Remove* on a file, × on a tab; not in File | × on the table's name | none | × on the name; the word "Close" |
| Undo | The workspace | Its own history, plus a second ↶↷ inside the decision page | The workspace, invisibly | This area only, and it says what it undid |
| Name shown at top | "Untitled ●" | Table names; no session name or dot | Session name; the sweep's is gone | One work name + dot, everywhere |
| Moving around | Rail + tabs | Steps + tabs | Write / Both / Preview | Steps only for a real order, tabs for views, rail for tools |
| Right-click | Full menu | None on a table row | Not tried | Same menu idea on every row and plot |
| Nothing yet | One sentence + 4 choices | Question at 22 px + 3 cards | "Nothing is written yet" above a page of text | One sentence, one black button |
| Wrong | Red-edged toast; red counts without any limit | Blue-edged bar for "No combination holds" | Bold text | Red only for a broken limit |
| Done | Toast; green ticks for things not judged | "0 of 24 hold", no colour | Toast | Green only when a limit was set and held |

## Words

| Meaning | Seen in English | One word | Hebrew |
|---|---|---|---|
| One opened measurement | "Compare **runs**", "2 **files**", "Coloured by **recording**"; the automatic report uses all three | **recording** | הקלטה |
| One row of a sweep | run; step 1 says "10 runs", step 2 "10 recordings", for the same ten | **run** (recording if it is one) | ריצה |
| What you choose | combination, set, setting, option | **combination** | צירוף (not סט, כוונון) |
| What it must survive | scenario, case | **scenario** | תרחיש (not מצב, מקרה) |
| A number that decides pass or fail | limit, tolerance, requirement, declared criterion, condition | **limit** | גבול (not מגבלה, טולרנס) |
| Something noticed | finding, observation, "found by the app" | **finding** | ממצא |
| Something to send | report, *Page for the boss*, "The report shows…" (which is the decision page) | **report**; the boss page is one kind of it | דוח / דף למנהל |

## Hebrew
Layout is sound: no broken mirroring on the main screens. Problems:
- **The area is "מעטפות ריצה" in the app and "סריקות" in the approved sketch.** Use סריקות everywhere, including the Settings chip.
- "קווים חיים והגדרות…" means live *lines*. Use **"חיבורים חיים והגדרות…"**.
- "השוואת ריצות" → **"השוואת הקלטות"**. "ריצת ייחוס" → **"הקלטת ייחוס"**.
- "הגדרת טולרנס…" → **"קביעת גבול…"**.
- "שוברת מגבלה ב-6 מקרים אחרים" → **"חורג מהגבול ב-6 תרחישים אחרים"**.
- "כל צירוף צריך לעמוד ב-54 מצבים" → **"…ב-54 תרחישים"** (step 1 already says so).
- "פתיחת סשן / שמירת סשן" → **"פתיחת עבודה / שמירת העבודה"** (opinion).
- "הכנס ערך" → **"הכנסת ערך"**, like its neighbours.
- **English left over:** report parts (*Opening and verification*, *Data quality*…) because the report's language stays English; tab names *Compare 1*; the statistic *mean*. The first ready report is cut at its start: "…omatic report" (h5.png).
- **Small histograms run low to high from the left, while the range beside them reads 9.049 – 1.346** (h7.png). Keep number ranges left to right.
- A limit breaks across lines: "overshoot_pct <=" / "12" (h1.png).

## Dark
- **Sweeps axis numbers have a thick white halo and are hard to read** (z2.png).
- The report preview stays a white page (d4.png). Fine as paper, but say so or follow the theme.
- My contrast check (under 3.5:1) found no other text on five screens. It does not cover drawn plots or the preview.
- In *light*, the unselected Sweeps lines nearly vanish (23.png).

## Decide ONCE, before cleaning any area
1. **Headline:** every screen opens with its answer in 24 px and the reason in 15 px; with no answer yet, that place says what to do.
2. **One black button** per screen, in the top end corner; the area switch and example banners stop using black.
3. **Words:** the table above is the law in both languages, enforced by a test on the string files.
4. **Colour of judgement:** red and green appear only against a limit the user set or accepted; everything else is grey.
5. **Save / Export / Close:** Save keeps the work, Export makes a file for others, Close is × on the name; one place each.
6. **Undo** changes only what is on this screen and names what it undid.
7. **Crossing areas** always shows the thing you brought, with a link back.
8. **A report is tied to the recordings it was made from**; opening another one never changes it silently.

Rules 6–8 are behaviour, not looks. If time is short, do 8, 7, 6 first.

## Order: one by one, after the eight
1. **Shared frame and words:** top bar, Save/Export, toasts, strings. Everything else sits in it.
2. **The broken connections:** findings 1–4 and 7. Small and separate; they cost trust now.
3. **Recordings:** the first screen, and furthest from rule 1. Start with Checks and Compare, where an answer exists but sits at 11–13 px.
4. **Report:** last, because it repeats the words and verdicts of the others.

Sweeps is already moving to its sketch; it should take rules 2, 3 and 5 from here, not invent its own. All three at once would produce three versions of the same rule (opinion).

## What do we not know that we do not know?
- How many reports already sent changed because another file was open? Nothing in the page warned the author.
- Does anyone use all three areas in one sitting? If not, the crossings were never really tested.
- Which Hebrew words do the users' own teams say aloud: ריצה, הקלטה or ניסוי? Ask five of them before freezing rule 3.