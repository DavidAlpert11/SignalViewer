/* What one operation made is said in ONE message (OPEN-1, 2026-12-28: on linked files three stood over the plot at once): the
   signal made, for how many other files Link operations made it too, and that the lines are coloured by recording - only when
   that is new. Its parts come at different moments (the plot's colour rule speaks after the change is drawn, the other files
   are made one by one): each is added to the message that is up. */
import { translate, type TKey } from "./i18n";
import { changed, joined } from "./i18n/drawn";
import { useApp } from "./store/state";

/** The message's key: one at a time, gone once a made signal is deleted (its Undo would find nothing). */
export const MADE_KEY = "made-signal";
const RULE = "mrc-rule";
interface Made { /** the other files it was made for */ files: Set<string>; coloured: boolean; /** a colour notice already up before it: not of this operation */ before?: string }
/** DRV-1: the other files it can be made for too (Link operations off), and what makes it there. */
export interface More { files: number; run: () => void }
const parts = new Map<string, Made>();                         // by the made signal's id, while it is new
let up: { ids: string[]; said: string[]; undo: () => void; more?: More } | null = null;

const notice = () => useApp.getState().toasts.find((t) => t.key === RULE && t.words?.key === "mrcByRecording");
const part = (id: string): Made => {
  if (!parts.has(id)) parts.set(id, { files: new Set(), coloured: false, before: notice()?.id });
  return parts.get(id)!;
};

/** "For the other 3 files too" */
export const forOthers = (n: number) => translate(useApp.getState().lang, n === 1 ? "dsForOther" : "dsForOthers", { n });

function show() {
  if (!up) return;
  const mine = up.ids.map(part), n = new Set(mine.flatMap((m) => [...m.files])).size;
  const rule = notice();
  const [first] = parts.values();                             // (when the operation began)
  if (rule && first?.before !== rule.id) {                     // (the message's own Undo takes the signals away, and their colours with them)
    useApp.getState().dismiss(rule.id);
    mine.forEach((m) => { m.coloured = true; });
  }
  const L = useApp.getState().lang, tr = (k: TKey, v?: Record<string, number>) => translate(L, k, v);
  const all = [...up.said, ...(n ? [tr(n === 1 ? "dsAlsoOne" : "dsAlsoFor", { n })] : []), ...(mine.some((m) => m.coloured) ? [tr("dsByRecording")] : [])];
  // (joined, not added up: in Hebrew each piece keeps the way its names are read)
  const more = n ? undefined : up.more;                       // (made there now: said above, not offered again)
  useApp.getState().toast({ kind: "info", ms: more ? 15000 : 9000, key: MADE_KEY, ...(more ? { action2: { label: forOthers(more.files), run: more.run } } : {}), action: { label: tr("undo"), run: up.undo },
    text: all.length > 1 ? joined([changed(all[0], (s) => s.replace(/\.$/, "")), ...all.slice(1)], " · ") : all[0] });
}

/** The operation made these (`said`: what it says of them, piece by piece; `more`: the other files it can be made for); what the other files got before or gets after is in the same message. */
export function sayMade(ids: string[], said: string[], undo: () => void, more?: More) {
  up = { ids, said, undo, more };
  for (const id of [...parts.keys()]) if (!ids.includes(id)) parts.delete(id);
  show();
  window.setTimeout(() => { if (up?.ids === ids && notice()) show(); }, 0);      // the colour rule's notice comes after the change
}

/** Link operations begins with these / made this one for that file. */
export function linkBegins(ids: string[]) {
  const said = useApp.getState().toasts.some((t) => t.key === MADE_KEY);
  for (const id of ids) { if (!said || !up?.ids.includes(id)) parts.delete(id); part(id); }
}
export const linkedTo = (id: string, file: string) => { part(id).files.add(file); };
/** The other files are done: said in the message, when the operation has said its own already (else sayMade, after it, says both). */
export function sayLinked(ids: string[]) {
  if (up && ids.some((id) => up!.ids.includes(id))) window.setTimeout(show, 0);
}

/** They are gone: nothing is said of them any more. */
export function forgetMade(ids: Iterable<string>) {
  for (const id of ids) parts.delete(id);
  up = null;
  useApp.setState((x) => ({ toasts: x.toasts.filter((t) => t.key !== MADE_KEY) }));
}
