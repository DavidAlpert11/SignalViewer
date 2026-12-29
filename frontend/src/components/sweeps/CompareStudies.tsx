/* FIN-1 B1: two or three studies side by side - which gave the better answer (or why that cannot be said), what differs in them, the
   best of each with every result and limit, and all their combinations on one picture. Everything is only read; the numbers are the server's
   (svcore/study_compare.py), the words sweeps/compareStudies.ts. */
import { useCallback, useEffect, useState, type ReactNode } from "react";
import { api, type RecentItem } from "../../api";
import { useT } from "../../i18n";
import { Icon } from "../../icons";
import { closeCompare, useCompareAsk } from "../../sweeps/compareAsk";
import { askCompare, byFirstText, cellText, firstBestText, firstLimitText, letter, limitText, nice, notes, num, putCompareInReport, rangeText, rowText, sameText, verdictText, whyTexts,
  type Cell, type Compared, type Comparison } from "../../sweeps/compareStudies";
import { useEscape } from "../Overlays";
import AllStudies from "./AllStudies";
import ComparePicture, { StudyMark } from "./ComparePicture";
import "./compare.css";

export default function CompareStudies() {
  const { picking, first, of } = useCompareAsk();
  if (of.length) return <Side key={of.map((x) => x.path).join("|")} />;
  return picking ? <Picker key={first?.path ?? ""} /> : null;
}

function Picker() {
  const first = useCompareAsk((s) => s.first);
  const [items, setItems] = useState<RecentItem[]>([]);
  useEffect(() => { api.recent().then((r) => setItems(r.items.filter((x) => x.kind === "study" && x.exists))).catch(() => {}); }, []);
  return <AllStudies items={items} first={first} onClose={closeCompare} />;
}

/** A cell of *What differs*; of a command, the words that are not the first one's stand out. */
function Differs({ c }: { c: Cell | null }) {
  const t = useT();
  if (!c?.words) return <bdi>{cellText(t, c)}</bdi>;
  return <code className="stc-cmd" dir="ltr">{c.words.map((w, i) => <span key={i}>{i > 0 && " "}{c.marks?.includes(i) ? <mark>{w}</mark> : w}</span>)}</code>;
}

function Side() {
  const t = useT();
  const of = useCompareAsk((s) => s.of);
  const [d, setD] = useState<Comparison | null>(null), [error, setError] = useState(""), [busy, setBusy] = useState(true);
  const read = useCallback(() => { askCompare(of).then((x) => { setD(x); setError(""); }).catch((e: Error) => setError(e.message)).finally(() => setBusy(false)); }, [of]);
  useEffect(read, [read]);
  useEscape(closeCompare);
  const toReport = () => { if (d) { putCompareInReport(d); closeCompare(); } };
  return (
    <div className="scrim" onMouseDown={closeCompare}>
      <div className="dialog stc" role="dialog" aria-label={t("stcTitle")} aria-busy={busy} onMouseDown={(e) => e.stopPropagation()}>
        <div className="dialog-head"><h2>{t("stcTitle")}</h2><button className="iconbtn" onClick={closeCompare} aria-label={t("close")}><Icon.X /></button></div>
        <div className="dialog-body stc-body">
          {error && <p className="sw-error" role="alert">{error}</p>}
          {!d && !error && <p className="hint">{t("stcReading")}</p>}
          {d && <><Verdict d={d} /><div className="stc-cols"><Table d={d} /><ComparePicture d={d} /></div></>}
        </div>
        <div className="dialog-foot">
          {d?.studies.some((x) => x.running) && <button className="btn ghost" disabled={busy} onClick={() => { setBusy(true); read(); }}>{t("stcAgain")}</button>}
          <button className="btn outline stc-report" disabled={!d} onClick={toReport}>{t("stcReport")}</button>
          <button className="btn primary" onClick={closeCompare}>{t("close")}</button>
        </div>
      </div>
    </div>
  );
}

/** One sentence: which is better - or that it cannot be said, each reason under it, and what it is by the first one's limits. */
function Verdict({ d }: { d: Comparison }) {
  const t = useT();
  const why = Object.keys(d.verdict.why).flatMap((i) => whyTexts(t, d, Number(i))), by = byFirstText(t, d);
  return (
    <div className="stc-verdict" data-better={d.verdict.better ?? undefined}>
      <p className="stc-says">{verdictText(t, d)}</p>
      {why.length > 0 && <ul>{why.map((x) => <li key={x}>{x}</li>)}</ul>}
      {by && <p className="stc-by-first" data-better={d.by_first?.better ?? undefined}>{by}</p>}
    </div>
  );
}

