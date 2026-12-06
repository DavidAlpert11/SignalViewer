You are working on Signal Viewer (repo davidalpert11/signalviewer, branch main). Read CLAUDE.md and follow it,
then `docs/dev/TASKS.md` (Current state, Open specs). The owner writes in Hebrew - answer him in Hebrew. Use the
skills in `.claude/skills/` (`sv-flow`, `sv-checks`, `sv-ui`, `sv-report-part`, `sv-patch`, `sv-release`).

Task: TR14 - the decision report for working assumptions, then release 1.47.0 as one patch.

The design was made in a separate session; its files are in the folder `TR14-decision-report/` that I attached (if
you cannot find it, stop and ask me for it). Start with `HANDOFF.md`, then open `example_payload_kg.html` in a
browser (Playwright) and read `decision_template_prototype.html` and `sweep_decision_prototype.py`. They are a
prototype, not code to paste.

1. Review and decide (write it in TASKS.md before coding, and tell me in Hebrew in a few lines):
   - Is the design right for a manager who has to choose, and for the engineers below him? Keep the definitions in
     HANDOFF.md ("Definitions") unless one is wrong - then say which and why.
   - Check the numbers in "Numbers to verify" against `svcore/sweep/transfer.py` on the example study.
   - Decide each item of "Known gaps / decisions for the reviewer": where the page lives (a part of the Across
     report, Save as HTML, `[[sweep]]`, CLI), the browser what-ifs vs the backend invariant, MAX_EVERY, conditions the
     page cannot edit, PDF / Word.
   - Decide how the Present mode works (HANDOFF.md "Presentation flow"): reuse the viewer's Story (P10) where it fits.
2. Implement it in the repo's style as TR14 (add it to ROADMAP.md and TASKS.md): the computation in Python
   (`svcore`, tested; the default answer must equal `transfer()` - add a test that compares them), the page as a
   report asset / template with every string in en + he (RTL checked), light and dark themes, offline, no new
   dependency. Small commits. Tests: backend pytest for the computation and the spec, a Vitest or pytest for the
   page's logic, the relevant e2e (open the saved page, pick "Tune for", Apply, Present). Run
   `python tools/quick_check.py`, then the whole e2e suite once at the end. Update CHANGELOG (user-facing),
   `docs/features.md`, `docs/limitations.md`, the README (English and Hebrew), and a picture if the interface changed
   (`sv-media`).
3. Release (I ask for it): prepare 1.47.0 with `sv-release` - the version in all its places, the CHANGELOG section
   renamed with a highlights line, the README / docs review. Do not tag.
4. Deliver one patch (`sv-patch`): ONE file with ALL commits since GitHub's main (`git fetch origin`,
   `git rebase origin/main`, `git format-patch --stdout origin/main..HEAD > TR14-1.47.0.patch`), checked with `git am`
   on a fresh clone, plus the checks green there. Commits authored as `David Alpert <davidalpert11@gmail.com>`.
   If you have push access, ask me before pushing.

Finish with a short summary in Hebrew: what you decided and why, what changed, how to see it (the example to open,
the Present mode), the test results, and anything left open.
