# The top of Results and Data: five rows, then the picture
A looked for + buttons, B pills, C headline, D and E lines; the picture from y ≈ 260 fills the rest.

## Who needs each line, and its place
| Today | Who, when | Place |
|---|---|---|
| Back to my study | after an example | steps' row, beside *Save* |
| "worst wind, payload 100" | quoting the number | A, the picture's axis |
| Pills | from 2 rounds or tables | B; *Only this* in its ⋯ |
| Computed on ... | only when something is left out | *Details*; else an amber pill in B, with the reason |
| "payload left out: 524" | checking counts | *Details*; bottom bar "262 of 786 runs in the answer" |
| Solid / sensitive; payload breaks it | before choosing | D / E |
| ★ after choosing | when it is not ✓ | E; values and *Look closer around ★* in its side row |
| "not known if they join", 4th place | rarely | card title's tip; *1 more ▾* |

**A** Smallest miss in the worst wind, with payload 100, at most 28 · 131 of 288 tried ▾
miss הכי קטן ברוח הגרועה, עם payload 100, לכל היותר 28 · נוסו 131 מתוך 288 ▾

**B** `☑ Round 1 · 756 runs · ★ 13 ⋯` `☑ Round 2 · 30 runs · 22 ⋯` `+ Table` `Details ▾`
Never wraps: from 5 pills, runs move to the tip; from 7, rule M's field. Several warnings: the worst, "+1 more ▾".

## The states
**1. One round:** no B; *+ Table* and *Details* open inside A.
~~~
★ azimuth 60, distance 2000, gain 1.4
miss 14.59 · over the limit if payload is 120 (36.59)
Not known if solid: 4 of 6 beside it were run, all 4 meet the limit
~~~
miss 14.59 · מעל הגבול אם payload הוא 120 ‏(36.59)
לא ידוע אם יציב: 4 מתוך 6 השכנים הורצו, וכולם עומדים בגבול

**2. Several rounds:** the same, with B.

**3. Lowest is sensitive, another is solid**
~~~
Lowest: 13, sensitive. Solid: 17.71
★ 120 / 1250 / 1.8 · 3 of 5 beside it meet the limit · payload 120: 15
4 60 / 1750 / 1 · 17.71 (+4.71) · 5 of 5 · payload 120: 40.71, over the limit
~~~
הכי נמוך: 13, רגיש. יציב: 17.71
★ ‏3 מתוך 5 השכנים עומדים בגבול · payload 120: ‏15
4 ‏17.71 (‎+4.71) · 5 מתוך 5 · payload 120: ‏40.71, מעל הגבול

**Also wrong today:** the top says only ★'s good news on payload; that the solid one breaks is in a side card.

**4. Chosen**
~~~
✓ azimuth 60, distance 1750, gain 1.8
miss 17.71 · over the limit if payload is 120 (40.71) · 4 of 5 beside it run, all 4 meet the limit
Why: "solid"  Edit  Undo the choice    ★ is lower: 13, sensitive
~~~
למה: "solid"  עריכה  ביטול הבחירה    ★ נמוך יותר: 13, רגיש

New results beat ✓: the ★ part turns amber.

**5. Ready tables, one wind each** (B: `☑ design_C · 53 of 120 meet the limit`)
~~~
Lowest fuel: 1.59 at wind 0, 4.75 at 5, 7.01 at 10
Each combination was run at one wind only: no one best for all
228 of 720 meet the limit where they were run
~~~
fuel הכי נמוך: 1.59 ב-wind 0, ‏4.75 ב-5, ‏7.01 ב-10
כל צירוף הורץ ב-wind אחד בלבד: אין אחד שטוב לכולם
228 מתוך 720 עומדים בגבול במקום שבו הורצו

*Each table at each wind* cuts the picture: to a second side card. Over 3 winds: "1.59 to 7.01, by wind". Run at every wind: state 2.

**6. Something missing** (amber; B when 2 rounds)
~~~
96 of 480 runs did not come back
All at azimuth 180 and 200: "azimuth out of range"
○ Best of the rest: 11.59 at 60 / 1750 / 1.4
~~~
96 מתוך 480 ריצות לא חזרו
כולן ב-azimuth 180 ו-200: "azimuth out of range"
○ הטוב מבין השאר: 11.59

