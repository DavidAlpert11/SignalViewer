/* RN-2 (the owner, 2026-12-23: "once I define what to run, the app should show a table of the parameters that are about to
   run in the round, and maybe let the user edit it"): the heart of Next runs - one row per run. Before the round: each
   value is changed in place, a run unticked, added or copied, the whole written to a CSV and read back; the changes are
   this round's only (`next.edited_runs`, sweeps/runEdits.ts) - the values in Columns stay. D3: a row per set - its runs
   (every scenario, table, seed) go together, one tick for all of them - and under it, opened, each run by itself. While
   it runs and after: a row per run says how it is doing, with its log (EV4). The command of the row selected is above. */
import { handsBusy } from "../../keys";
import { joined, marked } from "../../i18n/drawn";
import { noNext } from "../../sweeps/writtenRound";
import { said as said_ } from "../../sweeps/conclusion";
import { loopAct } from "../../sweeps/loopAct";
import { Fragment, useEffect, useMemo, useRef, useState } from "react";
import { fmtInt, fmtNum, useT, type TKey } from "../../i18n";
import { pickPath, useApp } from "../../store";
import { Icon } from "../../icons";
import { editStudy, setNotCounted, setStar, starredOf, isUnsaved, reqOf, useStudyPanel } from "../../sweeps/studyStore";
import { studyApi } from "../../sweeps/studyApi";
import { notify, notifyError } from "../../sweeps/notify";
import { planColumns } from "../../sweeps/setup";
import { chooseWay } from "../../sweeps/nextWay";
import { addRun, offOf, cellValue, removeRun, setCell, tick, writeEdits } from "../../sweeps/runEdits";
import { PAGE, type NextTable, type View } from "../../sweeps/roundTable";
import type { RoundRow, RoundTable, RowProblem, RowWhy, SentTable } from "../../sweeps/studyTypes";
import { goFlow } from "../../sweeps/goFlow";
import { aroundSaid } from "../../sweeps/around";
import { mergeRound } from "../../sweeps/mergeRound";
import { useRunWhy } from "../../sweeps/runWhy";
import { whySaid } from "../../sweeps/rowWhy";
import { howLong } from "../../sweeps/roundNow";
import { saveStudyDialog } from "./StudyPanel";

/** What the bar and the table share: which round is shown, its row, its page. */
export interface TableState {
  view: View; setView: (v: View) => void; sel: number | null; setSel: (n: number | null) => void; page: number; setPage: (p: number) => void;
  next: NextTable; sent: { t: SentTable | null; error: string }; only: "" | "failed" | "starred"; setOnly: (o: "" | "failed" | "starred") => void; again: () => void;
  /** the person took hold of the round's runs: they stay in front when the round ends (or when its failed runs sent again are in) */ stay: () => void;
  /** *Each run alone*: a row per run instead of a row per set */
  each: boolean; setEach: (on: boolean) => void;
}

/** The columns in the order of the Columns step (the server's own order for what it does not name). */
function useOrder(cols: RoundTable["columns"]): RoundTable["columns"] {
  const study = useStudyPanel((x) => x.study);
  const order = study ? planColumns(study).map((c) => c.name) : [];
  const at = (n: string) => { const i = order.indexOf(n); return i < 0 ? order.length : i; };
  return cols.map((c, i) => ({ c, i })).sort((a, b) => at(a.c.name) - at(b.c.name) || a.i - b.i).map((x) => x.c);
}

/** The rows of a page by set: those of one set that follow each other (and are one table's), with all its runs' numbers. */
interface SetRows { key: string; rows: RoundRow[]; runs: number[] }
function bySet(t: RoundTable): SetRows[] {
  const of = new Map<number, number[]>();
  for (const g of t.set_runs ?? []) for (const n of g) of.set(n, g);
  const out: SetRows[] = [];
  for (const r of t.rows) {
    const runs = of.get(r.n) ?? [r.n], last = out.at(-1);
    if (last && last.runs === runs && last.rows[0].table === r.table) last.rows.push(r);
    else out.push({ key: `${r.table}|${r.n}`, rows: [r], runs });
  }
  return out;
}
/** "95, 96" or "1-8" */
const numbers = (ns: number[]): string => (ns.length > 3 && ns.at(-1)! - ns[0] === ns.length - 1 ? `${ns[0]}-${ns.at(-1)}` : ns.length > 4 ? `${ns.slice(0, 3).join(", ")}, … ${ns.at(-1)}` : ns.join(", "));

