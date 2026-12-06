# TR14 – Decision report for working assumptions (handoff from a design session)

Owner's request (2026-12-06/07, in a chat session, summarised): the *Across a column / working assumptions* export
describes what happens at each assumption, but does not help a manager **decide**. Make it a page that goes from the
question to a choice, simple enough to present to a manager, with violins as in the current export.

Everything in this folder is a **prototype** made outside the repo. It is the agreed design, not code to paste: the
template was assembled iteratively, has long minified-style lines, inline strings and no tests. Review it, decide, and
re-implement it in the repo's style.

## Files

| File | What it is |
|---|---|
| `decision_template_prototype.html` | The page template: one JSON slot (`__SV_DECISION_SPEC__`), all logic in the browser, offline. |
| `sweep_decision_prototype.py` | Fills the slot from a `svcore/sweep/transfer.transfer()` result `r` (uses `r["every"]`, `r["perValue"]`, `r["order"]`, ...). |
| `example_payload_kg.html` | The prototype run on real data (1296 runs, 24 sets, payload_kg 2 → 1 → 3). Open it in a browser. |
| `current_across_export_payload_kg.html` | The app's current Across export of the same study (its `<script class="data">` block holds the runs). |
| `build_example_from_export.py` | How the example was built from that export (rebuilds an `r` from its blocks). |

## The page (top to bottom)

1. **The question** – one sentence (what you choose, goal, limits, scenarios, assumptions most likely first). *Edit the
   question* (engineers): candidate parameter values, scenario values kept, likelihood order (↑ ↓), assumptions left
   out, the goal (column, min/max, worst / P90 / mean).
2. **Recommendation** (plain words) – the option to use, then one line per case: value, limits met / which limit is
   broken and by how much / no setting works there (and what it would need). Then the way out: either "a setting that
   works for every (solvable) case exists, it costs x% in the most likely case – Show it", or "to have one setting for
   all: loosen A to a, B to b – **Apply**".
3. **Tune for…** – one button per assumption (+ "Works for every solvable case", + "Balanced" when different). One
   violin chart of the goal per case for the chosen setting (dots = runs, hover = scenario, black line = worst case,
   green dashes = best possible in that case, red = a limit broken; status under each violin). Below: **one violin
   chart per limit** (dashed limit line, the side past it shaded, "✓ x% margin" / "✗ x% over"), the **critical**
   limit first, named in a sentence. Every chart has a vertical Y-axis name.
4. **All options at a glance** – rows = options, columns = cases, cells ✓ value (+x%) / ✗ broken limit; "works in k
   of n"; a click shows the row in the charts.
