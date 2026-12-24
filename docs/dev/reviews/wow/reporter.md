# Reporter (Dana): the Report, English and Hebrew, v1.62.0

Pictures: `lab/reporter/`. Exports: `lab/reporter/delivered/`.

**Answer.** *Automatic report* takes one click and about 5 s, and its page one never states the finding or the decision. It points at the wrong time. My own page one works, but I wrote every sentence of it.

**Correction to the brief.** "Pitch stays flat" is not exact. In B, pitch sags by up to about 1 (at about 47 s), then returns to its command. My report says so. The sensor conclusion still holds: a real +1.6 for 45 s would move pitch by about 70 (if gyro_q is pitch per second; the files give no unit).

## 1. Path

| Step | Result |
|---|---|
| Open A and B, press *Automatic report* | 8 A4 pages, about 1,560 words (PDF text, axis labels included). No decision. |
| Click *Comparison of the files* | It did not replace the first report. It was pasted above it, so I had two reports in one, and the editor showed the end of the text (`13.png`). |
| Report options > *Empty*, *Compare open files*, write, insert two plots | 2 pages, decision in the title. My guess: 10 minutes. |

**Report screen:** 51 controls and 199 words with the automatic report; 53 and 299 with mine. The preview is not counted. The person's question is "what will my reader see first?".

## 2. Page one today, verbatim (PDF, above the first heading)

> Test report - flight_B.csv, flight_A.csv
> Did this recording meet its declared criteria - and what else stands out?
> No declared criteria - observations only - nothing can pass or fail here (no checks file, no chosen profile); the report lists observations only: 0 outside of 4 looked at.
> flight_A.csv, flight_B.csv · file dated 2026-12-24 · 90 s long
> Between the files: 5 of 5 signals differ a lot. The files differ most in 24.7 – 33.5 s; first to diverge: elev_cmd at 1.7 s. details
> At a glance: Files 2 · Duration 90.0 s

## What page one should say

Written by the app:

> **Flight B differs from flight A from about 43 s: gyro_q reads 1.6 higher and stays there.**
> Until then the two flights match, once B's 1.7 s later clock is lined up.
> pitch sags by up to 1 at about 47 s, then returns. Altitude ends 12 m lower in B (altitude / alt_m, paired by the app: please confirm).
> [one plot: gyro_q, A and B lined up]
> Times are flight B's clock. gyro_q has no unit in the files.
> **Decision needed:** *write it here. This line is left out of the exported file while it is empty, and the app tells you so.*

Dana's line: "Approve a new rate sensor (gyro_q) and a repeat flight before Thursday."

## 3. Findings, worst first

1. **Page one contradicts page five.** Page 1: the files differ most in 24.7–33.5 s, first at 1.7 s. Page 5: they parted between 42.18 and 44.1 s, which is right. Page 1 compares unaligned clocks, although the same page says B is 1.7 s later. The detail plots (pages 2–4) mostly show only that delay. After *Align* in Compare, page one says 42.3–90.0 s (`33.png`), but names pitch as first and gives gyro_q "—" for first divergence. (`auto/sheet.png`)
2. **"flight_B.csv - No problems found"** is on page 6, for the bad flight. It means only that two checks on pitch passed.
3. **The 12 m altitude loss is never reported.** `altitude` and `alt_m` are listed as "only in one file".
4. **The report follows the data view with no notice.** I zoomed a plot to 51–61 s: the report's plot and its min/max/mean table changed to that window, and the event at 43 s was gone (`24.png`). I pressed *Align*: the plot moved by 1.7 s under my sentence "at about 43 s", and neither the report nor the saved picture says B was shifted (`22.png`, `own/plot.png`).
5. **Bug: the PDF drops bold inside paragraphs.** The decision line is bold in HTML and Word and plain in the PDF, in both languages. (`own/sheet.png`, `he/sheet.png`)
6. **Bug: on a phone (390 px) a report with a plot is 601 px wide** because of the statistics table. *Open all / Close all* touches the decision line. (`own/html_both.png`)
7. **Bug: two identities.** The report says TR-99dfd434; the `auto.results.json` saved beside it says TR-86ae3640. Nobody asked for that file.
8. **Renaming a tab breaks the report's plots.** It is loud (red text, a question before export), but the rename should simply be followed.
9. **An advertisement in my report:** "Made with Signal Viewer … Get it free →", a GitHub link, at the end of the HTML.
10. **Bug: step plots lose vertical edges** in the data view (pitch_ref, `27.png`, `31.png`).

**To delete from the automatic report:** the italic question, "No declared criteria", the plots on pages 2–4, the heat-map text, both "No problems found" tables, the appendix. The exports already leave out the "Write here…" prompts: good.

## 4. As the receiver

| File | Decision after page one? | Notes |
|---|---|---|
| Automatic, any format | No | HTML opens folded: 126 words, no plot in sight |
| Own HTML, 1440 px | Yes | Playback bar is noise for a manager |
| Own PDF | Yes, from the title | Plots are vector and sharp; bold lost |
| Own Word (in LibreOffice) | Yes | Good |
| HTML printed from Chromium | Yes | 2 pages, bold kept; better than the app's PDF |
| Picture (PNG) | Partly | 4000×1600, sharp |

- **Offline:** the HTML files made no network request.
- **Checking it:** the colleague gets file hashes and a command line on page 8 of the automatic report. I did not run it.
- **Units:** missing signal units are not mentioned.
- **Print and copy:** the report has neither; Ctrl+K "print" offers only the PDF. Not tried: *Copy image*, Confluence, LaTeX, slides.

**Session:** saved, reloaded and reopened. Text, plots and the time shift all came back. Leave it.

## 5. Hebrew

- Settings > language changes the app, not the report, which has its own language box beside Save. The hint wrongly sends you to "report options".
- Changing the box on an existing report gives a mixture: English headings, Hebrew paragraphs (`36.png`). Starting again from *Empty* gives a proper Hebrew one.
- Tables run right to left in PDF and HTML, but left to right in Word (LibreOffice).
- In the PDF, spaces next to numbers move: "+1.6" sticks to the next word.
- At 390 px the page is 586 px wide, and my screenshot cuts the text at the right. Check on a real phone.

## 6. Remove / add

Remove or hide:
1. "No declared criteria…" when no checks file is loaded.
2. The unaligned comparison, when the app found the delay.
3. "No problems found" → "2 checks on pitch passed. Nothing else was checked."
4. The "Get it free" footer and the unasked results file.
5. The paste behaviour of ready reports: ask "Replace the report / Add at the cursor".

Add:
1. A decision line at the top (text above).
2. A "keep this view" state for a plot in the report, or the notice: "The view of gyro_q changed since you wrote this. Update / Keep."
3. The shift in the caption: "flight_B.csv shown 1.698 s earlier."

## 7. What do we not know that we do not know?

- How often does a sent report differ from the one its author last read?
- Is "No problems found" read as clearance to fly?