const cellText = (v: number | string | null | undefined): string => (v === null || v === undefined ? "" : String(v));

/** SWP-1: why a combination was chosen - a cell of its own when the round's rows have it. */
function Why({ why }: { why: RowWhy | undefined }) {
  const t = useT();
  const lang = useApp((x) => x.lang);
  return <td className="rt-why">{why ? <span data-kind={why.kind}>{whySaid(t, why, lang)}</span> : null}</td>;
}

/** how: how the round about to be sent is chosen, at the start of the bar (RunPanel). Which round is shown: the tabs above. */
export default function RunTable({ s, how, onLimit }: { s: TableState; how: React.ReactNode; onLimit: () => void }) {
  const t = useT();
  return (
    <section className="rt" data-view={s.view} data-busy={s.view === "next" && s.next.busy ? "1" : "0"} aria-label={t("rtTitle")}>
      {s.view === "sent" ? <Sent s={s} onLimit={onLimit} /> : <Next s={s} which={how} />}
    </section>
  );
}

function Pages({ s, shown, total }: { s: TableState; shown: number; total: number }) {
  const t = useT();
  const lang = useApp((x) => x.lang);
  if (total <= PAGE) return null;
  const last = Math.max(0, Math.ceil(shown / PAGE) - 1);
  const go = (p: number) => { s.setPage(Math.min(last, Math.max(0, p))); s.setSel(null); };
  return (
    <div className="rt-pages">
      <button className="btn outline sm" disabled={s.page <= 0} onClick={() => go(s.page - 1)}>{t("rtPrev")}</button>
      <span className="card-meta">{t("rtPage", { a: fmtInt(s.page * PAGE + 1, lang), b: fmtInt(Math.min(shown, (s.page + 1) * PAGE), lang), n: fmtInt(total, lang) })}</span>
      <button className="btn outline sm rt-next-page" disabled={s.page >= last} onClick={() => go(s.page + 1)}>{t("rtNextPage")}</button>
      {shown < total && <span className="card-meta">{t("rtFirst", { n: fmtInt(shown, lang) })}</span>}
    </div>
  );
}

