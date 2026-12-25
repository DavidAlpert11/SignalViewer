/* Notes at a moment of the recording (saved with the session, in reports). Through commit. */
import { translate } from "../../i18n";
import { momentText } from "../../moment";
import { uid } from "../model";
import { useApp } from "../state";

const whereOf = (t: number, t2?: number) => {
  const L = useApp.getState().lang;
  return t2 === undefined ? translate(L, "noteAt", { t: momentText(t, L) }) : translate(L, "noteFromTo", { a: momentText(t, L), b: momentText(t2, L) });
};
async function writeNote(t: number, t2?: number) {
  const { prompt } = await import("../../components/Overlays");
  const text = await prompt(translate(useApp.getState().lang, t2 === undefined ? "noteAdd" : "noteAddSpan"), whereOf(t, t2), "", true);
  if (!text || !text.trim()) return;
  useApp.getState().commit((ws) => { ws.notes = [...(ws.notes ?? []), { id: uid("n"), t, ...(t2 !== undefined ? { t2 } : {}), text: text.trim() }]; return ws; });
}

export const noteActions = {
  /** A note at one moment: the active cursor's, or `at` (where the plot was right-clicked). Two cursors on screen do not
   *  make it a note over the time between them (NC-5: a note "at the cursor" turned half the picture blue) - that is
   *  `addNoteOnSpan`, an action of its own name. */
  async addNoteAtCursor(at?: number) {
    const { cursor: c, lang, toast } = useApp.getState();
    const t = at ?? (!c.on ? null : c.dual && c.active === 2 && c.t2 !== null ? c.t2 : c.t1);
    if (t === null) { toast({ kind: "info", text: translate(lang, "noteNeedsCursor") }); return; }
    await writeNote(t);
  },
  /** A note over the time between the two cursors (T23). */
  async addNoteOnSpan() {
    const { cursor: c, lang, toast } = useApp.getState();
    if (!c.on || !c.dual || c.t1 === null || c.t2 === null || c.t1 === c.t2) { toast({ kind: "info", text: translate(lang, "noteNeedsSpan") }); return; }
    await writeNote(Math.min(c.t1, c.t2), Math.max(c.t1, c.t2));
  },
  async editNote(id: string) {
    const st = useApp.getState();
    const n = st.ws.notes?.find((x) => x.id === id);
    if (!n) return;
    const { prompt } = await import("../../components/Overlays");
    const text = await prompt(translate(st.lang, "noteEdit"), whereOf(n.t, n.t2), n.text, true);
    if (text === null) return;
    st.commit((ws) => { ws.notes = (ws.notes ?? []).map((x) => (x.id === id ? { ...x, text: text.trim() } : x)).filter((x) => x.text); return ws; });
  },
  removeNote(id: string) {
    useApp.getState().commit((ws) => { ws.notes = (ws.notes ?? []).filter((x) => x.id !== id); return ws; });
  },
};