function Table({ d }: { d: Comparison }) {
  const t = useT();
  const n = d.studies.length, best = d.studies.map((x) => x.best), better = d.verdict.better;
  const row = (key: string, name: ReactNode, cell: (x: Compared, i: number) => ReactNode, cls?: string) => (
    <tr key={key} className={cls} data-row={key}><th scope="row">{name}</th>{d.studies.map((x, i) => <td key={i} data-better={better === i ? "1" : undefined}>{cell(x, i)}</td>)}</tr>);
  const head = (title: string) => <tr className="stc-sec"><th colSpan={n + 1} scope="colgroup">{title}</th></tr>;
  const limit = (x: Compared, name: string) => x.best?.limits.find((q) => q.limit === name);
  return (
    <table className="stc-table">
      <thead><tr><td />{d.studies.map((x, i) => (
        <th key={i} scope="col" data-better={better === i ? "1" : undefined} title={x.path}>
          <span className="stc-name"><StudyMark i={i} /> <b>{letter(i)}</b> <bdi>{x.name}</bdi></span>
          <span className="hint stc-folder"><bdi dir="ltr">{x.path.split(/[\\/]/).slice(-2, -1)[0]}</bdi></span>
          {better === i && <span className="stc-better">{t("stcBetterMark")}</span>}
          {notes(t, x).map((s) => <span key={s} className="stc-note" data-bad={s === x.error ? "1" : undefined}>{s}</span>)}
        </th>))}</tr></thead>
      <tbody className="stc-differs">
        {head(t("stcDiffers"))}
        {d.differs.map((r) => row(`${r.key}:${r.name}`, rowText(t, r), (_, i) => <Differs c={r.cells[i]} />))}
        {!d.differs.length && d.studies.filter((x) => !x.error).length > 1 && <tr><td colSpan={n + 1}>{t("stcNothing")}</td></tr>}
        {d.differs.length > 0 && d.same.length > 0 && <tr><td className="hint stc-same" colSpan={n + 1}>{sameText(t, d)}</td></tr>}
      </tbody>
      {best.some(Boolean) && <tbody className="stc-bests">
        {head(t("stcBests"))}
        {best.some((b) => b && !b.meets) && row("closest", "", (x) => (x.best && !x.best.meets ? <span className="stc-warn">{t("stcClosest")}</span> : ""))}
        {best.some((b) => typeof b?.goal === "number") && row("goal", t("stcGoal"), (x) => (typeof x.best?.goal === "number"
          ? <><b className="num">{num(x.best.goal)}</b> <span className="hint"><bdi>{x.best.goal_name || t("stcScore")}</bdi></span></> : "–"), "stc-goal")}
        {d.inputs.map((k) => row(`in:${k}`, <bdi>{k}</bdi>, (x) => <span className="num">{num(x.best?.values[k])}</span>))}
        <tr className="stc-sub"><th colSpan={n + 1}>{t("stcResults")}</th></tr>
        {d.results.map((k) => row(`out:${k}`, <bdi>{k}</bdi>, (x) => <span className="num" dir="ltr">{rangeText(x.best?.results[k])}</span>))}
        {d.limits.length > 0 && <tr className="stc-sub"><th colSpan={n + 1}>{t("stcLimitsHead")}</th></tr>}
        {d.limits.map((k) => row(`limit:${k}`, <bdi dir="ltr">{nice(k)}</bdi>, (x) => <span className={limit(x, k)?.met === false ? "stc-bad" : limit(x, k) ? undefined : "hint"}>{x.best ? limitText(t, limit(x, k)) : "–"}</span>))}
        {row("meet", t("stcMeet"), (x) => (x.tried ? t("stcMeetOf", { n: x.meet, of: x.tried }) : "–"))}
      </tbody>}
      {d.by_first && <tbody className="stc-first-limits">
        {head(t("stcByFirst", { a: letter(d.verdict.first ?? 0) }))}
        {row("first:this", t("stcThisBest"), (_, i) => <span className={d.by_first?.sides[i]?.limits?.some((q) => q.met === false) ? "stc-bad" : undefined}>{firstLimitText(t, d, i)}</span>)}
        {row("first:best", t("stcThenBest"), (_, i) => <bdi>{firstBestText(t, d, i)}</bdi>)}
      </tbody>}
    </table>
  );
}
