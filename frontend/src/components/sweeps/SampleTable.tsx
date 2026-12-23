/* What a results table looks like: the "?" beside *Open files* - a few rows of the example table, and what each kind of
   column is, by its colour. */
import { useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { useT } from "../../i18n";

const SAMPLE: { name: string; role: "hold" | "param" | "output" }[] = [
  { name: "scenario_wind_mps", role: "hold" }, { name: "kp_roll", role: "param" }, { name: "scenario_gusts", role: "hold" },
  { name: "filter_hz", role: "param" }, { name: "roll_error_deg", role: "output" }, { name: "overshoot_pct", role: "output" }, { name: "energy_wh", role: "output" },
];
const ROWS = [
  ["0", "0.10", "none", "20", "1.81", "4.1", "26.3"],
  ["5", "0.20", "mild", "20", "2.62", "6.9", "30.4"],
  ["10", "0.20", "strong", "40", "4.75", "9.8", "35.2"],
  ["10", "0.30", "strong", "10", "3.10", "21.6", "38.0"],
];

export default function SampleTable() {
  const t = useT();
  const [at, setAt] = useState<DOMRect | null>(null);
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!at) return;
    const off = (e: Event) => { if (!box.current?.contains(e.target as Node)) setAt(null); };
    const esc = (e: KeyboardEvent) => { if (e.key === "Escape") { e.stopPropagation(); setAt(null); } };
    window.addEventListener("mousedown", off); window.addEventListener("keydown", esc, true);
    return () => { window.removeEventListener("mousedown", off); window.removeEventListener("keydown", esc, true); };
  }, [at]);
  const w = Math.min(760, window.innerWidth - 16);
  return <>
    <button type="button" className={`fh-open ss-sample-open${at ? " on" : ""}`} aria-label={t("ssSample")} title={t("ssSample")} aria-expanded={!!at}
      onMouseDown={(e) => e.stopPropagation()} onClick={(e) => setAt(at ? null : e.currentTarget.getBoundingClientRect())}>?</button>
    {at && createPortal(
      <div className="popover fh-box ss-sample" ref={box} role="dialog" aria-label={t("ssSample")}
        style={{ top: at.bottom + 6, width: w, left: Math.max(8, Math.min(at.left + at.width / 2 - w / 2, window.innerWidth - w - 8)) }}>
        <b>{t("ssSample")}</b>
        <div className="ss-sample-wrap" dir="ltr">
          <table className="sw-table">
            <thead><tr>{SAMPLE.map((c) => <th key={c.name} className={`sw-th-${c.role}`}>{c.name}</th>)}</tr></thead>
            <tbody>{ROWS.map((r, i) => <tr key={i}>{r.map((v, j) => <td key={j}>{v}</td>)}</tr>)}</tbody>
          </table>
        </div>
        <ul className="ss-sample-kinds">
          <li><b className="sw-th-param">■ {t("hxKind_param")}</b>: {t("ssSampleParam")}</li>
          <li><b className="sw-th-hold">■ {t("hxKind_hold")}</b>: {t("ssSampleHold")}</li>
          <li><b className="sw-th-output">■ {t("ssSampleOut")}</b>: {t("ssSampleOutput")}</li>
        </ul>
        <p className="hint">{t("ssSampleNote")}</p>
      </div>, document.body)}
  </>;
}
