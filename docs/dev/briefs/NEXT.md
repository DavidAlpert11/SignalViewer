# NEXT - the state of the 2.0 work

The orders: [`NEXT_PROMPT.md`](NEXT_PROMPT.md) (the owner's, with his additions of 2026-12-31 at its end). At most 80 lines here.

## מה לנסות עכשיו
- עוד אין שינוי במסך: main זהה ל-1.65.1 בהתנהגות. בעבודה: סקר הצרכים והחזון.

## State
Session **1 of at most 12**. Stage 1 (needs and vision), in work.
Back to the start: branch `backup/v1.65.1-before-2.0` = tag v1.65.1 = 4afc42e8.

## Decisions (what, why, how to undo)
- 2026-12-31: the docs site is published by a finished release or by hand (`docs.yml`, `workflow_run` on *build*). Why: it described what is not released. Undo: revert the commit. Not tried on GitHub: the first release will show it.

## Next step
Research (`docs/dev/research/`) -> VISION.md -> architect's review -> stage 2 (measure first).
