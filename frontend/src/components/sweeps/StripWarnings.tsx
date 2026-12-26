/* What is not as it should be, under the strip's sentence (C1, A4, B7, N4): runs that did not come back - *Why?* and *Go on
   without them*; a better one in what is not counted - *Count it*; a round whose rows did not match - *Count by number* /
   *Leave out*; an added table whose file changed. The codes are the server's, the same as Run says (RoundNotices.tsx). */
import { Children, cloneElement, Fragment, isValidElement, useState, type ReactElement, type ReactNode } from "react";
import { fmtInt, useT } from "../../i18n";
import { useApp } from "../../store";
import { lacking as lackingOf } from "../../sweeps/missing";
import { partOf } from "../../sweeps/coverage";
import { canTick, changeTable, count, countThese, cutsOf, goOnWithout } from "../../sweeps/strip";
import type { Study } from "../../sweeps/state";
import { bestIndex } from "../../sweeps/best";
import { chooseUnmatched, isUnsaved } from "../../sweeps/studyStore";
import { notifyError } from "../../sweeps/notify";
import { bestNumber, iso, roundsIn, setText, stem, valueText } from "../../sweeps/stripText";
import type { StripAnswer } from "../../sweeps/stripApi";
import { saveStudyDialog } from "./StudyPanel";

/** One warning in the one line: its words together, cut before its buttons are, and whole in their tip. */
function inLine(p: ReactElement<{ children?: ReactNode }>): ReactElement {
  const flat = (x: ReactNode): ReactNode[] => Children.toArray(x).flatMap((y) => (isValidElement<{ children?: ReactNode }>(y) && y.type === Fragment ? flat(y.props.children) : [y]));
  const all = flat(p.props.children), acts = all.filter((x) => isValidElement(x) && x.type === "button"), words = all.filter((x) => !acts.includes(x));
  if (words.some((x) => isValidElement(x) && typeof x.type === "function")) return p;                // (it lays out its own words and button)
  return cloneElement(p, undefined, <span className="tp-warn-text" ref={(e) => { if (e) e.title = e.textContent ?? ""; }}>{words}</span>, ...acts);
}

const AGAIN = 2;                      // runs that failed again, told one by one

