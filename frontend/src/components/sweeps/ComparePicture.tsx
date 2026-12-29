/* FIN-1 B1: every combination of the studies compared, the goal along one parameter - a colour and a shape for each study, full where
   the limits are met, hollow where one is broken, the best ringed. A path for each kind: thousands of points are a few elements. */
import { useState } from "react";
import { useT } from "../../i18n";
import { letter, nice, num, type Comparison, type Point } from "../../sweeps/compareStudies";
import { niceTicks } from "../../sweeps/scales";

const W = 520, H = 360, PAD = { l: 62, r: 14, t: 26, b: 42 };
const MARKS = [
  (x: number, y: number, r: number) => `M${x - r} ${y}a${r} ${r} 0 1 0 ${2 * r} 0a${r} ${r} 0 1 0 ${-2 * r} 0z`,
  (x: number, y: number, r: number) => `M${x - r} ${y - r}h${2 * r}v${2 * r}h${-2 * r}z`,
  (x: number, y: number, r: number) => `M${x} ${y - 1.3 * r}L${x + 1.2 * r} ${y + r}H${x - 1.2 * r}z`,
];
/** A study's own mark: its shape in its colour (also in the table's head). */
export function StudyMark({ i }: { i: number }) {
  return <svg className="stc-mark" data-of={i} viewBox="0 0 14 14" aria-hidden="true"><path className="stc-pt met" d={MARKS[i](7, 7, 4.5)} /></svg>;
}

const spread = (vs: number[], by: number): [number, number] => {
  let lo = Infinity, hi = -Infinity;
  for (const v of vs) { if (v < lo) lo = v; if (v > hi) hi = v; }
  const pad = (hi - lo) * by || Math.abs(lo) * 0.05 || 1;
  return [lo - pad, hi + pad];
};

export default function ComparePicture({ d }: { d: Comparison }) {
  const t = useT();
  const p = d.picture, names = Object.keys(p.params);
  const [along, setAlong] = useState("");
  const x = names.includes(along) ? along : names[0];
  if (!x) return p.why && p.why !== "one" ? <p className="hint stc-no-pic">{t(`stcPic_${p.why}` as Parameters<typeof t>[0])}</p> : null;
  const of = p.params[x], every = of.flat();
  const [x0, x1] = spread(every.map((q) => q[0]), 0.05), [y0, y1] = spread(every.map((q) => q[1]), 0.06);
  const sx = (v: number) => +(PAD.l + (v - x0) / (x1 - x0) * (W - PAD.l - PAD.r)).toFixed(1), sy = (v: number) => +(H - PAD.b - (v - y0) / (y1 - y0) * (H - PAD.t - PAD.b)).toFixed(1);
  const path = (i: number, pts: Point[]) => pts.map((q) => MARKS[i](sx(q[0]), sy(q[1]), 3.6)).join("");
  const off = p.not_drawn.map((n, i) => (n ? `${letter(i)} ${n}` : "")).filter(Boolean);
  return (
    <figure className="stc-pic" data-along={x} data-points={every.length}>
      <figcaption>
        <h3>{t("stcPicture")}</h3>
        <label>{t("stcAlong")} <select value={x} onChange={(e) => setAlong(e.target.value)}>{names.map((n) => <option key={n} value={n}>{n}</option>)}</select></label>
      </figcaption>
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`${t("stcPicture")}: ${nice(p.goal)}, ${x}`}>
        {niceTicks(x0, x1).map((v) => <g key={`x${v}`}><line className="cp-grid" x1={sx(v)} x2={sx(v)} y1={PAD.t} y2={H - PAD.b} /><text className="cp-tick" x={sx(v)} y={H - PAD.b + 15} textAnchor="middle">{num(v)}</text></g>)}
        {niceTicks(y0, y1).map((v) => <g key={`y${v}`}><line className="cp-grid" x1={PAD.l} x2={W - PAD.r} y1={sy(v)} y2={sy(v)} /><text className="cp-tick" x={PAD.l - 6} y={sy(v) + 4} textAnchor="end">{num(v)}</text></g>)}
        <text className="cp-tick stc-axis" x={(W + PAD.l) / 2} y={H - 6} textAnchor="middle">{x}</text>
        <text className="cp-tick stc-axis" x={PAD.l} y={14} textAnchor="start">{nice(p.goal)}</text>
        {of.map((pts, i) => <g key={i} className="stc-of" data-of={i} data-points={pts.length}>
          <path className="stc-pt" d={path(i, pts.filter((q) => !q[2]))} /><path className="stc-pt met" d={path(i, pts.filter((q) => q[2]))} />
        </g>)}
        {d.studies.map((s, i) => {
          const v = s.best?.meets ? s.best.values[x] : null, g = s.best?.goal;
          return typeof v === "number" && typeof g === "number" ? <g key={i} data-of={i}><circle className="stc-ring" cx={sx(v)} cy={sy(g)} r={9} /><title>{`${letter(i)} ${num(v)}, ${num(g)}`}</title></g> : null;
        })}
      </svg>
      <div className="stc-legend">
        {d.studies.map((s, i) => (of[i]?.length ? <span key={i}><StudyMark i={i} /> <b>{letter(i)}</b> <bdi>{s.name}</bdi></span> : null))}
      </div>
      <p className="hint">{t("stcPicMet")} · {t("stcPicBroken")} · {t("stcPicBest")}{off.length > 0 && <><br />{t("stcPicMissing", { list: off.join(", ") })}</>}</p>
    </figure>
  );
}
