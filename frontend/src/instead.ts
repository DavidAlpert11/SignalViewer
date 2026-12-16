/* LY4 (audit, 2026-12-16): *Show B instead of A* - the menu item of a tab (its right-click) and of one plot (its ⋯ menu):
   every line of recording A in them becomes the same signal of B (store/actions/plots.ts showRecordingInstead). */
import { actions, useApp, type MenuItem, type Plot } from "./store";
import { translate } from "./i18n";
import { listRecordings, recordingsOf } from "./recordings";

/** `Show ▸ <B> instead of <A>` for these plots - one entry per recording A they show and every other open recording B;
 *  null when there is nothing to swap (fewer than two recordings open, or no recording's line in them). */
export function insteadItem(plots: Plot[]): MenuItem | null {
  const st = useApp.getState();
  const recs = listRecordings(st.runs);
  if (recs.length < 2) return null;
  const shown = recordingsOf(st.runs, plots.flatMap((p) => [...p.signals.map((s) => s.sig), ...(p.xSignal ? [p.xSignal] : [])]));
  if (!shown.length) return null;
  const name = (id: string) => { const r = recs.find((x) => x.id === id)!; return r.tag ? `${r.tag} · ${r.label}` : r.label; };
  const ids = plots.map((p) => p.id);
  const items: MenuItem[] = shown.flatMap((a) => recs.filter((b) => b.id !== a).map((b): MenuItem => ({
    label: translate(st.lang, "ly4Instead", { b: name(b.id), a: name(a) }),
    run: () => {
      const r = actions.showRecordingInstead(ids, a, b.id);
      const L = useApp.getState().lang;
      const text = translate(L, "ly4InsteadDone", { b: name(b.id), a: name(a), n: r.swapped })
        + (r.kept ? " " + translate(L, "ly4InsteadKept", { k: r.kept, b: name(b.id), a: name(a) }) : "");
      useApp.getState().toast({ kind: "info", text, undoesWs: true, ...(r.swapped ? { action: { label: translate(L, "undo"), run: () => useApp.getState().undo() } } : {}) });
    },
  })));
  return { label: translate(st.lang, "ly4Show"), run: () => {}, items };
}