/** The round about to be sent, changed in place. which: how it is chosen. */
function Next({ s, which }: { s: TableState; which: React.ReactNode }) {
  const t = useT();
  const lang = useApp((x) => x.lang);
  const { t: tb, error, ask } = s.next;
  const going = useStudyPanel((x) => x.loopProgress?.running !== false);
  const waits = useStudyPanel((x) => !!x.loopProgress?.begin);
  const [asking, setAsking] = useState(false);
  const cols = useOrder(tb?.columns ?? []);
  const groups = useMemo(() => (tb ? bySet(tb) : []), [tb]);
  const { each } = s;
  // a run just added: brought into view once the table has it, ready to type in
  const added = useRef<number | null>(null);
  useEffect(() => {
    if (added.current === null || !tb?.rows.some((r) => r.n === added.current)) return;
    const input = document.querySelector<HTMLInputElement>(`.rt-table tr[data-n="${added.current}"] .rt-cell input`);
    added.current = null;
    input?.scrollIntoView({ block: "nearest" });
    if (handsBusy(document.activeElement)) return;
    input?.focus({ preventScroll: true });
    input?.select();
  }, [tb]);
  const bar = <div className="rt-head">{which}</div>;
  // V3: the runs that complete combinations a scenario value added since was not sent to - ticked, and unticked for this round
  const more = tb?.complete;
  const chosen = useStudyPanel((x) => x.study?.next?.complete), lastRound = useStudyPanel((x) => x.study?.history?.at(-1)?.round ?? 0);
  const ticked = !(chosen && !chosen.on && chosen.round === lastRound);
  const completing = more && (
    <label className="su-check rt-complete" data-n={more.runs}><input type="checkbox" checked={ticked} onChange={(e) => {
      const on = e.target.checked;
      editStudy((x) => { const next = { ...x.next }; if (on) delete next.complete; else next.complete = { round: x.history?.at(-1)?.round ?? 0, on: false }; return { ...x, next }; });
    }} /> {more.runs === 1 ? t("rvCompleteOne", { k: more.round }) : t("rvComplete", { n: fmtInt(more.runs, lang), k: more.round })}</label>);
  const why = (p: RowProblem) => t(`rtBad_${p.code}` as TKey, { c: marked`\u2068${p.column ?? ""}\u2069`, v: marked`\u2068${p.value ?? ""}\u2069`, n: p.other ?? 0 });
  const whole = useStudyPanel((x) => x.study);
  // "nothing is left" was said of the choice before this one: not until the new answer is here
  if (tb && s.next.busy && (tb.kind === "exhausted" || tb.kind === "none")) return <>{bar}<p className="empty-note rt-none" data-busy="1">{t("rtWorking")}</p></>;
  if (!tb) return <>{bar}<p className="empty-note rt-none">{error || t("swReading")}</p></>;
  // the ticks as the study says them now (the rest of the row follows with the server's answer)
  const out = offOf(whole, tb);
  const askNow = async () => {
    if ((!useStudyPanel.getState().path || isUnsaved()) && !(await saveStudyDialog(t, "run"))) return;
    setAsking(true);
    try { await ask(); } catch (e) { notifyError(e); } finally { setAsking(false); }
  };
  if (tb.kind === "ask") return (
    <>{bar}<div className="rt-none rt-ask"><p className="card-meta">{t("rtAsk")}</p>
      <button className="btn outline sm rt-ask-go" disabled={asking} onClick={() => { void askNow(); }}>{t(asking ? "rtAsking" : "rtAskGo")}</button></div></>);
  if (tb.kind === "running") return <>{bar}{going && <p className="empty-note rt-none">{t(waits ? "rtWaits" : "rtRunning")}</p>}</>;   // (it has ended meanwhile: the next one is on its way)
  if (tb.kind === "exhausted") return (
    <>{bar}{completing}<div className="rt-none rt-ask rt-exhausted"><p className="card-meta">{tb.unsent ? t("rtUnsent", { k: tb.unsent.round, n: tb.unsent.runs }) : aroundSaid(t, tb.around) || (tb.rest ? t(tb.rest.how === "typed" ? "rtRestTyped" : "rtRest", { n: fmtInt(tb.rest.n, lang) }) : t("rtExhausted"))}{!tb.unsent && !aroundSaid(t, tb.around) && tb.short && ` ${said_(t, tb.short)}`}</p>
      {!tb.unsent && !aroundSaid(t, tb.around) && tb.short && <button className="btn primary sm rt-missing" onClick={() => { void loopAct(t, "next", undefined, { missing: true }); }}>{t("scRunMissing")}</button>}
      {!tb.unsent && !aroundSaid(t, tb.around) && tb.rest?.how === "typed" && <button className="btn primary sm rt-rest" onClick={() => editStudy((x) => chooseWay(x, "pool"))}>{t("rtRestGo")}</button>}
      {!tb.unsent && !aroundSaid(t, tb.around) && tb.rest?.how === "missing" && <button className="btn primary sm rt-rest" onClick={() => { void loopAct(t, "next", undefined, { failed: { rounds: tb.rest!.rounds! } }); }}>{tb.rest.runs === 1 ? t("rvAgainOne") : t("rvAgain", { n: fmtInt(tb.rest.runs!, lang) })}</button>}
      {!tb.unsent && !aroundSaid(t, tb.around) && !tb.rest && <button className="btn outline sm" onClick={() => goFlow("columns")}>{t("rxFiner")}</button>}</div></>);
  if (tb.kind === "none") return <>{bar}<p className="empty-note rt-none"><bdi>{tb.code === "none_counted" ? t("rvNoneCounted") : noNext(t, useStudyPanel.getState().study, tb.error)}</bdi></p></>;
  const edit = (f: (x: Parameters<typeof setCell>[0]) => Parameters<typeof setCell>[0]) => editStudy(f);
  const ed = tb.editable, c = tb.counts;
  const said = [c.changed ? t("rtChanged", { n: c.changed }) : "", c.added ? t("rtAdded", { n: c.added }) : "", c.off ? t("rtOff", { n: c.off }) : ""].filter(Boolean).join(" · ");
  const add = (from?: RoundRow) => {
    if (!tb) return;
    editStudy((x) => addRun(x, tb, from));
    const last = tb.last + (useStudyPanel.getState().study?.next?.edited_runs?.add?.length ?? 1);
    added.current = last;
    s.setPage(Math.floor(tb.shown / PAGE));
    s.setSel(last);
  };
  const exportCsv = async () => {
    const p = await pickPath({ mode: "save", title: t("rtExport"), exts: [".csv"], defaultName: `round_${tb.round}_runs.csv` });
    if (!p) return;
    try { const r = await studyApi.roundExport(reqOf(), p); notify(t("swExported", { n: r.rows, path: r.path })); } catch (e) { notifyError(e); }
  };
  const importCsv = async () => {
    const p = await pickPath({ mode: "open", title: t("rtImport"), exts: [".csv", ".txt", ".tsv"] });
    if (!p) return;
    try {
      const { edits } = await studyApi.roundImport(reqOf(), p);
      editStudy((x) => writeEdits(x, edits));
      s.setPage(0); s.setSel(null);
      notify(t("rtImported"));
    } catch (e) { notifyError(e); }
  };
  // Enter goes down the column, as in a spreadsheet
  const down = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key !== "Enter") return;
    const td = e.currentTarget.closest("td"), tr = td?.parentElement;
    const below = tr?.nextElementSibling?.children[[...(tr?.children ?? [])].indexOf(td!)]?.querySelector("input");
    if (below) { below.focus(); below.select(); } else e.currentTarget.blur();
  };
  const off = tb.rows.filter((r) => out.has(r.n)).length;
  const many = groups.some((g) => g.rows.length > 1);
  const open = (g: SetRows) => each || g.rows.length < 2 || g.rows.some((r) => r.problem);
  // the runs' numbers where one is spoken of by its number; what is new from the second round on
  const nums = each || tb.problem_count > 0, news = tb.rows.some((r) => r.fresh || r.ran !== undefined);
  const whys = tb.rows.some((r) => r.why);
  const isNew = (rows: RoundRow[], c: string) => rows.some((r) => r.fresh?.[c]);
  const whatIsNew = (rows: RoundRow[]) => {
    const ran = rows.find((r) => r.ran !== undefined)?.ran;
    if (ran !== undefined) return <>{t("rvRan", { k: ran })} <button className="linklike rt-count-it" onClick={(e) => { e.stopPropagation(); setNotCounted(ran, false); }}>{t("tpCountIt")}</button></>;
    const by = new Map<string, string[]>();
    for (const [c, k] of new Map(rows.flatMap((r) => Object.entries(r.fresh ?? {})))) by.set(k, [...(by.get(k) ?? []), c]);
    if (more?.numbers.includes(rows[0].n)) return t("rvCompletes", { k: more.round });
    if (!by.size) return rows[0].fresh ? t("rvNew_together") : "";
    return joined([...by].map(([k, cs]) => t(`rvNew_${k}` as TKey, { list: marked`\u2066${cs.join(", ")}\u2069` })), "; ");
  };
  const tickAll = (ns: number[], on: boolean) => edit((x) => ns.reduce((y, n) => tick(y, tb, n, on), x));
  // the ticks a box stands for: the whole set's, also of its runs on another page
  const box = (g: SetRows, ns: number[], label: string) => {
    const gone = ns.filter((n) => out.has(n)).length;
    return <input type="checkbox" checked={!gone} aria-label={label} ref={(el) => { if (el) el.indeterminate = gone > 0 && gone < ns.length; }}
      onClick={(e) => e.stopPropagation()} onChange={() => tickAll(ns, gone > 0)} data-set={g.key} />;
  };
  const oneRun = (r: RoundRow, inSet: boolean) => (
    <tr key={r.n} data-n={r.n} data-off={out.has(r.n) ? "1" : undefined} data-changed={r.changed || r.added ? "1" : undefined} aria-selected={s.sel === r.n}
      className={`${s.sel === r.n ? "sel" : ""}${out.has(r.n) ? " off" : ""}`} onClick={() => s.setSel(r.n)}>
      {ed && <td className="rt-tick"><input type="checkbox" checked={!out.has(r.n)} aria-label={t("rtTick", { n: r.n })} onChange={(e) => edit((x) => tick(x, tb, r.n, e.target.checked))} /></td>}
      {nums && <td className={`rt-runs${inSet ? " in-set" : ""}`}>{r.n}</td>}{tb.tables.length > 0 && <td>{r.table}</td>}
      {cols.map((x) => {
        const v = cellText(r.values[x.name]), mine = r.changed?.includes(x.name), bad = !!r.problem && r.problem.column === x.name;
        if (!ed || !(x.name in r.values)) return <td key={x.name} className={x.numeric ? "num" : ""}><bdi dir="ltr">{v || "–"}</bdi></td>;
        return (
          <td key={x.name} data-col={x.name} className={`rt-cell${x.numeric ? " num" : ""}${mine ? " mine" : ""}${bad ? " bad" : ""}${isNew([r], x.name) ? " fresh" : ""}`}>
            <input key={v} dir="ltr" defaultValue={v} aria-label={t("rtCell", { c: x.name, n: r.n })} title={mine ? t("rtWas", { v: cellText(r.was?.[x.name]) }) : undefined}
              onFocus={() => s.setSel(r.n)} onKeyDown={down}
              onBlur={(e) => { const text = e.target.value; if (text.trim() !== v) edit((y) => setCell(y, tb, r, x.name, cellValue(text))); }} /></td>);
      })}
      {whys && <Why why={inSet ? undefined : r.why} />}
      <td className="rt-state"><span className={r.problem ? "sw-error" : r.changed || r.added ? "sw-warn-txt" : ""}>
        {r.problem ? why(r.problem) : r.off && r.ran === undefined ? t("rtStOff") : r.added ? t("rtStAdded") : r.changed ? t("rtStChanged") : tb.kind === "resend" ? t("rtStResend") : whatIsNew([r])}</span>
        {ed && <span className="rt-acts">
          <button className="iconbtn sm rt-copy" title={t("rtCopy")} aria-label={`${t("rtCopy")}: ${r.n}`} onClick={(e) => { e.stopPropagation(); add(r); }}><Icon.Copy width={12} height={12} /></button>
          {r.added && <button className="iconbtn sm rt-remove" title={t("rtRemove")} aria-label={`${t("rtRemove")}: ${r.n}`}
            onClick={(e) => { e.stopPropagation(); edit((x) => removeRun(x, tb, r.n)); s.setSel(null); }}><Icon.X width={12} height={12} /></button>}</span>}</td>
    </tr>);
  // a set's own row: one tick, its runs' numbers, a value typed here is the whole set's; what differs among its runs is listed
  const setRow = (g: SetRows) => {
    const ns = g.runs, list = numbers(ns), first = g.rows[0], gone = ns.filter((n) => out.has(n)).length;
    const on = !open(g) && g.rows.some((r) => r.n === s.sel);
    return (
      <tr key={g.key} data-set={ns.join(" ")} data-off={gone === ns.length ? "1" : undefined} aria-selected={on} className={`rt-set${on ? " sel" : ""}${gone === ns.length ? " off" : ""}`} onClick={() => s.setSel(first.n)}>
        {ed && <td className="rt-tick">{box(g, ns, t("rxTickSet", { list }))}</td>}
        {nums && <td className="rt-runs"><bdi dir="ltr">{list}</bdi></td>}{tb.tables.length > 0 && <td>{first.table}</td>}
        {cols.map((x) => {
          const vs = [...new Set(g.rows.map((r) => cellText(r.values[x.name])))], v = vs[0], mine = g.rows.some((r) => r.changed?.includes(x.name));
          const cls = `${x.numeric ? "num" : ""}${mine ? " mine" : ""}${isNew(g.rows, x.name) ? " fresh" : ""}`;
          if (!ed || vs.length > 1 || !(x.name in first.values)) return <td key={x.name} className={cls}><bdi dir="ltr">{vs.map((w) => w || "–").slice(0, 8).join(", ")}{vs.length > 8 ? ", …" : ""}</bdi></td>;
          return (
            <td key={x.name} data-col={x.name} className={`rt-cell ${cls}`}>
              <input key={v} dir="ltr" defaultValue={v} aria-label={t("rxSetCell", { c: x.name, list })} onFocus={() => s.setSel(first.n)} onKeyDown={down}
                onBlur={(e) => { const text = e.target.value; if (text.trim() !== v) edit((y) => ns.reduce((z, n) => setCell(z, tb, tb.rows.find((r) => r.n === n) ?? { n, table: first.table, values: {} }, x.name, cellValue(text)), y)); }} /></td>);
        })}
        {whys && <Why why={g.rows.find((r) => r.why)?.why} />}
        <td className="rt-state"><span className={g.rows.some((r) => r.changed) ? "sw-warn-txt" : ""}>{gone === ns.length && g.rows.every((r) => r.ran === undefined) ? t("rtStOff") : gone && g.rows.every((r) => r.ran === undefined) ? t("rxPartly", { n: ns.length - gone, of: ns.length })
          : g.rows.some((r) => r.changed) ? t("rtStChanged") : tb.kind === "resend" ? t("rtStResend") : whatIsNew(g.rows)}</span></td>
      </tr>);
  };
  return (
    <>
      <div className="rt-head">
        {which}{tb.kind === "resend" && <b className="rt-title">{t("rtTitleResend")}</b>}
        <span className="card-meta rt-said" data-changed={c.changed} data-added={c.added} data-off={c.off}>{said}</span>
        <span className="spacer" />
        {(many || each) && <button type="button" className="btn ghost sm rt-each" aria-pressed={each} title={t("rxEachTip")} onClick={() => s.setEach(!each)}>{t("rxEach")}</button>}
        {ed && <button type="button" className="btn ghost sm rt-add" onClick={() => add()}>+ {t("rvAddRun")}</button>}
        {ed && !!said && <button className="btn ghost rt-back" onClick={() => edit((x) => writeEdits(x, null))}>{t("rtBack")}</button>}
        {tb.kind !== "resend" && <button className="btn ghost rt-export" title={t("rxExportTip")} onClick={() => { void exportCsv(); }}>{t("rxExport")}</button>}
        {ed && <button className="btn ghost rt-import" title={t("rtImportTip")} onClick={() => { void importCsv(); }}>{t("rxImport")}…</button>}
      </div>
      {completing}
      {tb.stale > 0 && <p className="card-meta sw-warn-txt rt-stale" role="note">{t("rtStale", { n: tb.stale })}</p>}
      {!ed && tb.kind !== "resend" && <p className="card-meta rt-big">{t("rtBig", { n: fmtInt(tb.cap, lang) })}</p>}
      {tb.problem_count > 0 && <p className="card-meta sw-error rt-problems" role="alert" data-n={tb.problem_count}>{tb.problems.slice(0, 3).map((p) => (
        <button key={p.n} className="linklike" onClick={() => { s.setPage(Math.floor(p.at / PAGE)); s.setSel(p.n); }}>{t("rtRun", { n: p.n })}: {why(p)}</button>))}
        {tb.problem_count > 3 && <span>{t("rtMoreBad", { n: tb.problem_count - 3 })}</span>}</p>}
      <div className="sw-table-wrap rt-wrap">
        <table className={`sw-table rt-table${whys ? " has-why" : ""}`}>
          <thead><tr>
            {ed && <th className="rt-tick"><input type="checkbox" aria-label={t("rtTickAll")} title={t("rtTickAll")} checked={!off} ref={(el) => { if (el) el.indeterminate = off > 0 && off < tb.rows.length; }}
              onChange={() => edit((x) => tb.rows.reduce((y, r) => (out.has(r.n) === !!off ? tick(y, tb, r.n, !!off) : y), x))} /></th>}
            {nums && <th className="rt-runs">{many ? t("rxRuns") : "#"}</th>}{tb.tables.length > 0 && <th>{t("nrTable")}</th>}
            {cols.map((x) => <th key={x.name} className={x.numeric ? "num" : ""}><bdi dir="ltr">{x.name}</bdi></th>)}
            {whys && <th className="rt-why">{t("plWhy")}</th>}
            <th className="rt-state" aria-label={t("nrState")}>{news ? t("rvNew") : ""}</th></tr></thead>
          <tbody>{groups.map((g) => (
            <Fragment key={g.key}>{!each && g.rows.length > 1 && setRow(g)}{open(g) && g.rows.map((r) => oneRun(r, !each && g.rows.length > 1))}</Fragment>))}</tbody>
        </table>
      </div>
      <Pages s={s} shown={tb.shown} total={tb.total} />
    </>
  );
}