5. **For engineers** (collapsed): limits editor; Stage 1 *each assumption alone* (best N sets per assumption as dot
   rows; an unsolvable one as gauges "limit now → value needed", the limiting one first, Try); Stage 2 *side by side*
   (one chart: grey range of the sets that hold, best dot, gap to the best assumption, red column + fix for an
   unsolvable one, "harder whatever you choose"); Stage 3 *plan* (most likely / a given assumption / "I really don't
   know"; scope: leave unsolvable assumptions out or count them as failures); Stage 4 *greedy / balanced / safest*
   cards + "what to expect from each choice in each reality" table + the hard-assumption box + the loosen-the-limits
   table; run-by-run evidence (violins of every limit); decision record (JSON); Explore (price of a limit curve,
   parameter maps, the loss table with best N per assumption, every set).

Words (owner): **assumption** = what you tune for, **reality / case** = what happens. No "world".

## Definitions (keep them exactly; they were argued over)

- **Holds** under an assumption: the set ran every kept scenario combination and every condition's **worst case**
  (over the scenarios) is inside its limit – the same rule as `svcore/sweep/evaluate.py`. Goal = worst case by default.
- **Loss** is always **relative to the best possible under that assumption** (regret, as a share of it), never the raw
  goal. Reason (owner's example): payload 3 gives the worst energy for *every* set (24 of 24); a rule on the absolute
  worst case would just tune for payload 3.
- **Good** = holds and loss ≤ T (slider, default 5 %).
- **Plan**: most likely (first in the order) / a given assumption / unknown. Unknown → Greedy bets on the assumption
  where the best goal is possible (optimistic), Balanced counts every assumption the same.
- **Greedy** = best set of the planned assumption. **Balanced** = holds under the plan (when known), then good under
  the most assumptions (likelihood order breaks ties), then the smallest largest loss. **Safest** = holds under every
  assumption in scope, the smallest largest relative loss.
- **Recommendation** (manager view): Safest when it exists and costs ≤ T in the planned case; otherwise "tune for the
  planned (most likely) assumption", with the risk and the way out.
- **Needed limit** for one condition alone under an assumption: the best worst case among the sets that pass every
  other condition. **Loosen-the-limits list**: per set, the smallest limits under which it holds everywhere in scope,
  sorted by the largest stretch (%). Rounded up to 3 significant digits (`niceUp`).
- **Hardest assumption**: the worst goal for ≥ 90 % of the sets. **Hard-assumption box**: compares "tuned for H" vs
  "tuned for W" in both realities; a small loss is only "small" if the limits still hold (on the payload data tuning
  for payload 2 breaks tracking by 6.2 % at payload 3 – the box must say it is not a small penalty).
- **Critical limit** (Tune for…): the smallest normalised margin over the **solvable** cases; unsolvable cases are
  named as "not counted".

## Numbers to verify (payload study, limits tracking ≤ 4, overshoot ≤ 12, temp ≤ 85, worst case)

- Each value alone: payload 2 → 1 set holds, best 70.88 (kp 1.4, kd 0.12, 60 Hz); payload 1 → none; payload 3 → 1
  set, 82.05 (kp 1.7, kd 0.12, 20 Hz). (= the app's `perValue`; the page checks itself against `check` and says so.)
- Payload 1 alone: tracking alone to 4.36 (+8.9 %) → kp 1.1, kd 0.12, 60 Hz holds.
- One set for payload 2 and 3: tracking 4 → 4.21 (+5.2 %), overshoot 12 → 12.2 (+1.2 %) → kp 1.4, kd 0.12, 20 Hz,
  worst 81.11; it is then the best set for both (70.05 / 81.11). Tracking left with < 0.1 % margin.
- Payload 3 is the worst energy for 24 of 24 sets.
- Tuned for payload 2: tracking broken by 6.2 % at payload 3, overshoot by 44.4 % at payload 1.

## Presentation flow (owner: "I need to present the HTML as a presentation")

A **Present** mode (button + `#present=1`, reuse the report viewer's Story mechanism, P10 in
`backend/app/report_assets/viewer.js`, where it fits): full screen, one section per slide, ← → / space, Esc ends,
a short speaker line per slide:
1. The question. 2. What is possible in each case (the Stage 2 side-by-side chart). 3. The recommendation.
4. Tune for… the recommended option (goal violins). 5. The limits – the critical one. 6. Tune for… another case (the
cost of being wrong, one click). 7. All options at a glance. 8. What it takes (Apply live – everything turns green)
and the decision asked of the manager. 9. The decision record.

## Known gaps / decisions for the reviewer

- Not carried yet: conditions with mode `atLeast` / `only`, `in` conditions, `combine: "or"`, objectives / Pareto,
  the robust tolerance (S06). The page must show them as fixed (not editable) or refuse clearly.
- `r["every"]` is None past `MAX_EVERY` (6000 runs): the page needs runs. Options: raise the cap for this export,
  or send per set × assumption aggregates (worst of each condition, goal stats) + runs only for the sets shown.
- CLAUDE.md invariant "heavy work stays in the backend": the page recomputes what-ifs in the browser from all runs.
  The default answer comes from the backend (`check`); decide whether this is acceptable (like the Sweeps-table
  exception, owner 2026-11-17) or whether the what-ifs go through the server.
- "No point is ever left out of a picture": violins draw every run as a dot – keep it; past a few thousand runs per
  violin use the density-per-pixel rule.
- i18n: every string must go through the report's words (en + he, RTL); the prototype is English only.
- Where it lives: a new part of the Across report (`include: decision`), *Save as HTML* in Sweeps, `[[sweep]]` in
  the report document, and the CLI (`signalviewer` Across `--format`). PDF / Word: the static parts (recommendation,
  the table, the violins as pictures).
