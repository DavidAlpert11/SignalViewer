/* SWP-1: under the answer - what the rounds so far reached of the limits (svcore/reach.py): how many combinations meet all of
   them; none: the nearest one, how far it is from each limit, which keeps it out most and whether it came nearer. The
   rounds one by one are behind a line. */
import { fmtInt, fmtNum, useT } from "../../i18n";
import { marked } from "../../i18n/drawn";
import { useApp } from "../../store";
import { limitSaid } from "../../sweeps/rowWhy";
import type { LimitReach, LoopProgress, Reach } from "../../sweeps/studyTypes";

const named = (x: LimitReach) => marked`\u2066${x.table ? `${x.table}: ` : ""}${x.limit}\u2069`;
const set = (v: Record<string, unknown>) => Object.entries(v).map(([k, x]) => `${k} ${typeof x === "number" ? fmtNum(x, "en", 5) : String(x)}`).join(", ");

const W = 200, H = 56, L = 34, B = 12;
/** RES-1: the best so far while nothing meets the limits - how far the nearest is from them, round by round, with its numbers. */
function Nearer({ rounds }: { rounds: Reach["rounds"] }) {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const got = rounds.filter((x) => x.total !== null) as { round: number; total: number }[];
  if (got.length < 2) return null;
  const top = Math.max(...got.map((x) => x.total)) || 1, x0 = got[0].round, span = got[got.length - 1].round - x0 || 1;
  const x = (k: number) => L + ((k - x0) / span) * (W - L - 6), y = (v: number) => 5 + (1 - v / top) * (H - B - 8);
  const num = (v: number) => fmtNum(v, lang, 2);
  return (
    <svg className="rn-nearer" width={W} height={H} viewBox={`0 0 ${W} ${H}`} role="img" aria-label={t("plNearerChart")}>
      <title>{t("plDistances")}</title>
      {[top, 0].map((v) => <g key={v}><line x1={L} x2={W - 4} y1={y(v)} y2={y(v)} stroke="var(--line)" /><text x={L - 4} y={y(v) + 3} textAnchor="end">{num(v)}</text></g>)}
      <polyline fill="none" stroke="var(--warn)" strokeWidth="2" strokeLinejoin="round" points={got.map((q) => `${x(q.round)},${y(q.total)}`).join(" ")} />
      {got.map((q) => <circle key={q.round} cx={x(q.round)} cy={y(q.total)} r="2.5" fill="var(--warn)" />)}
      <text x={x(x0)} y={H - 1} textAnchor="start">{x0}</text><text x={x(x0 + span)} y={H - 1} textAnchor="end">{x0 + span}</text>
    </svg>
  );
}

export default function ReachSaid({ p }: { p: LoopProgress }) {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const r: Reach | null | undefined = p.reach;
  // nothing came back at all: that is what is said (RoundNotices), not that no combination meets the limits
  if (!r || !r.rounds.length || !(p.runs.done + (p.written?.there ?? 0))) return null;
  const now = r.rounds[r.rounds.length - 1], before = r.rounds[r.rounds.length - 2];
  const top = r.closest, none = !r.meets, solveless = p.state === "no_solution";
  const worst = top && top.blocks !== null ? top.limits[top.blocks] : null;
  const far = Math.max(1, ...(top?.limits.map((x) => x.far ?? 0) ?? []));
  const head = solveless ? t("plNoSolution", { limit: worst ? named(worst) : t("plBlockedAny") })
    : none ? t("plNoneMeets", { of: fmtInt(r.sets, lang) })
      : t(r.meets === 1 ? "plMeetsOne" : "plMeets", { n: fmtInt(r.meets, lang), of: fmtInt(r.sets, lang), here: fmtInt(now.here, lang), k: now.round });
  return (
    <div className={`rn-reach${none ? " none" : ""}`} data-meets={r.meets} data-sets={r.sets} data-round={now.round}>
      <p className={`rn-reach-head${solveless ? " lp-state no_solution" : ""}`} role="status">{head}
        {none && now.nearer !== null && before && <> <span className="rn-reach-trend" data-nearer={now.nearer ? "1" : "0"}>{t(now.nearer ? "plNearer" : "plNotNearer", { k: before.round })}</span></>}</p>
      {none && r.rounds.length > 1 && <Nearer rounds={r.rounds} />}
      {none && !top && <p className="card-meta rn-reach-set">{t("plNoneKnown")}</p>}
      {none && top && <>
        <p className="card-meta rn-reach-set">{t("plNearest", { k: top.round })} <bdi dir="ltr">{set(top.values)}</bdi></p>
        <ul className="rn-reach-limits">{top.limits.map((x, i) => (
          <li key={`${x.table ?? ""}${x.limit}`} data-far={x.far ?? ""} className={top.blocks === i ? "blocks" : ""}>
            <bdi dir="ltr" className="rn-reach-name">{x.table ? `${x.table}: ` : ""}{x.limit}</bdi>
            <span className="rn-reach-bar" aria-hidden="true"><i style={{ width: `${Math.min(100, ((x.far ?? 0) / far) * 100)}%` }} /></span>
            <span>{limitSaid(t, x, lang)}
              {x.in && x.far ? <> {t("plIn", { what: marked`\u2066${set(x.in)}\u2069` })}</> : null}
              {top.blocks === i && top.limits.length > 1 && <span className="rn-reach-blocks"> · {t("plBlocks")}</span>}</span>
          </li>))}</ul></>}
      {r.rounds.length > 1 && <details className="rn-reach-rounds"><summary title={t("plByRoundTip")}>{t("plByRound")}</summary>
        <p className="card-meta">{t("plDistances")}</p>
        <ol>{r.rounds.map((x) => <li key={x.round} data-round={x.round}>{t("plRoundTotal", { k: x.round, v: x.total === null ? t("plUnknown") : x.total === 0 ? t("plMet") : fmtNum(x.total, lang, 3) })}</li>)}</ol></details>}
    </div>
  );
}
