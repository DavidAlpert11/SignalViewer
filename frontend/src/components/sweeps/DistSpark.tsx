/* R48-A3: a column's distribution on the whole table (the server's histogram: an output over every run, a
   parameter over every set), small, in the Goal step's Range column - with the goal's at-least / at-most limits
   drawn on it, so a limit is not chosen blind. Every bin with a run in it is drawn at least one pixel high: a lone
   extreme run still shows (CLAUDE.md: no point is ever left out of a picture). */
import { useT } from "../../i18n";
import { fmtValue } from "../../sweeps/scales";

export interface DistData { lo: number; hi: number; counts: number[]; of: "runs" | "sets"; n: number }

const W = 120, H = 22;

export default function DistSpark({ dist, atLeast, atMost, col }: { dist: DistData; atLeast: number | null; atMost: number | null; col: string }) {
  const t = useT();
  const { lo, hi, counts } = dist;
  const peak = Math.max(1, ...counts);
  const bw = W / counts.length;
  const x = (v: number) => Math.max(0, Math.min(W, ((v - lo) / (hi - lo)) * W));
  // a bin is inside the limits when its middle is (the bars outside are dimmed)
  const inside = (i: number) => {
    const mid = lo + ((i + 0.5) / counts.length) * (hi - lo);
    return (atLeast === null || mid >= atLeast) && (atMost === null || mid <= atMost);
  };
  const tip = t(dist.of === "runs" ? "swDistRunsHint" : "swDistSetsHint", { c: col, n: dist.n.toLocaleString(), lo: fmtValue(lo), hi: fmtValue(hi) });
  const line = (v: number, key: string) => {
    const off = v < lo || v > hi;                      // a limit beyond every value: drawn at the end it passes
    return <line key={key} className={`sw-dist-limit${off ? " off" : ""}`} x1={x(v)} x2={x(v)} y1={0} y2={H} />;
  };
  return (
    <svg className="sw-dist" width={W} height={H} viewBox={`0 0 ${W} ${H}`} style={{ direction: "ltr" }} role="img" aria-label={tip} data-col={col}>
      <title>{tip}</title>
      {counts.map((n, i) => (n > 0 ? (
        <rect key={i} className={inside(i) ? "in" : "out"} x={i * bw + 0.5} width={Math.max(1, bw - 1)}
          y={H - Math.max(1, (n / peak) * (H - 2))} height={Math.max(1, (n / peak) * (H - 2))} />
      ) : null))}
      {atLeast !== null && line(atLeast, "lo")}
      {atMost !== null && line(atMost, "hi")}
    </svg>
  );
}