export default function StripWarnings({ s, study, onWhy, cuts, lacking, first, notes = [] }: { notes?: string[]; s: StripAnswer; study: Study; onWhy: (rounds: number[]) => void;
  /** what was left out by hand (the one line's; Details has the sentence) */ cuts?: ReactNode; /** combinations that miss a scenario */ lacking?: ReactNode;
  /** in the one line: only the worst, and this for how many more there are */ first?: (more: number) => ReactNode }) {
  const t = useT();
  const lang = useApp((x) => x.lang);
  const [busy, setBusy] = useState(false);
  const can = canTick(study, s), n = (v?: number) => fmtInt(v ?? 0, lang);
  const again = s.warnings.filter((w) => w.code === "failed_again" && w.used);
  const act = (f: () => Promise<unknown>) => () => { setBusy(true); void f().catch(notifyError).finally(() => setBusy(false)); };
  const unmatched = (k: number, c: "by_number" | "left_out") => act(async () => { if (isUnsaved() && !(await saveStudyDialog(t))) return; await chooseUnmatched(k, c); });
  const best = () => {
    const i = bestIndex(study), col = (c: string) => study.answer?.sets.find((x) => x.name === c);
    if (i < 0) return "";
    const v = Object.fromEntries((study.answer?.sets ?? []).filter((c) => c.group === "param").map((c) => [c.name, c.kind === "cat" ? c.labels?.[c.values[i]] : c.values[i]]));
    return `${iso(valueText((col("#score") ?? col("#goal"))?.values[i]))} (${setText(v)})`;
  };
  const told = s.warnings.map((w) => {
      if (w.code === "runs_missing") return (
        <p key={w.code} className="tp-warn" data-warn={w.code} role="status"><b>{t((w.sent ?? 0) - (w.back ?? 0) === 1 ? "tpMissing1" : "tpMissing", { n: n((w.sent ?? 0) - (w.back ?? 0)), sent: n(w.of ?? w.sent) })}</b>{w.rounds?.length ? ` ${t(w.rounds.length === 1 ? "tpMissingOf1" : "tpMissingOf", { k: w.rounds.join(", ") })}` : ""}{" "}
          {best() && t("tpMissingBest", { best: best() })}{" "}
          <button className="btn outline sm tp-why" onClick={() => onWhy(w.rounds ?? [])}>{t("tpWhyBtn")}</button>{" "}
          {can && <button className="btn outline sm tp-go-on" onClick={() => goOnWithout(w)}>{t("tpGoOn")}</button>}</p>);
      if (w.code === "round_not_matched") return (
        <p key={`${w.code}${w.round}`} className="tp-warn" data-warn={w.code} role="alert"><b>{t("tpNoMatch", { k: w.round!, n: n(w.sent) })}</b>{" "}
          {can && <><button className="btn outline sm tp-by-number" disabled={busy} title={t("rxByNumberTip")} onClick={unmatched(w.round!, "by_number")}>{t("rxByNumber")}</button>{" "}
            <button className="btn outline sm tp-leave-out" disabled={busy} title={t("rxLeaveOutTip")} onClick={unmatched(w.round!, "left_out")}>{t("rxLeaveOut")}</button></>}</p>);
      if (w.code === "program_changed") {
        const other = new Set(w.fix?.code === "not_count" ? w.fix.args.rounds : []);
        return <p key={w.code} className="tp-warn" data-warn={w.code} role="status">
          {w.round === w.was_round ? t("tpProgramMixed", { round: w.round! }) : first ? t("tpProgramShort", { was_round: w.was_round! }) : t((w.rounds ?? []).length === 1 ? "tpProgram1" : "tpProgram", { was_round: w.was_round!, round: w.round!, rounds: roundsIn(w.rounds ?? []) })}{" "}
          {can && other.size > 0 && <button className="btn outline sm tp-program-out" onClick={() => { countThese(s, (c) => c.counted && !(c.round !== undefined && other.has(c.round))); }}>{t(other.size === 1 ? "tpProgramOut1" : "tpProgramOut")}</button>}</p>;
      }
      if (w.code === "uncounted_better") {
        const c = s.chips.find((x) => (typeof w.round === "number" ? x.round === w.round : x.table === w.table));
        return <p key={`${w.code}${w.round ?? w.table}`} className="tp-warn" data-warn={w.code} role="status">
          {t("tpBetter", { name: typeof w.round === "number" ? t("tpRound", { k: w.round }) : iso(stem(w.name ?? w.table ?? "")), best: `${bestNumber({ values: {}, goal: w.score ?? null, goals: w.goals })} (${setText(w.values ?? {})})` })}{" "}
          {can && c && <button className="btn outline sm tp-count-it" onClick={() => { void count(s, "on", c).catch(notifyError); }}>{t("tpCountIt")}</button>}</p>;
      }
      if (w.code === "file_changed" || w.code === "file_gone" || w.code === "file") {
        const c = s.chips.find((x) => x.table === w.table);
        return <p key={`${w.code}${w.table}`} className="tp-warn" data-warn={w.code} role="alert" title={w.path}>
          {t(w.code === "file_changed" ? "tpFileChanged" : w.code === "file_gone" ? "tpFileGone" : "tpFileBad", { name: iso(stem(w.name ?? w.table ?? "")) })}{" "}
          {can && c && <>{w.code === "file_changed" && <><button className="btn outline sm" disabled={busy} onClick={act(() => changeTable(c, { as_: c.as ?? "join" }, () => {}))}>{t("tpTakeNow")}</button>{" "}</>}
            <button className="btn outline sm" disabled={busy} onClick={act(() => changeTable(c, { remove: true }, () => {}))}>{t("tpTakeOut")}</button></>}</p>;
      }
      return null;
    }).filter((x) => x !== null);
  const miss = lacking && study.answer && !partOf(study) && lackingOf(study.answer.counts) > 0 ? <p key="lacking" className="tp-warn" data-warn="lacking" role="status">{lacking}</p> : null;
  const by = cuts && (cutsOf(s, study).length || s.computed_on.fixed) ? <p key="cut" className="tp-warn" data-warn="cut" role="status">{cuts}</p> : null;
  const all = [...notes.map((x) => <p key={x} className="tp-warn" data-warn="note" role="status">{x}</p>), ...told, ...(miss ? [miss] : []), ...(by ? [by] : [])];
  if (first) return all.length ? <>{inLine(all[0])}{all.length > 1 && first(all.length - 1)}</> : null;
  return <>
    {all}
    {again.length > 0 && <p className="hint tp-again">{again.slice(0, AGAIN).map((w) => t("tpAgain", { set: setText(w.values ?? {}), state: t(w.state === "failed" ? "tpAgain_failed" : "tpAgain_not_run"), k: w.round!, used: w.used! })).join(" ")}
      {again.length > AGAIN && ` ${t("tpAgainMore", { n: again.length - AGAIN })}`}</p>}
  </>;
}
