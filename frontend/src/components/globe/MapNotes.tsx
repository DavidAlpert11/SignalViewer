/* The one place of what must be said on the picture itself, in one row under everything else on the map (M4): what matters most first, and what does not fit
   is counted behind a press - never dropped. An illustrated ground is always in sight, in few words where there is little room. */
import { useLayoutEffect, useEffect, useRef, useState } from "react";
import { useT } from "../../i18n";
import { useEscape } from "../Overlays";

export interface Note { key: string; text: string; /** in few words, where there is no room */ brief?: string; /** never behind the press */ keep?: boolean; title?: string; go?: () => void; /** goes on with the one before it: no dot between them */ more?: boolean; strong?: boolean }

/** Which of the notes stand in the row at this step of making room: all as they are, then the brief words, then one less at each step, the last first. */
export function notesAt(notes: Note[], step: number): { row: Note[]; away: Note[]; last: boolean } {
  const brief = notes.some((n) => n.brief), less = Math.max(0, step - (brief ? 1 : 0)), may = notes.filter((n, i) => i > 0 && !n.keep), away = new Set(may.slice(Math.max(0, may.length - less)));
  return { row: notes.filter((n) => !away.has(n)).map((n) => (brief && step > 0 && n.brief ? { ...n, text: n.brief, title: n.title ?? n.text } : n)), away: notes.filter((n) => away.has(n)), last: less >= may.length };
}

export default function MapNotes({ notes }: { notes: Note[] }) {
  const t = useT(), row = useRef<HTMLDivElement>(null), [width, setWidth] = useState(0), [fit, setFit] = useState({ of: "", step: 0 }), [open, setOpen] = useState(false);
  const of = `${width} ${notes.map((n) => n.text).join("|")}`, step = fit.of === of ? fit.step : 0, { row: shown, away, last } = notesAt(notes, step);
  useEffect(() => {
    const el = row.current?.parentElement;
    if (!el) return;
    const ro = new ResizeObserver(() => setWidth(Math.round(el.clientWidth)));
    ro.observe(el);
    return () => ro.disconnect();
  }, [notes.length === 0]);      // eslint-disable-line react-hooks/exhaustive-deps
  useLayoutEffect(() => { const el = row.current; if (el && !last && el.scrollWidth > el.clientWidth + 1) setFit({ of, step: step + 1 }); });
  useEscape(() => setOpen(false), open);
  if (!notes.length) return null;
  const one = (n: Note) => (n.go ? <button className={`ground-under${n.strong ? " strong" : ""}`} title={n.title} onClick={() => { setOpen(false); n.go!(); }}>{n.text}</button> : <span className={n.strong ? "strong" : undefined} title={n.title}>{n.text}</span>);
  return (
    <div className="ground-row">
      {open && away.length > 0 && <ul className="ground-more">{away.map((n) => <li key={n.key}>{one(n)}</li>)}</ul>}
      <div ref={row} className={`ground-note${last ? " tight" : ""}`} role="note">
        {shown.map((n, i) => <span key={n.key} className={`note-one${i ? "" : " first"}`}>{i ? (n.more ? "; " : " · ") : ""}{one(n)}</span>)}
        {away.length > 0 && <button className="note-more" aria-expanded={open} aria-label={t("notesMore", { n: String(away.length) })} title={t("notesMore", { n: String(away.length) })} onClick={() => setOpen(!open)}>+{away.length}</button>}
      </div>
    </div>
  );
}
