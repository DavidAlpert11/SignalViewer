/* NC-7: opens the averages before and after a moment (components/BeforeAfter.tsx, in the Inspector's statistics). */
import { translate } from "./i18n";
import { useApp } from "./store";

/** Open it: around this moment or stretch, else around the cursors - a cursor's moment, or the time between two. */
export function beforeAfter(span?: { a: number; b: number; whole?: boolean }) {
  const { cursor: c, lang, toast } = useApp.getState();
  const at = span ?? (!c.on || c.t1 === null ? null : c.dual && c.t2 !== null ? { a: Math.min(c.t1, c.t2), b: Math.max(c.t1, c.t2) } : { a: c.t1, b: c.t1 });
  if (!at) { toast({ kind: "info", text: translate(lang, "baNeeds") }); return; }
  useApp.setState({ statsSplit: at, inspectorOpen: true });
}
