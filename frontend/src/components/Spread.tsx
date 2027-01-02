import { useEffect, useRef, useState, type ReactNode } from "react";
import { api, type JumpHere, type SpreadCurves } from "../api";
import { useT } from "../i18n";
import { nameIn } from "../i18n/drawn";
import { momentText } from "../moment";
import { levelDigits, levelsOf, pathOf, rangeOf, spreadRows, spreadTicks, spreadWindow, type SpreadRow } from "../spread";
import { useApp } from "../store";
import { plainLevel, whenSaid } from "../jumpHere";

/** The answer of *Why did this jump here?*, drawn: a row for each signal in the order of time - its own curve, over it the band in which it began, through them all the band of
 *  the jump asked about; the signal's other jumps behind, each laid by its own time. No line from one to another: an order is never drawn. What is said of a row
 *  (`said`): WhyHere.tsx; the rows and the window: spread.ts; the curves: svcore/spread.py. Each row is text before it is a picture, in the same order. */
export default function Spread({ r, said, onName }: { r: JumpHere; said: (row: SpreadRow) => ReactNode; onName: (id: string) => void }) {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const runs = useApp((s) => s.runs);
  const box = useRef<HTMLDivElement>(null);
  const [px, setPx] = useState(0);
  const [c, setC] = useState<SpreadCurves | null>(null);
  const [err, setErr] = useState("");
  const rows: SpreadRow[] = spreadRows(r), [a, b] = spreadWindow(r, rows), at = r.jump ? r.jump.t : (r.stretch[0] + r.stretch[1]) / 2;
  const ids = rows.length ? rows.map((x) => x.id) : [r.about.id];
  const others = (r.others?.jumps ?? []).filter((x) => !x.asked).map((x) => x.t);
  useEffect(() => {
    const el = box.current!;
    const ob = new ResizeObserver(() => setPx((was) => { const w = Math.round(el.clientWidth * (window.devicePixelRatio || 1)); return Math.abs(w - was) < 8 ? was : w; }));
    ob.observe(el);
    return () => ob.disconnect();
  }, []);
  useEffect(() => {
    if (!px) return;
    let gone = false;
    api.jumpCurves({ ids, at, others, a, b, px }).then((x) => { if (!gone) { setC(x); setErr(""); } }).catch((e) => { if (!gone) setErr(String((e as Error).message)); });
    return () => { gone = true; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [r, px]);
  const X = (s: number) => Math.min(1000, Math.max(0, ((s - at - a) / (b - a)) * 1000));
  const band = (lo: number, hi: number, cls: string) => <rect className={cls} x={X(lo)} width={Math.max(0.01, X(hi) - X(lo))} y={cls === "sp-asked" ? -2 : 3} height={cls === "sp-asked" ? 104 : 94} />;
  const info = (id: string) => runs.flatMap((x) => x.signals).find((x) => x.id === id);
  const picture = (id: string, row: SpreadRow | null) => {
    const d = c?.rows[id];
    const held = !!row?.of?.written || row?.change.kind === "state" || !!info(id)?.discrete;
    const range = d && rangeOf(d, a, b);
    return <svg viewBox="0 0 1000 100" preserveAspectRatio="none" aria-hidden="true" focusable="false">
      {r.jump ? band(r.jump.lo, r.jump.hi, "sp-asked") : band(r.stretch[0], r.stretch[1], "sp-stretch")}
      {row?.of && band(row.change.lo, row.change.hi, "sp-band")}
      {d && d.behind.map((p, k) => <path key={k} className="sp-behind" d={pathOf(p, a, b, range!, held)} />)}
      {d && <path className="sp-own" d={pathOf(d.own, a, b, range!, held)} />}
    </svg>;
  };
  const levels = (row: SpreadRow) => {
    const [u, v] = levelsOf(row.change, c?.rows[row.id]), names = info(row.id)?.labels;
    const n = levelDigits(u, v), say = (q: number) => names?.[String(q)] ?? plainLevel(q, lang, n);
    return `${say(u)} → ${say(v)}`;
  };
  const n = c?.drawn.length ?? 0, of = (r.others?.n ?? 1) - 1, name = nameIn(r.about.name);
  return <div className="sp" data-ready={c ? "1" : ""} data-window={`${at + a} ${at + b}`}>
    {err && <p className="hint err">{err}</p>}
    <ol className="sp-rows" aria-label={t("spRows")}>
      {rows.map((row) => <li key={row.id} className={`sp-row wh-row${row.of ? "" : " sp-mine"}`} data-name={row.name} data-group={row.of?.group ?? "asked"} data-said={row.of?.count.said}>
        <div className="sp-name">
          {row.of ? <button className="linklike wc-name" title={t("occDifferAdd")} onClick={() => onName(row.id)}><bdi>{row.name}</bdi></button> : <strong className="wc-name"><bdi>{row.name}</bdi></strong>}
          <bdi dir="ltr" className="num">{levels(row)}</bdi>
          <span className="num">{whenSaid(t, lang, row.change)}</span>
        </div>
        <div className="sp-draw" ref={row.of ? undefined : box}>{picture(row.id, row)}</div>
        <div className="sp-say">{said(row)}</div>
      </li>)}
      {!rows.length && <li className="sp-row sp-mine"><div className="sp-name"><strong className="wc-name"><bdi>{r.about.name}</bdi></strong></div>
        <div className="sp-draw" ref={box}>{picture(r.about.id, null)}</div><div className="sp-say"><span>{t("spStretch")}</span></div></li>}
    </ol>
    <div className="sp-row sp-axis" aria-hidden="true"><div /><div className="sp-ticks" dir="ltr">
      {spreadTicks(at + a, at + b, px && px < 420 ? 3 : 6).filter((s) => X(s) > 35 && X(s) < 965).map((s) => <span key={s} style={{ left: `${X(s) / 10}%` }}>{momentText(s, lang)}</span>)}</div><div /></div>
    {r.jump && <p className="hint sp-key" data-drawn={n} data-of={of}>
      {rows.length > 1 && <span><i className="sp-k-band" />{t("spBand")}</span>}
      <span><i className="sp-k-asked" />{t("spAsked", { name })}</span>
      {n > 0 && <span><i className="sp-k-behind" />{n < of ? t("spBehindSome", { n, of, name }) : n === 1 ? t("spBehindOne", { name }) : t("spBehind", { n, name })}</span>}
    </p>}
  </div>;
}
