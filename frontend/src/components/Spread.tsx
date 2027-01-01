import { useEffect, useRef, useState } from "react";
import { api, type JumpHere, type SpreadCurves, type SpreadPiece } from "../api";
import { fmtNum, useT } from "../i18n";
import { ltrIn, nameIn } from "../i18n/drawn";
import { countSaid, firstSaid, reasonSaid, relSaid, whySaid } from "../jumpHere";
import { momentText } from "../moment";
import { headNames, spreadRows, spreadWindow, steps } from "../spread";
import { actions, useApp } from "../store";

const TOP = 12, FOOT = 26;                     // of a row's picture; the seconds under them all

/** The path of a piece; held: it stays until its next value. */
function path(p: SpreadPiece, x: (t: number) => number, y: (v: number) => number, held: boolean, end: number): string {
  let d = "", on = false, last = 0;
  p.t.forEach((t, i) => {
    const v = p.y[i];
    if (v === null) { on = false; return; }
    const X = x(t).toFixed(1), Y = y(v).toFixed(1);
    d += !on ? `M${X} ${Y}` : held ? `H${X}V${Y}` : `L${X} ${Y}`;
    on = true; last = t;
  });
  return held && on && last < end ? `${d}H${x(end).toFixed(1)}` : d;
}

/** The answer of *Why did this jump here?*, drawn: a row for each signal in the order they moved, one line stepping through their beginnings (a band where the order
 *  is not known), the signal's other jumps behind in grey. What may be said: jumpHere.ts; where the line may step: spread.ts; the curves: svcore/spread.py. */