/** FIN-1 C6: a run's star - to find it again (*Starred only*, Rounds so far). */
export function Star({ round, run, on }: { round: number; run: number; on: boolean }) {
  const t = useT();
  const label = t(on ? "ctUnstarRun" : "ctStarRun", { n: String(run) });
  return <button type="button" className={`iconbtn sm rt-star-btn${on ? " on" : ""}`} aria-pressed={on} title={label} aria-label={label}
    onClick={(e) => { e.stopPropagation(); setStar(round, run, !on); }}><Icon.Star width={14} height={14} /></button>;
}

/** EV4: the last round sent - each run's state (waiting / running / done / failed, with the reason, / no results), its time
 *  and its own log; the round's check (sent, back, failed, rows of no run, duplicates, outputs no row has); *Re-run
 *  failed* and *Merge again*. Polled while the round runs (read only: nothing written). */
function Sent({ s, onLimit }: { s: TableState; onLimit: () => void }) {
  const t = useT();
  const lang = useApp((x) => x.lang);
  const path = useStudyPanel((x) => x.path);
  const [log, setLog] = useState<{ run: string; text: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const { t: tb, error } = s.sent;
  const why = useRunWhy();
  // U6: a run that takes far longer than the others is marked, not ended
  const waiting = useStudyPanel((x) => x.loopProgress?.now?.waiting ?? 0);              // waiting is not running (U4)
  const starred = useStudyPanel((x) => (tb ? starredOf(x.study, tb.round).join(",") : "")), stars = starred ? starred.split(",").map(Number) : [];
  const slowRuns = useStudyPanel((x) => x.loopProgress?.now?.slow);
  const slow = new Map((slowRuns ?? []).map((x) => [x.run_id, x]));
  const cols = useOrder(tb?.columns ?? []);
  if (!tb) return <><p className="empty-note rt-none nr-none">{error || t("swReading")}</p></>;
  const rep = tb.status.report, live = tb.live;
  // while it runs the line on top says how it goes: this one only when something is wrong
  const trouble = !!rep && (rep.failed.length > 0 || rep.timed_out > 0 || (rep.missing > 0 && !live) || !!rep.unmatched || !!rep.duplicates || !!rep.merge_error);
  const act = async (what: "rerun" | "merge") => {
    if (what === "rerun" && isUnsaved() && !(await saveStudyDialog(t))) return;     // the server sends the saved command: the one on screen
    setBusy(true);
    try {
      if (what === "rerun") { notify(t("nrRerunSent", { n: (await studyApi.rerunFailed(path)).again })); }
      else await mergeRound(t);
      s.again();
    } catch (e) { notifyError(e); } finally { setBusy(false); }
  };
  const showLog = async (run: string) => {
    if (log?.run === run) { setLog(null); return; }
    try { setLog({ run, text: (await studyApi.runLog(path, run)).text }); } catch (e) { notifyError(e); }
  };
  const whys = tb.rows.some((r) => r.why);
  const wide = 5 + (tb.tables.length ? 1 : 0) + cols.length + (whys ? 1 : 0);
  return (
    <div className="nr-runs" data-round={tb.round} data-live={live ? "1" : "0"} onClickCapture={s.stay}>
      <div className="rt-head">
        {live && !trouble ? null : rep ? <p className="card-meta nr-report" role="status">{t(rep.back + rep.failed.length || !s.sent.t?.written ? "nrReport" : "nrReportWritten", { k: rep.round, sent: rep.sent, back: rep.back, failed: rep.failed.length, timed: rep.timed_out, stopped: rep.stopped ?? 0, missing: rep.missing - (rep.stopped ?? 0), running: rep.running - (rep.running ? waiting : 0) })}
          {!!rep.unmatched && <> · {t("nrUnmatched", { n: rep.unmatched })}</>}
          {!!rep.duplicates && <> · {t("nrDuplicates", { n: rep.duplicates })}</>}
          {!live && rep.outputs_missing.length > 0 && <> · <span className="sw-error">{t("nrOutputsMissing", { list: rep.outputs_missing.join(", ") })}</span></>}
          {!!rep.merge_error && <span className="sw-error nr-merge-error"> · {t("nrMergeError")} <bdi dir="ltr">{rep.merge_error}</bdi></span>}
          {rep.ended && <span className="nr-ended" data-reason={rep.ended.reason}> · {t(`nrEnded_${rep.ended.reason}` as TKey)}</span>}
          {!!rep.skipped?.rows && <span className="nr-skipped"> · {t("nrSkipped", { n: rep.skipped.rows })} <bdi dir="ltr" className="mono">{rep.skipped.where.map((w) => `${w.file.split(/[\\/]/).pop() ?? w.file}: ${w.lines.join(", ")}`).join("; ")}</bdi></span>}</p>
          : <p className="card-meta cp-run-states" role="status">{t("cpRunsCount", { k: tb.round, done: tb.status.counts.done, sub: tb.status.counts.submitted, failed: tb.status.counts.failed, missing: tb.status.counts.missing })}</p>}
        <span className="spacer" />
        {(tb.again > 0 && tb.all > PAGE || s.only === "failed") && <button className={`btn outline sm rt-only${s.only === "failed" ? " on" : ""}`} aria-pressed={s.only === "failed"}
          onClick={() => { s.setOnly(s.only === "failed" ? "" : "failed"); s.setPage(0); }}>{t("rtOnlyFailed", { n: tb.again })}</button>}
        {(stars.length > 0 || s.only === "starred") && <button className={`btn outline sm rt-starred${s.only === "starred" ? " on" : ""}`} aria-pressed={s.only === "starred"}
          onClick={() => { s.setOnly(s.only === "starred" ? "" : "starred"); s.setPage(0); }}>{t("ctStarredOnly", { n: stars.length })}</button>}
        {tb.again > 0 && <button className="btn outline sm nr-rerun" disabled={busy || live} onClick={() => { void act("rerun"); }}>{t("nrRerun", { n: tb.again })}</button>}
        {/* B2: while the round runs it is *More ▸ Read the results now* */}
        {!live && <button className="btn outline sm nr-merge" disabled={busy} title={t("nrMergeTip")} onClick={() => { void act("merge"); }}>{t("nrMergeAgain")}</button>}
      </div>
      <div className="sw-table-wrap rt-wrap">
        <table className={`sw-table rt-table${whys ? " has-why" : ""}`}>
          <thead><tr><th className="rt-star" aria-label={t("ctStar")} /><th className="num">#</th>{tb.tables.length > 0 && <th>{t("nrTable")}</th>}
            {cols.map((x) => <th key={x.name} className={x.numeric ? "num" : ""}><bdi dir="ltr">{x.name}</bdi></th>)}
            {whys && <th className="rt-why">{t("plWhy")}</th>}<th>{t("nrState")}</th><th className="num">{t("nrTime")}</th><th className="rt-state">{t("rtLogResult")}</th></tr></thead>
          <tbody>{tb.rows.map((r) => {
            const run = r.run!, now = run.live ?? run.state;
            // its program ended, and while the round runs its file is still awaited
            const st = live && now === "missing" ? "file" : now, bad = st === "failed" || st === "timed_out" || st === "missing";
            return (
              <Fragment key={run.run_id}>
                <tr data-n={r.n} data-run={run.run_id} data-state={run.state} data-live={st} aria-selected={s.sel === r.n} className={s.sel === r.n ? "sel" : ""} onClick={() => s.setSel(r.n)}>
                  <td className="rt-star"><Star round={tb.round} run={r.n} on={stars.includes(r.n)} /></td><td className="num">{r.n}</td>{tb.tables.length > 0 && <td>{r.table}</td>}
                  {cols.map((x) => <td key={x.name} className={x.numeric ? "num" : ""}><bdi dir="ltr">{cellText(r.values[x.name]) || "–"}</bdi></td>)}
                  {whys && <Why why={r.why} />}
                  <td className={bad ? "sw-error" : st === "done" ? "rt-done" : st === "file" ? "card-meta" : ""}>{t(st === "file" ? "rvWaitsFile" : `nrState_${st}` as TKey)}{slow.has(run.run_id) && <> <span className="sw-warn-txt rt-slow">{t("rvSlow", { t: howLong(t, slow.get(run.run_id)!.seconds), m: howLong(t, slow.get(run.run_id)!.median_s) })}</span> <button className="linklike rt-limit" onClick={onLimit}>{t("rvLimit")}</button></>}{run.code && st !== "stopped" && st !== "not_started" ? ` (${run.code})` : ""}{(run.reason || run.why) && st !== "stopped" && st !== "not_started" ? <span className="nr-reason" dir="auto">: {why(run)}</span> : null}</td>
                  <td className="num">{run.seconds != null ? <bdi dir="ltr">{fmtNum(run.seconds, lang, 3)} s</bdi> : ""}</td>
                  <td className="rt-state">{run.log && <button className="linklike nr-log" aria-expanded={log?.run === run.run_id} onClick={() => { void showLog(run.run_id); }}>{t("nrShowLog")}</button>}{" "}
                    {run.result && <bdi dir="ltr" className="hint mono rt-result" title={run.result}>{run.result.split("/").pop()}</bdi>}</td>
                </tr>
                {log?.run === run.run_id && <tr className="nr-log-row"><td colSpan={wide}><pre dir="ltr" className="nr-log-text">{log.text || "-"}</pre></td></tr>}
              </Fragment>);
          })}</tbody>
        </table>
      </div>
      <Pages s={s} shown={tb.shown} total={tb.total} />
    </div>
  );
}
