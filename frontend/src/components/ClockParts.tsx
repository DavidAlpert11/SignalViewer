import { useLayoutEffect, useRef, useState } from "react";
import { api, type ClockRead } from "../api";
import { useApp } from "../store";
import { fmtNum, useT } from "../i18n";
import { momentFull, momentText } from "../moment";
import { addSpan, clockHeadline, compareParts, inRow, markSpan, moveEnd, onlyPart, removeSpan, said, spansOf, unwrapped, type Asked, type Spans } from "../clockParts";

const W = 1000, H = 120;

/** The Time axis dialog's part for a clock that starts again: the column as a small picture with its stretches (grey:
 *  in none of them), the stretches in a table, and the three answers. `found` is what the server saw; a stretch marked
 *  by hand - dragged on the picture, or its two samples written - is measured again. */
export default function ClockParts({ runId, column, found, rising, choose, scale, ownScale, close }:
  { runId: string; column: string | null; found: ClockRead; rising?: string[]; choose: (column: string) => void; scale: number; ownScale: number; close: () => void }) {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const [clock, setClock] = useState(found);
  const [spans, setSpans] = useState<Spans>(() => spansOf(found));
  const [pick, setPick] = useState(() => Math.max(0, found.parts.findIndex((p) => p.offered)));
  const [error, setError] = useState("");
  const [byHand, setByHand] = useState(false);
  const [drag, setDrag] = useState<[number, number] | null>(null);
  const [waits, setWaits] = useState(false);
  const turn = useRef(0);
  // what the answers use: a sample just typed is still being measured when its answer is pressed - they wait for it
  const now = useRef({ clock, spans, one: 0 });
  const measured = useRef<Promise<boolean>>(Promise.resolve(true));
  const parts = clock.parts;
  const one = Math.min(pick, Math.max(0, parts.length - 1));

  useLayoutEffect(() => { now.current = { clock, spans, one }; });
  const open = useRef(true);
  useLayoutEffect(() => { open.current = true; return () => { open.current = false; }; }, []);
  const mark = (next: { spans: Spans; at: number } | null) => { if (next) measured.current = measure(next); return measured.current; };
  /** false: it could not be measured (said here). */
  const measure = async (next: { spans: Spans; at: number }): Promise<boolean> => {
    const mine = ++turn.current;
    setError(""); setWaits(true);
    try {
      const got = (await api.checkTimeAxis(runId, column, next.spans)).clock;
      if (mine !== turn.current || !got) return true;               // (a later mark was asked meanwhile: its answer counts)
      setClock(got); setSpans(spansOf(got)); setPick(next.at); setByHand(true);
      return true;
    } catch (e) { if (mine === turn.current) setError(String((e as Error).message)); return false; }
    finally { if (mine === turn.current) setWaits(false); }
  };
  const go = async (fn: (asked: Asked, one: number) => Promise<unknown> | undefined) => {
    if (!(await measured.current)) { measured.current = Promise.resolve(true); return; }      // said here, and still open
    await new Promise((r) => window.setTimeout(r, 0));             // (drawn: `now` is the measured one)
    if (!open.current) return;                                     // closed meanwhile: not wanted any more
    const { one: k, ...as } = now.current;
    close();
    void said(() => fn({ runId, column, ...as, scale, ownScale }, k));
  };
  const rowAt = (e: React.PointerEvent<SVGSVGElement>) => {
    const r = e.currentTarget.getBoundingClientRect();
    return Math.min(1, Math.max(0, (e.clientX - r.left) / r.width)) * clock.rows;
  };
  const dragged = (e: React.PointerEvent<SVGSVGElement>) => {
    if (!drag) return;
    const to = rowAt(e), px = (Math.abs(to - drag[0]) / clock.rows) * e.currentTarget.getBoundingClientRect().width;
    setDrag(null);
    if (px >= 4) { void mark(markSpan(spans, drag[0], to, clock.rows)); return; }
    const hit = parts.findIndex((p) => to >= p.rows[0] && to < p.rows[1]);
    if (hit >= 0) setPick(hit);
  };

  const values = clock.picture.map((p) => p[1]);
  const lo = Math.min(...values), hi = Math.max(...values);
  const x = (row: number) => (row / Math.max(1, clock.rows)) * W;
  const y = (v: number) => H - 6 - ((v - lo) / (hi - lo || 1)) * (H - 24);
  const offered = parts.filter((p) => p.offered).length;
  const out = parts.map((p, i) => (p.offered || p.n < 2 ? 0 : i + 1)).filter(Boolean);
  const still = parts.map((p, i) => (p.n < 2 ? i + 1 : 0)).filter(Boolean);
  const line = (points: [number, number][]) => points.map(([row, v]) => `${x(row)},${y(v)}`).join(" ");
  const left = parts.map((p, i) => ({ i, n: parts[i].n < 2 ? 0 : p.left ?? 0 })).filter((p) => p.n > 0);
  const step = momentFull(clock.step * scale, lang);

  return (
    <fieldset className="sw-mode cp" aria-busy={waits}>
      <legend className="cp-head">{byHand
        ? t(parts.length === 1 ? "cpMarked1" : "cpMarked", { n: fmtNum(clock.inside, lang), total: fmtNum(clock.total, lang), p: parts.length })
        : clockHeadline(clock, lang)}</legend>
      <svg className="cp-picture" viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" role="img" aria-label={t("cpPicture")}
        onPointerDown={(e) => { if (e.button === 0) { e.currentTarget.setPointerCapture(e.pointerId); const r = rowAt(e); setDrag([r, r]); } }}
        onPointerMove={(e) => { if (drag) setDrag([drag[0], rowAt(e)]); }} onPointerUp={dragged} onPointerCancel={() => setDrag(null)}>
        {parts.map((p, i) => (
          <rect key={i} className={`cp-band${i === one ? " picked" : ""}`} x={x(p.rows[0])} y={0}
            width={Math.max(1, x(p.rows[1]) - x(p.rows[0]))} height={H} />
        ))}
        <polyline className="cp-line out" points={line(clock.picture)} />
        {parts.map((p, i) => <polyline key={i} className="cp-line" points={line(clock.picture.filter(([row]) => row >= p.rows[0] && row < p.rows[1]))} />)}
        {parts.flatMap((p) => p.rows).filter((r) => r > 0 && r < clock.rows).map((r, i) => <line key={i} className="cp-cut" x1={x(r)} x2={x(r)} y1={0} y2={H} />)}
        {drag && <rect className="cp-drag" x={x(Math.min(...drag))} y={0} width={x(Math.abs(drag[1] - drag[0]))} height={H} />}
      </svg>
      {!parts.length && <p className="hint">{t("cpNone")}</p>}
      <p className="hint cp-how">{t("cpMarkHint")}</p>
      {parts.length > 0 && (
        <div className="cp-table-wrap">
          <table className="vals cp-table">
            <thead><tr><th>{t("cpPart")}</th><th>{t("cpFirst")}</th><th>{t("cpLast")}</th><th>{t("cpStart")}</th><th>{t("cpLength")}</th><th>{t("cpSamples")}</th><th aria-label={t("cpRemoveCol")} /></tr></thead>
            <tbody>
              {parts.map((p, i) => (
                <tr key={i} className={i === one ? "picked" : ""} onClick={() => setPick(i)}>
                  <td>{i + 1}</td>
                  {(["first", "last"] as const).map((end) => {
                    const now = end === "first" ? p.rows[0] : p.rows[1] - 1;
                    return (
                      <td key={`${end}${now}`}><input type="number" dir="ltr" className={`cp-${end}`} defaultValue={now} min={0} max={clock.rows - 1}
                        aria-label={t(end === "first" ? "cpFirstOf" : "cpLastOf", { k: i + 1 })}
                        onBlur={(e) => { const v = Number(e.target.value); if (e.target.value && v !== now) void mark(moveEnd(spans, i, end, v, clock.rows)); }}
                        onKeyDown={(e) => { if (e.key === "Enter") { e.preventDefault(); e.currentTarget.blur(); } }} /></td>
                    );
                  })}
                  <td className="num"><bdi dir="ltr">{momentText(p.start * scale, lang)}</bdi></td>
                  <td className="num"><bdi>{momentFull(p.length * scale, lang, 4)}</bdi></td>
                  <td className="num">{fmtNum(p.n, lang)}</td>
                  <td><button className="iconbtn cp-remove" aria-label={t("cpRemove", { k: i + 1 })} title={t("cpRemove", { k: i + 1 })}
                    onClick={(e) => { e.stopPropagation(); void mark({ spans: removeSpan(spans, i), at: Math.max(0, i - 1) }); }}>×</button></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {!!clock.more && <p className="hint">{t("cpMore", { n: fmtNum(parts.length, lang), more: fmtNum(clock.more, lang) })}</p>}
      {still.length > 0 && <p className="hint err cp-still">{t("cpStill", { list: still.join(", ") })}</p>}
      {out.length > 0 && <p className="hint">{t("cpNotOffered", { list: out.length > 40 ? `${out.slice(0, 40).join(", ")}…` : out.join(", ") })}</p>}
      <div className="cp-by-hand">
        <button className="btn outline sm cp-add" onClick={() => void mark(addSpan(spans, clock.rows))}>{t("cpAdd")}</button>
        {byHand && <button className="btn outline sm cp-found" onClick={() => {
          turn.current++; setWaits(false); setClock(found); setSpans(spansOf(found)); setPick(0); setByHand(false); setError("");
        }}>{t("cpFound")}</button>}
      </div>
      {left.length > 0 && <p className="hint cp-left">{left.slice(0, 5).map((p) => t("cpLeft", { k: p.i + 1, n: fmtNum(p.n, lang) })).join(" ")}</p>}
      {!parts.length && !!rising?.length && (
        <p className="hint cp-rising">{t("cpRising")}{" "}
          {rising.slice(0, 12).map((c) => <button key={c} className="btn outline sm" onClick={() => choose(c)}>{c}</button>)}
        </p>
      )}
      {error && <p className="hint err">{error}</p>}

      <div className="cp-answers">
        {clock.wrap > 0 && <button className="btn primary cp-unwrap" onClick={() => go((a) => unwrapped(a))}>{t("cpUnwrap")}</button>}
        {parts.length === 1 && !clock.wrap && (
          <button className="btn primary cp-use" disabled={still.length > 0} onClick={() => go((a) => onlyPart(a, 0))}>{t("cpUse")}</button>
        )}
        {offered > 1 && (
          <div className="cp-answer">
            <button className={`btn cp-compare ${clock.wrap ? "outline" : "primary"}`} onClick={() => go((a) => compareParts(a))}>{t("cpCompare")}</button>
            <span className="hint">{t("cpCompareHint")}</span>
          </div>
        )}
        {parts.length > 1 && (
          <div className="cp-answer">
            <span className="cp-one-row">
              <button className="btn outline cp-one" disabled={still.includes(one + 1)} onClick={() => go((a, k) => onlyPart(a, k))}>{t("cpOne")}</button>
              <select className="cp-pick" aria-label={t("cpPart")} value={one} onChange={(e) => setPick(Number(e.target.value))}>
                {parts.map((_, i) => <option key={i} value={i}>{i + 1}</option>)}
              </select>
            </span>
            <span className="hint">{t("cpOneHint")}</span>
          </div>
        )}
        {parts.length > 1 && (
          <div className="cp-answer">
            <button className="btn outline cp-row" disabled={still.length > 0} onClick={() => go((a) => inRow(a))}>{t("cpRow")}</button>
            <span className="hint">{t("cpRowHint", { name: t("cpSignal"), step })}</span>
          </div>
        )}
      </div>
    </fieldset>
  );
}