`c_missing_he.png`: no pills with 2 rounds, and a ★ on the line; both break rules.

**7. Data**
~~~
67 of 168 combinations meet the limit
azimuth 140 never does: 0 of 24
At every other value it depends on the combination
~~~
67 מתוך 168 צירופים עומדים בגבול
azimuth 140 אף פעם לא: 0 מתוך 24
בכל ערך אחר זה תלוי בצירוף

An input that decides stays the headline. *Drag along an axis* titles the picture.

## "Holds / עומד"
"meets the limit / עומד בגבול"; several: "the limits / בגבולות". Column: "In limit / בגבול". JSON keys stay.

## The test
Per state, he + en: at most 5 rows, none wraps, the picture whole, every warning visible.

# Decided after the readings (the expert, ready tables, a first-time reader): these win over what is above
1. Words: en "meets the limit(s)", he **"בתוך הגבול" / "בתוך הגבולות"** (never "עומד בגבול": two of three read "right on the edge"); it pairs with "over the limit / מעל הגבול". Column "In limit / בתוך הגבול".
2. State 3: names, never bare numbers; the second one's number circled as in the picture:
   **miss הכי נמוך: 13, אבל רגיש. יציב: 17.71** / "Lowest miss: 13, but sensitive. Solid: 17.71"
   ★ azimuth 120, distance 1250, gain 1.8 · 3 מתוך 5 השכנים בתוך הגבול · אם payload הוא 120: 15
   ④ azimuth 60, distance 1750, gain 1 · 5 מתוך 5 השכנים בתוך הגבול · אם payload הוא 120: 40.71, מעל הגבול
   No "(+4.71)". Too long: shorten the neighbours' words, never the inputs' names. A tip on "neighbours / השכנים": "combinations one step away / צירופים במרחק צעד אחד".
3. State 1 and 2, nothing breaks: ★'s good news ("also at payload 80 and 120: at worst 15").
4. State 4: a limit nearly reached is said (`limits[].near`); "not known if solid" comes before "4 of 5 run"; a choice measured at one scenario keeps "measured at wind 5 only / נמדד רק ב-wind 5" on the ✓ line, and is compared only with ★ of that scenario.
5. State 5: **the table x scenario table stays under the headline, ★ in the winning cell of each scenario, and the picture is smaller**; "measured / נמדד", never "run / הורץ"; "lowest that meets the limit"; `unequal` ("design_C has 120 combinations, the others 300") is one of the two lines or in the table's row. One table: no such table, the picture whole.
6. State 6: the program's reason and the count (the server names one failing value only); "○ הטוב מבין אלה שחזרו: miss 11.59 ב-azimuth 60, distance 1750, gain 1.4"; ready tables: "96 of 720 rows have no result / ל-96 מתוך 720 שורות אין תוצאה". Runs that would fail again the same way are not offered to run again without saying so.
7. State 7: the third line is dropped (not known to be true); ready tables: "where they were measured".
8. States that were missing: **may be luck** (grey ★, "No input shows a clear effect: this best may be luck"), **none meets the limit** (the closest one and the limit it breaks), **no limit set** (never "solid" nor "meets"; no green badge on a row).
9. Tried at other values than typed: in Details.

From round 4's people, with it:
- *The best 10* says when all are of one scenario: "The best 10 (all at wind 0)". `_source` is "table" in the Excel file too; About's "Study: -" is left out.
- Setting a limit or closing a box moves nothing under the pointer on Columns and Data (Rina clicked settle_time instead of fuel).
- A joined table keeps its reservations on its pill or in its tip and Details: "payload 100 assumed; miss differs by up to 1.8 % in 12 shared runs".
- "Last year's best is the same place as ② / ★" is said when it is so (server).
- *Choose* shows every limit's value, and its rows are not scrambled in Hebrew (name and value stay together).
- The page for the boss: with "how it was done" ticked it said "Must hold at every wind" beside "Measured at wind = 5 only".
