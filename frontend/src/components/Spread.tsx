import { useEffect, useRef, useState, type ReactNode } from "react";
import type { JumpHere } from "../api";
import { useT } from "../i18n";
import { nameIn } from "../i18n/drawn";
import { Icon } from "../icons";
import { momentText } from "../moment";
import { behindOf, cutOf, laidBy, levelDigits, levelsOf, lonesOf, pathOf, rangeOf, spreadRows, spreadTicks, spreadWindow, type SpreadCurves, type SpreadRow } from "../spread";
import { useApp } from "../store";
import { plainLevel, whenSaid } from "../jumpHere";

/** The answer of *Why did this jump here?*, drawn: a row for each signal in the order of time - its own curve, over it the band in which it began, through them all the band of
 *  the jump asked about; the signal's other jumps behind, each laid by its own time. No line from one to another: an order is never drawn. What is said of a row
 *  (`said`): WhyHere.tsx; the rows and the window: spread.ts; the curves: svcore/spread.py. Each row is text before it is a picture, in the same order. */
export default function Spread({ r, c, said, onName }: { r: JumpHere; c: SpreadCurves; said: (row: SpreadRow) => { bold: string; line: string; rest: ReactNode }; onName: (id: string) => void }) {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const runs = useApp((s) => s.runs);
  const box = useRef<HTMLDivElement>(null);
  const [px, setPx] = useState(0);
  const rows: SpreadRow[] = spreadRows(r), [a, b] = spreadWindow(r, rows), at = r.jump ? r.jump.t : (r.stretch[0] + r.stretch[1]) / 2;
  const { at: others, state } = behindOf(r);
  const [open, setOpen] = useState<string[]>([]);              // the rows whose rest is shown (of this answer: WhyHere.tsx gives each its own)
  const turnRow = (id: string) => setOpen((was) => (was.includes(id) ? was.filter((x) => x !== id) : [...was, id]));
  useEffect(() => {
    const el = box.current!;
    const ob = new ResizeObserver(() => setPx((was) => { const w = Math.round(el.clientWidth); return Math.abs(w - was) < 8 ? was : w; }));
    ob.observe(el);
    return () => ob.disconnect();
  }, []);
  const X = (s: number) => Math.min(1000, Math.max(0, ((s - at - a) / (b - a)) * 1000));
  const band = (lo: number, hi: number, cls: string) => <rect className={cls} x={X(lo)} width={Math.max(0.01, X(hi) - X(lo))} y={cls === "sp-asked" ? -2 : 3} height={cls === "sp-asked" ? 104 : 94} />;
  const info = (id: string) => runs.flatMap((x) => x.signals).find((x) => x.id === id);
  const stateOf = (id: string, row: SpreadRow | null) => row?.change.kind === "state" || !!info(id)?.discrete;
  const heldOf = (id: string, row: SpreadRow | null) => !!row?.of?.written || stateOf(id, row);
  const picture = (id: string, row: SpreadRow | null) => {
    const d = c.rows[id];
    const held = heldOf(id, row);
    const range = rangeOf(d, a, b, stateOf(id, row)), lones = lonesOf(d.own, a, b, range);
    return <svg viewBox="0 0 1000 100" preserveAspectRatio="none" aria-hidden="true" focusable="false">
      {r.jump ? band(r.jump.lo, r.jump.hi, "sp-asked") : band(r.stretch[0], r.stretch[1], "sp-stretch")}
      {row?.of && band(row.change.lo, row.change.hi, row.change.lo === row.change.hi ? "sp-band at" : "sp-band")}
      {d.behind.map((p, k) => <path key={k} className="sp-behind" d={pathOf(p, a, b, range, held, laidBy(d, p))} />)}
      <path className="sp-own" d={pathOf(d.own, a, b, range, held)} />
      {lones && <><path className="sp-lone ring" d={lones} /><path className="sp-lone" d={lones} /></>}
    </svg>;
  };
  const levels = (row: SpreadRow): [string, string] => {
    const [u, v] = levelsOf(row.change, c.rows[row.id]), names = info(row.id)?.labels;
    const n = levelDigits(u, v), say = (q: number) => names?.[String(q)] ?? plainLevel(q, lang, n);
    return [say(u), say(v)];
  };
  const n = c.drawn.length, of = (r.others?.n ?? 1) - 1, name = nameIn(r.about.name);
  const cut = rows.some((x) => cutOf(c.rows[x.id], a, b, rangeOf(c.rows[x.id], a, b, stateOf(x.id, x))));
  const behind = () => {
    if (state && !others.length) return of === 1 ? t("spBehindNoneOne", { name }) : t("spBehindNone", { of, name });
    if (state && n < of) { const [u, v] = levels(rows.find((x) => !x.of)!); return t("spBehindState", { n, of, name, a: nameIn(u), b: nameIn(v) }); }
    // (the answer lists some hundreds at the most: of more than that, those drawn need not be the nearest)
    const byTime = state || !!c.rows[r.about.id].turn, one = n === 1 && n === of, how = t(byTime ? one ? "spLaidTimeOne" : "spLaidTime" : one ? "spLaidStartOne" : "spLaidStart");
    return n < of ? t(of < r.others!.jumps.length ? "spBehindSome" : "spBehindFew", { n, of, name, how }) : one ? t("spBehindOne", { name, how }) : t("spBehind", { n, name, how });
  };
  return <div className="sp" data-ready="1" data-window={`${at + a} ${at + b}`}>
    <ol className="sp-rows" aria-label={t("spRows")}>
      {rows.map((row) => { const { bold, line, rest } = said(row), on = open.includes(row.id); return <li key={row.id} className={`sp-row wh-row${row.of ? "" : " sp-mine"}${rest ? " sp-more-of" : ""}`} data-name={row.name} data-group={row.of?.group ?? "asked"} data-said={row.of?.count.said}
        onClick={(e) => { if (rest && !(e.target as Element).closest("button, a, .sp-rest") && !window.getSelection()?.toString()) turnRow(row.id); }}>
        <div className="sp-name">
          {row.of ? <button className="linklike wc-name" title={t("occDifferAdd")} onClick={() => onName(row.id)}><bdi>{row.name}</bdi></button> : <strong className="wc-name"><bdi>{row.name}</bdi></strong>}
          <bdi dir="ltr" className="num">{levels(row).join(" → ")}</bdi>
          <span className="num">{whenSaid(t, lang, row.change)}</span>
        </div>
        <div className="sp-draw" ref={row.of ? undefined : box}>{picture(row.id, row)}</div>
        <div className="sp-say">
          <strong className="wh-rel">{bold}</strong>
          {line && <span className="sp-line">{line}</span>}
          {rest && <button className="linklike sp-more" aria-expanded={on} aria-label={t("spMoreOf", { name: nameIn(row.name) })} onClick={() => turnRow(row.id)}>{t("spMore")}<Icon.Chevron className={on ? "up" : ""} aria-hidden="true" /></button>}
          {rest && on && <div className="sp-rest">{rest}</div>}
        </div>
      </li>; })}
      {!rows.length && <li className="sp-row sp-mine"><div className="sp-name"><strong className="wc-name"><bdi>{r.about.name}</bdi></strong></div>
        <div className="sp-draw" ref={box}>{picture(r.about.id, null)}</div><div className="sp-say"><span>{t("spStretch")}</span></div></li>}
    </ol>
    <div className="sp-row sp-axis" aria-hidden="true"><div /><div className="sp-ticks" dir="ltr">
      {spreadTicks(at + a, at + b, px && px < 420 ? 3 : 6).filter((s) => X(s) > 35 && X(s) < 965).map((s) => <span key={s} style={{ left: `${X(s) / 10}%` }}>{momentText(s, lang)}</span>)}</div><div /></div>
    {r.jump && <p className="hint sp-key" data-drawn={n} data-of={of}>
      {rows.length > 1 && <span><i className="sp-k-band" />{t("spBand")}</span>}
      <span><i className="sp-k-asked" />{t("spAsked", { name })}</span>
      {of > 0 && <span>{n > 0 && <i className="sp-k-behind" />}{behind()}{cut && ` ${t("spCut")}`}</span>}
    </p>}
  </div>;
}
