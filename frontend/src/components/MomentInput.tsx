/* A box for a moment of the recording: it shows what the plots show ("09:31:29.5" on a clock's recording, seconds on any
   other) and takes back what it shows - also "9:31", a whole date, or seconds from the start. What it cannot read, or a
   time outside the recording, is said under it - never dropped in silence. */
import { useEffect, useState } from "react";
import { useT } from "../i18n";
import { isClockTime, stretchText } from "../moment";
import { parseTimeFor } from "../shownStats";
import { useApp } from "../store";
import { recordingExtent } from "../store/selectors";
import { cursorDecimals, cursorTimeText } from "../values";

export default function MomentInput({ value, onCommit, label, className = "num", placeholder }: {
  value: number | null; onCommit: (v: number | null) => void; label: string; className?: string; placeholder?: string }) {
  const t = useT();
  const runs = useApp((s) => s.runs), lang = useApp((s) => s.lang);
  const shown = value === null ? "" : cursorTimeText(value, cursorDecimals(runs));
  const [txt, setTxt] = useState(shown);
  const [err, setErr] = useState("");
  const [was, setWas] = useState(shown);
  if (was !== shown) { setWas(shown); setTxt(shown); setErr(""); }
  useEffect(() => { if (!err) return; const h = setTimeout(() => setErr(""), 12000); return () => clearTimeout(h); }, [err]);
  const commit = () => {
    if (txt.trim() === shown) { setErr(""); return; }
    if (!txt.trim()) { if (placeholder !== undefined) onCommit(null); else setTxt(shown); setErr(""); return; }
    const ext = recordingExtent(runs), v = parseTimeFor(txt, ext);
    if (v === null) { setErr(t("miNotTime", { eg: cursorTimeText(ext ? (ext[0] + ext[1]) / 2 : 12.5, 1) })); return; }
    if (ext && isClockTime(ext[0]) && (v < ext[0] - 0.001 || v > ext[1] + 0.001)) { setErr(t("miOutside", { at: stretchText(ext[0], ext[1], lang) })); return; }
    setErr(""); setTxt(cursorTimeText(v, cursorDecimals(runs)));
    onCommit(v);
  };
  return (
    <span className="moment-in">
      <input className={className} aria-label={label} aria-invalid={err ? true : undefined} dir="ltr" inputMode="text" value={txt} placeholder={placeholder}
        onChange={(e) => { setTxt(e.target.value); if (err) setErr(""); }} onFocus={(e) => e.target.select()}
        onBlur={commit} onKeyDown={(e) => { if (e.key === "Enter") e.currentTarget.blur();   // (the keys go back to the plots: Backspace is the zoom before)
          else if (e.key === "Escape") { setTxt(shown); setErr(""); } }} />
      {err && <span className="moment-err" role="alert">{err}</span>}
    </span>
  );
}