export default function Spread({ r }: { r: JumpHere }) {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const box = useRef<HTMLDivElement>(null);
  const [size, setSize] = useState({ w: 0, h: 0 });
  const [c, setC] = useState<SpreadCurves | null>(null);
  const rows = spreadRows(r), groups = steps(rows), [a, b] = spreadWindow(r, rows), at = r.jump!.t;
  const others = (r.others?.jumps ?? []).filter((x) => !x.asked).map((x) => x.t);
  useEffect(() => {
    const el = box.current!;
    const ob = new ResizeObserver(() => setSize({ w: el.clientWidth, h: el.clientHeight }));
    ob.observe(el);
    return () => ob.disconnect();
  }, []);
  const px = Math.round(size.w);
  useEffect(() => {
    if (!px) return;
    let gone = false;
    api.jumpCurves({ ids: rows.map((x) => x.id), at, others, a, b, px }).then((x) => { if (!gone) setC(x); }).catch(() => undefined);
    return () => { gone = true; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [r, px]);
  const H = size.h ? (size.h - FOOT) / rows.length : 0;
  const x = (s: number) => ((s - a) / (b - a)) * size.w;
  const num = (v: number) => ltrIn(fmtNum(v, lang, 4));
  const names = headNames(r, groups);
  const list = names.map((g) => g.map(nameIn).reduce((p, q) => t("spAnd", { a: p, b: q }))).reduce((p, q) => (p ? t("spThen", { a: p, b: q }) : q), "");
  const first = firstSaid(t, lang, r);
  const n = c?.drawn.length ?? 0, of = (r.others?.n ?? 1) - 1, name = nameIn(r.about.name);
  const ticks = (() => {
    const raw = (b - a) / 6, p = 10 ** Math.floor(Math.log10(raw)), step = [1, 2, 5, 10].map((m) => m * p).find((s) => s >= raw)!;
    const out: number[] = [];
    for (let k = Math.ceil((at + a) / step); k * step <= at + b; k++) out.push(k * step);
    return out;
  })();
  const draw = (row: (typeof rows)[number], i: number) => {
    const d = c?.rows[row.id];
    if (!d || !H) return null;
    let lo = Infinity, hi = -Infinity;
    for (const p of [d.own, ...d.behind]) p.y.forEach((v, k) => { if (v !== null && p.t[k] >= a && p.t[k] <= b) { lo = Math.min(lo, v); hi = Math.max(hi, v); } });
    if (!(hi > lo)) { lo -= 1; hi += 1; }
    const y0 = i * H + TOP, y1 = (i + 1) * H - TOP, y = (v: number) => y1 - ((v - lo) / (hi - lo)) * (y1 - y0);
    const held = !!row.of?.written || row.change.kind === "state";
    return <g key={row.id} className={row.of ? "sp-row" : "sp-row sp-mine"}>
      {d.behind.map((p, k) => <path key={k} className="sp-behind" d={path(p, x, y, held, b)} />)}
      <path className="sp-own" d={path(d.own, x, y, held, b)} />
    </g>;
  };
  let k = 0;
  const marks = groups.map((g) => {
    const from = k; k += g.length;
    const lo = Math.min(...g.map((q) => q.change.lo)) - at, hi = Math.max(...g.map((q) => q.change.hi)) - at;
    const one = g.length === 1 ? g[0].change.t - at : null;
    return { g, from, to: k, lo, hi, left: x(one ?? lo), right: x(one ?? hi), one };
  });
  return <section className="sp" data-groups={groups.map((g) => g.map((q) => q.name).join("+")).join(" > ")} data-ready={c ? "1" : ""}>
    <h2 className="sp-head">{list ? t("spHead", { list, name }) : first}</h2>
    {list && <p className="sp-sub">{first}</p>}
    <div className="sp-card" style={{ ["--rows" as string]: rows.length }}>
      <ol className="sp-rows">{rows.map((row) => <li key={row.id} className="sp-li" data-name={row.name} data-group={row.of?.group ?? "asked"}>
        <div className="sp-name">
          {row.of ? <button className="linklike wc-name" onClick={() => actions.addSignalsToOneNewPlot([row.id])}><bdi>{row.name}</bdi></button> : <strong><bdi>{row.name}</bdi></strong>}
          <span className="num">{t("stAt", { t: momentText(row.change.t, lang) })}</span>
          <span className="num">{t("spLevels", { a: num(row.change.before), b: num(row.change.after) })}</span>
        </div>
        <div className="sp-say">
          <strong>{row.of ? relSaid(t, lang, row.of) : t("spHere")}</strong>
          {row.of && [whySaid(t, lang, r, row.of), reasonSaid(t, lang, row.of), row.of.tier === 1 ? "" : countSaid(t, row.of, true)].filter(Boolean).map((s, i) => <span key={i}>{s}</span>)}
        </div>
      </li>)}</ol>
      <div className="sp-draw" ref={box} dir="ltr">
        {size.w > 0 && <svg width={size.w} height={size.h} aria-hidden="true">
          {rows.map((_, i) => i > 0 && <line key={i} className="sp-base" x1={0} x2={size.w} y1={i * H} y2={i * H} />)}
          {marks.map((m, i) => <rect key={i} className={m.one === null ? "sp-band sp-untold" : "sp-band"} x={x(m.lo)} width={Math.max(0, x(m.hi) - x(m.lo))} y={m.from * H + 4} height={(m.to - m.from) * H - 8} />)}
          {rows.map(draw)}
          {marks.map((m, i) => <g key={i} className="sp-line">
            {m.one !== null && <><line x1={m.left} x2={m.left} y1={m.from * H + 8} y2={m.to * H - 8} /><circle cx={m.left} cy={m.from * H + 8} r={4} /></>}
            {i > 0 && <line x1={marks[i - 1].right} y1={m.from * H - 8} x2={m.left} y2={m.from * H + 8} />}
          </g>)}
          {ticks.map((s) => <text key={s} className="sp-tick" x={x(s - at)} y={size.h - 6} textAnchor="middle">{momentText(Number(s.toPrecision(12)), lang)}</text>)}
        </svg>}
      </div>
    </div>
    {of > 0 && <p className="hint sp-key"><span className="sp-k-own" />{t("spThis")}<span className="sp-k-behind" />{n < of ? t("spBehindSome", { n, of, name }) : n === 1 ? t("spBehindOne", { name }) : t("spBehind", { n, name })}</p>}
  </section>;
}
