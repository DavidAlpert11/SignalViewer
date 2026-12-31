import { useState } from "react";
import { api, type ClockRead } from "../api";
import { useApp } from "../store";
import { fmtNum, useT } from "../i18n";
import { momentText, secondsText } from "../moment";
import { addCut, clockHeadline, compareParts, inRow, moveCut, onlyPart, removeCut, spansOf, unwrapped, type Asked, type Spans } from "../clockParts";

const W = 1000, H = 120;

/** The Time axis dialog's part for a clock that starts again: the column as a small picture cut into its parts, the
 *  parts in a table, and the three answers. `found` is what the server saw; a cut moved by hand is measured again. */
export default function ClockParts({ runId, column, found, rising, choose, scale, ownScale, close }:
  { runId: string; column: string | null; found: ClockRead; rising?: string[]; choose: (column: string) => void; scale: number; ownScale: number; close: () => void }) {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const [clock, setClock] = useState(found);
  const [spans, setSpans] = useState<Spans>(() => spansOf(found));
  const [pick, setPick] = useState(() => Math.max(0, found.parts.findIndex((p) => p.offered)));
  const [error, setError] = useState("");
  const [editing, setEditing] = useState(false);
  const asked: Asked = { runId, column, clock, spans, scale, ownScale };
  const parts = clock.parts;
  const one = Math.min(pick, Math.max(0, parts.length - 1));

  const recut = async (next: Spans) => {
    if (next === spans) return;
    setSpans(next); setError("");
    try {
      const got = (await api.checkTimeAxis(runId, column, next)).clock;
      if (got) setClock(got);
    } catch (e) { setError(String((e as Error).message)); }
  };
  const go = (fn: () => unknown) => { close(); void fn(); };

  const values = clock.picture.map((p) => p[1]);
  const lo = Math.min(...values), hi = Math.max(...values);
  const x = (row: number) => (row / Math.max(1, clock.rows)) * W;
  const y = (v: number) => H - 6 - ((v - lo) / (hi - lo || 1)) * (H - 24);
  const offered = parts.filter((p) => p.offered).length;
  const out = parts.map((p, i) => (p.offered ? 0 : i + 1)).filter(Boolean);
  const step = `${secondsText(clock.step * scale, lang)} s`;

  return (
    <fieldset className="sw-mode cp">
      <legend className="cp-head">{clockHeadline(clock, lang)}</legend>
      <svg className="cp-picture" viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" role="img" aria-label={t("cpPicture")}
        onClick={(e) => {
          if (!editing) return;
          const r = e.currentTarget.getBoundingClientRect();
          void recut(addCut(spans, ((e.clientX - r.left) / r.width) * clock.rows, clock.rows));
        }}>
        {parts.map((p, i) => (
          <rect key={i} className={`cp-band${i === one ? " picked" : ""}${i % 2 ? " odd" : ""}`} x={x(p.rows[0])} y={0}
            width={Math.max(1, x(p.rows[1]) - x(p.rows[0]))} height={H} onClick={() => setPick(i)} />
        ))}
        <polyline className="cp-line" points={clock.picture.map(([row, v]) => `${x(row)},${y(v)}`).join(" ")} />
        {parts.slice(1).map((p, i) => <line key={i} className="cp-cut" x1={x(p.rows[0])} x2={x(p.rows[0])} y1={0} y2={H} />)}
      </svg>
      {parts.length > 0 && (
        <div className="cp-table-wrap">
          <table className="vals cp-table">
            <thead><tr><th>{t("cpPart")}</th><th>{t("cpStart")}</th><th>{t("cpLength")}</th><th>{t("cpSamples")}</th></tr></thead>
            <tbody>
              {parts.map((p, i) => (
                <tr key={i} className={i === one ? "picked" : ""} onClick={() => setPick(i)}>
                  <td>{i + 1}</td>
                  <td className="num"><bdi dir="ltr">{momentText(p.start * scale, lang)}</bdi></td>
                  <td className="num"><bdi dir="ltr">{secondsText(p.length * scale, lang)} s</bdi></td>
                  <td className="num">{fmtNum(p.n, lang)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {out.length > 0 && <p className="hint">{t("cpNotOffered", { list: out.join(", ") })}</p>}
      {!parts.length && <p className="hint">{t("cpNone")}</p>}
      {!parts.length && !!rising?.length && (
        <p className="hint cp-rising">{t("cpRising")}{" "}
          {rising.slice(0, 12).map((c) => <button key={c} className="btn outline sm" onClick={() => choose(c)}>{c}</button>)}
        </p>
      )}
      {error && <p className="hint err">{error}</p>}

      <div className="cp-answers">
        {clock.wrap > 0 && <button className="btn primary cp-unwrap" onClick={() => go(() => unwrapped(asked))}>{t("cpUnwrap")}</button>}
        {parts.length === 1 && !clock.wrap && (
          <button className="btn primary cp-use" onClick={() => go(() => onlyPart(asked, 0))}>{t("cpUse")}</button>
        )}
        {offered > 1 && (
          <div className="cp-answer">
            <button className={`btn cp-compare ${clock.wrap ? "outline" : "primary"}`} onClick={() => go(() => compareParts(asked))}>{t("cpCompare")}</button>
            <span className="hint">{t("cpCompareHint")}</span>
          </div>
        )}
        {parts.length > 1 && (
          <div className="cp-answer">
            <span className="cp-one-row">
              <button className="btn outline cp-one" onClick={() => go(() => onlyPart(asked, one))}>{t("cpOne")}</button>
              <select className="cp-pick" aria-label={t("cpPart")} value={one} onChange={(e) => setPick(Number(e.target.value))}>
                {parts.map((_, i) => <option key={i} value={i}>{i + 1}</option>)}
              </select>
            </span>
            <span className="hint">{t("cpOneHint")}</span>
          </div>
        )}
        {parts.length > 1 && (
          <div className="cp-answer">
            <button className="btn outline cp-row" onClick={() => go(() => inRow(asked))}>{t("cpRow")}</button>
            <span className="hint">{t("cpRowHint", { name: t("cpSignal"), step })}</span>
          </div>
        )}
      </div>

      {parts.length > 0 && (
        <details className="cp-cuts" onToggle={(e) => setEditing((e.target as HTMLDetailsElement).open)}>
          <summary>{t("cpCuts")}</summary>
          <p className="hint">{t("cpCutsHint")}</p>
          {spans.slice(1).map(([a], i) => (
            <span key={`${i}:${a}`} className="cp-cut-row">
              <label>{t("cpCut", { k: i + 1 })}
                <input type="number" dir="ltr" className="cp-cut-at" defaultValue={a} min={1} max={clock.rows - 1}
                  onBlur={(e) => { const v = Number(e.target.value); if (v !== a) void recut(moveCut(spans, i, v, clock.rows)); }}
                  onKeyDown={(e) => { if (e.key === "Enter") e.currentTarget.blur(); }} />
              </label>
              <button className="iconbtn cp-cut-remove" aria-label={t("cpCutRemove", { k: i + 1 })} title={t("cpCutRemove", { k: i + 1 })}
                onClick={() => void recut(removeCut(spans, i))}>×</button>
            </span>
          ))}
        </details>
      )}
    </fieldset>
  );
}
