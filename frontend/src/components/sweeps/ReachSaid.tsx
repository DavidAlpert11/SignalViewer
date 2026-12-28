/* SWP-1: under the answer - what the rounds so far reached of the limits (svcore/reach.py): how many combinations meet all of
   them; none: the nearest one, how far it is from each limit, which keeps it out most and whether it came nearer. The
   rounds one by one are behind a line. */
import { fmtInt, fmtNum, useT, type Lang, type TFn } from "../../i18n";
import { marked } from "../../i18n/drawn";
import { useApp } from "../../store";
import { byHow } from "../../sweeps/rowWhy";
import type { LimitReach, LoopProgress, Reach } from "../../sweeps/studyTypes";

const named = (x: LimitReach) => marked`\u2066${x.table ? `${x.table}: ` : ""}${x.limit}\u2069`;
/** How far one limit is, in words: a yes / no limit has no number, and next to nothing is not "0.000 over". */
export function limitSaid(t: TFn, x: LimitReach, lang: Lang): string {
  if (x.by === null) return t("plUnknown");
  if (!x.far) return t("plMet");
  return x.flag ? t("plNotMet") : x.far < 1e-6 ? t("plAtLimit") : byHow(t, x.by, lang);
}
const set = (v: Record<string, unknown>) => Object.entries(v).map(([k, x]) => `${k} ${typeof x === "number" ? fmtNum(x, "en", 5) : String(x)}`).join(", ");

export default function ReachSaid({ p }: { p: LoopProgress }) {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const r: Reach | null | undefined = p.reach;
  if (!r || !r.rounds.length) return null;
  const now = r.rounds[r.rounds.length - 1], before = r.rounds[r.rounds.length - 2];
  const top = r.closest, none = !r.meets, solveless = p.state === "no_solution";
  const worst = top && top.blocks !== null ? top.limits[top.blocks] : null;
  const far = Math.max(1, ...(top?.limits.map((x) => x.far ?? 0) ?? []));
  const head = solveless ? t("plNoSolution", { limit: worst ? named(worst) : t("plBlockedAny") })
    : none ? t("plNone", { of: fmtInt(r.sets, lang) })
      : t(r.meets === 1 ? "plMeetsOne" : "plMeets", { n: fmtInt(r.meets, lang), of: fmtInt(r.sets, lang), here: fmtInt(now.here, lang), k: now.round });
  return (
    <div className={`rn-reach${none ? " none" : ""}`} data-meets={r.meets} data-sets={r.sets} data-round={now.round}>
      <p className={`rn-reach-head${solveless ? " lp-state no_solution" : ""}`} role="status">{head}
        {none && now.nearer !== null && before && <> <span className="rn-reach-trend" data-nearer={now.nearer ? "1" : "0"}>{t(now.nearer ? "plNearer" : "plNotNearer", { k: before.round })}</span></>}</p>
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
        <ol>{r.rounds.map((x) => <li key={x.round} data-round={x.round}>{t("plRoundTotal", { k: x.round, v: x.total === null ? t("plUnknown") : x.total === 0 ? t("plMet") : fmtNum(x.total, lang, 3) })}</li>)}</ol></details>}
    </div>
  );
}
