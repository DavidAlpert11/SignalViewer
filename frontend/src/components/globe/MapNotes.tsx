/* The one place of what must be said on the picture itself, in one row under everything else on the map (M4): what matters most first, and what does not fit
   is counted behind a press - never dropped. What comes late is told to who does not see it, once. An illustrated ground is always in sight, in few words where there is little room. */
import { useLayoutEffect, useEffect, useRef, useState } from "react";
import { useT } from "../../i18n";
import { useEscape } from "../Overlays";
import { notesAt, type Note } from "./notes";

/** Said politely when it first comes, and not again with each new number of a recording that comes in: `of` tells one thing from another. It is not read twice by who goes over the page. */
function Told({ text, of }: { text: string; of: string }) {
  const [said, setSaid] = useState({ text: "", of: "" });
  if (text && said.of !== of) setSaid({ text, of });
  useEffect(() => {
    if (!said.text) return;
    const gone = window.setTimeout(() => setSaid((s) => ({ ...s, text: "" })), 10_000);
    return () => window.clearTimeout(gone);
  }, [said.text]);
  return <span className="map-told" aria-live="polite">{said.text}</span>;
}

export default function MapNotes({ notes, told }: { notes: Note[]; told: { text: string; of: string } }) {
  const t = useT(), any = notes.length > 0, row = useRef<HTMLDivElement>(null), list = useRef<HTMLUListElement>(null), [width, setWidth] = useState(0), [fit, setFit] = useState({ of: "", step: 0 }), [open, setOpen] = useState(false);
  const of = `${width} ${notes.map((n) => n.text).join("|")}`, step = fit.of === of ? fit.step : 0, { row: shown, away, last } = notesAt(notes, step);
  useEffect(() => {
    const el = any ? row.current?.parentElement : null;
    if (!el) return;
    const ro = new ResizeObserver(() => setWidth(Math.round(el.clientWidth)));
    ro.observe(el);
    return () => ro.disconnect();
  }, [any]);
  useLayoutEffect(() => { const el = row.current; if (el && !last && el.scrollWidth > el.clientWidth + 1) setFit({ of, step: step + 1 }); }, [last, of, step]);
  useEscape(() => { if (list.current?.contains(document.activeElement)) list.current.parentElement?.querySelector<HTMLElement>(".note-more")?.focus(); setOpen(false); }, open);
  const live = <Told {...told} />;
  if (!any) return live;
  const one = (n: Note) => (n.go ? <button className={`ground-under${n.strong ? " strong" : ""}`} title={n.title} onClick={() => { setOpen(false); n.go!(); }}>{n.text}</button> : <span className={n.strong ? "strong" : undefined} title={n.title}>{n.text}</span>);
  return (
    <>{live}<div className="ground-row">
      <div ref={row} className={`ground-note${last ? " tight" : ""}`} role="note">
        {shown.map((n, i) => <span key={n.key} className={`note-one${i ? "" : " first"}`}>{i ? (n.more ? "; " : " · ") : ""}{one(n)}</span>)}
        {away.length > 0 && <button className="note-more" aria-expanded={open} aria-label={t("notesMore", { n: String(away.length) })} title={t("notesMore", { n: String(away.length) })} onClick={() => setOpen(!open)}>+{away.length}</button>}
      </div>
      {open && away.length > 0 && <ul ref={list} className="ground-more" tabIndex={0} aria-label={t("notesMore", { n: String(away.length) })}>{away.map((n) => <li key={n.key}>{one(n)}</li>)}</ul>}
    </div></>
  );
}
